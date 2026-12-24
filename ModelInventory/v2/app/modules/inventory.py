import streamlit as st
from datetime import date

from ..db import (
    LIFECYCLE_STAGES,
    MODEL_TYPES,
    connect,
    execute,
    get_builders,
    get_model,
    get_models,
    get_units,
    get_versions,
    now,
)
from .auth_v2 import require_admin
from ..config import RISK_LEVELS


# ============================================================
# FORM THÔNG TIN MÔ HÌNH
# ============================================================

def model_form(existing=None):
    require_admin()

    units = get_units()
    unit_map = {u['unit_name']: u['unit_id'] for u in units}
    names = list(unit_map)

    r = existing or {}

    # Key prefix giúp tránh xung đột widget khi cùng một trang
    # có nhiều form / nhiều phiên bản.
    model_key = r.get('model_id', 'new')

    st.markdown('### Thông tin mô hình')

    c1, c2 = st.columns(2)

    with c1:
        model_id = st.text_input(
            'Mã mô hình *',
            value=r.get('model_id', ''),
            key=f'model_form_id_{model_key}'
        )

        model_name = st.text_input(
            'Tên mô hình *',
            value=r.get('model_name', ''),
            key=f'model_form_name_{model_key}'
        )

        model_type = st.selectbox(
            'Loại mô hình *',
            MODEL_TYPES,
            index=(
                MODEL_TYPES.index(r.get('model_type'))
                if r.get('model_type') in MODEL_TYPES
                else 0
            ),
            key=f'model_form_type_{model_key}'
        )

        risk = st.selectbox(
            'Cấp độ rủi ro mô hình *',
            [1, 2, 3],
            format_func=lambda x: RISK_LEVELS[x],
            index=max(
                0,
                [1, 2, 3].index(r.get('risk_level', 2))
            ),
            key=f'model_form_risk_{model_key}'
        )

    with c2:
        owner = st.selectbox(
            'Chủ sở hữu và đầu mối mô hình',
            names,
            index=(
                names.index(r.get('owner_unit_name'))
                if r.get('owner_unit_name') in names
                else 0
            ),
            key=f'model_form_owner_{model_key}'
        )

        validator = st.selectbox(
            'Đơn vị kiểm định độc lập',
            names,
            index=(
                names.index(r.get('validator_unit_name'))
                if r.get('validator_unit_name') in names
                else 0
            ),
            key=f'model_form_validator_{model_key}'
        )

        lifecycle = st.selectbox(
            'Trạng thái vòng đời',
            LIFECYCLE_STAGES,
            index=(
                LIFECYCLE_STAGES.index(r.get('lifecycle_stage'))
                if r.get('lifecycle_stage') in LIFECYCLE_STAGES
                else 5
            ),
            key=f'model_form_lifecycle_{model_key}'
        )

    # ========================================================
    # PHIÊN BẢN HIỆN TẠI
    # ========================================================

    st.markdown('### Phiên bản hiện tại')

    c1, c2 = st.columns(2)

    with c1:
        version = st.text_input(
            'Phiên bản *',
            value=r.get('version', '1'),
            key=f'model_form_version_{model_key}'
        )

        impl = st.date_input(
            'Ngày xây dựng/đưa vào sử dụng',
            value=(
                date.fromisoformat(r['implementation_date'])
                if r.get('implementation_date')
                else date.today()
            ),
            key=f'model_form_implementation_date_{model_key}'
        )

        usage_options = [
            'Hàng ngày',
            'Hàng tháng',
            'Hàng quý',
            'Hàng năm'
        ]

        usage_freq = st.selectbox(
            'Tần suất sử dụng',
            usage_options,
            index=(
                usage_options.index(r.get('usage_frequency'))
                if r.get('usage_frequency') in usage_options
                else 0
            ),
            key=f'model_form_usage_frequency_{model_key}'
        )

        deployment = st.text_input(
            'Nền tảng, giải pháp triển khai',
            value=r.get('deployment_platform', ''),
            key=f'model_form_deployment_{model_key}'
        )

    with c2:
        approval = st.text_input(
            'Cấp phê duyệt mô hình',
            value=r.get('approval_level', ''),
            key=f'model_form_approval_{model_key}'
        )

        refs = st.text_area(
            'Văn bản dẫn chiếu',
            value=r.get('references_text', ''),
            key=f'model_form_references_{model_key}'
        )

        target = st.text_input(
            'Đối tượng áp dụng',
            value=r.get('target_population', ''),
            key=f'model_form_target_{model_key}'
        )

    # ========================================================
    # MÔ TẢ & SỬ DỤNG
    # ========================================================

    st.markdown('### Mô tả & sử dụng')

    meaning = st.text_area(
        'Ý nghĩa / mục đích và tóm tắt phương pháp luận',
        value=r.get('meaning', ''),
        key=f'model_form_meaning_{model_key}'
    )

    scope = st.text_area(
        'Phạm vi sử dụng',
        value=r.get('usage_scope', ''),
        key=f'model_form_usage_scope_{model_key}'
    )

    related = st.text_area(
        'Mức độ liên quan đến các hoạt động/nghiệp vụ khác',
        value=r.get('related_activities', ''),
        key=f'model_form_related_activities_{model_key}'
    )

    application = st.text_area(
        'Ứng dụng của mô hình',
        value=r.get('application_description', ''),
        key=f'model_form_application_{model_key}'
    )

    limitations = st.text_area(
        'Giới hạn ứng dụng',
        value=r.get('application_limitations', ''),
        key=f'model_form_limitations_{model_key}'
    )

    # ========================================================
    # DỮ LIỆU MÔ HÌNH
    # ========================================================

    st.markdown('### Dữ liệu mô hình')

    input_f = st.text_area(
        'Các yếu tố đầu vào',
        value=r.get('input_factors', ''),
        key=f'model_form_input_factors_{model_key}'
    )

    output_f = st.text_area(
        'Các yếu tố đầu ra',
        value=r.get('output_factors', ''),
        key=f'model_form_output_factors_{model_key}'
    )

    # ========================================================
    # ĐƠN VỊ XÂY DỰNG
    # ========================================================

    st.markdown('### Đơn vị xây dựng & thành viên trực tiếp')

    builder_rows = (
        get_builders(r.get('model_version_id'))
        if r.get('model_version_id')
        else []
    )

    builder_default = '\n'.join(
        [
            f"{b['member_name']} | "
            f"{b['member_position']} | "
            f"{b['unit_name'] or ''}"
            for b in builder_rows
        ]
    )

    builders_text = st.text_area(
        'Danh sách thành viên (Tên | Chức danh | Đơn vị)',
        value=r.get('builders_text') or builder_default,
        key=f'model_form_builders_{model_key}',
        height=150
    )

    return locals()


