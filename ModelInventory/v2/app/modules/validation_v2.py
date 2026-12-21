# VALIDATION V2 - Phan he Kiem dinh mo hinh (POC)
from datetime import date, datetime
import pandas as pd
import streamlit as st
from ..db import q, execute, now, get_units, VALIDATION_TYPES, VALIDATION_RESULTS, PLAN_STATUSES, calculate_next_validation
from .auth_v2 import require_admin

from datetime import date, datetime

import pandas as pd
import streamlit as st

from ..db import (
    q,
    execute,
    now,
    get_models,
    get_units,
    VALIDATION_TYPES,
    VALIDATION_RESULTS,
    PLAN_STATUSES,
    calculate_next_validation,
)

# st.warning("TEST: validation_v2.py ĐANG ĐƯỢC LOAD")

# ============================================================
# HELPERS
# ============================================================

def format_date(value):
    if not value:
        return ""

    try:
        return date.fromisoformat(
            str(value)[:10]
        ).strftime("%d/%m/%Y")
    except Exception:
        return str(value)


def normalize_date(value):
    """
    Chuyển date/datetime/string về chuỗi YYYY-MM-DD
    để lưu vào SQLite.
    """
    if value is None:
        return None

    if isinstance(value, datetime):
        return value.date().isoformat()

    if isinstance(value, date):
        return value.isoformat()

    return str(value)[:10]

ADMIN_ROLE = 'Admin'
USER_ROLE = 'User'


def fmt_date(v):
    if not v: return ''
    try: return date.fromisoformat(str(v)[:10]).strftime('%d/%m/%Y')
    except Exception: return str(v)


def norm_date(v):
    if v is None: return None
    if isinstance(v, datetime): return v.date().isoformat()
    if isinstance(v, date): return v.isoformat()
    return str(v)[:10]


def risk_label(v):
    return {1:'Cấp độ 1 – Cao',2:'Cấp độ 2 – Trung bình',3:'Cấp độ 3 – Thấp'}.get(int(v) if v is not None else 0,'')


def result_label(v):
    return {'Xanh':'🟢 Xanh – Đạt','Vàng':'🟡 Vàng – Cần theo dõi','Đỏ':'🔴 Đỏ – Không đạt'}.get(v,v or '')


def validation_rows():
    return q('''SELECT vh.*, mv.model_id, mv.version, mv.implementation_date,
        m.model_name, m.model_type, m.risk_level, m.lifecycle_stage,
        u.unit_name AS validator_unit_name,
        vp.plan_id, vp.plan_year, vp.planned_validation_date, vp.status AS plan_status
        FROM validation_history vh
        JOIN model_versions mv ON mv.model_version_id=vh.model_version_id
        JOIN models m ON m.model_id=mv.model_id
        LEFT JOIN units u ON u.unit_id=vh.validator_unit_id
        LEFT JOIN validation_plan vp ON vp.actual_validation_id=vh.validation_id
        ORDER BY vh.validation_start_date DESC, vh.validation_id DESC''')


def get_validation(validation_id):
    return q('''SELECT vh.*, mv.model_id, mv.version, mv.implementation_date,
        m.model_name, m.model_type, m.risk_level, m.lifecycle_stage,
        u.unit_name AS validator_unit_name,
        vp.plan_id, vp.plan_year, vp.planned_validation_date, vp.status AS plan_status
        FROM validation_history vh
        JOIN model_versions mv ON mv.model_version_id=vh.model_version_id
        JOIN models m ON m.model_id=mv.model_id
        LEFT JOIN units u ON u.unit_id=vh.validator_unit_id
        LEFT JOIN validation_plan vp ON vp.actual_validation_id=vh.validation_id
        WHERE vh.validation_id=? LIMIT 1''',(validation_id,),one=True)


def open_plans():
    return q('''SELECT vp.*, m.model_name, m.model_type, m.risk_level, m.lifecycle_stage,
        mv.model_version_id, mv.version, mv.implementation_date
        FROM validation_plan vp JOIN models m ON m.model_id=vp.model_id
        LEFT JOIN model_versions mv ON mv.model_version_id=m.current_version_id
        WHERE vp.actual_validation_id IS NULL AND vp.status!='Hủy/Điều chỉnh'
        ORDER BY vp.planned_validation_date, vp.model_id''')


