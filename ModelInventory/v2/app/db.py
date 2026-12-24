import os
import sqlite3
from pathlib import Path
from datetime import datetime, date

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_POC_DB_PATH = (BASE_DIR / 'data' / 'model_inventory_v21_poc.db').resolve()
_ENV_DB_PATH = os.environ.get('MODEL_INVENTORY_DB_PATH', '').strip()
DB_PATH = Path(_ENV_DB_PATH).expanduser().resolve() if _ENV_DB_PATH else DEFAULT_POC_DB_PATH
APP_ENV = os.environ.get('APP_ENV', 'development').strip().lower()

MODEL_TYPES = [
    'Rủi ro tín dụng – IRB',
    'Rủi ro tín dụng – IFRS 9/Trích lập DPRR',
    'Rủi ro thị trường',
    'Rủi ro lãi suất sổ NH & Thanh khoản (ALM)',
    'Rủi ro hoạt động',
    'Vốn & Stress testing',
    'AML/Gian lận/Tội phạm tài chính',
    'Kinh doanh & Khách hàng',
    'Tài chính - Kế hoạch',
    'ESG/Khí hậu & Danh tiếng',
    'Khác',
]
RISK_LEVELS = {1: 'Cấp độ 1 – Cao', 2: 'Cấp độ 2 – Trung bình', 3: 'Cấp độ 3 – Thấp'}
LIFECYCLE_STAGES = [
    'Lập kế hoạch phát triển mô hình', 'Xây dựng mô hình', 'Kiểm định mô hình lần đầu',
    'Phê duyệt mô hình', 'Triển khai hệ thống', 'Sử dụng mô hình',
    'Giám sát mô hình', 'Ngừng/Dừng sử dụng mô hình'
]
VALIDATION_TYPES = ['Kiểm định ban đầu', 'Kiểm định định kỳ', 'Kiểm định đột xuất']
VALIDATION_RESULTS = ['Xanh', 'Vàng', 'Đỏ']
PLAN_STATUSES = ['Chưa bắt đầu', 'Đang thực hiện', 'Đã hoàn thành', 'Quá hạn', 'Hủy/Điều chỉnh']
REC_STATUSES = ['Chưa bắt đầu', 'Đang thực hiện', 'Đã hoàn thành']
REC_LEVELS = ['Cao', 'Trung bình', 'Thấp']
USAGE_FREQUENCIES = ['Hàng ngày', 'Hàng tháng', 'Hàng quý', 'Hàng năm']


def get_db_path():
    """Trả về đường dẫn DB hiện hành (tôn trọng gán động db.DB_PATH khi test)."""
    return Path(DB_PATH).resolve()


def is_protected_poc_db(path=None):
    target = Path(path).resolve() if path is not None else get_db_path()
    return target == DEFAULT_POC_DB_PATH


def get_table_columns(con, table_name):
    rows = con.execute(f'PRAGMA table_info("{table_name}")').fetchall()
    return {row[1] for row in rows}


def connect(db_path=None):
    target = Path(db_path).resolve() if db_path is not None else get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(
        target,
        check_same_thread=False,
        timeout=10.0,
    )

    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 10000")

    return con


