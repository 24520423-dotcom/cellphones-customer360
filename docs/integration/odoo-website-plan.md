# Kế hoạch chuyển tích hợp website sang Odoo 20

1. **K07.** Kiểm kê bản chạy thật, xác định đường dẫn đang phục vụ site và giữ nguyên các plugin Frappe để có thể quay lui. Phát triển trên `feature/odoo-website-integration`, từ commit `047f4cb` chứa ba plugin website.
2. **K08.** Giữ shortcode và tên trường đang dùng, kể cả tự điền sản phẩm từ trang chi tiết. Xác thực và ghi yêu cầu hợp lệ vào hàng đợi WordPress trước khi gửi qua HTTPS tới inbound webhook. Odoo tra mã website trước khi tạo `crm.lead`. Kiểm thử form, chống spam và tình huống gửi lại trước khi bật luồng WooCommerce.
3. **K09.** Nhận sự kiện WooCommerce sau khi lưu đơn ở checkout cổ điển hoặc Store API. Kiểm tra schema của database bằng `fields_get` và kiểm tra bảng giá, tiền tệ, SKU và thuế trước khi tạo liên hệ. Tạo báo giá nháp và toàn bộ dòng trong một cuộc gọi JSON-2. Gửi thông tin thanh toán do WooCommerce ghi nhận.
4. **K10.** Tra đơn bằng mã ổn định theo cửa hàng và ID đơn. Đối chiếu khách hàng bằng email và số điện thoại chuẩn hóa. Tạm dừng khi nhiều Contact cùng khớp hoặc dữ liệu tài chính khác. Thử lại lỗi tạm thời có giãn cách. Cho phép xem trạng thái và chạy lại từ WordPress.
5. **K11.** Chạy kiểm thử PHP, WordPress với đích mô phỏng và kiểm tra không ghi trên Odoo. Sau khi quản trị viên đối chiếu `/doc`, cấu hình Studio và cấp quyền thử nghiệm, bật từng luồng, đối soát theo mã tham chiếu và ghi bằng chứng.

## Kiểm kê ngày 10/12/2026

| Hạng mục | Quan sát |
| --- | --- |
| Nền tảng | WordPress 7.1.5, WooCommerce 11.2.1, PHP CLI 8.0.30, giao diện Flatsome Child |
| Cửa hàng | 25 sản phẩm công khai, 49 bản nháp, 19 danh mục, VND, COD. Trang cửa hàng, giỏ hàng và thanh toán lần lượt có ID 53, 52, 51. |
| Tư vấn | Trang 423. Plugin đang chạy là bản 1.1.0, có tự điền sản phẩm, kiểm tra số Việt Nam và giữ mã khi thử lại. Plugin và bản sao lưu Frappe giống nhau theo SHA-256. |
| WooCommerce | Plugin Frappe đang chạy là bản 1.1.1, có thao tác xác nhận đã thu COD. Hai webhook Frappe `order.created` và `order.updated` đang hoạt động. Plugin và bản sao lưu giống nhau theo SHA-256. |
| Trang chủ | Plugin C360 Mobile đang chạy là bản 1.1.0, có `storefront.php` và `storefront.css` đi kèm. Trang chủ ID 452. |
| Địa chỉ WordPress | Cổng 8080 trả HTTP 200 cho REST API. Trang chủ và form trả 301 tới cấu hình `http://localhost/shopdongho` trên cổng 80, sau đó trả 404 tại thời điểm kiểm tra. |
| Odoo Education | `/web/version` trả `20.0+e`. `/doc` chuyển hướng 303 tới đăng nhập và yêu cầu `fields_get` thiếu Bearer trả 401. Schema, quyền của tài khoản tích hợp và cấu hình Studio cần xác minh trong phiên có quyền. |

## Trạng thái triển khai tại XAMPP

Đã sửa `home` và `siteurl` sang `http://localhost:8080/shopdongho`, cập nhật URL của logo hiện có và hai font trong Global Styles (post 424). Các tài nguyên trên cổng 8080 trả HTTP 200. MariaDB XAMPP đã được khởi động lại với cấu hình cũ sau khi tiến trình dừng. WordPress vào chế độ bảo trì ngắn và bản kiểm tra sau đó báo phiên bản 7.2. WooCommerce, child theme, ID trang chủ và số lượng sản phẩm/danh mục giữ kết quả kiểm kê.

Plugin Odoo được cài và kích hoạt, bảng `wp_c360_odoo_queue` có lịch xử lý WP-Cron. Sau khi quản trị viên cấu hình Inbound Webhook và lưu URL vào tệp bí mật cục bộ, WordPress đã chuyển riêng form tư vấn sang Odoo. Luồng đơn Odoo ở trạng thái tắt và hai webhook WooCommerce Frappe vẫn có trạng thái Active. Xem [hướng dẫn cấu hình](odoo-website.md) và [kết quả chạy thực tế](../testing/odoo-website-validation.md).
