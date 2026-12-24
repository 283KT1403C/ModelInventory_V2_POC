import streamlit as st
from datetime import date
from ..db import (
    execute,
    get_model,
    get_models,
    now,
    q,
)


def show_monitoring():
    st.subheader('📈 Giám sát mô hình')

    # =========================================================
    # 1. DANH SÁCH BÁO CÁO GIÁM SÁT ĐÃ CÓ
    # =========================================================
    rows = q('''
        SELECT
            mr.*,
            m.model_name,
            mv.version
        FROM monitoring_reports mr
        JOIN model_versions mv
            ON mv.model_version_id = mr.model_version_id
        JOIN models m
            ON m.model_id = mv.model_id
        ORDER BY mr.report_period DESC
    ''')

    if rows:
        display = []

        for r in rows:
            display.append({
                'Mô hình': r['model_name'],
                'Phiên bản': r['version'],
                'Kỳ báo cáo': r['report_period'],
                'Kết quả triển khai': r['implementation_result'] or '',
                'Kết quả hiệu chỉnh': r['adjustment_result'] or '',
                'Kết quả kiểm định': r['validation_result'] or '',
                'Ứng dụng kết quả': r['model_application'] or '',
                'Tồn tại/hạn chế & khắc phục': r['limitations_remediation'] or '',
                'Đề xuất': r['proposal'] or '',
                'Số hồ sơ': r['report_document_id'] or '—'
            })

        st.dataframe(
            display,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info('Chưa có báo cáo giám sát mô hình.')


    # =========================================================
    # 2. CHỈ ADMIN ĐƯỢC NHẬP / CẬP NHẬT BÁO CÁO
    # =========================================================
    if st.session_state.get('role') != 'Admin':
        return

    st.markdown('---')
    st.markdown('### ➕ Thêm báo cáo giám sát mô hình')


    # =========================================================
    # 3. CHỌN MÔ HÌNH
    # =========================================================
    models = get_models()

    names = {
        m['model_id']: f"{m['model_id']} — {m['model_name']}"
        for m in models
    }

    if not names:
        st.warning('Chưa có mô hình trong danh mục.')
        return

    mid = st.selectbox(
        'Mô hình',
        list(names),
        format_func=lambda x: names[x]
    )

    model = get_model(mid)

    if not model:
        st.error('Không tìm thấy thông tin mô hình.')
        return

    vid = model.get('model_version_id')

    if not vid:
        st.warning(
            'Mô hình chưa có phiên bản hiện tại. '
            'Vui lòng cập nhật phiên bản trước khi lập báo cáo giám sát.'
        )
        return


    # =========================================================
    # 4. KỲ BÁO CÁO — CHỈ THEO NĂM
    # =========================================================
    current_year = date.today().year

    report_year = st.selectbox(
        'Năm báo cáo',
        list(range(current_year - 2, current_year + 2)),
        index=2
    )

    # Hệ thống tự chuẩn hóa giá trị lưu trong Database
    period = f'Năm {report_year}'


    # =========================================================
    # 5. NỘI DUNG BÁO CÁO GIÁM SÁT
    # =========================================================
    st.markdown('#### Nội dung báo cáo')

    implementation = st.text_area(
        'Kết quả triển khai mô hình trong kỳ báo cáo'
    )

    adjustment = st.text_area(
        'Kết quả hiệu chỉnh mô hình trong kỳ báo cáo (nếu có)'
    )

    validation = st.text_area(
        'Kết quả kiểm định mô hình trong kỳ báo cáo (nếu có)'
    )

    application = st.text_area(
        'Ứng dụng kết quả của mô hình'
    )

    limitations = st.text_area(
        'Tồn tại, hạn chế và biện pháp khắc phục'
    )

    proposal = st.text_area(
        'Đề xuất'
    )

    report = st.text_input(
        'Số hồ sơ báo cáo'
    )


    # =========================================================
    # 6. LƯU BÁO CÁO
    # =========================================================
    if st.button(
        '💾 Lưu báo cáo giám sát',
        key='save_monitoring_report'
    ):

        # Kiểm tra đã có báo cáo cho mô hình + năm này chưa
        existing = q(
            '''
            SELECT monitoring_id
            FROM monitoring_reports
            WHERE model_version_id = ?
              AND report_period = ?
            ''',
            (vid, period),
            one=True
        )

        if existing:
            st.warning(
                f'Mô hình này đã có báo cáo giám sát cho {period}. '
                'Không thể tạo thêm báo cáo trùng.'
            )
            return

        try:
            execute(
                '''
                INSERT INTO monitoring_reports(
                    model_version_id,
                    report_period,
                    implementation_result,
                    adjustment_result,
                    validation_result,
                    model_application,
                    limitations_remediation,
                    proposal,
                    report_document_id,
                    created_at
                )
                VALUES(?,?,?,?,?,?,?,?,?,?)
                ''',
                (
                    vid,
                    period,
                    implementation,
                    adjustment,
                    validation,
                    application,
                    limitations,
                    proposal,
                    report,
                    now()
                )
            )

            st.success(
                f'Đã lưu báo cáo giám sát {period} thành công.'
            )

            st.rerun()

        except Exception as e:
            st.error(
                f'Không thể lưu báo cáo giám sát: {e}'
            )