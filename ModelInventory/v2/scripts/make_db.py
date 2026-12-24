"""Sinh DB TEST (dữ liệu giả) và DB PROD sạch. Không có tài khoản; đặt Admin bằng setup_db.py."""
import sys
from datetime import date, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import init_db, connect, INTEGRITY_SQL


def add(c, table, **kw):
    for r in c.execute(f"PRAGMA table_info({table})"):
        if r["notnull"] and r["dflt_value"] is None and not r["pk"] and r["name"] not in kw:
            kw[r["name"]] = date.today().isoformat()
    return c.execute(f"INSERT INTO {table}({','.join(kw)}) VALUES({','.join('?'*len(kw))})", list(kw.values())).lastrowid


def day(n):
    return (date.today() + timedelta(days=n)).isoformat()


def build(path, demo):
    path = Path(path)
    path.unlink(missing_ok=True)
    init_db(path, enable_wal=False)
    c = connect(path)
    c.executescript(INTEGRITY_SQL)
    if demo:
        u = add(c, "units", unit_name="Đơn vị thử nghiệm")
        for i, (color, due) in enumerate([("Xanh", 200), ("Vàng", 10), ("Đỏ", -10)], 1):
            m = i
            add(c, "models", model_id=i, model_name=f"Mô hình TEST {i}", model_type="Khác", risk_level=i,
                    owner_unit_id=u, validator_unit_id=u, lifecycle_stage="Sử dụng mô hình")
            v = add(c, "model_versions", model_id=m, version="1.0")
            c.execute("UPDATE models SET current_version_id=? WHERE model_id=?", (v, m))
            add(c, "validation_history", model_version_id=v, validation_type="Kiểm định định kỳ",
                validation_start_date=day(-100), validation_end_date=day(-90), validation_result=color)
            add(c, "validation_plan", model_id=m, plan_year=int(day(due)[:4]),
                planned_validation_date=day(due), status="Chưa bắt đầu")
    c.commit()
    c.close()


if __name__ == "__main__":
    d = Path(__file__).resolve().parents[1] / "data"
    d.mkdir(exist_ok=True)
    build(d / "model_inventory_test.db", True)
    build(d / "model_inventory_prod.db", False)
