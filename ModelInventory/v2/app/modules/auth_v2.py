from datetime import datetime, timedelta
import streamlit as st

from ..db import connect, get_table_columns, is_protected_poc_db, now
from ..security import is_password_hashed, verify_password

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


def _write_auth_log(con, username, action, details="", db_path=None):
    """Ghi tracklog xác thực an toàn (không ghi mật khẩu/token; không sửa DB POC gốc)."""
    try:
        if is_protected_poc_db(db_path):
            return
        con.execute(
            """
            INSERT INTO tracklog(username, action, model_id, timestamp, details)
            VALUES(?,?,?,?,?)
            """,
            (username, action, None, now(), details),
        )
        con.commit()
    except Exception:
        # Không để lỗi ghi log làm gián đoạn phản hồi bảo mật khi DB thiếu bảng/quyền ghi
        pass


def authenticate_user(username, password, db_path=None):
    """
    Xác thực tài khoản bằng mật khẩu băm scrypt.
    Trả về tuple: (ok: bool, user: dict | None, code: str, message: str)
    """
    uname = str(username or "").strip()
    pwd = "" if password is None else str(password)

    if not uname or not pwd:
        return False, None, "MISSING_CREDENTIALS", "Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu."

    con = connect(db_path)
    try:
        cols = get_table_columns(con, "users")
        has_lock_cols = {"failed_attempts", "locked_until"}.issubset(cols)
        has_must_change = "must_change_password" in cols

        select_cols = ["username", "password", "role", "full_name", "unit_id"]
        if has_lock_cols:
            select_cols.extend(["failed_attempts", "locked_until"])
        if has_must_change:
            select_cols.append("must_change_password")

        row = con.execute(
            f"SELECT {', '.join(select_cols)} FROM users WHERE username = ?",
            (uname,),
        ).fetchone()

        if not row:
            _write_auth_log(con, uname, "LOGIN_FAILED", "Tài khoản không tồn tại", db_path=db_path)
            return False, None, "INVALID_CREDENTIALS", "Tên đăng nhập hoặc mật khẩu không đúng."

        user_row = dict(row)

        if has_lock_cols and user_row.get("locked_until"):
            try:
                locked_until = datetime.fromisoformat(str(user_row["locked_until"]))
                if locked_until > datetime.now():
                    _write_auth_log(con, uname, "LOGIN_LOCKED", "Đăng nhập trong thời gian tạm khóa", db_path=db_path)
                    return (
                        False,
                        None,
                        "ACCOUNT_LOCKED",
                        "Tài khoản đang tạm khóa do nhập sai nhiều lần. Vui lòng thử lại sau.",
                    )
            except ValueError:
                pass

        stored_pwd = user_row.get("password")
        if not is_password_hashed(stored_pwd):
            _write_auth_log(con, uname, "LOGIN_BLOCKED_LEGACY", "Mật khẩu chưa được băm an toàn", db_path=db_path)
            return (
                False,
                None,
                "LEGACY_PLAINTEXT",
                "Tài khoản đang dùng định dạng mật khẩu cũ không an toàn. "
                "Vui lòng chạy migrate_phase1.py hoặc scripts/reset_admin.py trên bản sao DB làm việc.",
            )

        if not verify_password(pwd, stored_pwd):
            if has_lock_cols and not is_protected_poc_db(db_path):
                attempts = int(user_row.get("failed_attempts") or 0) + 1
                if attempts >= MAX_FAILED_ATTEMPTS:
                    lock_time = (datetime.now() + timedelta(minutes=LOCKOUT_MINUTES)).isoformat(timespec="seconds")
                    con.execute(
                        "UPDATE users SET failed_attempts = ?, locked_until = ? WHERE username = ?",
                        (attempts, lock_time, uname),
                    )
                    con.commit()
                    _write_auth_log(con, uname, "LOGIN_LOCKED", f"Sai mật khẩu {attempts} lần liên tiếp", db_path=db_path)
                    return (
                        False,
                        None,
                        "ACCOUNT_LOCKED",
                        f"Nhập sai quá {MAX_FAILED_ATTEMPTS} lần. Tài khoản bị tạm khóa {LOCKOUT_MINUTES} phút.",
                    )
                con.execute(
                    "UPDATE users SET failed_attempts = ? WHERE username = ?",
                    (attempts, uname),
                )
                con.commit()

            _write_auth_log(con, uname, "LOGIN_FAILED", "Sai mật khẩu", db_path=db_path)
            return False, None, "INVALID_CREDENTIALS", "Tên đăng nhập hoặc mật khẩu không đúng."

        if has_lock_cols and not is_protected_poc_db(db_path):
            con.execute(
                "UPDATE users SET failed_attempts = 0, locked_until = NULL WHERE username = ?",
                (uname,),
            )
            con.commit()

        _write_auth_log(con, uname, "LOGIN_SUCCESS", "Đăng nhập thành công", db_path=db_path)
        return (
            True,
            {
                "username": user_row["username"],
                "role": user_row["role"],
                "full_name": user_row.get("full_name") or user_row["username"],
                "unit_id": user_row.get("unit_id"),
                "must_change_password": bool(user_row.get("must_change_password", 0)),
            },
            "OK",
            "Đăng nhập thành công.",
        )
    finally:
        con.close()


