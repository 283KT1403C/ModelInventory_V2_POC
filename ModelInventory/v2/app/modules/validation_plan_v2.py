# ============================================================
# VALIDATION PLAN V2
# Phân hệ Kế hoạch kiểm định mô hình
#
# POC
# ------------------------------------------------------------
# Admin:
#   - Xem danh sách kế hoạch
#   - Tạo kế hoạch
#   - Chỉnh sửa kế hoạch
#   - Cập nhật trạng thái
#   - Điều chỉnh kế hoạch
#
# User:
#   - Chỉ xem danh sách
#   - Xem chi tiết
#
# Không tạo database/table mới.
# Sử dụng trực tiếp bảng validation_plan hiện có.
# ============================================================

from datetime import date, datetime

import pandas as pd
import streamlit as st

from ..db import (
    q,
    execute,
    now,
    get_models,
    get_model,
    get_units,
    PLAN_STATUSES,
    calculate_next_validation,
)

from .auth_v2 import require_admin


# ============================================================
# 1. ROLE
# ============================================================

ADMIN_ROLE = "Admin"
USER_ROLE = "User"


# ============================================================
# 2. HÀM TIỆN ÍCH
# ============================================================

def risk_label(risk_level):
    """
    Hiển thị cấp độ rủi ro.
    """

    return {
        1: "Cấp độ 1 – Cao",
        2: "Cấp độ 2 – Trung bình",
        3: "Cấp độ 3 – Thấp",
    }.get(
        int(risk_level) if risk_level is not None else 0,
        "",
    )


def status_label(status):
    return status or ""


def format_date(value):
    """
    Hiển thị ngày theo dd/mm/yyyy.
    """

    if not value:
        return ""

    try:
        d = date.fromisoformat(
            str(value)[:10]
        )

        return d.strftime(
            "%d/%m/%Y"
        )

    except Exception:

        return str(value)


def normalize_date(value):
    """
    Chuyển date/datetime/string về YYYY-MM-DD.
    """

    if value is None:
        return None

    if isinstance(
        value,
        datetime,
    ):

        return value.date().isoformat()

    if isinstance(
        value,
        date,
    ):

        return value.isoformat()

    return str(value)[:10]


def calculate_plan_status(
    planned_date,
    current_status,
):
    """
    Không tự ghi đè status trong DB.

    Chỉ dùng để xác định trạng thái hiển thị
    nếu kế hoạch đã quá hạn nhưng status DB
    chưa được cập nhật.
    """

    if not planned_date:
        return current_status

    if current_status in (
        "Đã hoàn thành",
        "Hủy/Điều chỉnh",
    ):

        return current_status

    try:

        planned = date.fromisoformat(
            str(planned_date)[:10]
        )

        if planned < date.today():

            return "Quá hạn"

    except Exception:

        pass

    return current_status


# ============================================================
# 3. LẤY DỮ LIỆU PLAN
# ============================================================

def get_plan_rows(year=None):
    """
    Lấy toàn bộ kế hoạch kiểm định.

    Kết hợp:
    - validation_plan
    - models
    - units
    - model_versions
    """

    sql = """
        SELECT
            vp.plan_id,
            vp.model_id,
            vp.plan_year,
            vp.planned_validation_date,
            vp.status,
            vp.actual_validation_id,
            vp.plan_adjustment_reason,
            vp.responsible_unit_id,
            vp.notes,
            vp.created_at,
            vp.updated_at,

            m.model_name,
            m.model_type,
            m.risk_level,
            m.lifecycle_stage,
            m.owner_unit_id,
            m.validator_unit_id,

            mv.version,
            mv.implementation_date,

            u.unit_name AS responsible_unit_name

        FROM validation_plan vp

        JOIN models m
            ON m.model_id = vp.model_id

        LEFT JOIN model_versions mv
            ON mv.model_version_id =
               m.current_version_id

        LEFT JOIN units u
            ON u.unit_id =
               vp.responsible_unit_id
    """

    params = []

    if year is not None:

        sql += """
            WHERE vp.plan_year = ?
        """

        params.append(
            year
        )

    sql += """
        ORDER BY
            vp.planned_validation_date,
            vp.model_id
    """

    return q(
        sql,
        tuple(params),
    )