# ============================================================
# LƯU MÔ HÌNH
# ============================================================

def save_model(data, existing=False):
    require_admin()

    ts = now()
    model_id = data['model_id'].strip()
    version = data['version'].strip()

    if (
        not model_id
        or not data['model_name'].strip()
        or not version
    ):
        st.error(
            'Vui lòng nhập Mã mô hình, Tên mô hình và Phiên bản.'
        )
        return False

    con = connect()
    cur = con.cursor()

    try:

        # ====================================================
        # CẬP NHẬT MÔ HÌNH HIỆN TẠI
        # ====================================================

        if existing:

            # ------------------------------------------------
            # 1. Lấy current_version_id trực tiếp từ bảng models
            # ------------------------------------------------
            cur.execute(
                '''
                SELECT current_version_id
                FROM models
                WHERE model_id=?
                ''',
                (model_id,)
            )

            current_row = cur.fetchone()

            if not current_row:
                raise Exception(
                    f'Không tìm thấy mô hình có Mã mô hình = {model_id}'
                )

            # sqlite Row có thể truy cập bằng tên cột
            vid = current_row['current_version_id']

            if not vid:
                raise Exception(
                    f'Mô hình {model_id} chưa có phiên bản hiện tại.'
                )

            # ------------------------------------------------
            # 2. Cập nhật thông tin cấp MODEL
            # ------------------------------------------------
            cur.execute(
                '''
                UPDATE models
                SET
                    model_name=?,
                    model_type=?,
                    risk_level=?,
                    owner_unit_id=?,
                    validator_unit_id=?,
                    lifecycle_stage=?,
                    updated_at=?
                WHERE model_id=?
                ''',
                (
                    data['model_name'],
                    data['model_type'],
                    data['risk'],
                    data['unit_map'][data['owner']],
                    data['unit_map'][data['validator']],
                    data['lifecycle'],
                    ts,
                    model_id
                )
            )

            # ------------------------------------------------
            # 3. Cập nhật thông tin VERSION HIỆN TẠI
            # ------------------------------------------------
            cur.execute(
                '''
                UPDATE model_versions
                SET
                    implementation_date=?,
                    meaning=?,
                    usage_scope=?,
                    usage_frequency=?,
                    target_population=?,
                    deployment_platform=?,
                    input_factors=?,
                    output_factors=?,
                    application_description=?,
                    application_limitations=?,
                    related_activities=?,
                    approval_level=?,
                    references_text=?
                WHERE model_version_id=?
                ''',
                (
                    str(data['impl']),
                    data['meaning'],
                    data['scope'],
                    data['usage_freq'],
                    data['target'],
                    data['deployment'],
                    data['input_f'],
                    data['output_f'],
                    data['application'],
                    data['limitations'],
                    data['related'],
                    data['approval'],
                    data['refs'],
                    vid
                )
            )

        # ====================================================
        # TẠO MÔ HÌNH MỚI
        # ====================================================

        else:

            cur.execute(
                '''
                INSERT INTO models(
                    model_id,
                    model_name,
                    model_type,
                    risk_level,
                    owner_unit_id,
                    validator_unit_id,
                    lifecycle_stage,
                    created_at,
                    updated_at
                )
                VALUES(?,?,?,?,?,?,?,?,?)
                ''',
                (
                    model_id,
                    data['model_name'],
                    data['model_type'],
                    data['risk'],
                    data['unit_map'][data['owner']],
                    data['unit_map'][data['validator']],
                    data['lifecycle'],
                    ts,
                    ts
                )
            )

            cur.execute(
                '''
                INSERT INTO model_versions(
                    model_id,
                    version,
                    implementation_date,
                    meaning,
                    usage_scope,
                    usage_frequency,
                    target_population,
                    deployment_platform,
                    input_factors,
                    output_factors,
                    application_description,
                    application_limitations,
                    related_activities,
                    approval_level,
                    references_text,
                    created_at
                )
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ''',
                (
                    model_id,
                    version,
                    str(data['impl']),
                    data['meaning'],
                    data['scope'],
                    data['usage_freq'],
                    data['target'],
                    data['deployment'],
                    data['input_f'],
                    data['output_f'],
                    data['application'],
                    data['limitations'],
                    data['related'],
                    data['approval'],
                    data['refs'],
                    ts
                )
            )

            vid = cur.lastrowid

            cur.execute(
                '''
                UPDATE models
                SET current_version_id=?
                WHERE model_id=?
                ''',
                (vid, model_id)
            )

        # ====================================================
        # CẬP NHẬT BUILDERS
        # ====================================================

        cur.execute(
            'DELETE FROM model_builders WHERE model_version_id=?',
            (vid,)
        )

        for line in data['builders_text'].splitlines():

            parts = [
                x.strip()
                for x in line.split('|')
            ]

            if len(parts) >= 2:

                unit_id = (
                    data['unit_map'].get(parts[2])
                    if len(parts) >= 3
                    else None
                )

                cur.execute(
                    '''
                    INSERT INTO model_builders(
                        model_version_id,
                        unit_id,
                        member_name,
                        member_position
                    )
                    VALUES(?,?,?,?)
                    ''',
                    (
                        vid,
                        unit_id,
                        parts[0],
                        parts[1]
                    )
                )

        con.commit()

        return True

    except Exception as e:

        con.rollback()

        st.error(
            f'Không thể lưu: {e}'
        )

        return False

    finally:
        con.close()

