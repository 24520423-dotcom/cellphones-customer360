# Dashboard và Customer Analytics

Dashboard theo dõi khối lượng công việc. Customer 360 quản lý từng hồ sơ. Customer Analytics tổng hợp dữ liệu theo phạm vi người xem và kỳ đo. Khoảng ngày chọn hai đầu ngày bao gồm, theo múi giờ của site. `All dates` kết thúc cuối ngày hiện tại.

## Dashboard

| KPI hoặc danh sách | Nguồn và công thức |
| --- | --- |
| New Leads, New Orders | Số `CRM Lead` và `Customer Order` có `creation` trong kỳ. |
| Confirmed Receipts | Tổng `total_amount` của đơn `Completed` và `Paid`, có `paid_at` trong kỳ. |
| Open Deals, Sales Pipeline | Deal hiện ở loại trạng thái Open, Ongoing hoặc On Hold. Pipeline cộng `expected_deal_value` của các deal này khi có giá trị và dùng VND. Giá trị trộn tiền tệ hoặc bị thiếu được đánh dấu chưa đủ dữ liệu. |
| Unread Messages | Tổng `unread_count` của các hội thoại người dùng được xem theo cùng phạm vi Inbox. |
| Open Support Tickets, Pending Tasks | Ticket Open/Pending/In Progress. Task Backlog/Todo/In Progress. |
| Lead chưa phân công | Lead chưa chuyển đổi và `lead_owner` trống. |
| Deal cần theo dõi | Deal đang mở có ít nhất một CRM Task nhìn thấy, chưa hoàn thành và đã đến hạn. |
| Hội thoại cần phản hồi | Hội thoại chưa Resolved, có tin đến và chưa có tin đi trạng thái Sent từ thời điểm tin đến mới nhất. |
| Xác minh, đơn chờ xác nhận, chăm sóc | Source Record hiện Needs Review. Đơn hiện Draft. Task chăm sóc đang mở, đã đến hạn và liên kết tới đơn người dùng thấy. |

Chỉ New Leads, New Orders và Confirmed Receipts phụ thuộc kỳ. Hàng đợi còn lại phản ánh trạng thái hiện tại. Support Ticket chưa có ngày đến hạn hoặc SLA nên Dashboard chỉ đếm ticket chưa giải quyết.

## Customer Analytics

| Tab | Nguồn, công thức và kỳ |
| --- | --- |
| Customers | Tổng hồ sơ chưa gộp được tạo đến cuối kỳ. Hồ sơ mới tính theo `creation`. Biểu đồ tăng trưởng nhóm theo tháng tạo. RFM và nhãn phân khúc dùng quy tắc Customer 360. Tỷ lệ mua lại = số khách có từ hai đơn mua xác nhận / số khách có ít nhất một đơn mua xác nhận đến cuối kỳ. Chất lượng dùng điện thoại/email thiếu hoặc trùng trong phạm vi xem. Xác minh tồn đọng dùng trạng thái hiện tại; biểu đồ nguồn intake dùng `received_at` trong kỳ. |
| Sales & Channels | Giá trị đơn hợp lệ và AOV dùng đơn Confirmed/Processing/Completed theo `order_date`. Biểu đồ giá trị nhóm theo ngày và kênh bán. Tiền thu dùng `paid_at` và cùng định nghĩa Dashboard. Tỷ lệ chuyển đổi = số lead tạo trong kỳ có ít nhất một deal trong kỳ / tổng lead tạo trong kỳ. Win rate = Won / (Won + Lost), tập deal tạo trong kỳ theo trạng thái hiện tại. Cơ hội mở là dự kiến. Nguồn khách dùng hồ sơ nhìn thấy đến cuối kỳ. Kết hợp nguồn profile, intake đã liên kết và đơn hợp lệ để chia kênh. Website/App/Facebook/Zalo/Hotline là trực tuyến hoặc từ xa, Store là tại cửa hàng. |
| Customer Value & Cost | Tổng Direct, ABC, CAC và phục vụ dùng `posting_date` trong kỳ. CAC là `COST-01`. Chi phí nhóm theo tên hoạt động qua các kỳ định mức. CLV dùng chính công thức và cấu hình của hồ sơ. Ngày cuối kỳ là ngày định giá, ngày đầu kỳ chỉ lọc chi phí, không đổi cửa sổ CLV. CLV bình quân bỏ hồ sơ Insufficient Data. Xếp hạng hiển thị tối đa 10 High và 10 Negative, kèm chi phí phục vụ quy đổi năm. |
| Loyalty | Hồ sơ tham gia là khách đang hoạt động đã có hồ sơ Loyalty tại mốc đo. Số khách có giao dịch trong kỳ đếm khách phân biệt trong sổ điểm. Earn, Redeem, số lần đổi và phần thưởng phổ biến lấy từ ledger/voucher trong kỳ. Số dư và hạng dùng mốc cuối kỳ hoặc hiện tại nếu kỳ kết thúc tương lai. Hết hạn voucher đổi trạng thái hiệu lực, hệ thống hiện không có nghiệp vụ hoàn điểm hoặc hủy giao dịch đã ghi. |
| After-sales | Cùng nhóm ticket theo `created_date` trong kỳ và phân loại theo trạng thái hiện tại. Tỷ lệ xử lý = (Resolved + Closed) / số ticket trong nhóm. Thời gian trung bình dùng cặp thời điểm mở/giải quyết hợp lệ. Xu hướng nhóm theo ngày mở, khiếu nại lọc `ticket_type = Complaint`. |

Các báo cáo hiển thị 0 khi tập hợp hợp lệ không có bản ghi. Tỷ lệ không có mẫu số và giá trị không đủ dữ liệu hiển thị **No data**. Nhóm không có quyền được ẩn hoặc ghi **No access** tùy quyền của chỉ số trong nhóm. Số liệu hiển thị theo phạm vi bản ghi và quyền trường của Frappe. Quyền chi phí được xác minh tại backend trước khi truy vấn.
