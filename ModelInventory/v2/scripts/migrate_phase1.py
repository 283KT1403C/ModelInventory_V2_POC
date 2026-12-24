"""
Script migration Đợt 1 — nâng cấp schema ràng buộc toàn vẹn & cột bảo mật bảng users.

Đặc điểm an toàn:
1. Từ chối tuyệt đối thao tác trực tiếp lên database POC gốc.
2. Hỗ trợ --dry-run để kiểm tra pre-flight toàn bộ dữ liệu trước khi sửa.
3. Tự động tạo bản backup kèm kiểm tra SHA-256 trước khi migration.
4. Thực hiện trong transaction; nếu vi phạm constraint sẽ rollback tự động.
5. Kiểm tra PRAGMA integrity_check và PRAGMA foreign_key_check sau migration.
6. KHÔNG thêm bất kỳ ràng buộc nào cấm owner_unit_id == validator_unit_id
   hoặc cấm plan_year != year(planned_validation_date).
"""

import argparse
import hashlib
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from app.db import (
    CANONICAL_SCHEMA_SQL,
    LIFECYCLE_STAGES,
    PLAN_STATUSES,
    REC_LEVELS,
    REC_STATUSES,
    VALIDATION_RESULTS,
    VALIDATION_TYPES,
    is_protected_poc_db,
)
from app.security import is_password_hashed


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def backup_db(db_path, backup_dir=None):
    src = Path(db_path).resolve()
    dst_dir = Path(backup_dir).resolve() if backup_dir else src.parent / "backups"
    dst_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = dst_dir / f"{src.stem}.pre_phase1_{ts}{src.suffix}"
    shutil.copy2(src, dst)
    h_src = sha256_file(src)
    h_dst = sha256_file(dst)
    if h_src != h_dst:
        raise RuntimeError("Backup verification failed: SHA-256 không khớp!")
    return dst, h_dst