# ============================================================
# TẠO PHIÊN BẢN MỚI
# ============================================================

def create_new_version(model_id, base):

    require_admin()

    st.markdown('### ➕ Tạo phiên bản mới')

    # --------------------------------------------------------
    # PREFIX KEY
    # --------------------------------------------------------
    # Đây là phần quan trọng nhất để tránh
    # StreamlitDuplicateElementId.
    # Mỗi widget của phiên bản mới có key riêng.
    # --------------------------------------------------------

    key_prefix = f'new_version_{model_id}'

    c1, c2 = st.columns(2)

    with c1:

        version = st.text_input(
            'Phiên bản mới *',
            value='',
            key=f'{key_prefix}_version'
        )

        impl = st.date_input(
            'Ngày xây dựng/đưa vào sử dụng',
            value=date.today(),
            key=f'{key_prefix}_implementation_date'
        )

        meaning = st.text_area(
            'Ý nghĩa',
            value=base.get('meaning') or '',
            key=f'{key_prefix}_meaning'
        )

        scope = st.text_area(
            'Phạm vi sử dụng',
            value=base.get('usage_scope') or '',
            key=f'{key_prefix}_usage_scope'
        )

        input_f = st.text_area(
            'Các yếu tố đầu vào',
            value=base.get('input_factors') or '',
            key=f'{key_prefix}_input_factors'
        )

        output_f = st.text_area(
            'Các yếu tố đầu ra',
            value=base.get('output_factors') or '',
            key=f'{key_prefix}_output_factors'
        )

    with c2:

        opts = [
            'Hàng ngày',
            'Hàng tháng',
            'Hàng quý',
            'Hàng năm'
        ]

        freq = st.selectbox(
            'Tần suất sử dụng',
            opts,
            index=(
                opts.index(base.get('usage_frequency'))
                if base.get('usage_frequency') in opts
                else 0
            ),
            key=f'{key_prefix}_usage_frequency'
        )

        target = st.text_input(
            'Đối tượng áp dụng',
            value=base.get('target_population') or '',
            key=f'{key_prefix}_target_population'
        )

        deployment = st.text_input(
            'Nền tảng, giải pháp triển khai',
            value=base.get('deployment_platform') or '',
            key=f'{key_prefix}_deployment_platform'
        )

        approval = st.text_input(
            'Cấp phê duyệt mô hình',
            value=base.get('approval_level') or '',
            key=f'{key_prefix}_approval_level'
        )

        refs = st.text_area(
            'Văn bản dẫn chiếu',
            value=base.get('references_text') or '',
            key=f'{key_prefix}_references'
        )

    # --------------------------------------------------------
    # ỨNG DỤNG
    # --------------------------------------------------------

    application = st.text_area(
        'Ứng dụng của mô hình',
        value=base.get('application_description') or '',
        key=f'{key_prefix}_application'
    )

    limitations = st.text_area(
        'Giới hạn ứng dụng',
        value=base.get('application_limitations') or '',
        key=f'{key_prefix}_limitations'
    )

    related = st.text_area(
        'Mức độ liên quan đến hoạt động/nghiệp vụ khác',
        value=base.get('related_activities') or '',
        key=f'{key_prefix}_related_activities'
    )

    # --------------------------------------------------------
    # TẠO VERSION
    # --------------------------------------------------------

    if st.button(
        '💾 Tạo phiên bản mới',
        key=f'{key_prefix}_create_button'
    ):

        if not version.strip():

            st.error(
                'Vui lòng nhập phiên bản mới.'
            )

            return

        try:

            sql = '''
                INSERT INTO model_versions(
                    model_id,
                    version,
                    implementation_date,
                    meaning,
                    usage_scope,
                    usage_frequency,
                    target_population,
                    deployment_platform,
                    input_factors,
                    output_factors,
                    application_description,
                    application_limitations,
                    related_activities,
                    approval_level,
                    references_text,
                    created_at
                )
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            '''

            vid = execute(
                sql,
                (
                    model_id,
                    version,
                    str(impl),
                    meaning,
                    scope,
                    freq,
                    target,
                    deployment,
                    input_f,
                    output_f,
                    application,
                    limitations,
                    related,
                    approval,
                    refs,
                    now()
                )
            )

            execute(
                '''
                UPDATE models
                SET
                    current_version_id=?,
                    updated_at=?
                WHERE model_id=?
                ''',
                (
                    vid,
                    now(),
                    model_id
                )
            )

            st.success(
                f'Đã tạo phiên bản {version} '
                f'và đặt làm phiên bản hiện tại.'
            )

            st.rerun()

        except Exception as e:

            st.error(
                f'Không thể tạo phiên bản: {e}'
            )