CANONICAL_SCHEMA_SQL = '''
    PRAGMA foreign_keys = ON;
    CREATE TABLE IF NOT EXISTS units (
        unit_id INTEGER PRIMARY KEY AUTOINCREMENT,
        unit_name TEXT NOT NULL UNIQUE
    );
    CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY,
        password TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('Admin','User')),
        full_name TEXT,
        unit_id INTEGER,
        must_change_password INTEGER NOT NULL DEFAULT 0 CHECK(must_change_password IN (0,1)),
        failed_attempts INTEGER NOT NULL DEFAULT 0 CHECK(failed_attempts >= 0),
        locked_until TEXT,
        updated_at TEXT,
        FOREIGN KEY(unit_id) REFERENCES units(unit_id)
    );
    CREATE TABLE IF NOT EXISTS models (
        model_id TEXT PRIMARY KEY,
        model_name TEXT NOT NULL,
        model_type TEXT NOT NULL,
        risk_level INTEGER NOT NULL CHECK(risk_level IN (1,2,3)),
        owner_unit_id INTEGER,
        validator_unit_id INTEGER,
        current_version_id INTEGER,
        lifecycle_stage TEXT NOT NULL CHECK(lifecycle_stage IN (
            'Lập kế hoạch phát triển mô hình',
            'Xây dựng mô hình',
            'Kiểm định mô hình lần đầu',
            'Phê duyệt mô hình',
            'Triển khai hệ thống',
            'Sử dụng mô hình',
            'Giám sát mô hình',
            'Ngừng/Dừng sử dụng mô hình'
        )),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(owner_unit_id) REFERENCES units(unit_id),
        FOREIGN KEY(validator_unit_id) REFERENCES units(unit_id),
        FOREIGN KEY(current_version_id) REFERENCES model_versions(model_version_id) ON DELETE SET NULL
    );
    CREATE TABLE IF NOT EXISTS model_versions (
        model_version_id INTEGER PRIMARY KEY AUTOINCREMENT,
        model_id TEXT NOT NULL,
        version TEXT NOT NULL,
        implementation_date TEXT,
        meaning TEXT,
        usage_scope TEXT,
        usage_frequency TEXT,
        target_population TEXT,
        deployment_platform TEXT,
        input_factors TEXT,
        output_factors TEXT,
        application_description TEXT,
        application_limitations TEXT,
        related_activities TEXT,
        approval_level TEXT,
        references_text TEXT,
        created_at TEXT NOT NULL,
        UNIQUE(model_id, version),
        FOREIGN KEY(model_id) REFERENCES models(model_id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS model_builders (
        builder_id INTEGER PRIMARY KEY AUTOINCREMENT,
        model_version_id INTEGER NOT NULL,
        unit_id INTEGER,
        member_name TEXT,
        member_position TEXT,
        FOREIGN KEY(model_version_id) REFERENCES model_versions(model_version_id) ON DELETE CASCADE,
        FOREIGN KEY(unit_id) REFERENCES units(unit_id)
    );
    CREATE TABLE IF NOT EXISTS validation_history (
        validation_id INTEGER PRIMARY KEY AUTOINCREMENT,
        model_version_id INTEGER NOT NULL,
        validation_type TEXT NOT NULL CHECK(validation_type IN (
            'Kiểm định ban đầu',
            'Kiểm định định kỳ',
            'Kiểm định đột xuất'
        )),
        validator_unit_id INTEGER,
        validation_start_date TEXT,
        validation_end_date TEXT,
        validation_result TEXT CHECK(validation_result IS NULL OR validation_result IN ('Xanh','Vàng','Đỏ')),
        report_document_id TEXT,
        validation_notes TEXT,
        next_validation_estimated TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY(model_version_id) REFERENCES model_versions(model_version_id) ON DELETE CASCADE,
        FOREIGN KEY(validator_unit_id) REFERENCES units(unit_id)
    );
    CREATE TABLE IF NOT EXISTS recommendations (
        recommendation_id INTEGER PRIMARY KEY AUTOINCREMENT,
        validation_id INTEGER NOT NULL,
        model_id TEXT NOT NULL,
        title TEXT NOT NULL,
        detail TEXT,
        recommendation_level TEXT NOT NULL CHECK(recommendation_level IN ('Cao','Trung bình','Thấp')),
        status TEXT NOT NULL CHECK(status IN ('Chưa bắt đầu','Đang thực hiện','Đã hoàn thành')),
        due_date TEXT,
        completed_date TEXT,
        owner_unit_id INTEGER,
        recommendation_by TEXT,
        FOREIGN KEY(validation_id) REFERENCES validation_history(validation_id) ON DELETE CASCADE,
        FOREIGN KEY(model_id) REFERENCES models(model_id) ON DELETE CASCADE,
        FOREIGN KEY(owner_unit_id) REFERENCES units(unit_id)
    );
    CREATE TABLE IF NOT EXISTS monitoring_reports (
        monitoring_id INTEGER PRIMARY KEY AUTOINCREMENT,
        model_version_id INTEGER NOT NULL,
        report_period TEXT NOT NULL,
        implementation_result TEXT,
        adjustment_result TEXT,
        validation_result TEXT,
        model_application TEXT,
        limitations_remediation TEXT,
        proposal TEXT,
        report_document_id TEXT,
        created_at TEXT NOT NULL,
        UNIQUE(model_version_id, report_period),
        FOREIGN KEY(model_version_id) REFERENCES model_versions(model_version_id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS validation_plan (
        plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
        model_id TEXT NOT NULL,
        plan_year INTEGER NOT NULL,
        planned_validation_date TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN (
            'Chưa bắt đầu',
            'Đang thực hiện',
            'Đã hoàn thành',
            'Quá hạn',
            'Hủy/Điều chỉnh'
        )),
        actual_validation_id INTEGER,
        plan_adjustment_reason TEXT,
        responsible_unit_id INTEGER,
        notes TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE(model_id, plan_year),
        CHECK(status != 'Đã hoàn thành' OR actual_validation_id IS NOT NULL),
        FOREIGN KEY(model_id) REFERENCES models(model_id) ON DELETE CASCADE,
        FOREIGN KEY(actual_validation_id) REFERENCES validation_history(validation_id),
        FOREIGN KEY(responsible_unit_id) REFERENCES units(unit_id)
    );
    CREATE TABLE IF NOT EXISTS tracklog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        action TEXT,
        model_id TEXT,
        timestamp TEXT,
        details TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_models_risk_level ON models(risk_level);
    CREATE INDEX IF NOT EXISTS idx_plan_year ON validation_plan(plan_year);
    CREATE UNIQUE INDEX IF NOT EXISTS idx_plan_actual_val_unique
        ON validation_plan(actual_validation_id)
        WHERE actual_validation_id IS NOT NULL;
    CREATE INDEX IF NOT EXISTS idx_validation_model ON validation_history(model_version_id);
    CREATE INDEX IF NOT EXISTS idx_validation_start_date ON validation_history(validation_start_date);
    CREATE INDEX IF NOT EXISTS idx_rec_model ON recommendations(model_id);
'''