def preflight_audit(db_path):
    con = sqlite3.connect(f"file:{Path(db_path).resolve().as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    issues = []
    warnings = []
    try:
        # 1. Plaintext passwords
        users = con.execute("SELECT username, password FROM users").fetchall()
        plain_users = [r["username"] for r in users if not is_password_hashed(r["password"])]
        if plain_users:
            warnings.append(
                f"Có {len(plain_users)} tài khoản chưa băm mật khẩu (cần đặt lại qua reset_admin.py): {plain_users}"
            )

        # 2. Duplicate actual_validation_id
        dups = con.execute(
            """
            SELECT actual_validation_id, COUNT(*) AS cnt
            FROM validation_plan
            WHERE actual_validation_id IS NOT NULL
            GROUP BY actual_validation_id
            HAVING cnt > 1
            """
        ).fetchall()
        if dups:
            issues.append(
                f"Vi phạm UNIQUE(actual_validation_id): {len(dups)} validation_id bị gắn trùng nhiều plan."
            )

        # 3. Completed plans missing actual_validation_id
        bad_done = con.execute(
            "SELECT plan_id, model_id, plan_year FROM validation_plan WHERE status='Đã hoàn thành' AND actual_validation_id IS NULL"
        ).fetchall()
        if bad_done:
            issues.append(
                f"Vi phạm CHECK(status='Đã hoàn thành' => actual_validation_id IS NOT NULL): {len(bad_done)} kế hoạch ({[dict(r) for r in bad_done]})."
            )

        # 4. Enum checks
        bad_life = con.execute(
            f"SELECT COUNT(*) FROM models WHERE lifecycle_stage NOT IN ({','.join('?' for _ in LIFECYCLE_STAGES)})",
            tuple(LIFECYCLE_STAGES),
        ).fetchone()[0]
        if bad_life:
            issues.append(f"Có {bad_life} models có lifecycle_stage không hợp lệ.")

        bad_vt = con.execute(
            f"SELECT COUNT(*) FROM validation_history WHERE validation_type NOT IN ({','.join('?' for _ in VALIDATION_TYPES)})",
            tuple(VALIDATION_TYPES),
        ).fetchone()[0]
        if bad_vt:
            issues.append(f"Có {bad_vt} validation_history có validation_type không hợp lệ.")

        bad_vr = con.execute(
            f"SELECT COUNT(*) FROM validation_history WHERE validation_result IS NOT NULL AND validation_result NOT IN ({','.join('?' for _ in VALIDATION_RESULTS)})",
            tuple(VALIDATION_RESULTS),
        ).fetchone()[0]
        if bad_vr:
            issues.append(f"Có {bad_vr} validation_history có validation_result không hợp lệ.")

        bad_ps = con.execute(
            f"SELECT COUNT(*) FROM validation_plan WHERE status NOT IN ({','.join('?' for _ in PLAN_STATUSES)})",
            tuple(PLAN_STATUSES),
        ).fetchone()[0]
        if bad_ps:
            issues.append(f"Có {bad_ps} validation_plan có status không hợp lệ.")

        bad_rl = con.execute(
            f"SELECT COUNT(*) FROM recommendations WHERE recommendation_level NOT IN ({','.join('?' for _ in REC_LEVELS)})",
            tuple(REC_LEVELS),
        ).fetchone()[0]
        if bad_rl:
            issues.append(f"Có {bad_rl} recommendations có recommendation_level không hợp lệ.")

        bad_rs = con.execute(
            f"SELECT COUNT(*) FROM recommendations WHERE status NOT IN ({','.join('?' for _ in REC_STATUSES)})",
            tuple(REC_STATUSES),
        ).fetchone()[0]
        if bad_rs:
            issues.append(f"Có {bad_rs} recommendations có status không hợp lệ.")

        # 5. Duplicate monitoring reports
        dup_mon = con.execute(
            """
            SELECT model_version_id, report_period, COUNT(*) AS cnt
            FROM monitoring_reports
            GROUP BY model_version_id, report_period
            HAVING cnt > 1
            """
        ).fetchall()
        if dup_mon:
            issues.append(
                f"Vi phạm UNIQUE(model_version_id, report_period) trong monitoring_reports: {len(dup_mon)} nhóm trùng."
            )

        # 6. Invalid models.current_version_id FK
        bad_cv = con.execute(
            """
            SELECT m.model_id, m.current_version_id
            FROM models m
            LEFT JOIN model_versions mv ON mv.model_version_id = m.current_version_id
            WHERE m.current_version_id IS NOT NULL AND mv.model_version_id IS NULL
            """
        ).fetchall()
        if bad_cv:
            issues.append(f"Có {len(bad_cv)} models có current_version_id không tồn tại trong model_versions.")

        return issues, warnings
    finally:
        con.close()


def apply_migration(db_path, backup_dir=None, dry_run=False):
    target = Path(db_path).resolve()
    if is_protected_poc_db(target):
        raise RuntimeError(
            "Từ chối chạy migration trực tiếp lên database POC gốc. "
            "Hãy sao chép sang DB TEST/DEV trước."
        )
    if not target.exists():
        raise FileNotFoundError(f"Không tìm thấy database: {target}")

    issues, warnings = preflight_audit(target)
    if dry_run or issues:
        return {"applied": False, "issues": issues, "warnings": warnings, "backup_path": None}

    bak_path, bak_hash = backup_db(target, backup_dir)

    con = sqlite3.connect(target, timeout=10.0)
    try:
        con.execute("PRAGMA foreign_keys = OFF")
        con.execute("BEGIN")

        # Tạo schema mới trên các bảng *_new để áp dụng CHECK/UNIQUE/FK an toàn
        new_sql = (
            CANONICAL_SCHEMA_SQL
            .replace("CREATE TABLE IF NOT EXISTS ", "CREATE TABLE ")
            .replace("CREATE TABLE units", "CREATE TABLE units_new")
            .replace("CREATE TABLE users", "CREATE TABLE users_new")
            .replace("CREATE TABLE models", "CREATE TABLE models_new")
            .replace("CREATE TABLE model_versions", "CREATE TABLE model_versions_new")
            .replace("CREATE TABLE model_builders", "CREATE TABLE model_builders_new")
            .replace("CREATE TABLE validation_history", "CREATE TABLE validation_history_new")
            .replace("CREATE TABLE recommendations", "CREATE TABLE recommendations_new")
            .replace("CREATE TABLE monitoring_reports", "CREATE TABLE monitoring_reports_new")
            .replace("CREATE TABLE validation_plan", "CREATE TABLE validation_plan_new")
            .replace("CREATE TABLE tracklog", "CREATE TABLE tracklog_new")
        )
        # Bỏ phần CREATE INDEX để tạo lại sau khi rename
        sql_tables_only = "\n".join(
            line for line in new_sql.splitlines() if not line.strip().startswith(("CREATE INDEX", "CREATE UNIQUE INDEX", "ON validation_plan", "WHERE actual_validation_id", "PRAGMA "))
        )
        con.executescript(sql_tables_only)
        # executescript tự commit trong sqlite3 Python -> mở transaction copy dữ liệu rõ ràng
        con.execute("PRAGMA foreign_keys = OFF")
        con.execute("BEGIN")

        existing_user_cols = {r[1] for r in con.execute("PRAGMA table_info(users)").fetchall()}
        existing_rec_cols = {r[1] for r in con.execute("PRAGMA table_info(recommendations)").fetchall()}

        con.execute("INSERT INTO units_new(unit_id, unit_name) SELECT unit_id, unit_name FROM units")

        must_chg = "must_change_password" if "must_change_password" in existing_user_cols else "0"
        failed_att = "failed_attempts" if "failed_attempts" in existing_user_cols else "0"
        locked_u = "locked_until" if "locked_until" in existing_user_cols else "NULL"
        upd_at = "updated_at" if "updated_at" in existing_user_cols else "NULL"
        con.execute(
            f"""
            INSERT INTO users_new(
                username, password, role, full_name, unit_id,
                must_change_password, failed_attempts, locked_until, updated_at
            )
            SELECT username, password, role, full_name, unit_id,
                   {must_chg}, {failed_att}, {locked_u}, {upd_at}
            FROM users
            """
        )

        con.execute("INSERT INTO models_new SELECT * FROM models")
        con.execute("INSERT INTO model_versions_new SELECT * FROM model_versions")
        con.execute("INSERT INTO model_builders_new SELECT * FROM model_builders")
        con.execute("INSERT INTO validation_history_new SELECT * FROM validation_history")

        rec_by_expr = "recommendation_by" if "recommendation_by" in existing_rec_cols else "NULL"
        con.execute(
            f"""
            INSERT INTO recommendations_new(
                recommendation_id, validation_id, model_id, title, detail,
                recommendation_level, status, due_date, completed_date, owner_unit_id, recommendation_by
            )
            SELECT recommendation_id, validation_id, model_id, title, detail,
                   recommendation_level, status, due_date, completed_date, owner_unit_id, {rec_by_expr}
            FROM recommendations
            """
        )

        con.execute("INSERT INTO monitoring_reports_new SELECT * FROM monitoring_reports")
        con.execute("INSERT INTO validation_plan_new SELECT * FROM validation_plan")
        con.execute("INSERT INTO tracklog_new SELECT * FROM tracklog")

        for tbl in (
            "tracklog",
            "validation_plan",
            "monitoring_reports",
            "recommendations",
            "validation_history",
            "model_builders",
            "model_versions",
            "models",
            "users",
            "units",
        ):
            con.execute(f"DROP TABLE {tbl}")
            con.execute(f"ALTER TABLE {tbl}_new RENAME TO {tbl}")

        con.execute("CREATE INDEX IF NOT EXISTS idx_models_risk_level ON models(risk_level)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_plan_year ON validation_plan(plan_year)")
        con.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_plan_actual_val_unique
            ON validation_plan(actual_validation_id)
            WHERE actual_validation_id IS NOT NULL
            """
        )
        con.execute("CREATE INDEX IF NOT EXISTS idx_validation_model ON validation_history(model_version_id)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_validation_start_date ON validation_history(validation_start_date)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_rec_model ON recommendations(model_id)")

        con.commit()
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("PRAGMA journal_mode = WAL")

        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        fk_violations = con.execute("PRAGMA foreign_key_check").fetchall()
        if integrity != "ok" or fk_violations:
            raise RuntimeError(f"Kiểm tra sau migration thất bại: integrity={integrity}, fk={fk_violations}")

        return {
            "applied": True,
            "issues": [],
            "warnings": warnings,
            "backup_path": str(bak_path),
            "backup_sha256": bak_hash,
            "integrity_check": integrity,
            "foreign_key_violations": len(fk_violations),
        }
    except Exception:
        try:
            con.rollback()
        except Exception:
            pass
        raise
    finally:
        con.close()


def main():
    parser = argparse.ArgumentParser(description="Migration Đợt 1 (bảo mật & ràng buộc schema).")
    parser.add_argument("--db", required=True, help="Đường dẫn database đích (không phải DB POC gốc).")
    parser.add_argument("--backup-dir", default=None, help="Thư mục lưu backup.")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ kiểm tra pre-flight, không ghi thay đổi.")
    args = parser.parse_args()

    result = apply_migration(args.db, backup_dir=args.backup_dir, dry_run=args.dry_run)
    for w in result["warnings"]:
        print(f"[WARN] {w}")
    for i in result["issues"]:
        print(f"[BLOCKER] {i}")

    if result["applied"]:
        print(f"[OK] Migration hoàn tất. Backup: {result['backup_path']} (SHA-256: {result['backup_sha256']})")
    elif args.dry_run:
        print("[DRY-RUN] Không thay đổi dữ liệu.")
    else:
        print("[ABORTED] Migration bị dừng do dữ liệu hiện tại vi phạm ràng buộc pre-flight.")
        sys.exit(1)


if __name__ == "__main__":
    main()
