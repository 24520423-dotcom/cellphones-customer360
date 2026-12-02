# Kiểm tra Dashboard và Customer Analytics

Bản tích hợp ngày 03/12/2026 xuất phát từ `ddc17ad` trên `integration/customer-cost-clv-20261202`. Workspace chạy site vẫn ở `feature/cv11-woocommerce-integration` với các thay đổi local. Bản CRM native đang chạy lấy `998be5d` làm HEAD và có patch Inbox, Loyalty và A45 trên working tree. Nhóm dùng phiên bản tích hợp để phát triển và giữ phạm vi cập nhật site ở các file báo cáo.

## Kiểm kê trước thay đổi

| Màn hình | KPI, biểu đồ và bộ lọc trước thay đổi |
| --- | --- |
| Dashboard native | Tổng lead, deal đang xử lý và đã thắng, giá trị deal bình quân và giá trị deal thắng bình quân, thời gian đóng lead/deal bình quân. Biểu đồ xu hướng bán hàng, doanh thu dự báo, phễu, giai đoạn deal, lý do thua, nguồn lead/deal, lãnh thổ và nhân viên bán hàng. Kỳ 7/30/60/90 ngày hoặc tùy chỉnh, lọc nhân viên ở vai trò quản lý. Layout đã lưu được giữ ở **Saved charts**. |
| Customer Analytics | Customers gồm tổng/mới/quay lại và có đơn, biểu đồ mix kênh, phân khúc, nguồn và loại hồ sơ mới. Identity có nguồn đã nhận, Created, Linked, Needs Review, Invalid, tồn đọng và trùng lặp. Orders có tổng/hoàn tất/hủy, giá trị đơn hợp lệ, tiền thu, AOV, khách nhiều đơn, biểu đồ trạng thái và ngày. After-sales có tổng, backlog, hoàn tất, tỷ lệ, thời gian xử lý, biểu đồ trạng thái, loại và ngày. Kỳ 7/30/90 ngày, tất cả hoặc tùy chỉnh. |
| Customer 360 | Tìm kiếm và lọc phân khúc; hồ sơ gồm Overview, Orders, Leads & Deals, After-sales, Inbox, Customer Value & Cost, Timeline và Loyalty theo quyền. Đây là nguồn đối chiếu cho từng khách. |

Lead, Deal và nội dung bán hàng xuất hiện ở Dashboard native và API Analytics. Bản mới đưa phân tích doanh số và phân khúc vào Analytics, đồng thời giữ New Leads, New Orders, tiền thu và pipeline ở Dashboard để mở đúng hàng đợi. Hai cách diễn đạt về tiền thu dùng chung hàm tổng hợp. Bản cũ thiếu hàng đợi dựa trên Inbox, Customer Intake và chăm sóc, báo cáo CLV toàn tập cùng dữ liệu Loyalty trong Analytics.

## Kiểm thử

- 132/132 ca đạt trên QA gồm 117 ca backend Frappe, 13 ca WooCommerce/Messenger proxy và 2 ca frontend Loyalty. Gồm đủ 129 ca trước và ba ca mới cho kỳ đo, quyền và CLV. Khi chọn kỳ quá khứ không có dữ liệu, số phát sinh bằng 0 và hàng đợi hiện tại giữ nguyên.
- Chrome/Edge QA hiển thị Dashboard, danh sách từ KPI và trạng thái rỗng theo ngày. Đã mở đủ năm tab Analytics và xác minh liên kết tới hồ sơ ở giá trị khách hàng. Kết quả SQL đối chiếu trực tiếp tiền thu, số đơn, lead, tin chưa đọc, ticket và tồn đọng. CLV và chi phí phục vụ của các khách trong bảng xếp hạng khớp hồ sơ cùng mốc. Tổng Direct và ABC khớp API chi phí cũ. Điểm Earn khớp sổ Loyalty.
- Quyền quản lý có User Permission chỉ thấy khách được cấp trong báo cáo CLV. API từ chối tab chi phí và hàng đợi Inbox cho tài khoản thiếu quyền. Dashboard dùng cùng phạm vi hội thoại với Inbox.
- Trên cùng bản sao dùng chụp ảnh trước và sau, Dashboard chạy 934 ms lần đầu và 80 ms ở lần lặp. CLV chạy 319 ms và 35 ms ở lần lặp. Đo từ tiến trình Frappe, lần lặp tương ứng 19 và 6 truy vấn SQL. Tính CLV theo lô khách tránh truy vấn riêng từng hồ sơ. Các phép đo dùng database local và chưa kiểm tra tải lớn.
- Build native thành công. Phát lại patch thống nhất từ `638bf3d` cho tree `d8b88554c666787ad10d4d4b9f2c8eae65d2f528`, trùng bản build QA.

Đã cập nhật `crm.localhost:8000` bằng sáu file backend và gói frontend đã build trên QA. Trình duyệt site thật mở được Dashboard, drill-down với kỳ trống và đủ năm tab Analytics. Đối chiếu trên site thật với `All dates` cho tiền thu xác nhận 249.490.000 ₫ ở cả hai màn hình, 17 hồ sơ có ước tính CLV và 22.950 điểm Earn. Đo trong Frappe, Dashboard và CLV lần lượt 104 ms và 28 ms ở lần lặp trên site thật. Website trả HTTP 200. Kiểm tra webhook WooCommerce, xác thực Consultation, poll Website Chat, truy vấn Messenger chỉ đọc, quyền chi phí và timestamp Loyalty đều chạy qua.

### Ảnh trước và sau

- [Dashboard trước](../../evidence/reporting/dashboard-before.png) · [Dashboard sau](../../evidence/reporting/dashboard-after.png)
- [Analytics trước](../../evidence/reporting/analytics-before.png) · [Analytics sau](../../evidence/reporting/analytics-after.png) · [Customer Value & Cost](../../evidence/reporting/analytics-cost-after.png)

## Giới hạn và hoàn nguyên

Ticket chưa có trường SLA hoặc hạn nghiệp vụ. Dashboard chỉ hiển thị ticket chưa giải quyết. Loyalty hiện hỗ trợ Earn, Redeem và hết hạn voucher. Không có loại giao dịch hoàn điểm hoặc hủy đã ghi để tính. Tỷ lệ thiếu mẫu số và pipeline thiếu giá trị hoặc lẫn tiền tệ hiển thị **No data**. Một lượt gửi Messenger tới người dùng bên ngoài nằm ngoài kiểm thử đọc và bộ hồi quy lần này.

Bản sao DB, site config, file và mã nguồn trước khi chỉnh nằm trong `C:/Users/Giang/C360Backups/Reporting-20261202_234034`. Có thể khôi phục backend theo `ddc17ad`, đảo patch native báo cáo và dùng tar frontend trước giao. Thay đổi báo cáo không thêm hoặc sửa schema. Không cần phục hồi DB khi chỉ hoàn nguyên code và frontend.

[KPI Definition](../design/reporting-kpi-definition.md) · [API Contract](../api/reporting-api.md) · [User Guide](../integration/reporting-user-guide.md)
