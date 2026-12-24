
import html
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date, datetime

from ..db import get_models, q, MODEL_TYPES
from ..services import dashboard_metrics, plan_rows, attention_models
from ..config import RISK_LEVELS


# Dashboard V2: presentation layer for the Model Validation overview.
# Business/data logic remains delegated to db.py and services.py.


# ============================================================
# DASHBOARD DESIGN TOKENS
# ============================================================

PRIMARY_COLOR = "#006B68"
BLUE = "#1769E0"
GREEN = "#149447"
YELLOW = "#F59E0B"
RED = "#D92D20"
ORANGE = "#FDB71A"
GRAY = "#98A2B3"
LIGHT_GRAY = "#F2F4F7"
BORDER = "#D9E1E7"
TEXT = "#0B1F33"
MUTED = "#4B5768"
WHITE = "#FFFFFF"


# ============================================================
# SMALL HELPERS
# ============================================================

def esc(value):
    return html.escape("" if value is None else str(value))


def risk_label(level):
    try:
        level_int = int(level)
    except Exception:
        level_int = level

    try:
        return RISK_LEVELS.get(level_int, f"Cấp {level_int}")
    except Exception:
        return f"Cấp {level_int}"


def result_color(result):
    return {
        "Xanh": GREEN,
        "Vàng": YELLOW,
        "Đỏ": RED,
    }.get(result, MUTED)


def normalize_text(value):
    return str(value or "").strip().lower()

# ============================================================
# DASHBOARD CSS
# ============================================================