# ============================================================
# CHỈNH SỬA MÔ HÌNH / QUẢN LÝ PHIÊN BẢN
# ============================================================

def show_edit():

    st.subheader(
        '✏️ Chỉnh sửa mô hình / Quản lý phiên bản'
    )

    rows = get_models()

    if not rows:

        st.info(
            'Chưa có mô hình.'
        )

        return

    names = {
        r['model_id']:
        f"{r['model_id']} — {r['model_name']}"
        for r in rows
    }

    mid = st.selectbox(
        'Chọn mô hình',
        list(names),
        format_func=lambda x: names[x],
        key='edit_model_selector'
    )

    row = get_model(mid)

    tab1, tab2 = st.tabs(
        [
            'Thông tin phiên bản hiện tại',
            'Lịch sử phiên bản'
        ]
    )

    # ========================================================
    # TAB 1 - THÔNG TIN HIỆN TẠI
    # ========================================================

    with tab1:

        data = model_form(row)

        if st.button(
            '💾 Lưu thay đổi',
            key='save_edit'
        ):

            if save_model(
                data,
                existing=True
            ):

                st.success(
                    'Đã cập nhật mô hình.'
                )

                st.rerun()

    # ========================================================
    # TAB 2 - LỊCH SỬ PHIÊN BẢN
    # ========================================================

    with tab2:

        create_new_version(
            mid,
            row
        )

        vers = get_versions(mid)

        st.dataframe(
            [
                {
                    'Phiên bản': v['version'],
                    'Ngày đưa vào sử dụng':
                        v['implementation_date'],
                    'Ngày tạo bản ghi':
                        v['created_at']
                }
                for v in vers
            ],
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            'V2 đã tách model và model_version; '
            'các trường thuộc phiên bản được lưu theo từng version, '
            'không ghi đè lịch sử.'
        )


# ============================================================
# DANH MỤC MÔ HÌNH
# ============================================================

def show_inventory():

    st.subheader(
        '📋 Danh mục mô hình'
    )

    rows = get_models()

    if not rows:

        st.info(
            'Chưa có dữ liệu.'
        )

        return

    types = [
        'Tất cả'
    ] + MODEL_TYPES

    chosen = st.selectbox(
        'Lọc theo loại mô hình',
        types,
        key='inventory_model_type_filter'
    )

    if chosen != 'Tất cả':

        rows = [
            r
            for r in rows
            if r['model_type'] == chosen
        ]

    st.dataframe(
        [
            {
                'Mã mô hình': r['model_id'],
                'Tên mô hình': r['model_name'],
                'Phiên bản': r.get('version'),
                'Loại mô hình': r['model_type'],
                'Cấp độ': RISK_LEVELS[r['risk_level']],
                'Vòng đời': r['lifecycle_stage'],
                'Đơn vị sở hữu': r['owner_unit_name']
            }
            for r in rows
        ],
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        f'{len(rows)} mô hình'
    )

    if st.button(
        '➕ Thêm mô hình',
        key='inventory_add_model'
    ):

        st.session_state['page'] = 'Thêm mô hình'

        st.rerun()