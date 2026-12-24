import sqlite3, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import app.db as db
from make_db import build, add, day


@pytest.fixture
def c(tmp_path, monkeypatch):
    p = tmp_path / "t.db"
    build(p, True)
    monkeypatch.setattr(db, "DB_PATH", p)
    con = db.connect(p)
    yield con
    con.close()


def test_one_validation_one_plan(c):
    c.execute("UPDATE validation_plan SET actual_validation_id=1 WHERE plan_id=1")
    with pytest.raises(sqlite3.IntegrityError):
        c.execute("UPDATE validation_plan SET actual_validation_id=1 WHERE plan_id=2")


def test_done_requires_validation(c):
    with pytest.raises(sqlite3.IntegrityError):
        c.execute("UPDATE validation_plan SET status='Đã hoàn thành' WHERE plan_id=1")


def test_alerts_and_retired(c):
    from app.services import attention_models as am
    assert {int(x["model_id"]): x["severity"] for x in am()} == {2: "Theo dõi", 3: "Cao"}
    c.execute("UPDATE models SET lifecycle_stage='Ngừng/Dừng sử dụng mô hình'"); c.commit()
    assert [x["reasons"] for x in am() if int(x["model_id"]) == 2] == ["Kết quả kiểm định Vàng"]


def test_cycle_survives_new_version(c):
    from app.services import next_validation_estimated as nxt
    before = nxt(1)
    v = add(c, "model_versions", model_id=1, version="2.0")
    c.execute("UPDATE models SET current_version_id=? WHERE model_id=1", (v,)); c.commit()
    assert before == nxt(1) == db.calculate_next_validation(day(-90), 1)


def test_user_is_read_only(c):
    c.set_authorizer(db.user_authorizer)
    for sql in ("DELETE FROM models", "UPDATE models SET risk_level=1", "UPDATE users SET role='Admin'"):
        with pytest.raises(sqlite3.DatabaseError):
            c.execute(sql)
    assert c.execute("SELECT COUNT(*) FROM models").fetchone()[0] == 3


def test_session_expiry_and_revoke(c):
    from app import sessions as s
    c.execute("INSERT INTO users(username,password,role,full_name) VALUES('a','x','Admin','A')"); c.commit()
    t = s.create("a", now=1000)
    assert s.validate(t, now=1100)["role"] == "Admin"
    assert s.validate(t, now=1100 + s.IDLE) is None
    t = s.create("a", now=1000)
    s.revoke(t)
    assert s.validate(t, now=1001) is None
    t = s.create("a", now=1000)
    c.execute("UPDATE users SET password='y'"); c.commit()
    assert s.validate(t, now=1001) is None


def test_audit_adhoc_user_export(c):
    from app import extras as x
    db.ensure_integrity()
    c.execute("UPDATE validation_plan SET planned_validation_date='2030-01-01' WHERE plan_id=1"); c.commit()
    assert c.execute("SELECT COUNT(*) FROM tracklog WHERE action='ĐIỀU CHỈNH NGÀY KẾ HOẠCH'").fetchone()[0] == 1
    assert x.add_adhoc(1, day(0), "Đỏ", "") 
    assert x.add_adhoc(1, day(0), "Đỏ", "sự cố") is None
    assert x.save_user("u2", "Abcdefg123", "User", "") is None
    assert x.export_xlsx()[:2] == b"PK"


def test_disable_audit_values_missing_data(c):
    from app import extras as x
    from app.services import attention_models as am
    db.ensure_integrity()
    x.save_user("u3", "Abcdefg123", "User", "")
    assert x.disable_user("u3", "admin") is None
    c.execute("DELETE FROM validation_plan WHERE model_id=1")
    c.execute("DELETE FROM validation_history WHERE model_version_id=1"); c.commit()
    assert "Thiếu dữ liệu" in next(m["reasons"] for m in am() if int(m["model_id"]) == 1)
    assert c.execute("SELECT COUNT(*) FROM tracklog WHERE action='DELETE validation_plan'").fetchone()[0] == 1
    assert x.backup_bytes()[:6] == b"SQLite"


def test_backup_restore(c, tmp_path):
    from app import extras as x
    from restore import restore
    b = tmp_path / "bk.db"
    b.write_bytes(x.backup_bytes())
    c.execute("DELETE FROM models"); c.commit()
    restore(b, db.DB_PATH)
    assert c.execute("SELECT COUNT(*) FROM models").fetchone()[0] == 3
    (tmp_path / "bad.db").write_bytes(b"x" * 200)
    with pytest.raises(Exception):
        restore(tmp_path / "bad.db", db.DB_PATH)


