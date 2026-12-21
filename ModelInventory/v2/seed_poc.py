from app.db import *
from datetime import date, timedelta
import random

random.seed(42)
# Rebuild the POC DB from scratch so the dataset stays deterministic.
if DB_PATH.exists(): DB_PATH.unlink()
init_db(); con=connect(); cur=con.cursor()

units = [
    "Ban Hỗ trợ ALCO",
    "Ban Kế hoạch",
    "Ban Tài chính Kế toán",
    "Ban Quản lý đầu tư",
    "Ban Kiểm tra và Giám sát Tuân thủ",
    "Ban Kiểm toán Nội bộ",
    "Ban Chính sách & Giám sát hệ thống",
    "Ban Quản lý khách hàng doanh nghiệp",
    "Ban Khách hàng doanh nghiệp lớn",
    "Ban Khách hàng doanh nghiệp nước ngoài",
    "Ban Định chế Tài chính",
    "Ban Kinh doanh vốn và Tiền tệ",
    "Ban Khách hàng Bán lẻ",
    "Ban Sản phẩm Bán lẻ",
    "Trung tâm KHCNCC",
    "Trung tâm CSKH",
    "Trung tâm Thẻ và vận hành",
    "Ban QLRRHĐTT",
    "Trung tâm xử lý nợ I",
    "Trung tâm xử lý nợ II",
    "Trung tâm thẩm định và phê duyệt I",
    "Trung tâm thẩm định và phê duyệt II",
    "Ban QLRR tích hợp",
    "Ban QLRR tín dụng",
    "Trung tâm Định giá tài sản",
    "Trung tâm Dịch vụ khách hàng",
    "Trung tâm tác nghiệp và tài trợ thương mại",
    "Trung tâm Quản lý và dịch vụ kho quỹ",
    "Trung tâm thanh toán",
    "Trung tâm CNTT",
    "Văn phòng",
    "TT Phát triển Phần mềm",
    "Ban QL&PT Core Banking",
    "Ban Công nghệ",
    "Trung tâm Dữ liệu và Phân tích",
    "Trung tâm AI và ĐMST",
    "Ban Thư ký và QHCĐ",
    "Ban Nghiên cứu và Quản trị chiến lược",
    "Trung tâm mua sắm tập trung",
    "Ban Truyền thông và thương hiệu",
    "Ban Quản lý tài sản nội ngành",
    "Ban Quản lý dự án XDCB",
    "Ban Pháp chế",
    "Ban TCNS",
    "Khác",
]

assert len(units) == 45

for u in units: cur.execute('INSERT OR IGNORE INTO units(unit_name) VALUES(?)',(u,))
uid={r[1]:r[0] for r in cur.execute('SELECT * FROM units')}
cur.execute("INSERT OR IGNORE INTO users(username,password,role,full_name,unit_id) VALUES('admin','admin123','Admin','Quản trị hệ thống',?)",(uid[units[0]],))
cur.execute("INSERT OR IGNORE INTO users(username,password,role,full_name,unit_id) VALUES('user','user123','User','Người dùng POC',?)",(uid[units[1]],))

