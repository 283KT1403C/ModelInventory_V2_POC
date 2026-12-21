# Mapping 20 trường thông tin danh mục mô hình

| # | Trường BIDV | V2.1 | Nguồn / ghi chú |
|---|---|---|---|
| 1 | Tên mô hình | `models.model_name` | Định danh ổn định |
| 2 | Phiên bản | `model_versions.version` | Quản lý theo lịch sử phiên bản |
| 3 | Ngày xây dựng mô hình | `model_versions.implementation_date` | Một mốc duy nhất, tương ứng bước Sử dụng mô hình |
| 4 | Đơn vị xây dựng + thành viên | `model_builders.unit_id/member_name/member_position` | Gắn với từng `model_version_id` |
| 5 | Chủ sở hữu & đầu mối | `models.owner_unit_id` | Đơn vị sở hữu/đầu mối |
| 6 | Ý nghĩa | `model_versions.meaning` | Mục đích + tóm tắt phương pháp luận |
| 7 | Phạm vi sử dụng | `model_versions.usage_scope` | |
| 8 | Tần suất sử dụng | `model_versions.usage_frequency` | Hàng ngày/tháng/quý/năm |
| 9 | Đối tượng áp dụng | `model_versions.target_population` | |
| 10 | Nền tảng/giải pháp triển khai | `model_versions.deployment_platform` | |
| 11 | Yếu tố đầu vào | `model_versions.input_factors` | |
| 12 | Yếu tố đầu ra | `model_versions.output_factors` | |
| 13 | Ứng dụng + giới hạn | `application_description` + `application_limitations` | Tách hai ô để dễ khai báo |
| 14 | Liên quan nghiệp vụ khác | `model_versions.related_activities` | |
| 15 | Cấp phê duyệt | `model_versions.approval_level` | |
| 16 | Văn bản dẫn chiếu | `model_versions.references_text` | Giữ nguyên, không tách bảng |
| 17 | Kết quả kiểm định | `validation_history.validation_result` + liên kết `recommendations` | Kết quả Xanh/Vàng/Đỏ; chi tiết khuyến nghị drill-down |
| 18 | Ngày kiểm định + số hồ sơ | `validation_start_date` + `report_document_id` | Trong `validation_history` |
| 19 | Kết quả nâng cấp/hiệu chỉnh | `recommendations` | Theo dõi số lượng/trạng thái khuyến nghị |
| 20 | Ngày nâng cấp/hiệu chỉnh | `recommendations.completed_date` | Có thể có nhiều khuyến nghị hoàn thành ở các ngày khác nhau |

## Trường bổ sung phục vụ quản trị hệ thống
- `model_type`: 11 nhóm thống nhất cho Dashboard.
- `risk_level`: Cấp độ 1 Cao / 2 Trung bình / 3 Thấp.
- `validator_unit_id`: đơn vị kiểm định độc lập.
- `lifecycle_stage`: trạng thái vòng đời.
- `next_validation_estimated`: Ngày kiểm định tiếp theo_Dự kiến, tự động tính theo risk level.
- `validation_plan`: lịch kiểm định chính thức theo từng năm; là nguồn cho Dashboard và cảnh báo.
- `monitoring_reports`: biểu mẫu giám sát, tách khỏi validation.
