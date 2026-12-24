"""
CLI tạo tài khoản Admin/User an toàn (mật khẩu băm scrypt, nhập ẩn qua getpass).
Từ chối thao tác trực tiếp lên database POC gốc.
"""

import argparse
import getpass
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from app.db import connect, get_table_columns, init_db, is_protected_poc_db, now
from app.security import hash_password, validate_password_policy


def create_user(db_path, username, password, role="Admin", full_name="", unit_id=None, must_change_password=False):
    target = Path(db_path).resolve()
    if is_protected_poc_db(target):
        raise RuntimeError(
            "Từ chối ghi trực tiếp lên database POC gốc. "
            "Vui lòng sao chép sang DB TEST/DEV/PROD trước."
        )

    username = username.strip()
    if not username:
        raise ValueError("Username không được để trống.")
    if role not in ("Admin", "User"):
        raise ValueError("Role chỉ chấp nhận 'Admin' hoặc 'User'.")

    ok, msg = validate_password_policy(password)
    if not ok:
        raise ValueError(msg)

    init_db(target, enable_wal=True, allow_mutate_existing=False)
    pwd_hash = hash_password(password)
    ts = now()

    con = connect(target)
    try:
        cols = get_table_columns(con, "users")
        existing = con.execute("SELECT username FROM users WHERE username = ?", (username,)).fetchone()
        if existing:
            raise ValueError(f"Tài khoản '{username}' đã tồn tại. Dùng reset_admin.py để đặt lại mật khẩu.")

        if {"must_change_password", "failed_attempts", "locked_until", "updated_at"}.issubset(cols):
            con.execute(
                """
                INSERT INTO users(
                    username, password, role, full_name, unit_id,
                    must_change_password, failed_attempts, locked_until, updated_at
                )
                VALUES(?,?,?,?,?,?,?,?,?)
                """,
                (username, pwd_hash, role, full_name or username, unit_id, int(must_change_password), 0, None, ts),
            )
        else:
            con.execute(
                "INSERT INTO users(username, password, role, full_name, unit_id) VALUES(?,?,?,?,?)",
                (username, pwd_hash, role, full_name or username, unit_id),
            )

        con.execute(
            "INSERT INTO tracklog(username, action, model_id, timestamp, details) VALUES(?,?,?,?,?)",
            ("CLI", "CREATE_USER", None, ts, f"Tạo tài khoản '{username}' với role '{role}'"),
        )
        con.commit()
    finally:
        con.close()


def main():
    parser = argparse.ArgumentParser(description="Tạo tài khoản an toàn (scrypt).")
    parser.add_argument("--db", required=True, help="Đường dẫn file database đích (không phải DB POC gốc).")
    parser.add_argument("--username", required=True, help="Tên đăng nhập.")
    parser.add_argument("--role", default="Admin", choices=["Admin", "User"], help="Vai trò tài khoản.")
    parser.add_argument("--full-name", default="", help="Họ tên hiển thị.")
    parser.add_argument("--unit-id", type=int, default=None, help="unit_id (tùy chọn).")
    parser.add_argument("--must-change-password", action="store_true", help="Bắt buộc đổi mật khẩu ở lần đăng nhập sau.")
    args = parser.parse_args()

    pwd = getpass.getpass("Nhập mật khẩu mới: ")
    confirm = getpass.getpass("Xác nhận mật khẩu: ")
    if pwd != confirm:
        print("[ERROR] Mật khẩu xác nhận không khớp.")
        sys.exit(1)

    try:
        create_user(
            args.db,
            args.username,
            pwd,
            role=args.role,
            full_name=args.full_name,
            unit_id=args.unit_id,
            must_change_password=args.must_change_password,
        )
        print(f"[OK] Đã tạo tài khoản '{args.username}' ({args.role}) với mật khẩu băm scrypt.")
    except Exception as exc:
        print(f"[ERROR] {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