names=[
('PD KHDN IRB','Rủi ro tín dụng – IRB'),('LGD KHDN IRB','Rủi ro tín dụng – IRB'),('EAD KHDN IRB','Rủi ro tín dụng – IRB'),('PD KHCN IRB','Rủi ro tín dụng – IRB'),('Xếp hạng tín dụng nội bộ','Rủi ro tín dụng – IRB'),
('PD KHCN IFRS9','Rủi ro tín dụng – IFRS 9/Trích lập DPRR'),('LGD KHCN IFRS9','Rủi ro tín dụng – IFRS 9/Trích lập DPRR'),('ECL IFRS9 KHDN','Rủi ro tín dụng – IFRS 9/Trích lập DPRR'),('SICR IFRS9','Rủi ro tín dụng – IFRS 9/Trích lập DPRR'),('Overlay IFRS9','Rủi ro tín dụng – IFRS 9/Trích lập DPRR'),
('VaR FX','Rủi ro thị trường'),('VaR IR','Rủi ro thị trường'),('ES FRTB','Rủi ro thị trường'),('Market Risk Stress','Rủi ro thị trường'),('IRC Trading Book','Rủi ro thị trường'),
('IRRBB EVE','Rủi ro lãi suất sổ NH & Thanh khoản (ALM)'),('IRRBB NII','Rủi ro lãi suất sổ NH & Thanh khoản (ALM)'),('LCR','Rủi ro lãi suất sổ NH & Thanh khoản (ALM)'),('NSFR','Rủi ro lãi suất sổ NH & Thanh khoản (ALM)'),('Liquidity Stress','Rủi ro lãi suất sổ NH & Thanh khoản (ALM)'),
('Operational Risk Loss','Rủi ro hoạt động'),('RCSA','Rủi ro hoạt động'),('KRI Operational Risk','Rủi ro hoạt động'),('OpRisk Scenario','Rủi ro hoạt động'),
('ICAAP Capital','Vốn & Stress testing'),('Stress Test Credit','Vốn & Stress testing'),('Stress Test Market','Vốn & Stress testing'),('Capital Forecast','Vốn & Stress testing'),
('AML Transaction Monitoring','AML/Gian lận/Tội phạm tài chính'),('Fraud Detection','AML/Gian lận/Tội phạm tài chính'),('Sanctions Screening','AML/Gian lận/Tội phạm tài chính'),('Financial Crime Risk','AML/Gian lận/Tội phạm tài chính'),
('Customer Churn','Kinh doanh & Khách hàng'),('Pricing Model','Kinh doanh & Khách hàng'),('Next Best Offer','Kinh doanh & Khách hàng'),('Credit Limit Optimization','Kinh doanh & Khách hàng'),
('Budget Forecast','Tài chính - Kế hoạch'),('FTP','Tài chính - Kế hoạch'),('Profitability','Tài chính - Kế hoạch'),
('Climate Credit Risk','ESG/Khí hậu & Danh tiếng'),('Climate Stress Test','ESG/Khí hậu & Danh tiếng'),('Reputation Risk','ESG/Khí hậu & Danh tiếng'),
('Model Usage Forecast','Khác'),('Data Quality Score','Khác'),('Early Warning Composite','Khác'),('Portfolio Concentration','Khác'),('Recovery Forecast','Khác'),('Collection Optimization','Khác'),('Model Data Lineage','Khác')]
assert len(names)==49