def get_plan(plan_id):
    """
    Lấy một kế hoạch theo plan_id.
    """

    return q(
        """
        SELECT
            vp.*,

            m.model_name,
            m.model_type,
            m.risk_level,
            m.lifecycle_stage,

            mv.version,
            mv.implementation_date,

            u.unit_name AS responsible_unit_name

        FROM validation_plan vp

        JOIN models m
            ON m.model_id = vp.model_id

        LEFT JOIN model_versions mv
            ON mv.model_version_id =
               m.current_version_id

        LEFT JOIN units u
            ON u.unit_id =
               vp.responsible_unit_id

        WHERE vp.plan_id = ?
        """,
        (plan_id,),
        one=True,
    )


# ============================================================
# 4. LẤY THÔNG TIN NGÀY KIỂM ĐỊNH TIẾP THEO
# ============================================================

def get_suggested_validation_date(
    model_id,
):
    """
    Tính ngày kiểm định tiếp theo dự kiến.

    Ưu tiên:
    1. Ngày kiểm định gần nhất
    2. Ngày triển khai phiên bản hiện tại

    Sau đó áp dụng chu kỳ:
    Tier 1 -> 1 năm
    Tier 2 -> 2 năm
    Tier 3 -> 3 năm

    Đây chỉ là ngày GỢI Ý.
    Ngày chính thức do Admin lập kế hoạch.
    """

    row = q(
        """
        SELECT
            m.risk_level,
            mv.implementation_date,

            (
                SELECT
                    vh.validation_start_date

                FROM validation_history vh

                WHERE vh.model_version_id =
                      mv.model_version_id

                ORDER BY
                    vh.validation_start_date DESC,
                    vh.validation_id DESC

                LIMIT 1

            ) AS latest_validation_date

        FROM models m

        LEFT JOIN model_versions mv
            ON mv.model_version_id =
               m.current_version_id

        WHERE m.model_id = ?
        """,
        (model_id,),
        one=True,
    )

    if not row:

        return None

    base_date = (
        row.get(
            "latest_validation_date"
        )
        or row.get(
            "implementation_date"
        )
    )

    if not base_date:

        return None

    return calculate_next_validation(
        base_date,
        row.get("risk_level"),
    )


# ============================================================
# 5. KIỂM TRA KẾ HOẠCH TRÙNG
# ============================================================

def check_existing_plan(
    model_id,
    plan_year,
    exclude_plan_id=None,
):
    """
    Kiểm tra Model đã có kế hoạch cùng năm chưa.

    DB cũng có UNIQUE(model_id, plan_year).
    """

    sql = """
        SELECT
            plan_id
        FROM validation_plan
        WHERE model_id = ?
          AND plan_year = ?
    """

    params = [
        model_id,
        plan_year,
    ]

    if exclude_plan_id is not None:

        sql += """
            AND plan_id != ?
        """

        params.append(
            exclude_plan_id
        )

    return q(
        sql,
        tuple(params),
        one=True,
    )


# ============================================================
# 6. LƯU PLAN
# ============================================================