def inject_dashboard_css():
    st.markdown(
        f"""
        <style>

        /* ==================================================
           PAGE
           ================================================== */

        .block-container {{
            max-width: 100% !important;
            padding-top: 4.75rem !important;
            padding-right: 1.0rem !important;
            padding-bottom: 1.5rem !important;
            padding-left: 1.0rem !important;
            -webkit-font-smoothing: antialiased !important;
            -moz-osx-font-smoothing: grayscale !important;
            text-rendering: optimizeLegibility !important;
        }}

        [data-testid="stVerticalBlock"] {{
            gap: 0.55rem !important;
        }}

        [data-testid="stHorizontalBlock"] {{
            gap: 0.55rem !important;
            align-items: center !important;
        }}


        /* ==================================================
           SIDEBAR (thu hẹp + nhận diện thương hiệu BIDV:
           nền teal đậm + điểm nhấn vàng gold)
           ================================================== */

        section[data-testid="stSidebar"] {{
            min-width: 235px !important;
            max-width: 235px !important;
            background: linear-gradient(180deg, #0B3B38 0%, #052624 100%) !important;
        }}

        section[data-testid="stSidebar"] > div {{
            min-width: 235px !important;
            max-width: 235px !important;
        }}

        section[data-testid="stSidebar"] * {{
            color: #FFFFFF !important;
        }}

        section[data-testid="stSidebar"] hr {{
            border-color: rgba(255,255,255,0.15) !important;
        }}

        section[data-testid="stSidebar"] div[data-testid="stButton"] > button {{
            background: transparent !important;
            border: 1px solid {ORANGE} !important;
            color: {ORANGE} !important;
            font-weight: 750 !important;
        }}

        section[data-testid="stSidebar"] div[data-testid="stButton"] > button:hover {{
            background: {ORANGE} !important;
            color: #052624 !important;
        }}

        section[data-testid="stSidebar"] [data-baseweb="radio"] label {{
            padding: 4px 0 !important;
        }}

        section[data-testid="stSidebar"] [aria-checked="true"] {{
            color: {ORANGE} !important;
        }}


        /* ==================================================
           DẢI MÀU THƯƠNG HIỆU TRÊN CÙNG (teal → vàng gold)
           Gắn trực tiếp vào thanh stHeader có sẵn của Streamlit
           (KHÔNG set position/overflow lên stAppViewContainer,
           vì việc đó từng phá vỡ cơ chế cuộn nội bộ của Streamlit).
           ================================================== */

        # [data-testid="stHeader"] {{
        #     background-image: linear-gradient(
        #         90deg, {PRIMARY_COLOR}, {ORANGE}
        #     ) !important;
        #     background-repeat: no-repeat !important;
        #     background-size: 100% 4px !important;
        #     background-color: #FFFFFF !important;
        # }}


        /* ==================================================
           NHẬN DIỆN BIDV Ở VÙNG NỘI DUNG CHÍNH
           (không chỉ riêng sidebar): viền teal trên mỗi panel,
           selectbox năm + nút Làm mới theo màu thương hiệu.
           ================================================== */

        # div[data-testid="stVerticalBlockBorderWrapper"] {{
        #     border-top: 3px solid {PRIMARY_COLOR} !important;
        #     border-radius: 10px !important;
        #     overflow: hidden !important;
        # }}

        # div[data-testid="stSelectbox"] > div > div {{
        #     border-color: {BORDER} !important;
        # }}

        # div[data-testid="stSelectbox"] > div > div:focus-within {{
        #     border-color: {PRIMARY_COLOR} !important;
        #     box-shadow: 0 0 0 1px {PRIMARY_COLOR} !important;
        # }}

        # div[data-testid="stButton"] > button {{
        #     border-color: {PRIMARY_COLOR} !important;
        #     color: {PRIMARY_COLOR} !important;
        #     font-weight: 750 !important;
        # }}

        # div[data-testid="stButton"] > button:hover {{
        #     background: {PRIMARY_COLOR} !important;
        #     color: #FFFFFF !important;
        #     border-color: {PRIMARY_COLOR} !important;
        # }}


        /* ==================================================
           HEADER LEFT
           ================================================== */

        .mv-main-title {{
            color: #006B68 !important;
            font-size: 26px !important;
            font-weight: 850 !important;
            line-height: 1.15 !important;
            margin: 0 !important;
            padding: 0 !important;
            white-space: normal !important;
        }}

        .mv-main-subtitle {{
            color: #006B68 !important;
            font-size: 14px !important;
            font-weight: 700 !important;
            line-height: 1.2 !important;
            margin: 4px 0 12px 0 !important;
            padding: 0 !important;
            white-space: normal !important;
        }}


        /* ==================================================
           HEADER RIGHT
           (1 hàng ngang: Cập nhật | Làm mới | Avatar + Tên/Đơn vị)
           ================================================== */

        .mv-header-meta {{
            display: flex !important;
            align-items: center !important;
            justify-content: flex-end !important;
            gap: 5px !important;
            color: {MUTED} !important;
            font-size: 12px !important;
            font-weight: 650 !important;
            line-height: 1.2 !important;
            white-space: nowrap !important;
            border-right: 1px solid {BORDER};
            padding-right: 14px;
            min-height: 32px;
        }}

        .mv-header-user-block {{
            display: flex !important;
            align-items: center !important;
            justify-content: flex-start !important;
            gap: 9px !important;
            white-space: nowrap !important;
            border-left: 1px solid {BORDER};
            padding-left: 14px;
            min-height: 32px;
        }}

        .mv-header-user-name {{
            color: {TEXT} !important;
            font-size: 12.5px !important;
            font-weight: 850 !important;
            line-height: 1.25 !important;
            white-space: nowrap !important;
        }}

        .mv-header-user-dept {{
            color: {MUTED} !important;
            font-size: 11px !important;
            font-weight: 550 !important;
            line-height: 1.25 !important;
            white-space: nowrap !important;
        }}

        .mv-avatar {{
            width: 32px !important;
            height: 32px !important;
            min-width: 32px !important;
            border-radius: 50% !important;
            background: rgba(0, 107, 104, 0.12) !important;
            color: {PRIMARY_COLOR} !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            font-size: 13px !important;
            font-weight: 850 !important;
        }}


        /* ==================================================
           REFRESH BUTTON
           ================================================== */

        div[data-testid="stButton"] {{
            width: 100% !important;
            margin-top: 0 !important;
            margin-bottom: 0 !important;
            overflow: visible !important;
        }}

        div[data-testid="stButton"] > button {{
            width: 100% !important;
            min-width: 0 !important;
            height: 32px !important;
            min-height: 32px !important;

            padding: 0 10px !important;

            display: flex !important;
            align-items: center !important;
            justify-content: center !important;

            box-sizing: border-box !important;

            font-size: 13px !important;
            font-weight: 700 !important;
            line-height: 1.2 !important;

            white-space: nowrap !important;
            overflow: visible !important;
            text-overflow: clip !important;

            border-radius: 7px !important;
        }}

        div[data-testid="stButton"] > button p {{
            margin: 0 !important;
            padding: 0 !important;
            white-space: nowrap !important;
        }}


        /* ==================================================
           YEAR
           ================================================== */

        div[data-testid="stSelectbox"] {{
            margin-top: 0 !important;
            margin-bottom: 4px !important;
        }}

        div[data-testid="stSelectbox"] label {{
            font-size: 11px !important;
            font-weight: 750 !important;
            color: {TEXT} !important;
        }}


        /* ==================================================
           KPI
           ================================================== */

        .mv-kpi {{
            height: 132px;
            box-sizing: border-box;
            border: 1px solid {BORDER};
            border-radius: 9px;
            background: {WHITE};
            box-shadow: 0 1px 3px rgba(16,24,40,.06);
            padding: 11px 12px;
            position: relative;
            overflow: hidden;
        }}

        .mv-kpi-label {{
            font-size: 12px;
            font-weight: 850;
            color: {TEXT};
            line-height: 1.15;
            white-space: nowrap;
        }}

        .mv-kpi-value {{
            font-size: 40px;
            font-weight: 850;
            line-height: 1;
            margin-top: 8px;
        }}

        .mv-kpi-delta {{
            font-size: 11px;
            margin-top: 6px;
            white-space: nowrap;
        }}

        .mv-kpi-sub {{
            font-size: 10px;
            font-weight: 550;
            color: {MUTED};
            margin-top: 4px;
            white-space: nowrap;
        }}

        .mv-kpi-icon {{
            position: absolute;
            right: 11px;
            top: 14px;
            width: 34px;
            height: 34px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 16px;
        }}


        /* ==================================================
           PANEL
           ================================================== */

        .mv-panel-title {{
            font-size: 18px !important;
            font-weight: 850 !important;
            color: {TEXT} !important;
            line-height: 1.15 !important;
            margin: 0 0 14px 0 !important;
            padding: 0 0 8px 0 !important;
            border-bottom: 1px solid #EEF2F6 !important;
            white-space: nowrap !important;
        }}

        .mv-panel-title .info {{
            color: {PRIMARY_COLOR};
            font-size: 11px;
            margin-left: 3px;
        }}

        .mv-mini-label {{
            text-align: center;
            color: {MUTED};
            font-size: 10px;
            font-weight: 650;
            line-height: 1.25;
        }}

        .mv-mini-value {{
            text-align: center;
            font-size: 27px;
            font-weight: 850;
            line-height: 1;
            margin-top: 8px;
        }}

        .mv-mini-divider {{
            border-right: 1px solid {BORDER};
            min-height: 60px;
        }}

        .mv-mini-value-wrap {{
            min-height: 60px;
        }}


        /* ==================================================
           TABLE
           ================================================== */

        .mv-table-wrap {{
            width: 100%;
            overflow: hidden;
            border-radius: 5px;
            margin-top: 2px;
        }}

        .mv-table-scroll {{
            max-height: 235px;
            overflow-y: auto;
        }}

        .mv-table-scroll thead th {{
            position: sticky;
            top: 0;
            z-index: 1;
        }}

        .mv-table {{
            width: 100%;
            border-collapse: collapse;
            table-layout: fixed;
            font-size: 12px;
            color: {TEXT};
        }}

        .mv-table th {{
            background: #F8FAFC;
            color: {TEXT};
            font-weight: 850;
            text-align: left;
            padding: 9px 8px;
            border-bottom: 1px solid {BORDER};
            white-space: normal;
            line-height: 1.25;
        }}

        .mv-table td {{
            padding: 7px 8px;
            border-bottom: 1px solid #E9EEF2;
            vertical-align: middle;
            line-height: 1.25;
            overflow-wrap: anywhere;
        }}

        .mv-table tr:last-child td {{
            border-bottom: none;
        }}

        .mv-center {{
            text-align: center !important;
        }}

        .mv-total-row td {{
            font-weight: 850 !important;
            background: #F8FAFC !important;
        }}

        .mv-progress {{
            height: 8px;
            width: 100%;
            background: #E9EEF2;
            border-radius: 10px;
            overflow: hidden;
        }}

        .mv-progress > span {{
            display: block;
            height: 100%;
            border-radius: 10px;
            background: linear-gradient(
                90deg,
                {BLUE},
                {GREEN}
            );
        }}

        .mv-badge {{
            display: inline-block;
            min-width: 42px;
            padding: 3px 7px;
            border-radius: 6px;
            text-align: center;
            font-weight: 850;
        }}

        .mv-risk1 {{
            color: {RED};
            font-weight: 850;
        }}

        .mv-risk2 {{
            color: {ORANGE};
            font-weight: 850;
        }}

        .mv-risk3 {{
            color: {GREEN};
            font-weight: 850;
        }}


        /* ==================================================
           CRITERIA
           ================================================== */

        .mv-criteria {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin: 7px 0;
            color: {TEXT};
            font-size: 12px;
            font-weight: 650;
        }}

        .mv-dot {{
            width: 10px;
            height: 10px;
            min-width: 10px;
            border-radius: 50%;
        }}

        .mv-note {{
            background: #EEF5FF;
            border-radius: 8px;
            padding: 9px 10px;
            margin-top: 12px;
            color: {TEXT};
            font-size: 11px;
            line-height: 1.4;
        }}


        /* ==================================================
           LEGEND LIST (panel Khuyến nghị, kiểu KN.png)
           ================================================== */

        .mv-legend-row {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 6px 2px;
            margin-bottom: 2px;
            border-bottom: 1px solid #F1F4F7;
            font-size: 12px;
        }}

        .mv-legend-row:last-child {{
            border-bottom: none;
        }}

        .mv-legend-left {{
            display: flex;
            align-items: center;
            gap: 7px;
            color: {TEXT};
            font-weight: 650;
        }}

        .mv-legend-right {{
            color: {TEXT};
            font-weight: 850;
            white-space: nowrap;
        }}

        .mv-legend-pct {{
            color: {MUTED};
            font-weight: 600;
            font-size: 11px;
        }}


        /* ==================================================
           "XEM THÊM" LINK (dùng chung nhiều panel)
           ================================================== */

        .mv-view-more {{
            margin-top: 6px;
            color: {BLUE};
            font-size: 10px;
            font-weight: 750;
            cursor: default;
        }}

        /* Nút bấm thật kiểu "link" (Xem chi tiết / Xem tất cả...)
           — chỉ áp dụng cho nút Streamlit nằm ngay sau div đánh dấu
           .mv-link-btn-marker, không ảnh hưởng tới nút Làm mới. */
        .mv-link-btn-marker {{
            height: 0;
            margin: 0;
            padding: 0;
        }}

        div[data-testid="stElementContainer"]:has(.mv-link-btn-marker)
            + div[data-testid="stElementContainer"] {{
            margin-top: 4px !important;
        }}

        div[data-testid="stElementContainer"]:has(.mv-link-btn-marker)
            + div[data-testid="stElementContainer"] div[data-testid="stButton"] {{
            width: auto !important;
        }}

        div[data-testid="stElementContainer"]:has(.mv-link-btn-marker)
            + div[data-testid="stElementContainer"] div[data-testid="stButton"] > button {{
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            color: {BLUE} !important;
            font-size: 11px !important;
            font-weight: 800 !important;
            padding: 0 !important;
            height: auto !important;
            min-height: 0 !important;
        }}

        div[data-testid="stElementContainer"]:has(.mv-link-btn-marker)
            + div[data-testid="stElementContainer"] div[data-testid="stButton"] > button:hover {{
            color: {PRIMARY_COLOR} !important;
            text-decoration: underline !important;
            background: transparent !important;
        }}


        /* ==================================================
           FOOTER
           ================================================== */

        .mv-footer {{
            border-top: 1px solid {BORDER};
            margin-top: 3px;
            padding-top: 5px;
            display: flex;
            justify-content: space-between;
            gap: 20px;
            color: {MUTED};
            font-size: 8.5px;
        }}

        div[data-testid="stElementContainer"] {{
            margin-bottom: 0 !important;
        }}

        </style>
        """,
        unsafe_allow_html=True,
    )