def suggested_next(model_version_id, base_date=None):
    r=q('SELECT m.risk_level,mv.implementation_date FROM model_versions mv JOIN models m ON m.model_id=mv.model_id WHERE mv.model_version_id=?',(model_version_id,),one=True)
    if not r: return None
    if base_date: return calculate_next_validation(norm_date(base_date),r['risk_level'])
    h=q('''SELECT validation_end_date,validation_start_date FROM validation_history
           WHERE model_version_id=? ORDER BY validation_start_date DESC,validation_id DESC LIMIT 1''',(model_version_id,),one=True)
    base=(h.get('validation_end_date') or h.get('validation_start_date')) if h else r.get('implementation_date')
    return calculate_next_validation(base,r['risk_level']) if base else None


def save_validation(
    plan_id,
    validation_type,
    validator_unit_id,
    validation_start_date,
    validation_end_date,
    validation_result,
    report_document_id,
    validation_notes,
    next_validation_estimated,
    validation_id=None,
):
    """
    Tạo mới / cập nhật kỳ kiểm định.

    Đồng bộ tự động:
        Validation
            ↓
        validation_plan.actual_validation_id
            ↓
        validation_plan.status

    Quy tắc:
        - Có ngày kết thúc -> Đã hoàn thành
        - Chưa có ngày kết thúc -> Đang thực hiện
    """

    require_admin()

    # ========================================================
    # 1. KIỂM TRA INPUT
    # ========================================================

    if not plan_id:
        st.error(
            "Vui lòng chọn Kế hoạch kiểm định."
        )
        return False

    if validation_type not in VALIDATION_TYPES:
        st.error(
            "Loại kiểm định không hợp lệ."
        )
        return False

    if not validation_start_date:
        st.error(
            "Vui lòng nhập ngày bắt đầu kiểm định."
        )
        return False

    start_date = normalize_date(
        validation_start_date
    )

    end_date = normalize_date(
        validation_end_date
    )

    if end_date and end_date < start_date:
        st.error(
            "Ngày kết thúc không được trước "
            "ngày bắt đầu."
        )
        return False

    # ========================================================
    # 2. LẤY PLAN
    # ========================================================

    plan = q(
        """
        SELECT
            vp.plan_id,
            vp.model_id,
            vp.plan_year,
            vp.status,
            vp.actual_validation_id,

            m.model_name,
            m.current_version_id,
            m.risk_level

        FROM validation_plan vp

        JOIN models m
            ON m.model_id = vp.model_id

        WHERE vp.plan_id = ?

        LIMIT 1
        """,
        (plan_id,),
        one=True,
    )

    if not plan:
        st.error(
            "Không tìm thấy Kế hoạch kiểm định."
        )
        return False

    # ========================================================
    # 3. LẤY MODEL VERSION
    # ========================================================

    model_version_id = plan.get(
        "current_version_id"
    )

    if not model_version_id:
        st.error(
            f"Mô hình {plan['model_id']} "
            "chưa có phiên bản hiện tại."
        )
        return False

    # ========================================================
    # 4. KIỂM TRA PLAN ĐÃ CÓ VALIDATION CHƯA
    # ========================================================

    existing_validation_id = plan.get(
        "actual_validation_id"
    )

    # Nếu đang tạo mới nhưng Plan đã có Validation
    if (
        validation_id is None
        and existing_validation_id
    ):
        st.error(
            "Kế hoạch này đã được liên kết với "
            f"kỳ kiểm định #{existing_validation_id}. "
            "Không thể tạo thêm kỳ kiểm định."
        )
        return False

    # ========================================================
    # 5. CHUẨN HÓA DỮ LIỆU
    # ========================================================

    validator_unit_id = (
        int(validator_unit_id)
        if validator_unit_id
        else None
    )

    next_date = normalize_date(
        next_validation_estimated
    )

    # ========================================================
    # 6. XÁC ĐỊNH TRẠNG THÁI PLAN
    # ========================================================

    if end_date:
        plan_status = "Đã hoàn thành"
    else:
        plan_status = "Đang thực hiện"

    # ========================================================
    # 7. INSERT / UPDATE VALIDATION
    # ========================================================

    if validation_id is None:

        validation_id = execute(
            """
            INSERT INTO validation_history (
                model_version_id,
                validation_type,
                validator_unit_id,
                validation_start_date,
                validation_end_date,
                validation_result,
                report_document_id,
                validation_notes,
                next_validation_estimated,
                created_at
            )
            VALUES (
                ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?
            )
            """,
            (
                model_version_id,
                validation_type,
                validator_unit_id,
                start_date,
                end_date,
                validation_result,
                report_document_id,
                validation_notes,
                next_date,
                now(),
            ),
        )

        if not validation_id:
            st.error(
                "Không tạo được kỳ kiểm định."
            )
            return False

    else:

        # ----------------------------------------------------
        # Kiểm tra Validation tồn tại
        # ----------------------------------------------------

        existing_validation = q(
            """
            SELECT validation_id
            FROM validation_history
            WHERE validation_id = ?
            """,
            (validation_id,),
            one=True,
        )

        if not existing_validation:
            st.error(
                "Không tìm thấy kỳ kiểm định cần cập nhật."
            )
            return False

        execute(
            """
            UPDATE validation_history

            SET
                model_version_id = ?,
                validation_type = ?,
                validator_unit_id = ?,
                validation_start_date = ?,
                validation_end_date = ?,
                validation_result = ?,
                report_document_id = ?,
                validation_notes = ?,
                next_validation_estimated = ?

            WHERE validation_id = ?
            """,
            (
                model_version_id,
                validation_type,
                validator_unit_id,
                start_date,
                end_date,
                validation_result,
                report_document_id,
                validation_notes,
                next_date,
                validation_id,
            ),
        )

    # ========================================================
    # 8. ĐÂY LÀ PHẦN QUAN TRỌNG NHẤT
    #
    # Validation -> Validation Plan
    # ========================================================

    execute(
        """
        UPDATE validation_plan

        SET
            actual_validation_id = ?,
            status = ?,
            updated_at = ?

        WHERE plan_id = ?
        """,
        (
            validation_id,
            plan_status,
            now(),
            plan_id,
        ),
    )

    # ========================================================
    # 9. KIỂM TRA ĐỒNG BỘ THỰC SỰ
    # ========================================================

    st.write("DEBUG VALIDATION PLAN:", {
    "plan_id": plan_id,
    "validation_id": validation_id,
    "plan_status": plan_status,
    })

    synced_plan = q(
        """
        SELECT
            plan_id,
            model_id,
            status,
            actual_validation_id

        FROM validation_plan

        WHERE plan_id = ?

        LIMIT 1
        """,
        (plan_id,),
        one=True,
    )

    st.write("DEBUG SYNCED PLAN:", synced_plan)

    if not synced_plan:
        st.error(
            "Đã lưu kỳ kiểm định nhưng "
            "không tìm thấy Kế hoạch kiểm định."
        )
        return False

    if synced_plan.get(
        "actual_validation_id"
    ) != validation_id:

        st.error(
            "Kỳ kiểm định đã được lưu nhưng "
            "chưa đồng bộ được với Kế hoạch kiểm định."
        )
        return False

    if synced_plan.get(
        "status"
    ) != plan_status:

        st.error(
            "Kỳ kiểm định đã được lưu nhưng "
            "trạng thái Kế hoạch kiểm định "
            "chưa được cập nhật."
        )
        return False

    return True