def save_plan(
    model_id,
    plan_year,
    planned_validation_date,
    status,
    responsible_unit_id,
    plan_adjustment_reason,
    notes,
    plan_id=None,
):
    """
    Tạo mới hoặc cập nhật kế hoạch.
    """

    require_admin()

    # --------------------------------------------------------
    # VALIDATION
    # --------------------------------------------------------

    if not model_id:

        st.error(
            "Vui lòng chọn mô hình."
        )

        return False

    if not plan_year:

        st.error(
            "Vui lòng nhập năm kế hoạch."
        )

        return False

    if not planned_validation_date:

        st.error(
            "Vui lòng chọn ngày dự kiến kiểm định."
        )

        return False

    # --------------------------------------------------------
    # CHECK MODEL
    # --------------------------------------------------------

    model = get_model(
        model_id
    )

    if not model:

        st.error(
            "Không tìm thấy mô hình."
        )

        return False

    # --------------------------------------------------------
    # CHECK DUPLICATE
    # --------------------------------------------------------

    existing = check_existing_plan(
        model_id,
        plan_year,
        exclude_plan_id=plan_id,
    )

    if existing:

        st.error(
            "Mô hình này đã có kế hoạch "
            f"kiểm định năm {plan_year}."
        )

        return False

    # --------------------------------------------------------
    # NORMALIZE
    # --------------------------------------------------------

    planned_date = normalize_date(
        planned_validation_date
    )

    responsible_unit_id = (
        int(responsible_unit_id)
        if responsible_unit_id
        else None
    )

    # --------------------------------------------------------
    # INSERT
    # --------------------------------------------------------

    if plan_id is None:

        execute(
            """
            INSERT INTO validation_plan (
                model_id,
                plan_year,
                planned_validation_date,
                status,
                actual_validation_id,
                plan_adjustment_reason,
                responsible_unit_id,
                notes,
                created_at,
                updated_at
            )
            VALUES (
                ?, ?, ?, ?,
                NULL, ?, ?, ?,
                ?, ?
            )
            """,
            (
                model_id,
                int(plan_year),
                planned_date,
                status,
                plan_adjustment_reason,
                responsible_unit_id,
                notes,
                now(),
                now(),
            ),
        )

        return True

    # --------------------------------------------------------
    # UPDATE
    # --------------------------------------------------------

    execute(
        """
        UPDATE validation_plan

        SET
            plan_year = ?,
            planned_validation_date = ?,
            status = ?,
            plan_adjustment_reason = ?,
            responsible_unit_id = ?,
            notes = ?,
            updated_at = ?

        WHERE plan_id = ?
        """,
        (
            int(plan_year),
            planned_date,
            status,
            plan_adjustment_reason,
            responsible_unit_id,
            notes,
            now(),
            plan_id,
        ),
    )

    return True


# ============================================================
# 7. XÓA PLAN
# ============================================================

def delete_plan(plan_id):
    """
    Xóa kế hoạch.

    Chỉ cho phép xóa khi chưa liên kết
    với một validation thực tế.
    """

    require_admin()

    plan = get_plan(
        plan_id
    )

    if not plan:

        st.error(
            "Không tìm thấy kế hoạch."
        )

        return False

    if plan.get(
        "actual_validation_id"
    ):

        st.error(
            "Không thể xóa kế hoạch đã "
            "liên kết với một kỳ kiểm định."
        )

        return False

    execute(
        """
        DELETE FROM validation_plan
        WHERE plan_id = ?
        """,
        (plan_id,),
    )

    return True


# ============================================================
# 8. FORM TẠO PLAN
# ============================================================

