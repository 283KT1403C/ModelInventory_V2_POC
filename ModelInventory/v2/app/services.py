from datetime import date, timedelta
from .db import q, execute, now, calculate_next_validation


# ============================================================
# TRACKING / LOG
# ============================================================

def log(username, action, model_id=None, details=''):
    execute(
        '''
        INSERT INTO tracklog(username, action, model_id, timestamp, details)
        VALUES(?,?,?,?,?)
        ''',
        (username, action, model_id, now(), details)
    )


# ============================================================
# KẾ HOẠCH KIỂM ĐỊNH
# ============================================================

def plan_rows(year):
    """
    Lấy toàn bộ kế hoạch kiểm định của một năm.
    Dashboard và Menu "Kế hoạch kiểm định" cùng sử dụng dữ liệu này.
    """

    return q(
        '''
        SELECT
            vp.*,
            m.model_name,
            m.model_type,
            m.risk_level,
            m.lifecycle_stage,
            m.owner_unit_id,
            u.unit_name AS responsible_unit,
            mv.version,
            mv.implementation_date
        FROM validation_plan vp

        JOIN models m
            ON m.model_id = vp.model_id

        LEFT JOIN units u
            ON u.unit_id = vp.responsible_unit_id

        LEFT JOIN model_versions mv
            ON mv.model_version_id = m.current_version_id

        WHERE vp.plan_year = ?

        ORDER BY
            vp.planned_validation_date,
            m.model_id
        ''',
        (year,)
    )


# ============================================================
# TỔNG QUAN DASHBOARD
# ============================================================

def dashboard_metrics(year):
    """
    Các chỉ tiêu tổng quan phục vụ 4 KPI đầu Dashboard:
    - Tổng số mô hình
    - Phải kiểm định trong năm
    - Đã hoàn thành
    - Đang thực hiện
    - Quá hạn
    - Tỷ lệ hoàn thành
    """

    plans = plan_rows(year)

    total = len(plans)

    completed = sum(
        1 for r in plans
        if r['status'] == 'Đã hoàn thành'
    )

    in_progress = sum(
        1 for r in plans
        if r['status'] == 'Đang thực hiện'
    )

    overdue = sum(
        1
        for r in plans
        if (
            r['status'] not in ('Đã hoàn thành', 'Hủy/Điều chỉnh')
            and r['planned_validation_date']
            and r['planned_validation_date'] < date.today().isoformat()
        )
    )

    rate = round(completed / total * 100, 1) if total else 0.0

    return {
        'total': total,
        'completed': completed,
        'in_progress': in_progress,
        'overdue': overdue,
        'rate': rate
    }


# ============================================================
# TIẾN ĐỘ KIỂM ĐỊNH THEO LOẠI MÔ HÌNH
# ============================================================



# ============================================================
# ĐÁNH GIÁ MÔ HÌNH SAU KIỂM ĐỊNH
# ============================================================

def dashboard_validation_results():
    """
    Lấy kết quả kiểm định gần nhất của từng mô hình.

    Quan trọng:
    Không đếm toàn bộ lịch sử kiểm định.

    Mỗi mô hình chỉ được tính 1 lần,
    dựa trên kỳ kiểm định gần nhất.
    """

    rows = q(
        '''
        SELECT
            m.model_id,
            m.model_name,
            m.model_type,
            m.risk_level,
            vh.validation_id,
            vh.validation_result,
            vh.validation_start_date

        FROM models m

        LEFT JOIN validation_history vh
            ON vh.validation_id = (
                SELECT vh2.validation_id
                FROM validation_history vh2
                JOIN model_versions mv2
                    ON mv2.model_version_id = vh2.model_version_id
                WHERE mv2.model_id = m.model_id
                ORDER BY
                    vh2.validation_start_date DESC,
                    vh2.validation_id DESC
                LIMIT 1
            )

        ORDER BY m.model_id
        '''
    )

    counts = {
        'Xanh': 0,
        'Vàng': 0,
        'Đỏ': 0
    }

    details = []

    for r in rows:

        result = r['validation_result']

        if result in counts:
            counts[result] += 1

        details.append(r)

    return {
        'counts': counts,
        'details': details
    }


