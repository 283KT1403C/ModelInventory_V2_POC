"""Kiểm định đột xuất, quản lý User, xuất toàn bộ dữ liệu."""
import io, sqlite3, tempfile
from datetime import date
from pathlib import Path
import pandas as pd
import streamlit as st
from .db import connect, now
from .security import hash_password, validate_password_policy


def add_adhoc(model_id, day, result, reason):
    if not reason.strip():
        return "Bắt buộc ghi lý do kiểm định đột xuất."
    con = connect()
    try:
        m = con.execute("SELECT current_version_id v FROM models WHERE model_id=?", (model_id,)).fetchone()
        if not m or not m["v"]:
            return "Mô hình chưa có phiên bản hiện hành."
        con.execute("""INSERT INTO validation_history(model_version_id,validation_type,validation_start_date,
            validation_end_date,validation_result,validation_notes,created_at) VALUES(?,'Kiểm định đột xuất',?,?,?,?,?)""",
            (m["v"], str(day), str(day), result, reason.strip(), now()))
        con.commit()
    finally:
        con.close()


def save_user(name, password, role, full_name):
    ok, msg = validate_password_policy(password)
    if not ok or not name.strip():
        return msg or "Thiếu tên đăng nhập."
    con = connect()
    try:
        con.execute("""INSERT INTO users(username,password,role,full_name) VALUES(?,?,?,?)
            ON CONFLICT(username) DO UPDATE SET password=excluded.password, role=excluded.role,
            full_name=excluded.full_name, failed_attempts=0, locked_until=NULL""",
            (name.strip(), hash_password(password), role, full_name.strip() or name.strip()))
        con.commit()
    finally:
        con.close()


def export_xlsx():
    con, out = connect(), io.BytesIO()
    tables = [r[0] for r in con.execute("""SELECT name FROM sqlite_master WHERE type='table'
        AND name NOT LIKE 'sqlite_%' AND name NOT IN ('users','app_sessions','user_sessions')""")]
    order = ["models", "model_versions", "validation_plan", "validation_history", "recommendations",
             "monitoring_reports", "model_builders"]
    last = ["units", "tracklog"]
    tables.sort(key=lambda t: order.index(t) if t in order else len(order) + (t in last))
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        for t in tables:
            df = pd.read_sql_query(f'SELECT * FROM "{t}"', con)
            # chặn công thức Excel chèn từ dữ liệu nhập
            df = df.apply(lambda s: s.map(lambda v: "'" + v if isinstance(v, str) and v[:1] in "=+-@" else v))
            df.to_excel(w, sheet_name=t[:31], index=False)
    con.close()
    return out.getvalue()


def render(choice, role):
    if choice == "Báo cáo & Xuất dữ liệu":
        st.download_button("Tải toàn bộ dữ liệu (Excel)", export_xlsx(), "model_inventory.xlsx")
    if role != "Admin":
        return
    if choice == "Cài đặt hệ thống":
        settings()
    if choice != "Kiểm định mô hình":
        return
    with st.expander("Kiểm định đột xuất (không cần kế hoạch)"):
        con = connect()
        models = {f'{r["model_id"]} - {r["model_name"]}': r["model_id"]
                  for r in con.execute("SELECT model_id,model_name FROM models")}
        con.close()
        with st.form("adhoc", clear_on_submit=True):
            m = st.selectbox("Mô hình", list(models))
            d = st.date_input("Ngày kết thúc", date.today(), max_value=date.today())
            r = st.selectbox("Kết quả", ["Xanh", "Vàng", "Đỏ"])
            why = st.text_area("Lý do")
            if st.form_submit_button("Lưu") and m:
                err = add_adhoc(models[m], d, r, why)
                st.error(err) if err else st.success("Đã lưu.")


def disable_user(name, actor):
    """Khóa vô thời hạn và thu hồi phiên; mở lại bằng cách lưu lại tài khoản."""
    if name == actor:
        return "Không thể tự vô hiệu hóa tài khoản đang dùng."
    con = connect()
    try:
        con.execute("UPDATE users SET locked_until='9999-12-31T00:00:00' WHERE username=?", (name,))
        if con.execute("SELECT 1 FROM sqlite_master WHERE name='app_sessions'").fetchone():
            con.execute("DELETE FROM app_sessions WHERE username=?", (name,))
        con.commit()
    finally:
        con.close()


def backup_bytes():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "b.db"
        src, dst = connect(), sqlite3.connect(p)
        src.backup(dst)
        src.close(); dst.close()
        return p.read_bytes()


def settings():
    with st.expander("Quản lý User (tạo mới, đổi quyền, reset, mở khóa)"):
        with st.form("users", clear_on_submit=True):
            n = st.text_input("Tên đăng nhập")
            f = st.text_input("Họ tên")
            ro = st.selectbox("Quyền", ["User", "Admin"])
            pw = st.text_input("Mật khẩu mới", type="password")
            if st.form_submit_button("Lưu tài khoản"):
                err = save_user(n, pw, ro, f)
                st.error(err) if err else st.success("Đã lưu.")
        con = connect()
        names = [r[0] for r in con.execute("SELECT username FROM users")]
        con.close()
        who = st.selectbox("Vô hiệu hóa tài khoản", names)
        if st.button("Vô hiệu hóa"):
            err = disable_user(who, st.session_state.get("user"))
            st.error(err) if err else st.success("Đã vô hiệu hóa.")
    with st.expander("Nhật ký thao tác (500 dòng mới nhất)"):
        con = connect()
        st.dataframe(pd.read_sql_query("SELECT * FROM tracklog ORDER BY rowid DESC LIMIT 500", con))
        con.close()
    with st.expander("Sao lưu"):
        st.download_button("Tải bản sao lưu DB", backup_bytes(), "model_inventory_backup.db")