# ============================================================
# PANEL TITLE
# ============================================================

def panel_title(title):
    st.markdown(
        f'<div class="mv-panel-title">{esc(title)}'
        '<span class="info">ⓘ</span></div>',
        unsafe_allow_html=True,
    )



# ============================================================
# DATA FUNCTIONS
# ============================================================

def get_risk_counts():

    rows = q(
        """
        SELECT risk_level, COUNT(*) AS n
        FROM models
        GROUP BY risk_level
        """
    )

    out = {
        1: 0,
        2: 0,
        3: 0,
    }

    for row in rows:

        try:
            level = int(row["risk_level"])
        except Exception:
            continue

        if level in out:
            out[level] = int(
                row["n"] or 0
            )

    return out


def get_active_model_count():
    """
    Đếm đúng số mô hình có Trạng thái vòng đời = 'Sử dụng mô hình'
    (không suy đoán qua các từ khoá gần đúng nữa).
    """
    row = q(
        """
        SELECT COUNT(*) AS n
        FROM models
        WHERE lifecycle_stage = 'Sử dụng mô hình'
        """,
        one=True,
    )

    return int(row["n"] or 0) if row else 0


def get_kpi_snapshot(as_of_year):
    """
    'Chụp' số liệu KPI như thể đang đứng ở thời điểm cuối năm
    as_of_year, dùng models.created_at làm mốc (mô hình được tạo
    trước/trong năm đó mới được tính) — dùng để so sánh Tăng/giảm
    so với năm liền trước ở các thẻ KPI.

    Lưu ý: đây là ước tính tốt nhất có thể với dữ liệu hiện có,
    vì hệ thống chưa lưu lịch sử thay đổi risk_level/lifecycle_stage
    theo thời gian — nên số liệu "quá khứ" dùng risk_level/lifecycle
    hiện tại của các mô hình đã tồn tại đến thời điểm đó.
    """
    cutoff = f"{as_of_year}-12-31 23:59:59"

    total_row = q(
        """
        SELECT COUNT(*) AS n
        FROM models
        WHERE created_at <= ?
        """,
        (cutoff,),
        one=True,
    )
    total = int(total_row["n"] or 0) if total_row else 0

    risk_rows = q(
        """
        SELECT risk_level, COUNT(*) AS n
        FROM models
        WHERE created_at <= ?
        GROUP BY risk_level
        """,
        (cutoff,),
    )

    risk = {1: 0, 2: 0, 3: 0}
    for row in risk_rows:
        try:
            level = int(row["risk_level"])
        except Exception:
            continue
        if level in risk:
            risk[level] = int(row["n"] or 0)

    active_row = q(
        """
        SELECT COUNT(*) AS n
        FROM models
        WHERE created_at <= ?
          AND lifecycle_stage = 'Sử dụng mô hình'
        """,
        (cutoff,),
        one=True,
    )
    active = int(active_row["n"] or 0) if active_row else 0

    attention_prev = None  # không có snapshot lịch sử đáng tin cậy

    return {
        "total": total,
        "risk_1": risk[1],
        "risk_2": risk[2],
        "risk_3": risk[3],
        "active": active,
        "attention": attention_prev,
    }


