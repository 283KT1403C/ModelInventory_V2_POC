"""
CLI đặt lại mật khẩu an toàn thay thế reset_admin_plain.py.
- Nhập mật khẩu ẩn qua getpass (không hardcode credential).
- Băm scrypt có salt ngẫu nhiên.
- Mở khóa tài khoản (reset failed_attempts, locked_until).
- Ghi tracklog (không ghi mật khẩu).
- Từ chối thao tác trực tiếp lên database POC gốc.
"""

import argparse
import getpass
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from app.db import connect, get_table_columns, is_protected_poc_db, now
from app.security import hash_password, validate_password_policy


def reset_password(db_path, username, new_password, must_change_password=False):
    target = Path(db_path).resolve()
    if is_protected_poc_db(target):
        raise RuntimeError(
            "Từ chối ghi trực tiếp lên database POC gốc. "
            "Vui lòng sao chép sang DB TEST/DEV/PROD trước."
        )
    if not target.exists():
        raise FileNotFoundError(f"Không tìm thấy database: {target}")

    username = username.strip()
    ok, msg = validate_password_policy(new_password)
    if not ok:
        raise ValueError(msg)

    pwd_hash = hash_password(new_password)
    ts = now()

    con = connect(target)
    try:
        cols = get_table_columns(con, "users")
        row = con.execute("SELECT username FROM users WHERE username = ?", (username,)).fetchone()
        if not row:
            raise ValueError(f"Không tìm thấy tài khoản '{username}'.")

        if {"must_change_password", "failed_attempts", "locked_until", "updated_at"}.issubset(cols):
            con.execute(
                """
                UPDATE users
                SET password = ?,
                    must_change_password = ?,
                    failed_attempts = 0,
                    locked_until = NULL,
                    updated_at = ?
                WHERE username = ?
                """,
                (pwd_hash, int(must_change_password), ts, username),
            )
        else:
            con.execute(
                "UPDATE users SET password = ? WHERE username = ?",
                (pwd_hash, username),
            )

        con.execute(
            "INSERT INTO tracklog(username, action, model_id, timestamp, details) VALUES(?,?,?,?,?)",
            ("CLI", "RESET_PASSWORD", None, ts, f"Đặt lại mật khẩu cho tài khoản '{username}'"),
        )
        con.commit()
    finally:
        con.close()


def main():
    parser = argparse.ArgumentParser(description="Đặt lại mật khẩu tài khoản an toàn (scrypt).")
    parser.add_argument("--db", required=True, help="Đường dẫn file database đích (không phải DB POC gốc).")
    parser.add_argument("--username", default="admin", help="Tên đăng nhập cần đặt lại.")
    parser.add_argument("--must-change-password", action="store_true", help="Bắt buộc đổi mật khẩu lần đăng nhập tới.")
    args = parser.parse_args()

    pwd = getpass.getpass(f"Nhập mật khẩu mới cho '{args.username}': ")
    confirm = getpass.getpass("Xác nhận mật khẩu mới: ")
    if pwd != confirm:
        print("[ERROR] Mật khẩu xác nhận không khớp.")
        sys.exit(1)

    try:
        reset_password(args.db, args.username, pwd, must_change_password=args.must_change_password)
        print(f"[OK] Đã đặt lại mật khẩu (scrypt) và mở khóa cho '{args.username}'.")
    except Exception as exc:
        print(f"[ERROR] {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