def detail(validation_id):
    v=get_validation(validation_id)
    if not v: st.error('Không tìm thấy kỳ kiểm định.'); return
    st.divider(); st.markdown('### 📄 Chi tiết kết quả kiểm định')
    c=st.columns(4); c[0].metric('Mã mô hình',v['model_id']); c[1].metric('Phiên bản',v.get('version') or '')
    c[2].metric('Cấp độ',risk_label(v.get('risk_level'))); c[3].metric('Kết quả',result_label(v.get('validation_result')))
    data=[
      {'Trường':'Tên mô hình','Thông tin':v.get('model_name') or ''},
      {'Trường':'Loại kiểm định','Thông tin':v.get('validation_type') or ''},
      {'Trường':'Đơn vị kiểm định','Thông tin':v.get('validator_unit_name') or ''},
      {'Trường':'Ngày bắt đầu','Thông tin':fmt_date(v.get('validation_start_date'))},
      {'Trường':'Ngày kết thúc','Thông tin':fmt_date(v.get('validation_end_date'))},
      {'Trường':'Ngày kiểm định tiếp theo','Thông tin':fmt_date(v.get('next_validation_estimated'))},
      {'Trường':'Mã báo cáo','Thông tin':v.get('report_document_id') or ''},
      {'Trường':'Kế hoạch liên kết','Thông tin':v.get('plan_id') or 'Không có'},]
    st.dataframe(pd.DataFrame(data),use_container_width=True,hide_index=True)
    st.markdown('#### Nhận xét / kết luận')
    st.info(v.get('validation_notes') or 'Chưa có nhận xét.')


