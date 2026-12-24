# ============================================================
# MODEL INVENTORY V2 - MAIN APPLICATION
# POC - ADMIN / USER
# ============================================================

import io
from pathlib import Path
import sys

import pandas as pd
import streamlit as st


# ============================================================
# 1. PROJECT PATH
# ============================================================

APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))


# ============================================================
# 2. DATABASE
# ============================================================

from app.db import (
    init_db,
    get_models,
    get_model,
    get_versions,
)


# ============================================================
# 3. AUTHENTICATION
# ============================================================

from app.modules.auth_v2 import (
    login,
    logout,
)


# ============================================================
# 4. MODULES
# ============================================================

from app.modules.dashboard_v2 import show_dashboard
from app.theme import (
    inject_theme_css,
    render_app_header,
    render_sidebar_brand,
    render_sidebar_user,
)

from app.modules.management_v2 import (
    show_management,
    show_user_management,
)

from app.modules.validation_plan_v2 import (
    show_validation_plan,
)

from app.modules.validation_v2 import (
    show_validation,
)

from app.modules.recommendations import show_recommendations
from app.modules.monitoring import show_monitoring


# ============================================================
# 5. PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="Model Inventory",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)
# ============================================================
# BIDV UI THEME
# ============================================================

inject_theme_css()
from app.responsive import inject_responsive_css
inject_responsive_css()

# ============================================================
# 6. INITIALIZE DATABASE
# ============================================================

init_db()
from app.sessions import sync as sync_session
sync_session()
from app.db import ensure_integrity
ensure_integrity()


# ============================================================
# 7. LOGIN
# ============================================================

if not login():
    st.stop()


# ============================================================
# 8. SESSION INFORMATION
# ============================================================

username = st.session_state.get("user")
role = st.session_state.get("role")
full_name = st.session_state.get(
    "full_name",
    username or ""
)


# ============================================================
# 9. ROLE VALIDATION
# ============================================================

VALID_ROLES = {
    "Admin",
    "User",
}

if role not in VALID_ROLES:

    st.error(
        "Tài khoản chưa được phân quyền hợp lệ."
    )

    st.stop()


# ============================================================
# 10. SIDEBAR - BIDV BRAND + USER
# ============================================================

render_sidebar_brand()

render_sidebar_user(
    full_name,
    role,
)


# ============================================================
# 11. SIDEBAR - LOGOUT
# ============================================================

logout()


# ============================================================
# 12. MENU CONFIGURATION
# ============================================================

# ------------------------------------------------------------
# ADMIN
# ------------------------------------------------------------

ADMIN_MENU = [
    "Tổng quan",
    "Quản lý mô hình",
    "Kế hoạch kiểm định",
    "Kiểm định mô hình",
    "Khuyến nghị",
    "Giám sát mô hình",
    "Báo cáo & Xuất dữ liệu",
    "Cài đặt hệ thống",
]


# ------------------------------------------------------------
# USER
# ------------------------------------------------------------

USER_MENU = [
    "Tổng quan",
    "Danh mục mô hình",
    "Kế hoạch kiểm định",
    "Báo cáo & Xuất dữ liệu",
]


# ------------------------------------------------------------
# SELECT MENU ACCORDING TO ROLE
# ------------------------------------------------------------

if role == "Admin":

    menu = ADMIN_MENU

else:

    menu = USER_MENU


# ============================================================
# 13. KEEP CURRENT PAGE IN SESSION
# ============================================================

current_page = st.session_state.get(
    "page",
    "Tổng quan"
)


# ------------------------------------------------------------
# Nếu page hiện tại không thuộc menu của role
# thì đưa về Tổng quan.
# ------------------------------------------------------------

if current_page not in menu:

    current_page = "Tổng quan"

    st.session_state["page"] = current_page


# ============================================================
# 14. SIDEBAR MENU
# ============================================================

choice = st.sidebar.radio(
    "📌 MENU",
    menu,
    index=menu.index(current_page),
)


st.session_state["page"] = choice


# ============================================================
# 15. HEADER
# ============================================================

render_app_header()

# ============================================================
# 16. USER - READ ONLY MODEL INVENTORY
# ============================================================

def show_user_inventory():

    st.subheader(
        "📋 Danh mục mô hình"
    )

    st.caption(
        "Quyền User: chỉ xem và xuất danh sách mô hình."
    )

    rows = get_models()

    if not rows:

        st.info(
            "Hiện chưa có mô hình trong danh mục."
        )

        return

    # --------------------------------------------------------
    # FILTER
    # --------------------------------------------------------

    c1, c2, c3 = st.columns(3)

    with c1:

        search = st.text_input(
            "🔎 Tìm kiếm",
            placeholder="Mã mô hình / Tên mô hình...",
            key="user_model_search",
        )

    with c2:

        model_types = sorted(
            {
                r["model_type"]
                for r in rows
                if r["model_type"]
            }
        )

        type_options = [
            "Tất cả"
        ] + model_types

        selected_type = st.selectbox(
            "Loại mô hình",
            type_options,
            key="user_model_type_filter",
        )

    with c3:

        risk_options = [
            ("Tất cả", None),
            ("Cấp độ 1 – Cao", 1),
            ("Cấp độ 2 – Trung bình", 2),
            ("Cấp độ 3 – Thấp", 3),
        ]

        selected_risk_label = st.selectbox(
            "Cấp độ rủi ro",
            [x[0] for x in risk_options],
            key="user_model_risk_filter",
        )

        selected_risk = dict(
            risk_options
        )[selected_risk_label]

    # --------------------------------------------------------
    # FILTER DATA
    # --------------------------------------------------------

    filtered_rows = rows

    if search:

        search_lower = search.lower().strip()

        filtered_rows = [
            r
            for r in filtered_rows
            if (
                search_lower
                in str(
                    r["model_id"] or ""
                ).lower()
                or
                search_lower
                in str(
                    r["model_name"] or ""
                ).lower()
            )
        ]

    if selected_type != "Tất cả":

        filtered_rows = [
            r
            for r in filtered_rows
            if r["model_type"]
            == selected_type
        ]

    if selected_risk is not None:

        filtered_rows = [
            r
            for r in filtered_rows
            if r["risk_level"]
            == selected_risk
        ]

    # --------------------------------------------------------
    # TABLE
    # --------------------------------------------------------

    table_rows = []

    for r in filtered_rows:

        risk_level = r["risk_level"]

        risk_label = {
            1: "Cấp độ 1 – Cao",
            2: "Cấp độ 2 – Trung bình",
            3: "Cấp độ 3 – Thấp",
        }.get(
            risk_level,
            "",
        )

        table_rows.append(
            {
                "Mã mô hình":
                    r["model_id"],

                "Tên mô hình":
                    r["model_name"],

                "Phiên bản":
                    r.get("version")
                    or "",

                "Loại mô hình":
                    r["model_type"],

                "Cấp độ rủi ro":
                    risk_label,

                "Vòng đời":
                    r["lifecycle_stage"],

                "Đơn vị sở hữu":
                    r["owner_unit_name"]
                    or "",
            }
        )

    display_df = pd.DataFrame(
        table_rows
    )

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
    )

    st.caption(
        f"Hiển thị {len(filtered_rows)} / "
        f"{len(rows)} mô hình"
    )

    # --------------------------------------------------------
    # DETAIL
    # --------------------------------------------------------

    if not filtered_rows:

        st.warning(
            "Không tìm thấy mô hình phù hợp."
        )

        return

    st.divider()

    st.markdown(
        "### 👁 Xem chi tiết mô hình"
    )

    model_options = {
        f"{r['model_id']} — {r['model_name']}":
        r["model_id"]
        for r in filtered_rows
    }

    selected_label = st.selectbox(
        "Chọn mô hình",
        ["-- Chọn mô hình --"]
        + list(model_options.keys()),
        key="user_selected_model",
    )

    if selected_label == "-- Chọn mô hình --":

        return

    selected_model_id = model_options[
        selected_label
    ]

    model = get_model(
        selected_model_id
    )

    if not model:

        st.error(
            "Không tìm thấy thông tin mô hình."
        )

        return

    # --------------------------------------------------------
    # MODEL DETAIL
    # --------------------------------------------------------

    c1, c2, c3 = st.columns(3)

    with c1:

        st.markdown(
            "**Mã mô hình**"
        )

        st.write(
            model["model_id"]
        )

        st.markdown(
            "**Tên mô hình**"
        )

        st.write(
            model["model_name"]
        )

    with c2:

        st.markdown(
            "**Loại mô hình**"
        )

        st.write(
            model["model_type"]
        )

        risk_label = {
            1: "🔴 Cấp độ 1 – Cao",
            2: "🟡 Cấp độ 2 – Trung bình",
            3: "🟢 Cấp độ 3 – Thấp",
        }.get(
            model["risk_level"],
            "",
        )

        st.markdown(
            "**Cấp độ rủi ro**"
        )

        st.write(
            risk_label
        )

    with c3:

        st.markdown(
            "**Vòng đời**"
        )

        st.write(
            model["lifecycle_stage"]
        )

        st.markdown(
            "**Đơn vị sở hữu**"
        )

        st.write(
            model["owner_unit_name"]
            or ""
        )

    st.divider()

    # --------------------------------------------------------
    # VERSION
    # --------------------------------------------------------

    st.markdown(
        "### Phiên bản hiện tại"
    )

    version_info = {
        "Phiên bản":
            model.get("version")
            or "",

        "Ngày triển khai":
            model.get(
                "implementation_date"
            )
            or "",

        "Tần suất sử dụng":
            model.get(
                "usage_frequency"
            )
            or "",

        "Đối tượng áp dụng":
            model.get(
                "target_population"
            )
            or "",

        "Nền tảng triển khai":
            model.get(
                "deployment_platform"
            )
            or "",

        "Cấp phê duyệt":
            model.get(
                "approval_level"
            )
            or "",
    }

    version_df = pd.DataFrame(
        [
            {
                "Trường":
                    key,
                "Thông tin":
                    value,
            }
            for key, value
            in version_info.items()
        ]
    )

    st.dataframe(
        version_df,
        use_container_width=True,
        hide_index=True,
    )

    # --------------------------------------------------------
    # DESCRIPTION
    # --------------------------------------------------------

    st.markdown(
        "### Mục đích và phạm vi sử dụng"
    )

    st.markdown(
        "**Ý nghĩa / mục đích và "
        "tóm tắt phương pháp luận**"
    )

    st.write(
        model.get("meaning")
        or "Chưa cập nhật."
    )

    st.markdown(
        "**Phạm vi sử dụng**"
    )

    st.write(
        model.get("usage_scope")
        or "Chưa cập nhật."
    )

    st.markdown(
        "**Ứng dụng của mô hình**"
    )

    st.write(
        model.get(
            "application_description"
        )
        or "Chưa cập nhật."
    )

    # --------------------------------------------------------
    # DATA
    # --------------------------------------------------------

    st.markdown(
        "### Dữ liệu mô hình"
    )

    d1, d2 = st.columns(2)

    with d1:

        st.markdown(
            "**Các yếu tố đầu vào**"
        )

        st.write(
            model.get(
                "input_factors"
            )
            or "Chưa cập nhật."
        )

    with d2:

        st.markdown(
            "**Các yếu tố đầu ra**"
        )

        st.write(
            model.get(
                "output_factors"
            )
            or "Chưa cập nhật."
        )

    # --------------------------------------------------------
    # OTHER INFORMATION
    # --------------------------------------------------------

    st.markdown(
        "### Thông tin khác"
    )

    other_info = {
        "Giới hạn ứng dụng":
            model.get(
                "application_limitations"
            )
            or "",

        "Mức độ liên quan":
            model.get(
                "related_activities"
            )
            or "",

        "Đối tượng áp dụng":
            model.get(
                "target_population"
            )
            or "",

        "Văn bản dẫn chiếu":
            model.get(
                "references_text"
            )
            or "",
    }

    other_df = pd.DataFrame(
        [
            {
                "Trường":
                    key,
                "Thông tin":
                    value,
            }
            for key, value
            in other_info.items()
        ]
    )

    st.dataframe(
        other_df,
        use_container_width=True,
        hide_index=True,
    )

    # --------------------------------------------------------
    # VERSION HISTORY
    # --------------------------------------------------------

    versions = get_versions(
        selected_model_id
    )

    if versions:

        st.markdown(
            "### Lịch sử phiên bản"
        )

        version_history = []

        for v in versions:

            version_history.append(
                {
                    "Phiên bản":
                        v["version"],

                    "Ngày triển khai":
                        v[
                            "implementation_date"
                        ]
                        or "",

                    "Ngày tạo":
                        v["created_at"]
                        or "",
                }
            )

        st.dataframe(
            pd.DataFrame(
                version_history
            ),
            use_container_width=True,
            hide_index=True,
        )


# ============================================================
# 17. EXPORT MODEL INVENTORY
# ============================================================

def export_model_inventory():

    st.subheader(
        "📤 Báo cáo & Xuất dữ liệu"
    )

    st.caption(
        "Xuất danh sách Model Inventory ra Excel."
    )

    rows = get_models()

    if not rows:

        st.info(
            "Chưa có dữ liệu mô hình để xuất."
        )

        return

    export_rows = []

    for r in rows:

        risk_label = {
            1: "Cấp độ 1 – Cao",
            2: "Cấp độ 2 – Trung bình",
            3: "Cấp độ 3 – Thấp",
        }.get(
            r["risk_level"],
            "",
        )

        export_rows.append(
            {
                "Mã mô hình":
                    r["model_id"],

                "Tên mô hình":
                    r["model_name"],

                "Phiên bản":
                    r.get("version")
                    or "",

                "Loại mô hình":
                    r["model_type"],

                "Cấp độ rủi ro":
                    risk_label,

                "Vòng đời":
                    r["lifecycle_stage"],

                "Đơn vị sở hữu":
                    r["owner_unit_name"]
                    or "",

                "Đơn vị kiểm định":
                    r["validator_unit_name"]
                    or "",

                "Ngày triển khai":
                    r.get(
                        "implementation_date"
                    )
                    or "",

                "Tần suất sử dụng":
                    r.get(
                        "usage_frequency"
                    )
                    or "",

                "Đối tượng áp dụng":
                    r.get(
                        "target_population"
                    )
                    or "",
            }
        )

    df = pd.DataFrame(
        export_rows
    )

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
    )

    # --------------------------------------------------------
    # EXCEL
    # --------------------------------------------------------

    buffer = io.BytesIO()

    with pd.ExcelWriter(
        buffer,
        engine="openpyxl"
    ) as writer:

        df.to_excel(
            writer,
            index=False,
            sheet_name="Danh mục mô hình",
        )

    buffer.seek(0)

    st.download_button(
        label="⬇️ Tải danh sách mô hình (.xlsx)",
        data=buffer.getvalue(),
        file_name="Model_Inventory_V2.xlsx",
        mime=(
            "application/vnd.openxmlformats-"
            "officedocument.spreadsheetml.sheet"
        ),
        use_container_width=False,
    )


# ============================================================
# 18. ADMIN ONLY GUARD
# ============================================================

def require_admin_page():

    if role != "Admin":

        st.error(
            "Bạn không có quyền truy cập chức năng này."
        )

        st.stop()


# ============================================================
# 19. ROUTING
# ============================================================

if choice == "Tổng quan":

    show_dashboard()


# ============================================================
# MODEL MANAGEMENT
# ============================================================

elif choice == "Quản lý mô hình":

    show_management()

elif choice == "Kế hoạch kiểm định":
    show_validation_plan()

# ============================================================
# MODEL INVENTORY
# ============================================================

elif choice == "Danh mục mô hình":

    show_user_management()

# ============================================================
# VALIDATION PLAN - ADMIN
# ============================================================

elif choice == "Kế hoạch kiểm định":

    
    show_validation_plan()


# ============================================================
# VALIDATION - ADMIN
# ============================================================

elif choice == "Kiểm định mô hình":

    require_admin_page()

    show_validation()


# ============================================================
# RECOMMENDATION - ADMIN
# ============================================================

elif choice == "Khuyến nghị":

    require_admin_page()

    show_recommendations()


# ============================================================
# MONITORING - ADMIN
# ============================================================

elif choice == "Giám sát mô hình":

    require_admin_page()

    show_monitoring()


# ============================================================
# EXPORT - ADMIN + USER
# ============================================================

elif choice == "Báo cáo & Xuất dữ liệu":

    export_model_inventory()


# ============================================================
# SETTINGS - ADMIN
# ============================================================

elif choice == "Cài đặt hệ thống":

    require_admin_page()

    st.subheader(
        "⚙️ Cài đặt hệ thống"
    )

    st.info(
        "Các chức năng cấu hình hệ thống "
        "sẽ được hoàn thiện ở bước UI/POC tiếp theo."
    )

from app.extras import render as render_extras
render_extras(choice, role)