# ============================================================
# LỊCH KIỂM ĐỊNH CÁC THÁNG CÒN LẠI
# ============================================================



# ============================================================
# MÔ HÌNH CẦN CHÚ Ý
# ============================================================

def latest_valid_validation(model_id):
    """Kết quả hợp lệ gần nhất theo model_id (mọi phiên bản); ưu tiên ngày kết thúc."""
    return q("""SELECT vh.validation_result r, COALESCE(NULLIF(vh.validation_end_date,''),vh.validation_start_date) d
        FROM validation_history vh JOIN model_versions mv ON mv.model_version_id=vh.model_version_id
        WHERE mv.model_id=? AND vh.validation_result IN ('Xanh','Vàng','Đỏ')
          AND COALESCE(NULLIF(vh.validation_end_date,''),vh.validation_start_date)<=date('now','localtime')
        ORDER BY d DESC, vh.validation_id DESC LIMIT 1""",(model_id,),one=True)


def attention_models(year=None):
    """Cảnh báo theo trạng thái hiện tại; mỗi mô hình một dòng, giữ đủ lý do."""
    today=date.today(); t=today.isoformat(); soon=(today+timedelta(days=30)).isoformat()
    out=[]
    for m in q("""SELECT m.*,u.unit_name owner_unit_name FROM models m
                  LEFT JOIN units u ON u.unit_id=m.owner_unit_id ORDER BY m.model_id"""):
        mid=m['model_id']; high=[]; watch=[]
        v=latest_valid_validation(mid)
        if v and v['r']=='Đỏ': high.append('Kết quả kiểm định Đỏ')
        if v and v['r']=='Vàng': watch.append('Kết quả kiểm định Vàng')
        if not str(m['lifecycle_stage']).startswith('Ngừng'):
            dates=[p['planned_validation_date'] for p in q("""SELECT planned_validation_date FROM validation_plan
                WHERE model_id=? AND actual_validation_id IS NULL
                AND status NOT IN ('Đã hoàn thành','Hủy/Điều chỉnh')""",(mid,)) if p['planned_validation_date']]
            if any(d<t for d in dates): high.append('Kiểm định quá hạn')
            if any(t<=d<=soon for d in dates): watch.append('Kiểm định đến hạn trong 30 ngày')
        recs=q("""SELECT due_date FROM recommendations WHERE model_id=?
                  AND recommendation_level='Cao' AND status!='Đã hoàn thành'""",(mid,))
        late=sum(1 for r in recs if r['due_date'] and r['due_date']<t)
        if late: high.append(f'{late} khuyến nghị ưu tiên cao quá hạn')
        if len(recs)>late: watch.append(f'{len(recs)-late} khuyến nghị ưu tiên cao chưa hoàn thành')
        if (m['lifecycle_stage'] == 'Sử dụng mô hình' and not v and not q(
                "SELECT 1 FROM validation_plan WHERE model_id=? AND actual_validation_id IS NULL AND status!='Hủy/Điều chỉnh'",(mid,))):
            watch.append('Thiếu dữ liệu: chưa có kết quả kiểm định hợp lệ và chưa có kế hoạch')
        if high or watch:
            out.append({**m,'validation_result':v['r'] if v else None,'overdue_rec':late,
                        'severity':'Cao' if high else 'Theo dõi','reasons':'; '.join(high+watch)})
    return sorted(out,key=lambda x:x['severity']!='Cao')


# ============================================================
# TIẾN ĐỘ KHUYẾN NGHỊ
# ============================================================



# ============================================================
# LỊCH SỬ DỰ KIẾN KIỂM ĐỊNH
# ============================================================



# ============================================================
# NGÀY KIỂM ĐỊNH TIẾP THEO - DỰ KIẾN
# ============================================================

def next_validation_estimated(model_id):
    """Chu kỳ theo model_id, không reset khi có phiên bản mới."""
    m=q("""SELECT m.risk_level,mv.implementation_date FROM models m
        LEFT JOIN model_versions mv ON mv.model_version_id=m.current_version_id
        WHERE m.model_id=?""",(model_id,),one=True)
    if not m: return None
    v=latest_valid_validation(model_id)
    return calculate_next_validation(v['d'] if v else m['implementation_date'],m['risk_level'])
