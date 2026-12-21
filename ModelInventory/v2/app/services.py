from datetime import date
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

def dashboard_model_type_progress(year):
    """
    Thống kê kế hoạch kiểm định theo 11 loại mô hình.

    Kết quả:
    - Phải kiểm định
    - Đã hoàn thành
    - Đang thực hiện
    - Chưa bắt đầu
    - Quá hạn
    - Tỷ lệ hoàn thành
    """

    rows = plan_rows(year)

    if not rows:
        return []

    result = {}

    for r in rows:

        model_type = r['model_type'] or 'Khác'

        if model_type not in result:
            result[model_type] = {
                'Loại mô hình': model_type,
                'Phải kiểm định': 0,
                'Đã hoàn thành': 0,
                'Đang thực hiện': 0,
                'Chưa bắt đầu': 0,
                'Quá hạn': 0
            }

        item = result[model_type]

        item['Phải kiểm định'] += 1

        status = r['status']

        if status == 'Đã hoàn thành':
            item['Đã hoàn thành'] += 1

        elif status == 'Đang thực hiện':
            item['Đang thực hiện'] += 1

        elif status == 'Chưa bắt đầu':
            item['Chưa bắt đầu'] += 1

        elif status == 'Quá hạn':
            item['Quá hạn'] += 1

        # Trường hợp ngày kế hoạch đã quá hạn
        # nhưng status chưa được cập nhật thành "Quá hạn"
        if (
            status not in ('Đã hoàn thành', 'Hủy/Điều chỉnh')
            and r['planned_validation_date']
            and r['planned_validation_date'] < date.today().isoformat()
        ):
            if status != 'Quá hạn':
                item['Quá hạn'] += 1

    output = []

    for item in result.values():

        total = item['Phải kiểm định']
        completed = item['Đã hoàn thành']

        item['Tỷ lệ hoàn thành'] = (
            round(completed / total * 100, 1)
            if total else 0
        )

        output.append(item)

    output.sort(key=lambda x: x['Loại mô hình'])

    return output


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

def upcoming_validation_schedule(year):
    """
    Lấy các mô hình theo KẾ HOẠCH KIỂM ĐỊNH của năm.

    Đây là dữ liệu Dashboard sử dụng để trả lời:
    "Trong các tháng còn lại của năm sẽ kiểm định những mô hình nào?"

    Không sử dụng next_validation_estimated.
    """

    rows = plan_rows(year)

    today = date.today()

    result = []

    for r in rows:

        if not r['planned_validation_date']:
            continue

        try:
            planned_date = date.fromisoformat(
                str(r['planned_validation_date'])[:10]
            )
        except Exception:
            continue

        # Nếu đang xem năm hiện tại:
        # chỉ lấy từ tháng hiện tại trở đi.
        if year == today.year:

            if planned_date.month < today.month:
                continue

            if planned_date < today and r['status'] == 'Đã hoàn thành':
                continue

        # Nếu xem năm tương lai:
        # lấy toàn bộ kế hoạch.
        elif year > today.year:
            pass

        # Nếu xem năm quá khứ:
        # không coi là "các tháng còn lại".
        else:
            continue

        # Không hiển thị các kế hoạch đã hoàn thành
        if r['status'] == 'Đã hoàn thành':
            continue

        result.append({
            'Tháng': planned_date.strftime('%m/%Y'),
            'Mô hình': r['model_name'],
            'Loại mô hình': r['model_type'],
            'Cấp độ': r['risk_level'],
            'Ngày kế hoạch': str(planned_date),
            'Trạng thái': r['status'],
            'Đơn vị phụ trách': r['responsible_unit'] or ''
        })

    return result


# ============================================================
# MÔ HÌNH CẦN CHÚ Ý
# ============================================================

