# Xác minh danh tính đơn WooCommerce · 05/12/2026

Trước khi sửa, webhook trả `needs_review` rồi kết thúc mà chưa lưu nội dung đơn. Khi nhân viên chọn **Resolve Identity**, CRM chỉ liên kết Source Record. Bản sửa lưu nội dung đã xác thực trong **C360 Pending Order**. Resolve Identity tự chạy đồng bộ, giữ liên kết nếu tạo đơn thất bại và cung cấp **Process Pending Order** để thử lại. **View Customer Order** mở đơn theo quyền đọc.

## Đơn 522 trên CRM local

WooCommerce gửi một lần **Order updated** từ đơn gốc với cấu hình webhook đang hoạt động. CRM trả HTTP 200 và `created`. Lần gửi tiếp theo trả HTTP 200 và `replay`, cùng mã `ORD-00095`. Có đúng một Customer Order cho `woocommerce:522`.

| Đối chiếu | Trước | Sau |
| --- | --- | --- |
| Source Record | Linked với CUST-00101 | Linked với CUST-00101, đơn đã Synced |
| Customer Order | Chưa tồn tại | ORD-00095, Website, Draft, Unpaid, COD, Delivery |
| Dòng sản phẩm | — | Xiaomi Redmi Note 13 Pro 5G 256GB – Đen, SKU C360-XMI-RN13P5G-256-BK, số lượng 1 |
| Total Amount | — | 7.990.000 ₫ |
| WooCommerce Grand Total | — | 8.020.000 ₫ |
| Orders | 2 | 3 |
| Recorded Order Value | 21.000.000 ₫ | 28.990.000 ₫ |
| Confirmed Spend | 21.000.000 ₫ | 21.000.000 ₫ |
| Điểm Loyalty | 2.100 | 2.100, không có giao dịch Loyalty cho đơn mới |

[Source Record trước khôi phục](before-522.png) · [Source Record đã đồng bộ](after-522.png) · [Customer Order mở từ Desk](order-522.png) · [Chỉ số Customer 360](profile-522.png)

## Checkout thử 523 trên WooCommerce local

Đã đặt một đơn COD qua Store API bằng hồ sơ QA CUST-00083, dùng số điện thoại khớp và email thử khác. WooCommerce chạy tác vụ gửi webhook do checkout xếp hàng và nhận HTTP 200 `needs_review`. Trước khi xác minh, Source Record là **Needs Review**, đơn chờ là **Awaiting Identity**, chưa có Customer Order.

Trên Frappe Desk, chọn **Resolve Identity** và liên kết CUST-00083. CRM chuyển sang **Linked / Synced** và tự tạo đúng một đơn `ORD-00096` ngay trong lần xử lý đầu tiên. Lượt thử không cần phát lại webhook sau thao tác xác minh. Đơn ở trạng thái Draft/Unpaid, giá trị hàng 8.890.000 ₫ và WooCommerce Grand Total 8.920.000 ₫.

[523 trước khi xác minh](new-awaiting.png) · [523 sau khi xác minh](new-synced.png)

## Kết quả kiểm thử

| # | Ca | Kết quả và môi trường |
| --- | --- | --- |
| 1 | Khách hàng mới | Đạt trên Frappe QA. Tạo hồ sơ và một đơn. |
| 2 | Khách hàng cũ khớp hoàn toàn | Đạt trên Frappe QA. Dùng hồ sơ sẵn có. |
| 3 | Trùng điện thoại, khác email | Đạt trên Frappe QA và qua HTTP QA. Chuyển Needs Review. |
| 4 | Trùng email, khác điện thoại | Đạt trên Frappe QA. Chuyển Needs Review. |
| 5 | Chưa xác minh | Đạt trên Frappe QA và qua HTTP QA. Chưa có Customer Order. |
| 6 | Resolve Identity tự tạo đơn | Đạt trên Frappe QA và qua HTTP QA. |
| 7 | Sản phẩm, số lượng, SKU và số tiền | Đạt trên Frappe QA, qua HTTP QA và qua đối chiếu đơn 522. |
| 8 | Gửi lại webhook | Đạt trên Frappe QA, HTTP QA với hai yêu cầu song song và khi gửi lại 522 trên WooCommerce local. |
| 9 | Xử lý lại nhiều lần | Đạt trên Frappe QA và HTTP QA với hai yêu cầu thử lại song song. |
| 10 | Lỗi sau khi đã insert đơn | Đạt trên Frappe QA. Rollback đơn và dòng hàng, giữ dữ liệu chờ và liên kết. |
| 11 | Xử lý lại sau lỗi | Đạt trên Frappe QA. Lần thử lại tạo đúng một đơn. |
| 12 | Kiểm tra quyền | Đạt trên Frappe QA. Người thiếu quyền không thể resolve, retry hoặc truy cập payload nội bộ. |
| 13 | Sai chữ ký | Đạt trên unit test, Frappe QA và HTTP QA với phản hồi 403. |
| 14 | Webhook cũ đến trễ | Đạt trên unit test và Frappe QA. Dữ liệu mới và Paid được giữ. |
| 15 | Khôi phục đơn 522 | Đạt trên WooCommerce và CRM local. |
| 16 | Đơn thử mới cần xác minh | Đạt qua HTTP QA và WooCommerce local. Checkout 523 tạo ORD-00096 ngay sau Resolve Identity trong Desk. |
| 17 | Website Consultation và Live Chat | Đạt bộ hồi quy Frappe QA. Kiểm tra chữ ký và đường vào API đạt trên CRM local. |
| 18 | Customer Order, Loyalty, Customer Cost, ABC, CLV, Dashboard, Customer Analytics | Đạt bộ hồi quy QA và đối chiếu chỉ đọc trên CRM local. Dashboard và Customer Analytics đều ghi chi tiêu xác nhận toàn kỳ là 249.490.000 ₫ sau khi nhập đơn Draft 522. |

Tổng kết lần chạy cuối có **138/138** ca tự động đạt, gồm 123 Frappe, 13 WooCommerce/Messenger proxy và 2 Loyalty frontend. Kiểm thử HTTP QA và kiểm tra trực tiếp đơn 522, 523 được thực hiện riêng ngoài tổng này.

## Triển khai và hoàn nguyên

Worktree QA dùng dữ liệu riêng. CRM local gắn thư mục ứng dụng từ worktree chính trên nhánh tính năng đang có thay đổi của nhóm. Đã sao lưu database CRM và WooCommerce cùng các file chỉnh sửa. Triển khai chỉ chép mã liên quan, đồng bộ DocType mới bằng `reload-doc`, xóa cache và khởi động lại container Frappe đang phục vụ CRM. JavaScript dùng Desk, không cần build CRM native.

Để hoàn nguyên, triển khai lại các file ứng dụng đã sao lưu hoặc revert commit, xóa cache rồi restart Frappe. Giữ bảng đơn chờ và `ORD-00095` để đảm bảo khả năng đối chiếu và triển khai lại. Chi tiết thao tác ở [tài liệu tích hợp](../../docs/integration/woocommerce.md#hoàn-nguyên).
