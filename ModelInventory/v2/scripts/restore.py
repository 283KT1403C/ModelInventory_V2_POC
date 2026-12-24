"""Khôi phục DB từ bản sao lưu (tắt ứng dụng trước). DB hiện tại được giữ lại thành .before-restore."""
import argparse, sqlite3


def restore(backup, target):
    src = sqlite3.connect(f"file:{backup}?mode=ro", uri=True)
    try:
        if src.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Bản sao lưu bị hỏng.")
        src.execute("SELECT 1 FROM models LIMIT 1")
        dst = sqlite3.connect(target)
        old = sqlite3.connect(f"{target}.before-restore.db")
        dst.backup(old)
        src.backup(dst)
        old.close(); dst.close()
    finally:
        src.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--backup", required=True)
    ap.add_argument("--db", required=True)
    a = ap.parse_args()
    restore(a.backup, a.db)
    print("[OK] Đã khôi phục.")