def show_create_plan():
    """
    Form tạo kế hoạch mới.
    """

    require_admin()

    st.markdown(
        "### ➕ Tạo kế hoạch kiểm định"
    )

    st.caption(
        "Kế hoạch được gắn trực tiếp với Model "
        "và năm kế hoạch."
    )

    models = get_models()

    if not models:

        st.warning(
            "Chưa có mô hình trong danh mục. "
            "Hãy khai báo Model trước."
        )

        return

    model_options = {
        f"{m['model_id']} — {m['model_name']}":
        m["model_id"]
        for m in models
    }

    selected_model = st.selectbox(
        "Mô hình *",
        [
            "-- Chọn mô hình --"
        ] + list(model_options.keys()),
        key="plan_create_model",
    )

    if (
        selected_model
        == "-- Chọn mô hình --"
    ):

        st.info(
            "Vui lòng chọn mô hình để "
            "hệ thống hiển thị thông tin."
        )

        return

    model_id = model_options[
        selected_model
    ]

    model = get_model(
        model_id
    )

    # --------------------------------------------------------
    # MODEL INFO
    # --------------------------------------------------------

    st.markdown(
        "#### Thông tin mô hình"
    )

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        st.metric(
            "Cấp độ rủi ro",
            risk_label(
                model.get(
                    "risk_level"
                )
            ),
        )

    with c2:

        st.metric(
            "Loại mô hình",
            model.get(
                "model_type"
            )
            or "",
        )

    with c3:

        st.metric(
            "Phiên bản",
            model.get(
                "version"
            )
            or "",
        )

    with c4:

        st.metric(
            "Vòng đời",
            model.get(
                "lifecycle_stage"
            )
            or "",
        )

    # --------------------------------------------------------
    # SUGGESTED DATE
    # --------------------------------------------------------

    suggested_date = (
        get_suggested_validation_date(
            model_id
        )
    )

    if suggested_date:

        st.info(
            "💡 Ngày kiểm định tiếp theo "
            "dự kiến theo cấp độ rủi ro: "
            f"**{format_date(suggested_date)}**"
        )

        st.caption(
            "Đây chỉ là ngày gợi ý. "
            "Ngày kế hoạch chính thức do Admin xác lập."
        )

    # --------------------------------------------------------
    # PLAN INFO
    # --------------------------------------------------------

    st.markdown(
        "#### Thông tin kế hoạch"
    )

    c1, c2 = st.columns(2)

    with c1:

        current_year = date.today().year

        plan_year = st.number_input(
            "Năm kế hoạch *",
            min_value=2020,
            max_value=2100,
            value=current_year,
            step=1,
            key="plan_create_year",
        )

    with c2:

        default_date = date.today()

        if suggested_date:

            try:

                default_date = date.fromisoformat(
                    suggested_date
                )

            except Exception:

                pass

        planned_date = st.date_input(
            "Ngày dự kiến kiểm định *",
            value=default_date,
            key="plan_create_date",
        )

    c1, c2 = st.columns(2)

    with c1:

        status = st.selectbox(
            "Trạng thái *",
            PLAN_STATUSES,
            index=(
                PLAN_STATUSES.index(
                    "Chưa bắt đầu"
                )
                if "Chưa bắt đầu"
                in PLAN_STATUSES
                else 0
            ),
            key="plan_create_status",
        )

    with c2:

        units = get_units()

        unit_options = {
            "-- Chưa xác định --":
                None
        }

        for u in units:

            unit_options[
                u["unit_name"]
            ] = u["unit_id"]

        selected_unit = st.selectbox(
            "Đơn vị phụ trách",
            list(
                unit_options.keys()
            ),
            key="plan_create_unit",
        )

        responsible_unit_id = (
            unit_options[
                selected_unit
            ]
        )

    plan_adjustment_reason = st.text_area(
        "Lý do điều chỉnh kế hoạch",
        key="plan_create_adjustment_reason",
        placeholder=(
            "Chỉ nhập khi kế hoạch có điều chỉnh."
        ),
    )

    notes = st.text_area(
        "Ghi chú",
        key="plan_create_notes",
    )

    st.divider()

    if st.button(
        "💾 Lưu kế hoạch",
        type="primary",
        use_container_width=True,
        key="plan_create_save",
    ):

        if save_plan(
            model_id=model_id,
            plan_year=plan_year,
            planned_validation_date=planned_date,
            status=status,
            responsible_unit_id=responsible_unit_id,
            plan_adjustment_reason=
                plan_adjustment_reason,
            notes=notes,
        ):

            st.success(
                "Đã tạo kế hoạch kiểm định "
                "thành công."
            )

            st.session_state[
                "plan_selected_id"
            ] = None

            st.rerun()


