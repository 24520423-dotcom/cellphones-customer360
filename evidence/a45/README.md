# Minh chứng A4.5

Tất cả dữ liệu là **giả lập phục vụ đồ án**. Ảnh chụp ngày 02/12/2026 trên site `crm.localhost:8001`.

| File | Nội dung |
|---|---|
| `01-customer-value-cost-mai-medium.jpg` | Tab Customer Value & Cost của Nguyễn Thị Mai: ABC 255.000, CLV 3.300.000, Medium Value |
| `02-desk-cost-activity-list.jpg` | Danh sách `C360 Cost Activity` trong Frappe Desk (10 hoạt động, 2 kỳ đơn giá) |
| `03-customer-value-cost-han-negative.jpg` | Bùi Gia Hân: CLV âm −1.410.000, Negative Value, hoạt động hỗ trợ gộp hai kỳ đơn giá |
| `04-customer-value-cost-linh-insufficient.jpg` | Ngô Khánh Linh: chưa có đơn hợp lệ, hiển thị Insufficient Data (không gán 0) |
| `05-test-output.txt` | Kết quả chạy 19 test tự động (TC01–TC15 và 5 trường hợp review) |
| `06-retest-after-fixes.txt` | Kết quả sau sửa: 76/76 toàn app; 19 test cơ sở chạy riêng đạt; syntax và metadata |
| `07-demo-clv-after-fixes.json` | Kết quả API và đối chiếu SQL/Decimal độc lập cho đủ 20 khách, kiểm tra giới hạn Cost Pool |
| `08-clean-deployment.txt` | New từ volume trống, build/HTTP/seed, 76 test trên site mới, Verify và Update không áp lại patch |

Các tài liệu liên quan: `docs/testing/a45-test-and-demo.md` (dữ liệu, đối chiếu tính tay, kịch bản demo), `docs/testing/a45-final-review.md` (ma trận truy vết yêu cầu và review).
