# Bàn giao Model Inventory V2

## Cài đặt, chạy, đăng nhập
Cài Python 3.12, chạy `run.bat`. Lần đầu nhập mật khẩu cho `admin` (>=8 ký tự, có chữ và số). Đổi mật khẩu: sidebar → Đổi mật khẩu.
Các lệnh dưới đây chạy tại `ModelInventory\v2`, dùng `..\..\.venv\Scripts\python`.
- Reset và mở khóa: `scripts\reset_admin.py --db data\model_inventory_prod.db --username <tên>`
- DB TEST/PROD mới (GHI ĐÈ hai file này trong data\, sao lưu trước): `scripts\make_db.py`
- Đặt Admin cho DB TEST: `scripts\setup_db.py --db data\model_inventory_test.db`
- Chạy TEST: đặt biến `MODEL_INVENTORY_DB_PATH` trỏ tới DB TEST rồi chạy `run.bat`
- Test: cài `pytest`, chạy `python -m pytest tests`
- Migration DB cũ: `scripts\migrate_phase1.py --db <bản sao>`, sau đó `setup_db.py --db <bản sao>`

## Backup / restore
Tắt ứng dụng, chép file `.db` (cùng `-wal`, `-shm` nếu có) sang nơi an toàn. Restore: chép ngược lại.

## Kiến trúc, DB
Streamlit (`app/model_inventory_v2.py`, `app/modules`) → `app/services.py` → `app/db.py` (SQLite).
Bảng chính: models → model_versions → validation_history → recommendations; validation_plan.actual_validation_id trỏ tới đúng một hồ sơ.
Phân quyền: Admin toàn quyền; User chỉ đọc, ghi log, đổi mật khẩu.

## Chức năng quản trị
- Tab Kiểm định mô hình: Kiểm định đột xuất.
- Tab Cài đặt hệ thống: Quản lý User (tạo, đổi quyền, reset, mở khóa, vô hiệu hóa), Nhật ký thao tác, Sao lưu.
- Restore: tắt ứng dụng, xóa file -wal/-shm cũ, chép bản sao lưu đè lên DB đang dùng.
- Audit: bảng tracklog ghi người, thời điểm, giá trị cũ/mới khi sửa và giá trị cũ khi xóa.
- Session: cookie + hash token, 8 giờ / idle 30 phút; cookie chưa HttpOnly/Secure.

## Giao diện
`app/responsive.py`: bố cục 2 cột dưới 1100px, 1 cột dưới 640px, bảng cuộn ngang. Chưa kiểm chứng bằng trình duyệt.

## Vận hành bổ sung
Restore: tắt ứng dụng, chạy `scripts\\restore.py --backup <file sao lưu> --db <DB đang dùng>`.
Test: cài `..\\requirements-dev.txt`.

## Giới hạn còn lại
- Một số module còn dài; chưa rà UX từng form. Lịch sử Git của repository chưa được kiểm tra.
- Chưa kiểm thử tự động thao tác thêm/sửa/xóa trên các form nghiệp vụ cũ.
- Restore và Git hygiene mới kiểm tra trên Linux, bản sao repository.