def _format_delta(current, previous):
    """
    Trả về (html_delta, html_compare) cho 1 thẻ KPI:
    - html_delta: dòng '▲ 5 (11,4%)' hoặc '▼ 2 (8,3%)' hoặc '— 0 (0,0%)'
    - html_compare: dòng 'So với năm {year}: {previous}'
    """
    if previous is None:
        return "<span>Chưa có dữ liệu kỳ trước</span>", "—"
    current = int(current or 0)
    previous = int(previous or 0)
    delta = current - previous

    if delta > 0:
        arrow, color = "▲", GREEN
    elif delta < 0:
        arrow, color = "▼", RED
    else:
        arrow, color = "▬", MUTED

    if previous > 0:
        pct = abs(delta) / previous * 100
        pct_text = f"{pct:.1f}".replace(".", ",") + "%"
    elif delta > 0:
        pct_text = "mới"
    else:
        pct_text = "0,0%"

    delta_html = (
        f'<span style="color:{color};font-weight:800;">'
        f"{arrow} {abs(delta)} ({pct_text})</span>"
    )

    return delta_html, previous


def get_recommendation_summary():

    rows = q(
        """
        SELECT status, COUNT(*) AS n
        FROM recommendations
        GROUP BY status
        """
    )

    values = {}

    for row in rows:

        status = str(
            row["status"]
        )

        values[status] = int(
            row["n"] or 0
        )

    completed = values.get(
        "Đã hoàn thành",
        0,
    )

    in_progress = values.get(
        "Đang thực hiện",
        0,
    )

    not_started = values.get(
        "Chưa bắt đầu",
        0,
    )

    overdue_rows = q(
        """
        SELECT COUNT(*) AS n
        FROM recommendations
        WHERE status != 'Đã hoàn thành'
          AND due_date < date('now')
        """
    )

    if overdue_rows:
        overdue = int(
            overdue_rows[0]["n"] or 0
        )
    else:
        overdue = 0

    total = (
        completed
        + in_progress
        + not_started
    )

    return {
        "Đã hoàn thành": completed,
        "Đang thực hiện": in_progress,
        "Chưa bắt đầu": not_started,
        "Quá hạn": overdue,
        "total": total,
    }

# ============================================================
# HEADER
# ============================================================

def get_current_user_unit():
    """
    Lấy tên đơn vị (Khối/Ban) của user đang đăng nhập.
    auth_v2.py chỉ lưu 'user', 'role', 'full_name' vào session_state
    (không lưu đơn vị), nên ở đây tự truy vấn qua bảng users/units.
    """
    username = st.session_state.get("user")

    if not username:
        return None

    row = q(
        """
        SELECT u.unit_name
        FROM users us
        LEFT JOIN units u ON u.unit_id = us.unit_id
        WHERE us.username = ?
        """,
        (username,),
        one=True,
    )

    return row["unit_name"] if row else None