# ============================================================
# 9. FORM CHỈNH SỬA PLAN
# ============================================================

def show_edit_plan(plan_id):
    """
    Chỉnh sửa kế hoạch.
    """

    require_admin()

    plan = get_plan(
        plan_id
    )

    if not plan:

        st.error(
            "Không tìm thấy kế hoạch."
        )

        return

    st.markdown(
        "### ✏️ Chỉnh sửa kế hoạch"
    )

    st.caption(
        f"{plan['model_id']} — "
        f"{plan['model_name']}"
    )

    # --------------------------------------------------------
    # MODEL INFO - READ ONLY
    # --------------------------------------------------------

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        st.metric(
            "Model",
            plan["model_id"],
        )

    with c2:

        st.metric(
            "Phiên bản",
            plan.get(
                "version"
            )
            or "",
        )

    with c3:

        st.metric(
            "Cấp độ",
            risk_label(
                plan.get(
                    "risk_level"
                )
            ),
        )

    with c4:

        st.metric(
            "Năm",
            plan.get(
                "plan_year"
            ),
        )

    # --------------------------------------------------------
    # FORM
    # --------------------------------------------------------

    c1, c2 = st.columns(2)

    with c1:

        plan_year = st.number_input(
            "Năm kế hoạch *",
            min_value=2020,
            max_value=2100,
            value=int(
                plan["plan_year"]
            ),
            step=1,
            key=f"plan_edit_year_{plan_id}",
        )

    with c2:

        try:

            current_date = date.fromisoformat(
                str(
                    plan[
                        "planned_validation_date"
                    ]
                )[:10]
            )

        except Exception:

            current_date = date.today()

        planned_date = st.date_input(
            "Ngày dự kiến kiểm định *",
            value=current_date,
            key=f"plan_edit_date_{plan_id}",
        )

    status = st.selectbox(
        "Trạng thái *",
        PLAN_STATUSES,
        index=(
            PLAN_STATUSES.index(
                plan["status"]
            )
            if plan["status"]
            in PLAN_STATUSES
            else 0
        ),
        key=f"plan_edit_status_{plan_id}",
    )

    # --------------------------------------------------------
    # RESPONSIBLE UNIT
    # --------------------------------------------------------

    units = get_units()

    unit_options = {
        "-- Chưa xác định --":
            None
    }

    unit_reverse = {}

    for u in units:

        unit_options[
            u["unit_name"]
        ] = u["unit_id"]

        unit_reverse[
            u["unit_id"]
        ] = u["unit_name"]

    current_unit_name = (
        unit_reverse.get(
            plan.get(
                "responsible_unit_id"
            ),
            "-- Chưa xác định --",
        )
    )

    unit_names = list(
        unit_options.keys()
    )

    current_index = (
        unit_names.index(
            current_unit_name
        )
        if current_unit_name
        in unit_names
        else 0
    )

    selected_unit = st.selectbox(
        "Đơn vị phụ trách",
        unit_names,
        index=current_index,
        key=f"plan_edit_unit_{plan_id}",
    )

    responsible_unit_id = (
        unit_options[
            selected_unit
        ]
    )

    plan_adjustment_reason = st.text_area(
        "Lý do điều chỉnh kế hoạch",
        value=(
            plan.get(
                "plan_adjustment_reason"
            )
            or ""
        ),
        key=f"plan_edit_adjustment_{plan_id}",
    )

    notes = st.text_area(
        "Ghi chú",
        value=(
            plan.get(
                "notes"
            )
            or ""
        ),
        key=f"plan_edit_notes_{plan_id}",
    )

    if plan.get(
        "actual_validation_id"
    ):

        st.info(
            "Kế hoạch này đã được liên kết "
            "với một kỳ kiểm định thực tế. "
            "Không thể xóa kế hoạch."
        )

    st.divider()

    c1, c2 = st.columns(2)

    with c1:

        if st.button(
            "💾 Lưu thay đổi",
            type="primary",
            use_container_width=True,
            key=f"plan_edit_save_{plan_id}",
        ):

            if save_plan(
                model_id=plan["model_id"],
                plan_year=plan_year,
                planned_validation_date=
                    planned_date,
                status=status,
                responsible_unit_id=
                    responsible_unit_id,
                plan_adjustment_reason=
                    plan_adjustment_reason,
                notes=notes,
                plan_id=plan_id,
            ):

                st.success(
                    "Đã cập nhật kế hoạch."
                )

                st.session_state[
                    "plan_selected_id"
                ] = None

                st.rerun()

    with c2:

        if not plan.get(
            "actual_validation_id"
        ):

            if st.button(
                "🗑️ Xóa kế hoạch",
                use_container_width=True,
                key=f"plan_delete_{plan_id}",
            ):

                st.session_state[
                    f"confirm_delete_plan_{plan_id}"
                ] = True

        else:

            st.button(
                "🗑️ Xóa kế hoạch",
                disabled=True,
                use_container_width=True,
                key=f"plan_delete_disabled_{plan_id}",
            )

    # --------------------------------------------------------
    # CONFIRM DELETE
    # --------------------------------------------------------

    if st.session_state.get(
        f"confirm_delete_plan_{plan_id}",
        False,
    ):

        st.warning(
            "Bạn có chắc chắn muốn xóa "
            "kế hoạch này?"
        )

        c1, c2 = st.columns(2)

        with c1:

            if st.button(
                "Có, xóa kế hoạch",
                type="primary",
                key=f"confirm_yes_{plan_id}",
            ):

                if delete_plan(
                    plan_id
                ):

                    st.success(
                        "Đã xóa kế hoạch."
                    )

                    st.session_state[
                        f"confirm_delete_plan_{plan_id}"
                    ] = False

                    st.session_state[
                        "plan_selected_id"
                    ] = None

                    st.rerun()

        with c2:

            if st.button(
                "Hủy",
                key=f"confirm_no_{plan_id}",
            ):

                st.session_state[
                    f"confirm_delete_plan_{plan_id}"
                ] = False

                st.rerun()


