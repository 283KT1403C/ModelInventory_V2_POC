import streamlit as st
from datetime import date

from ..db import (
    REC_LEVELS,
    REC_STATUSES,
    execute,
    get_model,
    get_models,
    q,
)


def _effective_status(status, due_date):
    """
    Tự xác định trạng thái hiển thị Quá hạn.
    Không thay đổi status gốc trong database.
    """
    if status != 'Đã hoàn thành' and due_date:
        try:
            due = date.fromisoformat(str(due_date)[:10])
            if due < date.today():
                return 'Quá hạn'
        except Exception:
            pass

    return status


def show_recommendations():

    st.subheader('📌 Quản lý khuyến nghị')

    # =========================================================
    # 1. DANH SÁCH KHUYẾN NGHỊ
    # =========================================================
    
    rows = q('''
        SELECT
            r.*,
            m.model_name,
            m.model_type,
            u.unit_name AS owner_unit_name,
            vh.validation_type,
            vh.validation_start_date
        FROM recommendations r
        JOIN models m
            ON m.model_id = r.model_id
        LEFT JOIN units u
            ON u.unit_id = r.owner_unit_id
        LEFT JOIN validation_history vh
            ON vh.validation_id = r.validation_id
        ORDER BY
            CASE
                WHEN r.status != 'Đã hoàn thành'
                     AND r.due_date < date('now')
                THEN 0
                WHEN r.status = 'Đang thực hiện'
                THEN 1
                WHEN r.status = 'Chưa bắt đầu'
                THEN 2
                ELSE 3
            END,
            r.due_date
    ''')

    if rows:

        display = []

        for r in rows:

            display.append({
                'Mô hình': r['model_name'],
                'Loại mô hình': r['model_type'],
                'Kỳ kiểm định': (
                    f"{r['validation_type']} - "
                    f"{r['validation_start_date'] or '—'}"
                ),
                'Khuyến nghị': r['title'],
                'Người khuyến nghị': r.get('recommendation_by') or '—',
                'Mức độ': r['recommendation_level'],
                'Trạng thái': _effective_status(
                    r['status'],
                    r['due_date']
                ),
                'Hạn thực hiện': r['due_date'] or '—',
                'Ngày hoàn thành': r['completed_date'] or '—',
                'Đơn vị phụ trách': r['owner_unit_name'] or '—'
            })

        st.dataframe(
            display,
            use_container_width=True,
            hide_index=True
        )

        # -----------------------------------------------------
        # Thống kê nhanh
        # -----------------------------------------------------

        total = len(rows)

        completed = sum(
            1 for r in rows
            if r['status'] == 'Đã hoàn thành'
        )

        in_progress = sum(
            1 for r in rows
            if r['status'] == 'Đang thực hiện'
        )

        not_started = sum(
            1 for r in rows
            if r['status'] == 'Chưa bắt đầu'
        )

        overdue = sum(
            1 for r in rows
            if _effective_status(
                r['status'],
                r['due_date']
            ) == 'Quá hạn'
        )

        c1, c2, c3, c4 = st.columns(4)

        c1.metric('Tổng khuyến nghị', total)
        c2.metric('Đã hoàn thành', completed)
        c3.metric('Đang thực hiện', in_progress)
        c4.metric('Quá hạn', overdue)

    else:

        st.info('Chưa có khuyến nghị.')


    # =========================================================
    # 2. CHỈ ADMIN ĐƯỢC QUẢN LÝ
    # =========================================================

    if st.session_state.get('role') != 'Admin':
        return

    st.divider()

    # =========================================================
    # 3. THÊM KHẢN NGHỊ
    # =========================================================

    with st.expander('➕ Thêm khuyến nghị'):

        models = get_models()

        if not models:
            st.warning('Chưa có mô hình trong hệ thống.')
            return

        names = {
            m['model_id']: m['model_name']
            for m in models
        }

        mid = st.selectbox(
            'Mô hình',
            list(names),
            format_func=lambda x: names[x],
            key='rec_model'
        )

        # -----------------------------------------------------
        # Lấy lịch sử kiểm định
        # -----------------------------------------------------

        validations = q('''
            SELECT
                vh.*,
                mv.version
            FROM validation_history vh
            JOIN model_versions mv
                ON mv.model_version_id =
                   vh.model_version_id
            WHERE mv.model_id = ?
            ORDER BY
                vh.validation_start_date DESC,
                vh.validation_id DESC
        ''', (mid,))

        if not validations:

            st.warning(
                'Mô hình chưa có kỳ kiểm định. '
                'Vui lòng tạo Validation trước.'
            )
            return

        validation_options = {
            v['validation_id']:
                (
                    f"{v['validation_type']} | "
                    f"Version {v['version']} | "
                    f"{v['validation_start_date'] or '—'}"
                )
            for v in validations
        }

        validation_id = st.selectbox(
            'Kỳ kiểm định phát sinh khuyến nghị',
            list(validation_options),
            format_func=lambda x:
                validation_options[x],
            key='rec_validation'
        )

        # -----------------------------------------------------
        # Nội dung khuyến nghị
        # -----------------------------------------------------

        c1, c2 = st.columns(2)

        with c1:

            title = st.text_input(
                'Tên khuyến nghị *',
                key='rec_title'
            )

            recommender = st.text_input(
                'Người khuyến nghị *',
                key='rec_recommender'
            )

            level = st.selectbox(
                'Mức độ khuyến nghị',
                REC_LEVELS,
                key='rec_level'
            )

            due = st.date_input(
                'Hạn hoàn thành',
                value=date.today(),
                key='rec_due'
            )

        with c2:

            status = st.selectbox(
                'Trạng thái',
                REC_STATUSES,
                key='rec_status'
            )

            detail = st.text_area(
                'Chi tiết khuyến nghị',
                key='rec_detail'
            )

            completed = None

            if status == 'Đã hoàn thành':

                completed = st.date_input(
                    'Ngày hoàn thành',
                    value=date.today(),
                    key='rec_completed'
                )

        if st.button(
            '💾 Lưu khuyến nghị',
            key='save_recommendation'
        ):

            if not title.strip():

                st.error(
                    'Vui lòng nhập tên khuyến nghị.'
                )
                return
            if not recommender.strip():

                st.error(
                    'Vui lòng nhập Người khuyến nghị.'
                )
                return

            model = get_model(mid)

            execute(
                '''
                INSERT INTO recommendations(
                    validation_id,
                    model_id,
                    title,
                    recommendation_by,
                    detail,
                    recommendation_level,
                    status,
                    due_date,
                    completed_date,
                    owner_unit_id
                )
                VALUES(?,?,?,?,?,?,?,?,?,?)
                ''',
                (
                    validation_id,
                    mid,
                    title.strip(),
                    recommender.strip(),
                    detail.strip(),
                    level,
                    status,
                    str(due),
                    str(completed)
                    if completed else None,
                    model['owner_unit_id']
                )
            )

            st.success(
                'Đã lưu khuyến nghị thành công.'
            )

            st.rerun()


    # =========================================================
    # 4. CẬP NHẬT TRẠNG THÁI
    # =========================================================

    if rows:

        st.divider()

        with st.expander(
            '✏️ Cập nhật khuyến nghị'
        ):

            rec_options = {
                r['recommendation_id']:
                    f"{r['model_name']} — {r['title']}"
                for r in rows
            }

            rec_id = st.selectbox(
                'Chọn khuyến nghị',
                list(rec_options),
                format_func=lambda x:
                    rec_options[x],
                key='edit_rec'
            )

            selected = next(
                r for r in rows
                if r['recommendation_id'] == rec_id
            )

            new_status = st.selectbox(
                'Trạng thái mới',
                REC_STATUSES,
                index=(
                    REC_STATUSES.index(
                        selected['status']
                    )
                    if selected['status']
                    in REC_STATUSES
                    else 0
                ),
                key='edit_rec_status'
            )

            new_due = st.date_input(
                'Hạn hoàn thành',
                value=(
                    date.fromisoformat(
                        selected['due_date']
                    )
                    if selected['due_date']
                    else date.today()
                ),
                key='edit_rec_due'
            )

            new_completed = None

            if new_status == 'Đã hoàn thành':

                new_completed = st.date_input(
                    'Ngày hoàn thành',
                    value=(
                        date.fromisoformat(
                            selected['completed_date']
                        )
                        if selected['completed_date']
                        else date.today()
                    ),
                    key='edit_rec_completed'
                )

            if st.button(
                '💾 Cập nhật',
                key='update_recommendation'
            ):

                execute(
                    '''
                    UPDATE recommendations
                    SET
                        status = ?,
                        due_date = ?,
                        completed_date = ?
                    WHERE recommendation_id = ?
                    ''',
                    (
                        new_status,
                        str(new_due),
                        (
                            str(new_completed)
                            if new_completed
                            else None
                        ),
                        rec_id
                    )
                )

                st.success(
                    'Đã cập nhật khuyến nghị.'
                )

                st.rerun()