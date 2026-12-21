import sqlite3

DB_PATH = "data/models.db"
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute("""
INSERT OR REPLACE INTO users (username, password, role, full_name, email)
VALUES ('admin', 'admin123', 'Admin', 'Quản trị viên hệ thống', 'admin@bidv.vn')
""")
conn.commit()
conn.close()
print("✅ Đã tạo lại user admin (mật khẩu: admin123, dạng text).")