def catalog(read_only=False):
    st.markdown('### 📋 Danh mục kiểm định mô hình')
    rows=validation_rows()
    if not rows: st.info('Chưa có kỳ kiểm định nào.'); return
    a,b,c=st.columns(3)
    keyword=a.text_input('🔎 Tìm kiếm',key='val_search_user' if read_only else 'val_search_admin',placeholder='Mã Model / Tên Model...')
    result=b.selectbox('Kết quả',['Tất cả']+list(VALIDATION_RESULTS),key='val_result_user' if read_only else 'val_result_admin')
    vtype=c.selectbox('Loại kiểm định',['Tất cả']+list(VALIDATION_TYPES),key='val_type_user' if read_only else 'val_type_admin')
    k=keyword.strip().lower(); filtered=[]
    for r in rows:
        if k and k not in f"{r.get('model_id','')} {r.get('model_name','')}".lower(): continue
        if result!='Tất cả' and r.get('validation_result')!=result: continue
        if vtype!='Tất cả' and r.get('validation_type')!=vtype: continue
        filtered.append(r)
    c=st.columns(4); c[0].metric('Tổng',len(filtered)); c[1].metric('🟢 Xanh',sum(r.get('validation_result')=='Xanh' for r in filtered)); c[2].metric('🟡 Vàng',sum(r.get('validation_result')=='Vàng' for r in filtered)); c[3].metric('🔴 Đỏ',sum(r.get('validation_result')=='Đỏ' for r in filtered))
    table=[{'Mã mô hình':r['model_id'],'Tên mô hình':r['model_name'],'Phiên bản':r.get('version') or '',
      'Loại kiểm định':r['validation_type'],'Ngày bắt đầu':fmt_date(r.get('validation_start_date')),
      'Ngày kết thúc':fmt_date(r.get('validation_end_date')),'Kết quả':result_label(r.get('validation_result')),
      'Đơn vị kiểm định':r.get('validator_unit_name') or ''} for r in filtered]
    st.dataframe(pd.DataFrame(table),use_container_width=True,hide_index=True)
    if not filtered: st.warning('Không tìm thấy kỳ kiểm định phù hợp.'); return
    opts={f"{r['validation_id']} — {r['model_id']} — {r['model_name']}":r['validation_id'] for r in filtered}
    sel=st.selectbox('Kỳ kiểm định',['-- Chọn kỳ kiểm định --']+list(opts),key='val_select_user' if read_only else 'val_select_admin')
    if sel!='-- Chọn kỳ kiểm định --':
        st.session_state['validation_selected_id']=opts[sel]
        if read_only: detail(opts[sel])
        else: edit(opts[sel])


def edit(validation_id):
    require_admin(); v=get_validation(validation_id)
    if not v: st.error('Không tìm thấy kỳ kiểm định.'); return
    st.markdown('### ✏️ Cập nhật kỳ kiểm định'); st.caption(f"{v['model_id']} — {v['model_name']} — Version {v.get('version') or ''}")
    typ=st.selectbox('Loại kiểm định *',VALIDATION_TYPES,index=VALIDATION_TYPES.index(v['validation_type']) if v['validation_type'] in VALIDATION_TYPES else 0,key=f'val_edit_type_{validation_id}')
    units=get_units(); um={'-- Chưa xác định --':None}; rev={}
    for u in units: um[u['unit_name']]=u['unit_id']; rev[u['unit_id']]=u['unit_name']
    cur=rev.get(v.get('validator_unit_id'),'-- Chưa xác định --'); names=list(um); unit=st.selectbox('Đơn vị kiểm định',names,index=names.index(cur) if cur in names else 0,key=f'val_edit_unit_{validation_id}')
    c1,c2=st.columns(2)
    try: sd=date.fromisoformat(str(v.get('validation_start_date'))[:10])
    except: sd=date.today()
    start=c1.date_input('Ngày bắt đầu kiểm định *',sd,key=f'val_edit_start_{validation_id}')
    try: ed=date.fromisoformat(str(v.get('validation_end_date'))[:10]) if v.get('validation_end_date') else start
    except: ed=start
    end=c2.date_input('Ngày kết thúc kiểm định',ed,key=f'val_edit_end_{validation_id}')
    curres=v.get('validation_result') or 'Xanh'; res=st.selectbox('Kết quả đánh giá mô hình *',VALIDATION_RESULTS,index=VALIDATION_RESULTS.index(curres) if curres in VALIDATION_RESULTS else 0,format_func=result_label,key=f'val_edit_result_{validation_id}')
    report=st.text_input('Mã báo cáo / tài liệu kiểm định',value=v.get('report_document_id') or '',key=f'val_edit_report_{validation_id}')
    notes=st.text_area('Nhận xét / kết luận kiểm định',value=v.get('validation_notes') or '',height=150,key=f'val_edit_notes_{validation_id}')
    sug=suggested_next(v['model_version_id'],end)
    if sug: st.info(f'💡 Ngày kiểm định tiếp theo dự kiến: **{fmt_date(sug)}**')
    try: nd=date.fromisoformat(str(v.get('next_validation_estimated'))[:10])
    except: nd=date.fromisoformat(sug) if sug else date.today()
    nextd=st.date_input('Ngày kiểm định tiếp theo dự kiến',nd,key=f'val_edit_next_{validation_id}')
    if st.button('💾 Lưu kết quả kiểm định',type='primary',use_container_width=True,key=f'val_edit_save_{validation_id}'):
        if not v.get('plan_id'): st.error('Kỳ kiểm định chưa liên kết với Kế hoạch kiểm định.'); return
        if save_validation(v['plan_id'],typ,um[unit],start,end,res,report,notes,nextd,validation_id): st.success('Đã cập nhật kết quả kiểm định.'); st.rerun()


