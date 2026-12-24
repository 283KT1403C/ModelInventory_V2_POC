"""Tạo DB làm việc (không ghi vào DB POC gốc) và đặt mật khẩu Admin."""
import argparse, getpass, sqlite3, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from app.db import DEFAULT_POC_DB_PATH as POC, connect, init_db, is_protected_poc_db, INTEGRITY_SQL
from app.security import hash_password, validate_password_policy
from migrate_phase1 import apply_migration
from reset_admin import reset_password


def setup(target, password, clean=False):
    target = Path(target).resolve()
    if is_protected_poc_db(target):
        raise RuntimeError("DB đích không được là DB POC gốc.")
    ok, msg = validate_password_policy(password)
    if not ok:
        raise ValueError(msg)
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        if POC.exists() and not clean:
            src = sqlite3.connect(f"file:{POC.as_posix()}?mode=ro", uri=True)
            dst = sqlite3.connect(target)
            src.backup(dst)
            src.close(); dst.close()
            apply_migration(target)
        else:
            init_db(target)
    con = connect(target)
    con.executescript(INTEGRITY_SQL)
    if not con.execute("SELECT 1 FROM users WHERE username='admin'").fetchone():
        con.execute("INSERT INTO users(username,password,role,full_name) VALUES('admin',?,'Admin','Quản trị')",
                    (hash_password(password),))
        con.commit()
    con.close()
    reset_password(target, "admin", password)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--clean", action="store_true", help="DB trống, không sao chép POC")
    a = ap.parse_args()
    if Path(a.db).exists():
        c = sqlite3.connect(a.db)
        has = c.execute("SELECT 1 FROM users WHERE username='admin'").fetchone()
        c.close()
        if has:
            sys.exit(0)
    pwd = getpass.getpass("Mật khẩu Admin mới (>=8 ký tự, có chữ và số): ")
    if pwd != getpass.getpass("Nhập lại: "):
        sys.exit("Mật khẩu không khớp.")
    try:
        setup(a.db, pwd, a.clean)
    except Exception as e:
        sys.exit(f"[ERROR] {e}")
    print("[OK] Đăng nhập bằng tài khoản admin và mật khẩu vừa đặt.")