def login():
    if st.session_state.get("user"):
        return True

    st.sidebar.markdown("### 🔐 Đăng nhập")
    u = st.sidebar.text_input("Tên đăng nhập", key="login_username")
    p = st.sidebar.text_input("Mật khẩu", type="password", key="login_password")

    if st.sidebar.button("Đăng nhập", use_container_width=True, key="login_submit"):
        ok, user, _code, message = authenticate_user(u, p)
        if ok and user:
            st.session_state.update(
                user=user["username"],
                role=user["role"],
                full_name=user["full_name"],
                unit_id=user["unit_id"],
                must_change_password=user["must_change_password"],
            )
            st.rerun()
        else:
            st.sidebar.error(message)

    return False


def logout():
    if st.session_state.get("user"):
        with st.sidebar.expander("Đổi mật khẩu"):
            o = st.text_input("Mật khẩu hiện tại", type="password", key="pw_old")
            n = st.text_input("Mật khẩu mới", type="password", key="pw_new")
            if st.button("Lưu", key="pw_save"):
                u = st.session_state["user"]
                u = u["username"] if isinstance(u, dict) else u
                ok, msg = change_password(u, o, n)
                (st.success if ok else st.error)(msg)
    if st.session_state.get("user") and st.sidebar.button("Đăng xuất", use_container_width=True, key="logout_submit"):
        username = st.session_state.get("user")
        con = connect()
        try:
            _write_auth_log(con, username, "LOGOUT", "Đăng xuất chủ động")
        finally:
            con.close()
        from ..sessions import revoke
        revoke(st.session_state.get("_token"))
        st.session_state.clear()
        st.rerun()


def require_admin():
    if st.session_state.get("role") != "Admin":
        st.error("Bạn không có quyền thực hiện thao tác này.")
        st.stop()


def change_password(username, old, new, db_path=None):
    from ..security import hash_password, validate_password_policy
    ok, msg = validate_password_policy(new)
    if not ok:
        return False, msg
    con = connect(db_path)
    try:
        row = con.execute("SELECT password FROM users WHERE username=?", (username,)).fetchone()
        if not row or not verify_password(old, row["password"]):
            return False, "Mật khẩu hiện tại không đúng."
        con.execute("UPDATE users SET password=?, must_change_password=0 WHERE username=?",
                    (hash_password(new), username))
        con.commit()
        _write_auth_log(con, username, "CHANGE_PASSWORD", db_path=db_path)
        return True, "Đã đổi mật khẩu."
    finally:
        con.close()