def render_header():

    # Chia header thành 2 vùng:
    # trái = tiêu đề
    # phải = cập nhật + user + làm mới
    left, right = st.columns(
        [6.5, 3.5],
        gap="medium",
    )

    # ========================================================
    # BÊN TRÁI
    # ========================================================

    with left:

        st.markdown(
            '<div class="mv-main-title">MODEL VALIDATION</div>'
            '<div class="mv-main-subtitle">'
            'Tổng quan hoạt động kiểm định mô hình'
            '</div>',
            unsafe_allow_html=True,
        )

    # ========================================================
    # BÊN PHẢI — 1 hàng ngang: Cập nhật | Làm mới | User
    # (chỉ 3 cột, tránh lồng quá nhiều cột hẹp gây co lại
    # và mất nội dung trên một số độ phân giải/khổ màn hình)
    # ========================================================

    with right:

        username = (
            st.session_state.get("user")
            or st.session_state.get("username")
            or st.session_state.get("full_name")
            or "Người dùng"
        )

        unit_name = get_current_user_unit() or "—"

        update_text = datetime.now().strftime(
            "%d/%m/%Y %H:%M"
        )

        name_parts = username.split()
        initials = "".join(p[0] for p in name_parts[:2]).upper() if name_parts else "U"

        meta_col, btn_col, user_col = st.columns(
            [1.7, 1.0, 1.9],
            gap="small",
        )

        with meta_col:
            st.markdown(
                f'<div class="mv-header-meta">🗓 Cập nhật: {esc(update_text)}</div>',
                unsafe_allow_html=True,
            )

        with btn_col:
            if st.button(
                "↻  Làm mới",
                key="dashboard_refresh",
                use_container_width=True,
            ):
                st.rerun()

        with user_col:
            st.markdown(
                f"""
                <div class="mv-header-user-block">
                    <div class="mv-avatar">{esc(initials)}</div>
                    <div>
                        <div class="mv-header-user-name">{esc(username)}</div>
                        <div class="mv-header-user-dept">{esc(unit_name)}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

# ============================================================
# KPI CARD
# ============================================================

def render_kpi_card(
    label,
    value,
    icon,
    value_color,
    icon_bg,
    delta_html,
    prev_year,
    prev_value,
):

    st.markdown(
        f"""
        <div class="mv-kpi">
            <div class="mv-kpi-label">
                {esc(icon)} &nbsp;{esc(label)}
            </div>
            <div class="mv-kpi-value" style="color:{value_color};">
                {esc(value)}
            </div>
            <div class="mv-kpi-delta">{delta_html}</div>
            <div class="mv-kpi-sub">So với năm {esc(prev_year)}: {esc(prev_value)}</div>
            <div class="mv-kpi-icon"
                 style="background:{icon_bg};color:{value_color};">
                {esc(icon)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpis(metrics, attention_count, year):
    models = get_models()
    risk = get_risk_counts()
    active = get_active_model_count()

    prev_year = year - 1
    snapshot = get_kpi_snapshot(prev_year)

    total_delta, total_prev = _format_delta(len(models), snapshot["total"])
    r1_delta, r1_prev = _format_delta(risk[1], snapshot["risk_1"])
    r2_delta, r2_prev = _format_delta(risk[2], snapshot["risk_2"])
    r3_delta, r3_prev = _format_delta(risk[3], snapshot["risk_3"])
    active_delta, active_prev = _format_delta(active, snapshot["active"])
    attn_delta, attn_prev = _format_delta(attention_count, snapshot["attention"])

    cols = st.columns(6, gap="small")

    cards = [
        (
            "TỔNG SỐ MÔ HÌNH",
            len(models),
            "▦",
            PRIMARY_COLOR,
            "#E8F7F5",
            total_delta,
            prev_year,
            total_prev,
        ),
        (
            "CẤP ĐỘ 1 - RỦI RO CAO",
            risk[1],
            "♢",
            RED,
            "#FDECEC",
            r1_delta,
            prev_year,
            r1_prev,
        ),
        (
            "CẤP ĐỘ 2 - RỦI RO TRUNG BÌNH",
            risk[2],
            "♢",
            ORANGE,
            "#FFF4E5",
            r2_delta,
            prev_year,
            r2_prev,
        ),
        (
            "CẤP ĐỘ 3 - RỦI RO THẤP",
            risk[3],
            "♢",
            GREEN,
            "#EAF7EF",
            r3_delta,
            prev_year,
            r3_prev,
        ),
        (
            "ĐANG SỬ DỤNG",
            active,
            "▶",
            BLUE,
            "#EAF2FF",
            active_delta,
            prev_year,
            active_prev,
        ),
        (
            "CẦN CHÚ Ý",
            attention_count,
            "!",
            RED,
            "#FDECEC",
            attn_delta,
            prev_year,
            attn_prev,
        ),
    ]

    for col, card in zip(cols, cards):
        with col:
            render_kpi_card(*card)


# ============================================================
# ROW 2 - ANNUAL PLAN
# ============================================================

def render_annual_plan(metrics, year):
    with st.container(border=True, height=320):
        panel_title(f"KẾ HOẠCH KIỂM ĐỊNH NĂM {year}")

        # ----------------------------------------------------
        # Hàng 1 (nhỏ, gọn): 2 số liệu mini đặt riêng, KHÔNG
        # chung st.columns với donut bên dưới — tránh bị kéo
        # giãn theo chiều cao của donut gây dư khoảng trống.
        # ----------------------------------------------------
        c1, c2 = st.columns(2, gap="small")

        with c1:
            st.markdown(
                f"""
                <div class="mv-mini-divider">
                    <div class="mv-mini-label">
                        Số mô hình phải kiểm định trong năm
                    </div>
                    <div class="mv-mini-value" style="color:{BLUE};">
                        {metrics["total"]}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with c2:
            st.markdown(
                f"""
                <div class="mv-mini-value-wrap">
                    <div class="mv-mini-label">
                        Số mô hình đã hoàn thành
                    </div>
                    <div class="mv-mini-value" style="color:{GREEN};">
                        {metrics["completed"]}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # ----------------------------------------------------
        # Hàng 2: donut chiếm toàn bộ chiều rộng còn lại,
        # to hơn để lấp đầy khoảng trống bên dưới.
        # ----------------------------------------------------

        completed = int(metrics["completed"])
        total = int(metrics["total"])
        remaining = max(total - completed, 0)

        chart_df = pd.DataFrame(
            {
                "Trạng thái": ["Đã hoàn thành", "Chưa hoàn thành"],
                "Số lượng": [completed, remaining],
            }
        )

        fig = px.pie(
            chart_df,
            names="Trạng thái",
            values="Số lượng",
            hole=0.70,
            color="Trạng thái",
            color_discrete_map={
                "Đã hoàn thành": BLUE,
                "Chưa hoàn thành": "#E4E7EC",
            },
        )

        fig.update_traces(textinfo="none")

        fig.update_layout(
            height=150,
            margin=dict(l=10, r=10, t=6, b=0),
            showlegend=False,
            annotations=[
                dict(
                    text=f"<b>{metrics['rate']}%</b>",
                    x=0.5,
                    y=0.5,
                    showarrow=False,
                    font=dict(size=19, color=TEXT),
                )
            ],
        )

        left_pad, chart_col, right_pad = st.columns(
            [0.12, 0.76, 0.12],
            gap="small",
        )

        with chart_col:
            st.plotly_chart(
                fig,
                use_container_width=True,
                config={"displayModeBar": False},
                key="annual_progress_chart",
            )

        st.markdown(
            '<div style="text-align:center;font-size:10.5px;'
            'font-weight:750;color:#667085;margin-top:2px;">'
            f'Tỷ lệ hoàn thành kế hoạch năm: {metrics["rate"]}%'
            "</div>",
            unsafe_allow_html=True,
        )


# ============================================================
# ROW 2 - PROGRESS BY TYPE
# ============================================================

def render_progress_by_type(year):
    with st.container(border=True, height=320):
        panel_title(f"TIẾN ĐỘ KIỂM ĐỊNH THEO LOẠI MÔ HÌNH (NĂM {year})")

        rows = plan_rows(year)

        # Đếm theo từng loại mô hình đã có kế hoạch trong năm.
        counts = {}
        if rows:
            df = pd.DataFrame(rows)
            grouped = (
                df.groupby("model_type")
                .agg(
                    total=("model_id", "count"),
                    completed=(
                        "status",
                        lambda s: int((s == "Đã hoàn thành").sum()),
                    ),
                )
                .reset_index()
            )
            for _, r in grouped.iterrows():
                counts[r["model_type"]] = (
                    int(r["total"]),
                    int(r["completed"]),
                )

        # Luôn hiển thị đủ 11 nhóm mô hình theo danh mục chuẩn
        # (MODEL_TYPES trong db.py), nhóm nào chưa có kế hoạch
        # trong năm sẽ hiện 0/0 và tỷ lệ "—".
        body = []
        sum_total = 0
        sum_completed = 0

        for i, model_type in enumerate(MODEL_TYPES, start=1):
            total, completed = counts.get(model_type, (0, 0))
            sum_total += total
            sum_completed += completed

            if total > 0:
                pct = round(completed / total * 100, 1)
                progress_cell = (
                    "<div style='display:flex;align-items:center;gap:6px;'>"
                    f"<div class='mv-progress'><span style='width:{pct}%;'></span></div>"
                    f"<b style='font-size:9px;min-width:38px;text-align:right;'>{pct:.1f}%</b>"
                    "</div>"
                )
            else:
                progress_cell = (
                    "<span style='color:#98A2B3;font-size:9.5px;'>"
                    "Chưa có kế hoạch</span>"
                )

            body.append(
                "<tr>"
                f"<td class='mv-center' style='width:5%;'>{i}</td>"
                f"<td style='width:41%;'>{esc(model_type)}</td>"
                f"<td class='mv-center' style='width:13%;'>{total}</td>"
                f"<td class='mv-center' style='width:14%;'>{completed}</td>"
                f"<td style='width:27%;'>{progress_cell}</td>"
                "</tr>"
            )

        overall_pct = (
            round(sum_completed / sum_total * 100, 1)
            if sum_total > 0
            else 0.0
        )

        body.append(
            "<tr class='mv-total-row'>"
            "<td class='mv-center'>—</td>"
            "<td>Tổng</td>"
            f"<td class='mv-center'>{sum_total}</td>"
            f"<td class='mv-center'>{sum_completed}</td>"
            f"<td class='mv-center'>{overall_pct:.1f}%</td>"
            "</tr>"
        )

        html_table = (
            '<div class="mv-table-wrap mv-table-scroll">'
            '<table class="mv-table">'
            "<colgroup><col style='width:5%'><col style='width:41%'>"
            "<col style='width:13%'><col style='width:14%'>"
            "<col style='width:27%'></colgroup>"
            "<thead><tr>"
            "<th class='mv-center'>STT</th>"
            "<th>Loại mô hình</th>"
            '<th class="mv-center">Phải kiểm định</th>'
            '<th class="mv-center">Đã hoàn thành</th>'
            "<th>Tỷ lệ hoàn thành</th>"
            "</tr></thead>"
            "<tbody>"
            + "".join(body)
            + "</tbody></table></div>"
        )

        st.markdown(html_table, unsafe_allow_html=True)


# ============================================================
# ROW 2 - SCHEDULE
# ============================================================

def render_remaining_validation(year):
    with st.container(
        border=True,
        height=320,
    ):
        panel_title(
            f"LỊCH KIỂM ĐỊNH THEO KẾ HOẠCH "
            f"(CÁC THÁNG CÒN LẠI NĂM {year})"
        )

        rows = plan_rows(year)

        if not rows:
            st.info(f"Chưa có kế hoạch kiểm định cho năm {year}.")
            return

        today = date.today()
        data = []

        for row in rows:
            planned = row["planned_validation_date"]
            if not planned:
                continue

            try:
                planned_date = date.fromisoformat(planned)
            except Exception:
                continue

            if year == today.year:
                valid_month = planned_date.month >= today.month
            else:
                valid_month = True

            if (
                planned_date.year == year
                and valid_month
                and row["status"] != "Đã hoàn thành"
            ):
                data.append(
                    {
                        "Tháng": planned_date.strftime("%m/%Y"),
                        "Tên": row["model_name"],
                    }
                )

        if not data:
            st.success(
                "Không còn mô hình nào phải kiểm định "
                "trong các tháng còn lại."
            )
            return

        schedule_df = pd.DataFrame(data)

        records = []
        for month, grp in schedule_df.groupby("Tháng"):
            names = grp["Tên"].tolist()
            sample = ", ".join(names[:5])
            if len(names) > 5:
                sample += ", ..."
            records.append(
                {
                    "Tháng": month,
                    "Số mô hình": len(names),
                    "Mô hình tiêu biểu": sample,
                }
            )

        records.sort(
            key=lambda x: (
                int(x["Tháng"].split("/")[1]),
                int(x["Tháng"].split("/")[0]),
            )
        )

        body = []
        for item in records:
            body.append(
                "<tr>"
                f"<td style='width:22%;font-weight:750;'>{esc(item['Tháng'])}</td>"
                f"<td class='mv-center' style='width:18%;'>{item['Số mô hình']}</td>"
                f"<td style='width:60%;'>{esc(item['Mô hình tiêu biểu'])}</td>"
                "</tr>"
            )

        total = sum(item["Số mô hình"] for item in records)

        body.append(
            "<tr class='mv-total-row'>"
            "<td>Tổng</td>"
            f"<td class='mv-center'>{total}</td>"
            "<td>—</td>"
            "</tr>"
        )

        table = (
            '<div class="mv-table-wrap mv-table-scroll">'
            '<table class="mv-table">'
            "<colgroup><col style='width:22%'><col style='width:18%'>"
            "<col style='width:60%'></colgroup>"
            "<thead><tr><th>Tháng</th>"
            '<th class="mv-center">Số mô hình</th>'
            "<th>Một số mô hình tiêu biểu</th></tr></thead>"
            "<tbody>"
            + "".join(body)
            + "</tbody></table></div>"
        )

        st.markdown(table, unsafe_allow_html=True)


# ============================================================
# ROW 3 - RECOMMENDATIONS
# ============================================================

def render_recommendations_summary():
    with st.container(border=True, height=245):
        panel_title("KHUYẾN NGHỊ")

        values = get_recommendation_summary()

        status_order = [
            ("Đã hoàn thành", GREEN),
            ("Đang thực hiện", ORANGE),
            ("Chưa bắt đầu", "#A0A4AA"),
            ("Quá hạn", RED),
        ]

        total = int(values.get("total", 0) or 0)

        if total == 0:
            st.info("Chưa có khuyến nghị.")
            return

        chart_df = pd.DataFrame(
            {
                "Trạng thái": [s for s, _ in status_order],
                "Số lượng": [int(values[s] or 0) for s, _ in status_order],
            }
        )
        # "Quá hạn" là cảnh báo chồng lên trạng thái gốc: không đưa vào biểu đồ để tránh đếm trùng
        chart_df = chart_df[(chart_df["Số lượng"] > 0) & (chart_df["Trạng thái"] != "Quá hạn")]

        fig = px.pie(
            chart_df,
            names="Trạng thái",
            values="Số lượng",
            hole=0.64,
            color="Trạng thái",
            color_discrete_map=dict(status_order),
        )

        fig.update_traces(textinfo="none")

        fig.update_layout(
            height=140,
            margin=dict(l=6, r=6, t=6, b=6),
            showlegend=False,
            annotations=[
                dict(
                    text=(
                        f"<b>{total}</b><br>"
                        "<span style='font-size:9px'>Tổng số</span>"
                    ),
                    x=0.5,
                    y=0.5,
                    showarrow=False,
                    font=dict(size=15, color=TEXT),
                )
            ],
        )

        # ----------------------------------------------------
        # Donut (trái) + legend dạng danh sách (phải),
        # giống bố cục trong KN.png
        # ----------------------------------------------------
        chart_col, legend_col = st.columns([0.42, 0.58], gap="small")

        with chart_col:
            st.plotly_chart(
                fig,
                use_container_width=True,
                config={"displayModeBar": False},
                key="recommendation_chart",
            )

        with legend_col:
            legend_rows = []
            for status, color in status_order:
                n = int(values[status] or 0)
                pct = (n / total * 100) if total > 0 else 0
                legend_rows.append(
                    "<div class='mv-legend-row'>"
                    "<span class='mv-legend-left'>"
                    f"<span class='mv-dot' style='background:{color};'></span>"
                    f"<span>{esc(status)}</span>"
                    "</span>"
                    "<span class='mv-legend-right'>"
                    f"<b>{n}</b>"
                    f"<span class='mv-legend-pct'> ({pct:.1f}%)</span>"
                    "</span>"
                    "</div>"
                )

            st.markdown(
                "".join(legend_rows),
                unsafe_allow_html=True,
            )

        st.markdown(
            '<div class="mv-link-btn-marker"></div>',
            unsafe_allow_html=True,
        )
        if st.button("Xem chi tiết  →", key="rec_view_more_btn"):
            st.session_state["page"] = "Khuyến nghị"
            st.rerun()


# ============================================================
# ROW 3 - VALIDATION MATRIX
# ============================================================

def render_validation_matrix():
    with st.container(border=True, height=245):
        panel_title("ĐÁNH GIÁ MÔ HÌNH SAU KIỂM ĐỊNH")

        rows = q(
            """
            SELECT
                vh.validation_result,
                m.risk_level,
                COUNT(*) AS n
            FROM validation_history vh
            JOIN model_versions mv
                ON mv.model_version_id = vh.model_version_id
            JOIN models m
                ON m.model_id = mv.model_id
            WHERE vh.validation_result IS NOT NULL
            GROUP BY vh.validation_result, m.risk_level
            """
        )

        matrix = {
            "Xanh": {1: 0, 2: 0, 3: 0},
            "Vàng": {1: 0, 2: 0, 3: 0},
            "Đỏ": {1: 0, 2: 0, 3: 0},
        }

        for row in rows:
            result = row["validation_result"]
            if result not in matrix:
                continue

            try:
                level = int(row["risk_level"])
            except Exception:
                continue

            if level in (1, 2, 3):
                matrix[result][level] = int(row["n"] or 0)

        labels = [
            ("Xanh", "Xanh (Đạt)"),
            ("Vàng", "Vàng (Cần theo dõi)"),
            ("Đỏ", "Đỏ (Không đạt)"),
        ]

        body = []
        col_totals = {1: 0, 2: 0, 3: 0, "all": 0}

        for key, label in labels:
            values = [
                matrix[key][1],
                matrix[key][2],
                matrix[key][3],
            ]
            total = sum(values)

            col_totals[1] += values[0]
            col_totals[2] += values[1]
            col_totals[3] += values[2]
            col_totals["all"] += total

            bg = {
                "Xanh": "#EEF8F1",
                "Vàng": "#FFF8E8",
                "Đỏ": "#FDECEC",
            }[key]

            body.append(
                f"<tr style='background:{bg};'>"
                f"<td style='width:29%;font-weight:750;'>{esc(label)}</td>"
                f"<td class='mv-center' style='width:20%;'>{values[0]}</td>"
                f"<td class='mv-center' style='width:20%;'>{values[1]}</td>"
                f"<td class='mv-center' style='width:20%;'>{values[2]}</td>"
                f"<td class='mv-center' style='width:11%;font-weight:850;'>{total}</td>"
                "</tr>"
            )

        body.append(
            "<tr class='mv-total-row'>"
            "<td>Tổng</td>"
            f"<td class='mv-center'>{col_totals[1]}</td>"
            f"<td class='mv-center'>{col_totals[2]}</td>"
            f"<td class='mv-center'>{col_totals[3]}</td>"
            f"<td class='mv-center'>{col_totals['all']}</td>"
            "</tr>"
        )

        table = (
            '<div class="mv-table-wrap"><table class="mv-table">'
            "<colgroup><col style='width:29%'><col style='width:20%'>"
            "<col style='width:20%'><col style='width:20%'>"
            "<col style='width:11%'></colgroup>"
            "<thead><tr>"
            "<th>Kết quả kiểm định</th>"
            '<th class="mv-center">Cấp độ 1 - Rủi ro cao</th>'
            '<th class="mv-center">Cấp độ 2 - Rủi ro trung bình</th>'
            '<th class="mv-center">Cấp độ 3 - Rủi ro thấp</th>'
            '<th class="mv-center">Tổng</th>'
            "</tr></thead><tbody>"
            + "".join(body)
            + "</tbody></table></div>"
        )

        st.markdown(table, unsafe_allow_html=True)


# ============================================================
# ROW 4 - ATTENTION LIST
# ============================================================

def render_attention_models(year):
    with st.container(border=True, height=300):
        panel_title("DANH SÁCH MÔ HÌNH CẦN CHÚ Ý")

        attention = attention_models(year)

        if not attention:
            st.success("Không có mô hình cần chú ý.")
            return

        body = []

        for i, row in enumerate(attention[:10], start=1):
            level = row.get("risk_level")
            label = risk_label(level)

            try:
                level_int = int(level)
            except Exception:
                level_int = 0

            risk_class = {
                1: "mv-risk1",
                2: "mv-risk2",
                3: "mv-risk3",
            }.get(level_int, "")

            result = row.get("validation_result") or "Chưa có"
            color = result_color(result)

            result_bg = {
                "Xanh": "#EAF7EF",
                "Vàng": "#FFF4E5",
                "Đỏ": "#FDECEC",
            }.get(result, "#F2F4F7")

            date_value = row.get("planned_validation_date") or "—"

            overdue = int(row.get("overdue_rec") or 0)

            body.append(
                "<tr>"
                f"<td class='mv-center' style='width:4%;'>{i}</td>"
                f"<td style='width:17%;font-weight:750;'>{esc(row['model_name'])}</td>"
                f"<td style='width:18%;'>{esc(row['model_type'])}</td>"
                f"<td class='mv-center {risk_class}' style='width:9%;'>{esc(label)}</td>"
                "<td class='mv-center' style='width:10%;'>"
                f"<span class='mv-badge' style='color:{color};background:{result_bg};'>"
                f"{esc(result)}</span></td>"
                f"<td class='mv-center' style='width:11%;font-weight:750;'>{esc(date_value)}</td>"
                f"<td class='mv-center' style='width:10%;font-weight:850;color:{RED if overdue else MUTED};'>{overdue}</td>"
                f"<td style='width:21%;'>{esc(row['reasons'])}</td>"
                "</tr>"
            )

        table = (
            '<div class="mv-table-wrap"><table class="mv-table">'
            "<colgroup>"
            "<col style='width:4%'><col style='width:17%'>"
            "<col style='width:18%'><col style='width:9%'>"
            "<col style='width:10%'><col style='width:11%'>"
            "<col style='width:10%'><col style='width:21%'>"
            "</colgroup>"
            "<thead><tr>"
            "<th class='mv-center'>STT</th>"
            "<th>Mô hình</th>"
            "<th>Loại mô hình</th>"
            "<th class='mv-center'>Cấp độ</th>"
            "<th class='mv-center'>Kết quả KD</th>"
            "<th class='mv-center'>Ngày kế hoạch</th>"
            "<th class='mv-center'>KN quá hạn</th>"
            "<th>Lý do cần chú ý</th>"
            "</tr></thead><tbody>"
            + "".join(body)
            + "</tbody></table></div>"
        )

        st.markdown(table, unsafe_allow_html=True)

        st.markdown(
            '<div class="mv-link-btn-marker"></div>',
            unsafe_allow_html=True,
        )
        if st.button("Xem tất cả mô hình cần chú ý  →", key="attention_view_all_btn"):
            st.session_state["page"] = "Giám sát mô hình"
            st.rerun()


# ============================================================
# ROW 4 - CRITERIA
# ============================================================

def render_attention_criteria():
    with st.container(border=True, height=300):
        panel_title("TIÊU CHÍ MODEL CẦN CHÚ Ý")

        criteria = [
            (RED, "Kết quả kiểm định = Đỏ"),
            (ORANGE, "Kết quả kiểm định = Vàng"),
            (RED, "Kiểm định quá hạn theo kế hoạch"),
            (ORANGE, "Sắp đến hạn kiểm định"),
            (RED, "Có khuyến nghị quá hạn"),
        ]

        for color, text in criteria:
            st.markdown(
                f"""
                <div class="mv-criteria">
                    <span class="mv-dot" style="background:{color};"></span>
                    <span>{esc(text)}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown(
            """
            <div class="mv-note">
                <i>
                Một mô hình chỉ xuất hiện trong danh sách cần chú ý
                nếu có ít nhất một trong các tiêu chí trên.
                </i>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ============================================================
# MAIN
# ============================================================

def show_dashboard():
    inject_dashboard_css()
    render_header()

    current_year = date.today().year

    year = st.selectbox(
        "Năm kế hoạch",
        list(range(current_year - 2, current_year + 4)),
        index=2,
        key="dash_year",
    )

    metrics = dashboard_metrics(year)
    attention = attention_models(year)

    # ROW 1 — six KPI cards
    render_kpis(metrics, len(attention), year)

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

    # ROW 2 — exactly like the agreed demo:
    # Annual plan | Progress by type | Schedule
    row2 = st.columns([1.02, 1.28, 1.18], gap="small")

    with row2[0]:
        render_annual_plan(metrics, year)

    with row2[1]:
        render_progress_by_type(year)

    with row2[2]:
        render_remaining_validation(year)

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

    # ROW 3 — Recommendations | Validation result matrix
    row3 = st.columns([0.92, 2.08], gap="small")

    with row3[0]:
        render_recommendations_summary()

    with row3[1]:
        render_validation_matrix()

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

    # ROW 4 — Attention list | Criteria
    row4 = st.columns([3.05, 0.95], gap="small")

    with row4[0]:
        render_attention_models(year)

    with row4[1]:
        render_attention_criteria()

    st.markdown(
        """
        <div class="mv-footer">
            <span>
                ⓘ Dữ liệu hiển thị theo Kế hoạch kiểm định năm đang chọn.
            </span>
            <span>
                Ngày kiểm định tiếp theo: hệ thống tự tính dựa trên cấp độ rủi ro.
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )
