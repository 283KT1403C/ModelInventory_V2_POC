# ============================================================
# MANAGEMENT V2
# Phân hệ quản trị Model Inventory
#
# POC:
#   Admin : xem + thêm + chỉnh sửa + quản lý version
#   User  : chỉ xem
#
# Lưu ý:
#   - Không tạo database mới
#   - Không tạo bảng Model mới
#   - Tái sử dụng nghiệp vụ Model đã được kiểm thử
#     trong inventory.py
# ============================================================

import io

import pandas as pd
import streamlit as st

from ..db import (
    MODEL_TYPES,
    RISK_LEVELS,
    get_models,
    get_model,
    get_versions,
)

from .auth_v2 import require_admin

from .inventory import (
    model_form,
    save_model,
    show_edit,
    create_new_version,
)


# ============================================================
# 1. CẤU HÌNH ROLE
# ============================================================

ADMIN_ROLE = "Admin"
USER_ROLE = "User"


# ============================================================
# 2. NHÃN RỦI RO
# ============================================================

def risk_label(risk_level):
    """
    Chuyển cấp độ rủi ro thành nhãn hiển thị.
    """

    return {
        1: "Cấp độ 1 – Cao",
        2: "Cấp độ 2 – Trung bình",
        3: "Cấp độ 3 – Thấp",
    }.get(
        risk_level,
        ""
    )


# ============================================================
# 3. DANH MỤC MODEL - READ ONLY
#    Dùng cho USER
# ============================================================

def show_model_catalog_readonly():

    st.subheader(
        "📋 Danh mục mô hình"
    )

    st.caption(
        "Quyền User: chỉ xem thông tin mô hình."
    )

    rows = get_models()

    if not rows:

        st.info(
            "Chưa có dữ liệu mô hình."
        )

        return

    # ========================================================
    # BỘ LỌC
    # ========================================================

    c1, c2, c3 = st.columns(3)

    with c1:

        search = st.text_input(
            "🔎 Tìm kiếm",
            placeholder="Mã mô hình / Tên mô hình...",
            key="management_user_search",
        )

    with c2:

        type_options = [
            "Tất cả"
        ] + MODEL_TYPES

        selected_type = st.selectbox(
            "Loại mô hình",
            type_options,
            key="management_user_type",
        )

    with c3:

        risk_options = [
            "Tất cả",
            "Cấp độ 1 – Cao",
            "Cấp độ 2 – Trung bình",
            "Cấp độ 3 – Thấp",
        ]

        selected_risk = st.selectbox(
            "Cấp độ rủi ro",
            risk_options,
            key="management_user_risk",
        )

    # ========================================================
    # FILTER
    # ========================================================

    filtered = rows.copy()

    if search:

        keyword = search.strip().lower()

        filtered = [
            r
            for r in filtered
            if (
                keyword
                in str(
                    r.get("model_id", "")
                ).lower()
                or
                keyword
                in str(
                    r.get("model_name", "")
                ).lower()
            )
        ]

    if selected_type != "Tất cả":

        filtered = [
            r
            for r in filtered
            if r.get("model_type")
            == selected_type
        ]

    risk_map = {
        "Cấp độ 1 – Cao": 1,
        "Cấp độ 2 – Trung bình": 2,
        "Cấp độ 3 – Thấp": 3,
    }

    if selected_risk != "Tất cả":

        filtered = [
            r
            for r in filtered
            if r.get("risk_level")
            == risk_map[selected_risk]
        ]

    # ========================================================
    # BẢNG MODEL
    # ========================================================

    table_data = []

    for r in filtered:

        table_data.append(
            {
                "Mã mô hình":
                    r.get("model_id"),

                "Tên mô hình":
                    r.get("model_name"),

                "Phiên bản":
                    r.get("version")
                    or "",

                "Loại mô hình":
                    r.get("model_type"),

                "Cấp độ rủi ro":
                    risk_label(
                        r.get("risk_level")
                    ),

                "Vòng đời":
                    r.get("lifecycle_stage"),

                "Đơn vị sở hữu":
                    r.get("owner_unit_name")
                    or "",

                "Đơn vị kiểm định":
                    r.get("validator_unit_name")
                    or "",
            }
        )

    df = pd.DataFrame(
        table_data
    )

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
    )

    st.caption(
        f"Hiển thị {len(filtered)} / "
        f"{len(rows)} mô hình"
    )

    if not filtered:

        st.warning(
            "Không tìm thấy mô hình phù hợp."
        )

        return

    # ========================================================
    # CHI TIẾT MODEL
    # ========================================================

    st.divider()

    st.markdown(
        "### 👁 Xem chi tiết mô hình"
    )

    model_options = {
        f"{r['model_id']} — {r['model_name']}":
        r["model_id"]
        for r in filtered
    }

    selected = st.selectbox(
        "Chọn mô hình",
        [
            "-- Chọn mô hình --"
        ] + list(model_options.keys()),
        key="management_user_detail_model",
    )

    if selected == "-- Chọn mô hình --":

        return

    model_id = model_options[
        selected
    ]

    show_model_detail(
        model_id
    )


# ============================================================
# 4. CHI TIẾT MODEL - READ ONLY
# ============================================================

def show_model_detail(model_id):

    model = get_model(
        model_id
    )

    if not model:

        st.error(
            "Không tìm thấy thông tin mô hình."
        )

        return

    # ========================================================
    # THÔNG TIN CHUNG
    # ========================================================

    st.markdown(
        "#### Thông tin chung"
    )

    c1, c2, c3 = st.columns(3)

    with c1:

        st.markdown(
            "**Mã mô hình**"
        )

        st.write(
            model.get("model_id")
            or ""
        )

        st.markdown(
            "**Tên mô hình**"
        )

        st.write(
            model.get("model_name")
            or ""
        )

    with c2:

        st.markdown(
            "**Loại mô hình**"
        )

        st.write(
            model.get("model_type")
            or ""
        )

        st.markdown(
            "**Cấp độ rủi ro**"
        )

        st.write(
            risk_label(
                model.get("risk_level")
            )
        )

    with c3:

        st.markdown(
            "**Vòng đời**"
        )

        st.write(
            model.get(
                "lifecycle_stage"
            )
            or ""
        )

        st.markdown(
            "**Đơn vị sở hữu**"
        )

        st.write(
            model.get(
                "owner_unit_name"
            )
            or ""
        )

    st.markdown(
        "**Đơn vị kiểm định độc lập**"
    )

    st.write(
        model.get(
            "validator_unit_name"
        )
        or ""
    )

    # ========================================================
    # PHIÊN BẢN HIỆN TẠI
    # ========================================================

    st.divider()

    st.markdown(
        "#### Phiên bản hiện tại"
    )

    version_data = [
        {
            "Trường": "Phiên bản",
            "Thông tin":
                model.get("version")
                or "",
        },
        {
            "Trường": "Ngày đưa vào sử dụng",
            "Thông tin":
                model.get(
                    "implementation_date"
                )
                or "",
        },
        {
            "Trường": "Tần suất sử dụng",
            "Thông tin":
                model.get(
                    "usage_frequency"
                )
                or "",
        },
        {
            "Trường": "Đối tượng áp dụng",
            "Thông tin":
                model.get(
                    "target_population"
                )
                or "",
        },
        {
            "Trường": "Nền tảng triển khai",
            "Thông tin":
                model.get(
                    "deployment_platform"
                )
                or "",
        },
        {
            "Trường": "Cấp phê duyệt",
            "Thông tin":
                model.get(
                    "approval_level"
                )
                or "",
        },
    ]

    st.dataframe(
        pd.DataFrame(
            version_data
        ),
        use_container_width=True,
        hide_index=True,
    )

    # ========================================================
    # MÔ TẢ
    # ========================================================

    st.markdown(
        "#### Mục đích và phạm vi sử dụng"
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

    st.markdown(
        "**Giới hạn ứng dụng**"
    )

    st.write(
        model.get(
            "application_limitations"
        )
        or "Chưa cập nhật."
    )

    # ========================================================
    # DỮ LIỆU
    # ========================================================

    st.markdown(
        "#### Dữ liệu mô hình"
    )

    c1, c2 = st.columns(2)

    with c1:

        st.markdown(
            "**Các yếu tố đầu vào**"
        )

        st.write(
            model.get(
                "input_factors"
            )
            or "Chưa cập nhật."
        )

    with c2:

        st.markdown(
            "**Các yếu tố đầu ra**"
        )

        st.write(
            model.get(
                "output_factors"
            )
            or "Chưa cập nhật."
        )

    # ========================================================
    # THÔNG TIN KHÁC
    # ========================================================

    st.markdown(
        "#### Thông tin khác"
    )

    other_data = [
        {
            "Trường":
                "Mức độ liên quan đến hoạt động/nghiệp vụ khác",
            "Thông tin":
                model.get(
                    "related_activities"
                )
                or "",
        },
        {
            "Trường":
                "Văn bản dẫn chiếu",
            "Thông tin":
                model.get(
                    "references_text"
                )
                or "",
        },
    ]

    st.dataframe(
        pd.DataFrame(
            other_data
        ),
        use_container_width=True,
        hide_index=True,
    )

    # ========================================================
    # LỊCH SỬ VERSION
    # ========================================================

    st.divider()

    st.markdown(
        "#### Lịch sử phiên bản"
    )

    versions = get_versions(
        model_id
    )

    if not versions:

        st.info(
            "Chưa có lịch sử phiên bản."
        )

        return

    version_history = []

    for v in versions:

        version_history.append(
            {
                "Phiên bản":
                    v.get("version"),

                "Ngày đưa vào sử dụng":
                    v.get(
                        "implementation_date"
                    )
                    or "",

                "Ngày tạo bản ghi":
                    v.get(
                        "created_at"
                    )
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
# 5. ADMIN - DANH MỤC MODEL
# ============================================================

def show_admin_catalog():

    require_admin()

    st.subheader(
        "📋 Danh mục mô hình"
    )

    rows = get_models()

    if not rows:

        st.info(
            "Chưa có dữ liệu mô hình."
        )

        return

    type_options = [
        "Tất cả"
    ] + MODEL_TYPES

    selected_type = st.selectbox(
        "Lọc theo loại mô hình",
        type_options,
        key="management_admin_type_filter",
    )

    filtered = rows

    if selected_type != "Tất cả":

        filtered = [
            r
            for r in rows
            if r.get("model_type")
            == selected_type
        ]

    table_data = []

    for r in filtered:

        table_data.append(
            {
                "Mã mô hình":
                    r.get("model_id"),

                "Tên mô hình":
                    r.get("model_name"),

                "Phiên bản":
                    r.get("version")
                    or "",

                "Loại mô hình":
                    r.get("model_type"),

                "Cấp độ":
                    risk_label(
                        r.get("risk_level")
                    ),

                "Vòng đời":
                    r.get("lifecycle_stage"),

                "Đơn vị sở hữu":
                    r.get("owner_unit_name")
                    or "",

                "Đơn vị kiểm định":
                    r.get("validator_unit_name")
                    or "",
            }
        )

    st.dataframe(
        pd.DataFrame(
            table_data
        ),
        use_container_width=True,
        hide_index=True,
    )

    st.caption(
        f"{len(filtered)} mô hình"
    )


# ============================================================
# 6. ADMIN - THÊM MODEL
# ============================================================

def show_add_model():

    require_admin()

    st.subheader(
        "➕ Thêm mô hình"
    )

    st.caption(
        "Khai báo mô hình mới và phiên bản đầu tiên."
    )

    data = model_form()

    st.divider()

    if st.button(
        "💾 Lưu mô hình",
        type="primary",
        use_container_width=True,
        key="management_save_new_model",
    ):

        if save_model(
            data,
            existing=False
        ):

            st.success(
                "Đã lưu mô hình thành công."
            )

            st.session_state[
                "management_subpage"
            ] = "Danh mục mô hình"

            st.rerun()


# ============================================================
# 7. ADMIN - CHỈNH SỬA + VERSION
# ============================================================

def show_edit_model():

    require_admin()

    show_edit()


# ============================================================
# 8. ADMIN MANAGEMENT
# ============================================================

def show_admin_management():

    require_admin()

    st.subheader(
        "🧩 Quản lý mô hình"
    )

    st.caption(
        "Quản trị danh mục Model, thông tin phiên bản "
        "và lịch sử phiên bản."
    )

    tabs = st.tabs(
        [
            "📋 Danh mục mô hình",
            "➕ Thêm mô hình",
            "✏️ Chỉnh sửa & Phiên bản",
        ]
    )

    # ========================================================
    # TAB 1
    # ========================================================

    with tabs[0]:

        show_admin_catalog()

    # ========================================================
    # TAB 2
    # ========================================================

    with tabs[1]:

        show_add_model()

    # ========================================================
    # TAB 3
    # ========================================================

    with tabs[2]:

        show_edit_model()


# ============================================================
# 9. USER MANAGEMENT
# ============================================================

def show_user_management():

    if st.session_state.get(
        "role"
    ) != USER_ROLE:

        st.error(
            "Bạn không có quyền truy cập."
        )

        st.stop()

    show_model_catalog_readonly()


# ============================================================
# 10. MAIN ENTRY POINT
# ============================================================

def show_management():

    role = st.session_state.get("role")

    if role != "Admin":

        st.error(
            "Bạn không có quyền truy cập phân hệ Quản lý mô hình."
        )

        st.stop()

    show_admin_management()