def init_db(db_path=None, enable_wal=True, allow_mutate_existing=False):
    """
    Khởi tạo schema chuẩn cho DB mới.

    Nguyên tắc bảo vệ dữ liệu POC gốc:
    - Nếu DB đã có bảng và allow_mutate_existing=False, KHÔNG chạy ALTER/WAL/INDEX
      để tránh ghi đè header hoặc nội dung file DB POC gốc.
    - Các thao tác nâng cấp schema trên DB có dữ liệu phải thực hiện qua script
      migration riêng (sau khi backup).
    """
    target = Path(db_path).resolve() if db_path is not None else get_db_path()
    existed = target.exists() and target.stat().st_size > 0

    if existed and not allow_mutate_existing:
        con = connect(target)
        try:
            tables = con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            if tables:
                return False
        finally:
            con.close()

    if is_protected_poc_db(target) and existed:
        raise RuntimeError(
            "Từ chối sửa đổi trực tiếp database POC gốc. "
            "Hãy sao chép sang DB TEST/DEV trước khi chạy khởi tạo hoặc migration."
        )

    con = connect(target)
    try:
        if enable_wal:
            con.execute("PRAGMA journal_mode = WAL")
        con.executescript(CANONICAL_SCHEMA_SQL)
        con.commit()
        return True
    finally:
        con.close()


def q(sql, params=(), one=False):
    con = connect(); con.row_factory = sqlite3.Row
    try:
        cur = con.execute(sql, params); rows = cur.fetchall()
        return (dict(rows[0]) if rows else None) if one else [dict(r) for r in rows]
    finally: con.close()


def execute(sql, params=()):
    con = connect(); cur = con.cursor()
    try:
        cur.execute(sql, params); con.commit(); return cur.lastrowid
    finally: con.close()




def now(): return datetime.now().isoformat(timespec='seconds')


def calculate_next_validation(implementation_or_validation_date, risk_level):
    if not implementation_or_validation_date: return None
    try:
        d = date.fromisoformat(str(implementation_or_validation_date)[:10])
        years = {1:1,2:2,3:3}[int(risk_level)]
        try: return d.replace(year=d.year+years).isoformat()
        except ValueError: return d.replace(month=2, day=28, year=d.year+years).isoformat()
    except Exception: return None


def get_units(): return q('SELECT * FROM units ORDER BY unit_name')

def get_models():
    return q('''SELECT m.*, u.unit_name owner_unit_name, vu.unit_name validator_unit_name,
                mv.version, mv.implementation_date, mv.model_version_id
                FROM models m LEFT JOIN units u ON u.unit_id=m.owner_unit_id
                LEFT JOIN units vu ON vu.unit_id=m.validator_unit_id
                LEFT JOIN model_versions mv ON mv.model_version_id=m.current_version_id
                ORDER BY m.model_id''')


def get_model(model_id):
    return q(
        '''
        SELECT
            m.*,
            u.unit_name AS owner_unit_name,
            vu.unit_name AS validator_unit_name,
            mv.model_version_id,
            mv.version,
            mv.implementation_date,
            mv.meaning,
            mv.usage_scope,
            mv.usage_frequency,
            mv.target_population,
            mv.deployment_platform,
            mv.input_factors,
            mv.output_factors,
            mv.application_description,
            mv.application_limitations,
            mv.related_activities,
            mv.approval_level,
            mv.references_text,
            mv.created_at AS version_created_at
        FROM models m
        LEFT JOIN units u
            ON u.unit_id = m.owner_unit_id
        LEFT JOIN units vu
            ON vu.unit_id = m.validator_unit_id
        LEFT JOIN model_versions mv
            ON mv.model_version_id = m.current_version_id
        WHERE m.model_id=?
        ''',
        (model_id,),
        one=True
    )


def get_versions(model_id): return q('SELECT * FROM model_versions WHERE model_id=? ORDER BY model_version_id DESC', (model_id,))
def get_builders(model_version_id): return q('SELECT mb.*, u.unit_name FROM model_builders mb LEFT JOIN units u ON u.unit_id=mb.unit_id WHERE mb.model_version_id=? ORDER BY mb.builder_id', (model_version_id,))

def get_latest_validation(model_id):
    return q('''SELECT vh.*, mv.model_id FROM validation_history vh
                JOIN model_versions mv ON mv.model_version_id=vh.model_version_id
                WHERE mv.model_id=? ORDER BY vh.validation_start_date DESC, vh.validation_id DESC LIMIT 1''', (model_id,), one=True)

def get_recommendations(model_id): return q('SELECT * FROM recommendations WHERE model_id=? ORDER BY due_date', (model_id,))

# ============================================================
# DASHBOARD DATA FUNCTIONS
# ============================================================







def dashboard_validation_results():
    """
    Kết quả kiểm định gần nhất của các mô hình hiện tại.
    """
    return q("""
        SELECT
            m.model_id,
            m.model_name,
            m.model_type,
            m.risk_level,
            vh.validation_result,
            vh.validation_start_date
        FROM models m
        LEFT JOIN validation_history vh
            ON vh.validation_id = (
                SELECT vh2.validation_id
                FROM validation_history vh2
                JOIN model_versions mv2
                    ON mv2.model_version_id =
                       vh2.model_version_id
                WHERE mv2.model_id = m.model_id
                ORDER BY
                    vh2.validation_start_date DESC,
                    vh2.validation_id DESC
                LIMIT 1
            )
        WHERE vh.validation_result IS NOT NULL
    """)









# Một hồ sơ kiểm định chỉ đóng một kế hoạch; hoàn thành phải có hồ sơ.
_DONE = "WHEN NEW.status='Đã hoàn thành' AND NEW.actual_validation_id IS NULL BEGIN SELECT RAISE(ABORT,'Thiếu hồ sơ kiểm định thực tế'); END;"
INTEGRITY_SQL = f"""
CREATE UNIQUE INDEX IF NOT EXISTS ux_plan_validation ON validation_plan(actual_validation_id) WHERE actual_validation_id IS NOT NULL;
CREATE TRIGGER IF NOT EXISTS trg_plan_done_i BEFORE INSERT ON validation_plan {_DONE}
CREATE TRIGGER IF NOT EXISTS trg_plan_done_u BEFORE UPDATE ON validation_plan {_DONE}
"""

_PWD_COLS = {'password', 'must_change_password', 'failed_attempts', 'locked_until', 'updated_at'}


def user_authorizer(action, table, column, *_):
    """RBAC tầng dữ liệu: role User chỉ đọc, ghi log và đổi mật khẩu."""
    if action == sqlite3.SQLITE_INSERT and table != 'tracklog':
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_DELETE:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_UPDATE and not (table == 'users' and column in _PWD_COLS):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def current_role():
    try:
        import streamlit as st
        return st.session_state.get('role')
    except Exception:
        return None


_raw_connect = connect


def connect(db_path=None):
    con = _raw_connect(db_path)
    con.create_function("app_user", 0, current_user)
    if current_role() == 'User':
        con.set_authorizer(user_authorizer)
    return con

INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_models_insert AFTER INSERT ON models BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'INSERT models',NEW.model_id,datetime('now','localtime'),'id=' || NEW.rowid); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_models_update AFTER UPDATE ON models BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'UPDATE models',NEW.model_id,datetime('now','localtime'),'id=' || NEW.rowid); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_model_versions_insert AFTER INSERT ON model_versions BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'INSERT model_versions',NEW.model_id,datetime('now','localtime'),'id=' || NEW.rowid); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_model_versions_update AFTER UPDATE ON model_versions BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'UPDATE model_versions',NEW.model_id,datetime('now','localtime'),'id=' || NEW.rowid); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_validation_plan_insert AFTER INSERT ON validation_plan BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'INSERT validation_plan',NEW.model_id,datetime('now','localtime'),'id=' || NEW.rowid); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_validation_plan_update AFTER UPDATE ON validation_plan BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'UPDATE validation_plan',NEW.model_id,datetime('now','localtime'),'id=' || NEW.rowid); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_validation_history_insert AFTER INSERT ON validation_history BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'INSERT validation_history',NULL,datetime('now','localtime'),'id=' || NEW.rowid); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_validation_history_update AFTER UPDATE ON validation_history BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'UPDATE validation_history',NULL,datetime('now','localtime'),'id=' || NEW.rowid); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_recommendations_insert AFTER INSERT ON recommendations BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'INSERT recommendations',NEW.model_id,datetime('now','localtime'),'id=' || NEW.rowid); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_recommendations_update AFTER UPDATE ON recommendations BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'UPDATE recommendations',NEW.model_id,datetime('now','localtime'),'id=' || NEW.rowid); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_users_insert AFTER INSERT ON users BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'INSERT users',NULL,datetime('now','localtime'),'id=' || NEW.username); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_users_update AFTER UPDATE OF role,full_name,password ON users BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'UPDATE users',NULL,datetime('now','localtime'),'id=' || NEW.username); END;
"""
INTEGRITY_SQL += """CREATE TRIGGER IF NOT EXISTS audit_plan_date AFTER UPDATE OF planned_validation_date ON validation_plan
WHEN OLD.planned_validation_date IS NOT NEW.planned_validation_date BEGIN
INSERT INTO tracklog(username,action,model_id,timestamp,details) VALUES(app_user(),'ĐIỀU CHỈNH NGÀY KẾ HOẠCH',NEW.model_id,datetime('now','localtime'),
'plan_id=' || NEW.plan_id || ': ' || IFNULL(OLD.planned_validation_date,'') || ' -> ' || IFNULL(NEW.planned_validation_date,'') || '; lý do: ' || IFNULL(NEW.plan_adjustment_reason,'')); END;
"""


def current_user():
    try:
        import streamlit as st
        return st.session_state.get("user") or "system"
    except Exception:
        return "system"


def ensure_integrity():
    if not is_protected_poc_db():
        con = _raw_connect()  # DDL hệ thống, không phụ thuộc role đang đăng nhập
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name='audit_users_delete'").fetchone():
            con.executescript(INTEGRITY_SQL)
            audit_values(con)
        con.close()


def audit_values(con):
    """Ghi giá trị cũ/mới khi sửa và giá trị cũ khi xóa (không ghi mật khẩu)."""
    for t in ('models', 'model_versions', 'validation_plan', 'validation_history', 'recommendations', 'users'):
        cols = [r[1] for r in con.execute(f'PRAGMA table_info({t})') if r[1] != 'password']
        old, new = ("json_object(" + ",".join(f"'{c}',{p}.{c}" for c in cols) + ")" for p in ('OLD', 'NEW'))
        of = ' OF role,full_name,password' if t == 'users' else ''
        con.execute(f'DROP TRIGGER IF EXISTS audit_{t}_update')
        for name, event, detail in ((f'audit_{t}_update', f'UPDATE{of}', f"{old} || ' -> ' || {new}"),
                                    (f'audit_{t}_delete', 'DELETE', old)):
            con.execute(f"""CREATE TRIGGER IF NOT EXISTS {name} AFTER {event} ON {t} BEGIN
                INSERT INTO tracklog(username,action,model_id,timestamp,details)
                VALUES(app_user(),'{event.split()[0]} {t}',NULL,datetime('now','localtime'),{detail}); END""")
    con.commit()

INTEGRITY_SQL += """
CREATE INDEX IF NOT EXISTS ix_ver_model ON model_versions(model_id);
CREATE INDEX IF NOT EXISTS ix_hist_ver ON validation_history(model_version_id);
CREATE INDEX IF NOT EXISTS ix_plan_model ON validation_plan(model_id);
CREATE INDEX IF NOT EXISTS ix_rec_model ON recommendations(model_id);
"""
