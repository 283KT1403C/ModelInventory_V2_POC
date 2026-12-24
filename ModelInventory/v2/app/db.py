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


def upsert(sql, params=()):
    return execute(sql, params)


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

def dashboard_kpi(year=None):
    """
    Tổng hợp các KPI chính cho Dashboard.
    """
    if year is None:
        year = date.today().year

    total_models = q("""
        SELECT COUNT(*) AS cnt
        FROM models
    """, one=True)['cnt']

    risk_counts = q("""
        SELECT risk_level, COUNT(*) AS cnt
        FROM models
        GROUP BY risk_level
    """)

    risk_map = {1: 0, 2: 0, 3: 0}

    for r in risk_counts:
        risk_map[int(r['risk_level'])] = r['cnt']

    plan_total = q("""
        SELECT COUNT(*) AS cnt
        FROM validation_plan
        WHERE plan_year = ?
    """, (year,), one=True)['cnt']

    plan_completed = q("""
        SELECT COUNT(*) AS cnt
        FROM validation_plan
        WHERE plan_year = ?
          AND status = 'Đã hoàn thành'
    """, (year,), one=True)['cnt']

    plan_in_progress = q("""
        SELECT COUNT(*) AS cnt
        FROM validation_plan
        WHERE plan_year = ?
          AND status = 'Đang thực hiện'
    """, (year,), one=True)['cnt']

    plan_not_started = q("""
        SELECT COUNT(*) AS cnt
        FROM validation_plan
        WHERE plan_year = ?
          AND status = 'Chưa bắt đầu'
    """, (year,), one=True)['cnt']

    completion_rate = (
        plan_completed / plan_total * 100
        if plan_total > 0 else 0
    )

    return {
        'total_models': total_models,
        'risk_1': risk_map[1],
        'risk_2': risk_map[2],
        'risk_3': risk_map[3],
        'plan_total': plan_total,
        'plan_completed': plan_completed,
        'plan_in_progress': plan_in_progress,
        'plan_not_started': plan_not_started,
        'completion_rate': completion_rate
    }


def dashboard_validation_progress(year=None):
    """
    Tiến độ kế hoạch kiểm định theo loại mô hình.
    """
    if year is None:
        year = date.today().year

    return q("""
        SELECT
            m.model_type,
            COUNT(vp.plan_id) AS total_plan,
            SUM(
                CASE
                    WHEN vp.status = 'Đã hoàn thành'
                    THEN 1 ELSE 0
                END
            ) AS completed,
            SUM(
                CASE
                    WHEN vp.status = 'Đang thực hiện'
                    THEN 1 ELSE 0
                END
            ) AS in_progress,
            SUM(
                CASE
                    WHEN vp.status = 'Chưa bắt đầu'
                    THEN 1 ELSE 0
                END
            ) AS not_started
        FROM validation_plan vp
        JOIN models m
            ON m.model_id = vp.model_id
        WHERE vp.plan_year = ?
        GROUP BY m.model_type
        ORDER BY m.model_type
    """, (year,))


def dashboard_monthly_plan(year=None):
    """
    Số mô hình dự kiến kiểm định theo các tháng
    còn lại của năm.
    """
    if year is None:
        year = date.today().year

    return q("""
        SELECT
            CAST(substr(vp.planned_validation_date, 6, 2) AS INTEGER)
                AS month_num,
            COUNT(*) AS model_count
        FROM validation_plan vp
        WHERE vp.plan_year = ?
        GROUP BY month_num
        ORDER BY month_num
    """, (year,))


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


def dashboard_result_summary():
    """
    Tổng hợp Xanh/Vàng/Đỏ theo kết quả kiểm định gần nhất.
    """
    rows = dashboard_validation_results()

    summary = {
        'Xanh': 0,
        'Vàng': 0,
        'Đỏ': 0
    }

    for r in rows:
        result = r['validation_result']

        if result in summary:
            summary[result] += 1

    return summary