def create():
    require_admin(); st.markdown('### ➕ Tạo kỳ kiểm định'); st.caption('Kỳ kiểm định được tạo từ Kế hoạch kiểm định đã thiết lập.')
    plans=open_plans()
    if not plans: st.info('Không có Kế hoạch kiểm định nào đang chờ thực hiện.'); return
    opts={f"{p['plan_id']} — {p['model_id']} — {p['model_name']} — Năm {p['plan_year']}":p['plan_id'] for p in plans}
    sel=st.selectbox('Kế hoạch kiểm định *',['-- Chọn kế hoạch --']+list(opts),key='val_create_plan')
    if sel=='-- Chọn kế hoạch --': st.info('Chọn một kế hoạch để bắt đầu.'); return
    p=next(x for x in plans if x['plan_id']==opts[sel])
    c=st.columns(4); c[0].metric('Mô hình',p['model_id']); c[1].metric('Phiên bản',p.get('version') or ''); c[2].metric('Cấp độ',risk_label(p.get('risk_level'))); c[3].metric('Ngày kế hoạch',fmt_date(p.get('planned_validation_date')))
    typ=st.selectbox('Loại kiểm định *',VALIDATION_TYPES,key='val_create_type')
    units=get_units(); um={'-- Chưa xác định --':None};
    for u in units: um[u['unit_name']]=u['unit_id']
    unit=st.selectbox('Đơn vị kiểm định',list(um),key='val_create_unit')
    c1,c2=st.columns(2); start=c1.date_input('Ngày bắt đầu kiểm định *',date.today(),key='val_create_start'); end=c2.date_input('Ngày kết thúc kiểm định',date.today(),key='val_create_end')
    res=st.selectbox('Kết quả đánh giá mô hình',VALIDATION_RESULTS,format_func=result_label,key='val_create_result')
    report=st.text_input('Mã báo cáo / tài liệu kiểm định',key='val_create_report'); notes=st.text_area('Nhận xét / kết luận kiểm định',height=150,key='val_create_notes')
    sug=calculate_next_validation(end.isoformat(),p.get('risk_level'))
    if sug: st.info(f'💡 Ngày kiểm định tiếp theo dự kiến: **{fmt_date(sug)}**')
    nextd=st.date_input('Ngày kiểm định tiếp theo dự kiến',date.fromisoformat(sug) if sug else date.today(),key='val_create_next')
    if st.button(
    '💾 Lưu kỳ kiểm định',
    type='primary',
    use_container_width=True,
    key='val_create_save'
    ):
        result = save_validation(
            p['plan_id'],
            typ,
            um[unit],
            start,
            end,
            res,
            report,
            notes,
            nextd
        )

        st.write("DEBUG SAVE RESULT:", result)

        if result:
            st.success(
                'Đã tạo kỳ kiểm định thành công.'
            )


def show_admin_validation():
    require_admin(); st.subheader('🧪 Kiểm định mô hình'); st.caption('Quản lý các kỳ kiểm định thực tế phát sinh từ Kế hoạch kiểm định.')
    a,b=st.tabs(['📋 Danh mục kiểm định','➕ Tạo kỳ kiểm định'])
    with a: catalog(False)
    with b: create()


def show_user_validation():
    if st.session_state.get('role')!=USER_ROLE: st.error('Bạn không có quyền truy cập.'); st.stop()
    st.subheader('🧪 Kiểm định mô hình'); st.caption('Quyền User: chỉ xem kết quả kiểm định.'); catalog(True)


def show_validation():
    role=st.session_state.get('role')
    if role==ADMIN_ROLE: show_admin_validation()
    elif role==USER_ROLE: show_user_validation()
    else: st.error('Role không hợp lệ.'); st.stop()