# ============================================================
# 10. DANH MỤC PLAN
# ============================================================

def show_plan_catalog(
    read_only=False,
):
    """
    Danh mục kế hoạch kiểm định.

    Admin:
        Có thể chọn kế hoạch để chỉnh sửa.

    User:
        Chỉ xem.
    """

    st.markdown(
        "### 📋 Danh mục kế hoạch kiểm định"
    )

    # --------------------------------------------------------
    # YEAR FILTER
    # --------------------------------------------------------

    current_year = date.today().year

    year_options = list(
        range(
            current_year - 2,
            current_year + 4,
        )
    )

    selected_year = st.selectbox(
        "Năm kế hoạch",
        year_options,
        index=year_options.index(
            current_year
        ),
        key=(
            "plan_catalog_year_user"
            if read_only
            else "plan_catalog_year_admin"
        ),
    )

    rows = get_plan_rows(
        selected_year
    )

    # --------------------------------------------------------
    # KPI
    # --------------------------------------------------------

    total = len(rows)

    completed = sum(
        1
        for r in rows
        if r["status"]
        == "Đã hoàn thành"
    )

    in_progress = sum(
        1
        for r in rows
        if r["status"]
        == "Đang thực hiện"
    )

    overdue = sum(
        1
        for r in rows
        if calculate_plan_status(
            r["planned_validation_date"],
            r["status"],
        )
        == "Quá hạn"
    )

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        st.metric(
            "Tổng kế hoạch",
            total,
        )

    with c2:

        st.metric(
            "Đã hoàn thành",
            completed,
        )

    with c3:

        st.metric(
            "Đang thực hiện",
            in_progress,
        )

    with c4:

        st.metric(
            "Quá hạn",
            overdue,
        )

    st.divider()

    if not rows:

        st.info(
            f"Chưa có kế hoạch kiểm định "
            f"cho năm {selected_year}."
        )

        return

    # --------------------------------------------------------
    # FILTERS
    # --------------------------------------------------------

    c1, c2, c3 = st.columns(3)

    with c1:

        keyword = st.text_input(
            "🔎 Tìm kiếm",
            placeholder=(
                "Mã Model / Tên Model..."
            ),
            key=(
                "plan_catalog_search_user"
                if read_only
                else "plan_catalog_search_admin"
            ),
        )

    with c2:

        status_options = [
            "Tất cả"
        ] + PLAN_STATUSES

        selected_status = st.selectbox(
            "Trạng thái",
            status_options,
            key=(
                "plan_catalog_status_user"
                if read_only
                else "plan_catalog_status_admin"
            ),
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
            key=(
                "plan_catalog_risk_user"
                if read_only
                else "plan_catalog_risk_admin"
            ),
        )

    # --------------------------------------------------------
    # FILTER DATA
    # --------------------------------------------------------

    filtered = rows

    if keyword:

        kw = keyword.strip().lower()

        filtered = [
            r
            for r in filtered
            if (
                kw
                in str(
                    r["model_id"]
                ).lower()
                or
                kw
                in str(
                    r["model_name"]
                ).lower()
            )
        ]

    if selected_status != "Tất cả":

        filtered = [
            r
            for r in filtered
            if calculate_plan_status(
                r["planned_validation_date"],
                r["status"],
            )
            == selected_status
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
            if r["risk_level"]
            == risk_map[
                selected_risk
            ]
        ]

    # --------------------------------------------------------
    # TABLE
    # --------------------------------------------------------

    table_data = []

    for r in filtered:

        display_status = calculate_plan_status(
            r["planned_validation_date"],
            r["status"],
        )

        table_data.append(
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

                "Cấp độ":
                    risk_label(
                        r["risk_level"]
                    ),

                "Năm":
                    r["plan_year"],

                "Ngày dự kiến":
                    format_date(
                        r[
                            "planned_validation_date"
                        ]
                    ),

                "Trạng thái":
                    display_status,

                "Đơn vị phụ trách":
                    r.get(
                        "responsible_unit_name"
                    )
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
        f"{len(rows)} kế hoạch"
    )

    if not filtered:

        st.warning(
            "Không tìm thấy kế hoạch phù hợp."
        )

        return

    # --------------------------------------------------------
    # SELECT PLAN
    # --------------------------------------------------------

    st.divider()

    if read_only:

        st.markdown(
            "### 👁 Xem chi tiết kế hoạch"
        )

    else:

        st.markdown(
            "### ✏️ Chọn kế hoạch"
        )

    plan_options = {
        (
            f"{r['plan_id']} — "
            f"{r['model_id']} — "
            f"{r['model_name']}"
        ):
            r["plan_id"]
        for r in filtered
    }

    selected = st.selectbox(
        "Kế hoạch",
        [
            "-- Chọn kế hoạch --"
        ] + list(
            plan_options.keys()
        ),
        key=(
            "plan_catalog_select_user"
            if read_only
            else "plan_catalog_select_admin"
        ),
    )

    if selected == "-- Chọn kế hoạch --":

        return

    selected_plan_id = plan_options[
        selected
    ]

    st.session_state[
        "plan_selected_id"
    ] = selected_plan_id

    # --------------------------------------------------------
    # DETAIL
    # --------------------------------------------------------

    if read_only:

        show_plan_detail_readonly(
            selected_plan_id
        )

    else:

        show_edit_plan(
            selected_plan_id
        )