for i,(name,mtype) in enumerate(names,1):
    mid=f'BIDV-M-{i:03d}'
    risk=[1,2,3][(i*7)%3]
    owner=uid[units[i%len(units)]]; validator=uid[units[0]]
    lifecycle='Sử dụng mô hình' if i<=43 else ['Kiểm định mô hình lần đầu','Phê duyệt mô hình','Triển khai hệ thống','Giám sát mô hình','Xây dựng mô hình','Ngừng/Dừng sử dụng mô hình'][i-44]
    cur.execute('INSERT INTO models(model_id,model_name,model_type,risk_level,owner_unit_id,validator_unit_id,lifecycle_stage,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)',(mid,name,mtype,risk,owner,validator,lifecycle,now(),now()))
    impl=date(2024,1,15)+timedelta(days=i*7)
    cur.execute('''INSERT INTO model_versions(model_id,version,implementation_date,meaning,usage_scope,usage_frequency,target_population,deployment_platform,input_factors,output_factors,application_description,application_limitations,related_activities,approval_level,references_text,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
        (mid,'1',impl.isoformat(),f'Mục đích và phương pháp luận của {name}.','Phạm vi sử dụng nội bộ BIDV',['Hàng ngày','Hàng tháng','Hàng quý','Hàng năm'][i%4],'Đối tượng nghiệp vụ tương ứng',['Python/SAS/SQL','SAS','Python','Excel'][i%4],'Các biến và nguồn dữ liệu nghiệp vụ','Chỉ tiêu/điểm số dự báo',f'Ứng dụng của {name}.','Không sử dụng ngoài phạm vi đã phê duyệt.','Các nghiệp vụ sử dụng kết quả mô hình.',['HĐQT','Tổng Giám đốc','Phó Tổng Giám đốc','Ủy ban'][i%4],f'QĐ-{2024+i%3:04d}-{i:03d}',now()))
    vid=cur.lastrowid; cur.execute('UPDATE models SET current_version_id=? WHERE model_id=?',(vid,mid))
    cur.execute('INSERT INTO model_builders(model_version_id,unit_id,member_name,member_position) VALUES(?,?,?,?)',(vid,owner,'Nguyễn Văn Mẫu','Chuyên gia xây dựng mô hình'))

    # Latest validation history: 29 Xanh, 15 Vàng, 5 Đỏ.
    result='Xanh' if i<=29 else ('Vàng' if i<=44 else 'Đỏ')
    vdate=date(2025,1,10)+timedelta(days=(i*11)%330)
    nextd=calculate_next_validation(vdate,risk)
    cur.execute('''INSERT INTO validation_history(model_version_id,validation_type,validator_unit_id,validation_start_date,validation_end_date,validation_result,report_document_id,validation_notes,next_validation_estimated,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)''',
        (vid,'Kiểm định định kỳ',validator,vdate.isoformat(),(vdate+timedelta(days=20)).isoformat(),result,f'BC-KD-{i:03d}/2025','Kết quả đánh giá tổng thể mô hình.',nextd,now()))
    validation_id=cur.lastrowid

    # 1-2 recommendations per model, 12 overdue on purpose for dashboard POC.
    rec_count=1 if i%3 else 2
    for j in range(rec_count):
        if i<=12 and j==0:
            due=date(2026,3,1)+timedelta(days=i)
            status='Đang thực hiện' if i%2 else 'Chưa bắt đầu'
            completed=None
        else:
            due=date(2026,9,1)+timedelta(days=(i*3+j*7)%100)
            status=['Đã hoàn thành','Đang thực hiện','Chưa bắt đầu'][(i+j)%3]
            completed=(due-timedelta(days=10)).isoformat() if status=='Đã hoàn thành' else None
        cur.execute('''INSERT INTO recommendations(validation_id,model_id,title,detail,recommendation_level,status,due_date,completed_date,owner_unit_id) VALUES(?,?,?,?,?,?,?,?,?)''',
            (validation_id,mid,f'Khuyến nghị {j+1} cho {name}','Mô tả chi tiết khuyến nghị.',['Cao','Trung bình','Thấp'][(i+j)%3],status,due.isoformat(),completed,owner))

# 2025 plan: 30 models, mostly completed.
for i in range(1,31):
    mid=f'BIDV-M-{i:03d}'; pd=date(2025,1+(i%12),min(25,5+(i*2)%20)); status='Đã hoàn thành' if i<=26 else ('Đang thực hiện' if i<=28 else 'Quá hạn')
    vh=cur.execute('SELECT validation_id FROM validation_history vh JOIN model_versions mv ON mv.model_version_id=vh.model_version_id WHERE mv.model_id=? ORDER BY vh.validation_id DESC LIMIT 1',(mid,)).fetchone()
    cur.execute('INSERT INTO validation_plan(model_id,plan_year,planned_validation_date,status,actual_validation_id,responsible_unit_id,notes,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)',(mid,2025,pd.isoformat(),status,vh[0] if status=='Đã hoàn thành' else None,uid[units[0]],'Kế hoạch POC 2025',now(),now()))

# 2026 plan: 32 models, with 21 completed, 6 in progress, 3 not started, 2 overdue.
plan_models=list(range(1,33))
for pos,i in enumerate(plan_models,1):
    mid=f'BIDV-M-{i:03d}'
    if pos<=21:
        month=min(8,1+(pos-1)//3); day=min(10+(pos%3)*3,28); status='Đã hoàn thành'
    elif pos<=27:
        month=8+(pos-22)//3; day=min(25,15+(pos%3)*3); status='Đang thực hiện'
    elif pos<=30:
        month=9+(pos-28); day=10+(pos%3)*4; status='Chưa bắt đầu'
    else:
        month=6; day=min(28,5+pos); status='Quá hạn'
    pd=date(2026,month,day)
    vh=cur.execute('SELECT validation_id FROM validation_history vh JOIN model_versions mv ON mv.model_version_id=vh.model_version_id WHERE mv.model_id=? ORDER BY vh.validation_id DESC LIMIT 1',(mid,)).fetchone()
    actual=vh[0] if status=='Đã hoàn thành' else None
    cur.execute('INSERT INTO validation_plan(model_id,plan_year,planned_validation_date,status,actual_validation_id,responsible_unit_id,notes,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)',(mid,2026,pd.isoformat(),status,actual,uid[units[0]],'Kế hoạch POC 2026',now(),now()))

con.commit(); con.close()
print(f'Seeded {len(names)} models into {DB_PATH}')