def test_admin_forms(c):
    from streamlit.testing.v1 import AppTest
    from app.security import hash_password
    c.execute("INSERT INTO users(username,password,role,full_name) VALUES('a',?,'Admin','A')", (hash_password("Testpass2026"),)); c.commit()
    at = AppTest.from_file(str(ROOT / "app/model_inventory_v2.py"), default_timeout=60).run()
    at.text_input[0].input("a"); at.text_input[1].input("Testpass2026"); at.button[0].click().run()
    at.sidebar.radio[0].set_value("Kiểm định mô hình").run()
    next(t for t in at.text_area if t.label == "Lý do").input("sự cố")
    next(b for b in at.button if b.label == "Lưu" and b.key != "pw_save").click().run()
    assert c.execute("SELECT COUNT(*) FROM validation_history WHERE validation_type='Kiểm định đột xuất'").fetchone()[0] == 1
    at.sidebar.radio[0].set_value("Cài đặt hệ thống").run()
    next(t for t in at.text_input if t.label == "Tên đăng nhập").input("u9")
    next(t for t in at.text_input if t.label == "Mật khẩu mới").input("Abcdefg123")
    next(b for b in at.button if b.label == "Lưu tài khoản").click().run()
    assert c.execute("SELECT role FROM users WHERE username='u9'").fetchone()[0] == "User"
    assert not at.exception


def login_admin(c, tab):
    from streamlit.testing.v1 import AppTest
    from app.security import hash_password
    c.execute("INSERT INTO users(username,password,role,full_name) VALUES('a',?,'Admin','A')", (hash_password("Testpass2026"),)); c.commit()
    at = AppTest.from_file(str(ROOT / "app/model_inventory_v2.py"), default_timeout=60).run()
    at.text_input[0].input("a"); at.text_input[1].input("Testpass2026"); at.button[0].click().run()
    at.sidebar.radio[0].set_value(tab).run()
    return at


@pytest.mark.parametrize("tab,fields,button,table", [
    ("Quản lý mô hình", {"Mã mô hình": "MH-T1", "Tên mô hình": "Mô hình form", "Phiên bản": "1.0"}, "Lưu mô hình", "models"),
    ("Khuyến nghị", {"Tên khuyến": "KN thử", "Người khuyến": "A"}, "Lưu khuyến nghị", "recommendations"),
    ("Giám sát mô hình", {"Số hồ sơ": "HS-1"}, "Lưu báo cáo", "monitoring_reports"),
])
def test_business_form(c, tab, fields, button, table):
    at = login_admin(c, tab)
    count = lambda: c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    before = count()
    for prefix, value in fields.items():
        next(t for t in at.text_input if t.label.startswith(prefix)).input(value)
    next(b for b in at.button if button in b.label).click().run()
    assert not at.exception, at.exception[0].value
    assert count() == before + 1, [e.value for e in at.error]


def test_plan_form(c):
    c.execute("DELETE FROM validation_plan"); c.commit()
    at = login_admin(c, "Kế hoạch kiểm định")
    next(s for s in at.selectbox if s.label == "Mô hình *").select_index(1).run()
    found = [b for b in at.button if "Lưu kế hoạch" in b.label]
    assert found, ([s.label for s in at.selectbox], [i.value for i in at.info], [w.value for w in at.warning])
    found[0].click().run()
    assert not at.exception, at.exception[0].value
    assert c.execute("SELECT COUNT(*) FROM validation_plan").fetchone()[0] == 1, [e.value for e in at.error]


def test_validation_form(c):
    at = login_admin(c, "Kiểm định mô hình")
    before = c.execute("SELECT COUNT(*) FROM validation_history").fetchone()[0]
    next(s for s in at.selectbox if s.label.startswith("Kế hoạch kiểm định")).select_index(1).run()
    found = [b for b in at.button if "Lưu kỳ kiểm định" in b.label]
    assert found, ([b.label for b in at.button], [s.label for s in at.selectbox], [i.value for i in at.info])
    found[0].click().run()
    assert not at.exception, at.exception[0].value
    assert c.execute("SELECT COUNT(*) FROM validation_history").fetchone()[0] == before + 1, [e.value for e in at.error]


def test_edit_model_form(c):
    at = login_admin(c, "Quản lý mô hình")
    [t for t in at.text_input if t.label.startswith("Tên mô hình")][1].input("Tên đã sửa")
    next(b for b in at.button if "Lưu thay đổi" in b.label).click().run()
    assert not at.exception, at.exception[0].value
    assert c.execute("SELECT COUNT(*) FROM models WHERE model_name='Tên đã sửa'").fetchone()[0] == 1, [e.value for e in at.error]