# ============================================================
# 11. PLAN DETAIL - USER
# ============================================================

def show_plan_detail_readonly(
    plan_id,
):
    """
    Chi tiết kế hoạch chỉ đọc.
    """

    plan = get_plan(
        plan_id
    )

    if not plan:

        st.error(
            "Không tìm thấy kế hoạch."
        )

        return

    st.divider()

    st.markdown(
        "### 📄 Chi tiết kế hoạch"
    )

    c1, c2, c3 = st.columns(3)

    with c1:

        st.markdown(
            "**Mã mô hình**"
        )

        st.write(
            plan["model_id"]
        )

        st.markdown(
            "**Tên mô hình**"
        )

        st.write(
            plan["model_name"]
        )

    with c2:

        st.markdown(
            "**Phiên bản**"
        )

        st.write(
            plan.get(
                "version"
            )
            or ""
        )

        st.markdown(
            "**Loại mô hình**"
        )

        st.write(
            plan["model_type"]
        )

    with c3:

        st.markdown(
            "**Cấp độ rủi ro**"
        )

        st.write(
            risk_label(
                plan["risk_level"]
            )
        )

        st.markdown(
            "**Năm kế hoạch**"
        )

        st.write(
            plan["plan_year"]
        )

    st.divider()

    detail_data = [
        {
            "Trường":
                "Ngày dự kiến kiểm định",
            "Thông tin":
                format_date(
                    plan[
                        "planned_validation_date"
                    ]
                ),
        },
        {
            "Trường":
                "Trạng thái",
            "Thông tin":
                calculate_plan_status(
                    plan[
                        "planned_validation_date"
                    ],
                    plan["status"],
                ),
        },
        {
            "Trường":
                "Đơn vị phụ trách",
            "Thông tin":
                plan.get(
                    "responsible_unit_name"
                )
                or "",
        },
        {
            "Trường":
                "Lý do điều chỉnh",
            "Thông tin":
                plan.get(
                    "plan_adjustment_reason"
                )
                or "",
        },
        {
            "Trường":
                "Ghi chú",
            "Thông tin":
                plan.get(
                    "notes"
                )
                or "",
        },
        {
            "Trường":
                "Kiểm định thực tế",
            "Thông tin":
                (
                    f"Đã thực hiện - "
                    f"Validation #{plan['actual_validation_id']}"
                    if plan.get(
                            "actual_validation_id"
                    )
                    else "Chưa thực hiện"
                ),
        },
    ]

    st.dataframe(
        pd.DataFrame(
            detail_data
        ),
        use_container_width=True,
        hide_index=True,
    )