def attention_models(year=None):
    """
    Xác định các mô hình cần chú ý trên Dashboard.

    Một mô hình được đưa vào danh sách nếu có ít nhất một:
    1. Kết quả kiểm định gần nhất = Vàng
    2. Kết quả kiểm định gần nhất = Đỏ
    3. Kế hoạch kiểm định quá hạn
    4. Có khuyến nghị quá hạn
    5. Có khuyến nghị mức độ Cao chưa hoàn thành
    """

    year = year or date.today().year

    rows = q(
        '''
        SELECT
            m.model_id,
            m.model_name,
            m.model_type,
            m.risk_level,
            m.lifecycle_stage,

            u.unit_name AS owner_unit_name,

            vh.validation_result,
            vh.validation_start_date,

            vp.planned_validation_date,
            vp.status AS plan_status,

            COALESCE(
                (
                    SELECT COUNT(*)
                    FROM recommendations r1
                    WHERE r1.model_id = m.model_id
                      AND r1.status != 'Đã hoàn thành'
                      AND r1.due_date IS NOT NULL
                      AND r1.due_date < date('now')
                ),
                0
            ) AS overdue_rec,

            COALESCE(
                (
                    SELECT COUNT(*)
                    FROM recommendations r2
                    WHERE r2.model_id = m.model_id
                      AND r2.status != 'Đã hoàn thành'
                      AND r2.recommendation_level = 'Cao'
                ),
                0
            ) AS high_open_rec

        FROM models m

        LEFT JOIN units u
            ON u.unit_id = m.owner_unit_id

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

        LEFT JOIN validation_plan vp
            ON vp.plan_id = (
                SELECT vp2.plan_id
                FROM validation_plan vp2
                WHERE vp2.model_id = m.model_id
                  AND vp2.plan_year = ?
                LIMIT 1
            )

        ORDER BY m.model_id
        ''',
        (year,)
    )

    output = []

    today = date.today().isoformat()

    for r in rows:

        reasons = []

        # ----------------------------------------------------
        # 1. Kết quả kiểm định
        # ----------------------------------------------------

        if r['validation_result'] == 'Đỏ':
            reasons.append('Kết quả kiểm định Đỏ')

        elif r['validation_result'] == 'Vàng':
            reasons.append('Kết quả kiểm định Vàng')

        # ----------------------------------------------------
        # 2. Kế hoạch kiểm định quá hạn
        # ----------------------------------------------------

        if (
            r['planned_validation_date']
            and r['planned_validation_date'] < today
            and r['plan_status']
            not in ('Đã hoàn thành', 'Hủy/Điều chỉnh')
        ):
            reasons.append('Kế hoạch kiểm định quá hạn')

        # ----------------------------------------------------
        # 3. Khuyến nghị quá hạn
        # ----------------------------------------------------

        overdue_rec = r['overdue_rec'] or 0

        if overdue_rec > 0:
            reasons.append(
                f'{overdue_rec} khuyến nghị quá hạn'
            )

        # ----------------------------------------------------
        # 4. Khuyến nghị mức độ Cao chưa hoàn thành
        # ----------------------------------------------------

        high_open_rec = r['high_open_rec'] or 0

        if high_open_rec > 0:
            reasons.append(
                f'{high_open_rec} khuyến nghị mức độ Cao chưa hoàn thành'
            )

        # ----------------------------------------------------
        # Chỉ đưa vào Dashboard nếu có lý do
        # ----------------------------------------------------

        if reasons:

            output.append({
                **r,
                'reasons': '; '.join(reasons)
            })

    return output


# ============================================================
# TIẾN ĐỘ KHUYẾN NGHỊ
# ============================================================

def dashboard_recommendation_progress():
    """
    Tổng hợp tình trạng khuyến nghị trên toàn bộ danh mục.
    """

    rows = q(
        '''
        SELECT
            status,
            COUNT(*) AS total
        FROM recommendations
        GROUP BY status
        '''
    )

    result = {
        'Chưa bắt đầu': 0,
        'Đang thực hiện': 0,
        'Đã hoàn thành': 0
    }

    for r in rows:

        if r['status'] in result:
            result[r['status']] = r['total']

    total = sum(result.values())

    overdue = q(
        '''
        SELECT COUNT(*) AS total
        FROM recommendations
        WHERE status != 'Đã hoàn thành'
          AND due_date IS NOT NULL
          AND due_date < date('now')
        ''',
        one=True
    )

    return {
        'total': total,
        'status': result,
        'overdue': overdue['total'] if overdue else 0
    }


# ============================================================
# LỊCH SỬ DỰ KIẾN KIỂM ĐỊNH
# ============================================================

def upcoming_months(year, start_month=None):
    """
    Trả về danh sách tháng còn lại của năm.
    """

    today = date.today()

    if start_month is None:
        start_month = (
            today.month
            if today.year == year
            else 1
        )

    if year < today.year:
        return []

    return list(range(start_month, 13))


# ============================================================
# NGÀY KIỂM ĐỊNH TIẾP THEO - DỰ KIẾN
# ============================================================

def next_validation_estimated(model_id):
    """
    Tính ngày kiểm định tiếp theo dự kiến dựa trên:
    - ngày triển khai / ngày kiểm định gần nhất
    - cấp độ rủi ro mô hình

    Đây KHÔNG phải ngày kế hoạch chính thức.

    Ngày kế hoạch chính thức được lấy từ validation_plan.
    """

    rows = q(
        '''
        SELECT
            m.risk_level,
            mv.implementation_date,

            (
                SELECT vh.validation_start_date
                FROM validation_history vh
                WHERE vh.model_version_id = mv.model_version_id
                ORDER BY
                    vh.validation_start_date DESC,
                    vh.validation_id DESC
                LIMIT 1
            ) AS latest_validation_date

        FROM models m

        LEFT JOIN model_versions mv
            ON mv.model_version_id = m.current_version_id

        WHERE m.model_id = ?
        ''',
        (model_id,)
    )

    if not rows:
        return None

    r = rows[0]

    base_date = (
        r['latest_validation_date']
        or r['implementation_date']
    )

    if not base_date:
        return None

    return calculate_next_validation(
        base_date,
        r['risk_level']
    )