def dashboard_recommendation_summary():
    """
    Tổng hợp tình trạng khuyến nghị.
    """
    rows = q("""
        SELECT
            status,
            COUNT(*) AS cnt
        FROM recommendations
        GROUP BY status
    """)

    result = {
        'Chưa bắt đầu': 0,
        'Đang thực hiện': 0,
        'Đã hoàn thành': 0
    }

    for r in rows:
        if r['status'] in result:
            result[r['status']] = r['cnt']

    return result


def dashboard_attention_models(year=None):
    """
    Danh sách mô hình cần chú ý.

    Tiêu chí:
    1. Kế hoạch kiểm định quá hạn nhưng chưa hoàn thành.
    2. Kết quả kiểm định gần nhất là Đỏ.
    3. Có khuyến nghị mức độ Cao chưa hoàn thành.
    4. Có khuyến nghị đã quá hạn.
    5. Kế hoạch kiểm định trong vòng 30 ngày.
    """
    if year is None:
        year = date.today().year

    today = date.today()

    models = get_models()
    attention = []

    for m in models:

        reasons = []
        due_dates = []

        # ----------------------------------------------------
        # 1. Kiểm tra kế hoạch kiểm định
        # ----------------------------------------------------
        plans = q("""
            SELECT *
            FROM validation_plan
            WHERE model_id = ?
              AND plan_year = ?
            ORDER BY planned_validation_date
        """, (m['model_id'], year))

        for p in plans:

            if p['planned_validation_date']:
                try:
                    planned_date = date.fromisoformat(
                        str(p['planned_validation_date'])[:10]
                    )

                    if (
                        planned_date < today
                        and p['status'] != 'Đã hoàn thành'
                    ):
                        reasons.append('Kế hoạch kiểm định quá hạn')
                        due_dates.append(planned_date)

                    elif (
                        today <= planned_date
                        and (planned_date - today).days <= 30
                        and p['status'] != 'Đã hoàn thành'
                    ):
                        reasons.append('Sắp đến hạn kiểm định')
                        due_dates.append(planned_date)

                except Exception:
                    pass

        # ----------------------------------------------------
        # 2. Kết quả kiểm định gần nhất
        # ----------------------------------------------------
        validation = get_latest_validation(m['model_id'])

        if validation:
            if validation['validation_result'] == 'Đỏ':
                reasons.append('Kết quả kiểm định Đỏ')

        # ----------------------------------------------------
        # 3. Kiểm tra recommendations
        # ----------------------------------------------------
        recommendations = get_recommendations(m['model_id'])

        for rec in recommendations:

            if rec['status'] != 'Đã hoàn thành':

                if rec['recommendation_level'] == 'Cao':
                    reasons.append('Khuyến nghị mức độ Cao')

                if rec['due_date']:
                    try:
                        due = date.fromisoformat(
                            str(rec['due_date'])[:10]
                        )

                        if due < today:
                            reasons.append('Khuyến nghị quá hạn')
                            due_dates.append(due)

                    except Exception:
                        pass

        # ----------------------------------------------------
        # 4. Loại bỏ trùng lý do
        # ----------------------------------------------------
        reasons = list(dict.fromkeys(reasons))

        if reasons:

            earliest_due = None

            if due_dates:
                earliest_due = min(due_dates).isoformat()

            attention.append({
                'model_id': m['model_id'],
                'model_name': m['model_name'],
                'model_type': m['model_type'],
                'risk_level': m['risk_level'],
                'reasons': ' / '.join(reasons),
                'due_date': earliest_due
            })

    return attention


def dashboard_plan_by_remaining_months(year=None):
    """
    Chi tiết kế hoạch kiểm định trong các tháng còn lại.
    """
    if year is None:
        year = date.today().year

    today = date.today()

    return q("""
        SELECT
            vp.plan_id,
            vp.model_id,
            m.model_name,
            m.model_type,
            m.risk_level,
            vp.planned_validation_date,
            vp.status
        FROM validation_plan vp
        JOIN models m
            ON m.model_id = vp.model_id
        WHERE vp.plan_year = ?
          AND vp.status != 'Đã hoàn thành'
          AND vp.planned_validation_date >= ?
        ORDER BY vp.planned_validation_date
    """, (year, today.isoformat()))