# ============================================================
# 12. ADMIN MANAGEMENT
# ============================================================

def show_admin_plan():

    require_admin()

    st.subheader(
        "📅 Kế hoạch kiểm định"
    )

    st.caption(
        "Thiết lập và quản lý kế hoạch kiểm định "
        "theo từng mô hình."
    )

    tabs = st.tabs(
        [
            "📋 Danh mục kế hoạch",
            "➕ Tạo kế hoạch",
        ]
    )

    # --------------------------------------------------------
    # TAB 1
    # --------------------------------------------------------

    with tabs[0]:

        show_plan_catalog(
            read_only=False
        )

    # --------------------------------------------------------
    # TAB 2
    # --------------------------------------------------------

    with tabs[1]:

        show_create_plan()


# ============================================================
# 13. USER MANAGEMENT
# ============================================================

def show_user_plan():

    role = st.session_state.get(
        "role"
    )

    if role != USER_ROLE:

        st.error(
            "Bạn không có quyền truy cập."
        )

        st.stop()

    st.subheader(
        "📅 Kế hoạch kiểm định"
    )

    st.caption(
        "Quyền User: chỉ xem kế hoạch kiểm định."
    )

    show_plan_catalog(
        read_only=True
    )


# ============================================================
# 14. MAIN ENTRY POINT
# ============================================================

def show_validation_plan():

    role = st.session_state.get(
        "role"
    )

    if role == ADMIN_ROLE:

        show_admin_plan()

    elif role == USER_ROLE:

        show_user_plan()

    else:

        st.error(
            "Role không hợp lệ."
        )

        st.stop()