# Kiến trúc và triển khai tích hợp website với Odoo 20

1. **K07.** Kiểm kê bản chạy thật, xác định đường dẫn đang phục vụ site và giữ nguyên các plugin Frappe để có thể quay lui. Phát triển trên `feature/odoo-website-integration`, từ commit `047f4cb` chứa ba plugin website.
2. **K08.** Giữ shortcode và tên trường đang dùng, kể cả tự điền sản phẩm từ trang chi tiết. Xác thực và ghi yêu cầu hợp lệ vào hàng đợi WordPress trước khi gửi qua HTTPS tới inbound webhook. Odoo tra mã website trước khi tạo `crm.lead`. Kiểm thử form, chống spam và tình huống gửi lại trước khi bật luồng WooCommerce.
3. **K09.** Nhận sự kiện WooCommerce sau khi lưu đơn ở checkout cổ điển hoặc Store API. Kiểm tra schema của database bằng `fields_get` và kiểm tra bảng giá, tiền tệ, SKU và thuế trước khi tạo liên hệ. Tạo báo giá nháp và toàn bộ dòng trong một cuộc gọi JSON-2. Gửi thông tin thanh toán do WooCommerce ghi nhận.
4. **K10.** Tra đơn bằng khóa ổn định theo cửa hàng và ID đơn, hiển thị `WC-{order_number}` trên báo giá. Dùng lại Contact hoạt động duy nhất theo email chuẩn hóa. Dừng để đối soát khi trùng Contact hoặc dữ liệu tài chính thay đổi. Thử lại lỗi tạm thời có giãn cách và cho phép xem kết quả trong WordPress.
5. **K11.** Chạy kiểm thử PHP, WordPress với đích mô phỏng và kiểm tra không ghi trên Odoo. Sau khi quản trị viên đối chiếu `/doc`, cấu hình Studio và cấp quyền thử nghiệm, bật từng luồng, đối soát theo mã tham chiếu và ghi bằng chứng.

## Kiểm kê trước chuyển luồng ngày 10/12/2026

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

Plugin **CellphoneS C360 Odoo Integration** đang xử lý cả hai luồng. Form tư vấn gửi tới CRM Education. Luồng WooCommerce dùng Company **1**, Pricelist **2**, VND và SKU phí giao hàng `WC-SHIPPING`. Hai webhook Frappe `order.created` và `order.updated` ở trạng thái Paused, plugin WooCommerce Frappe đã vô hiệu hóa. Điểm cắt trước khi bật luồng đơn Odoo là đơn #524, với hàng đợi đơn rỗng và 0 tác vụ Frappe đang chờ hoặc đang chạy. [Hướng dẫn triển khai và rollback](odoo-website.md#4-cấu-hình-wordpress-và-chuyển-luồng)

## Luồng dữ liệu và trách nhiệm

```mermaid
flowchart LR
    Form[Form tư vấn WordPress] --> Queue[(Hàng đợi C360 trong WordPress)]
    Checkout[WooCommerce Classic Checkout và Checkout Block] --> Queue
    Cron[WP-Cron] --> Queue
    Queue -->|HTTPS webhook theo UUID| Studio[Odoo Studio Automation Rule]
    Studio --> Lead[CRM Lead]
    Queue -->|HTTPS JSON-2 theo khóa đơn| Sales[Odoo Contact và báo giá]
    Sales -->|Confirm do người phụ trách thực hiện| Order[Đơn bán Odoo]
```

| Thành phần | Trách nhiệm |
| --- | --- |
| [WordPress](../../integrations/wordpress/c360-odoo/) | Giữ shortcode cũ, kiểm tra form và ghi yêu cầu hợp lệ theo UUID. Ghi đơn theo khóa cửa hàng và ID sau khi checkout lưu đơn. Trang quản trị hiển thị trạng thái, lần thử, lỗi và ID đích nếu đã biết. |
| Hàng đợi `wp_c360_odoo_queue` | Ràng buộc duy nhất theo `kind,reference`. WP-Cron xử lý tối đa một mục đến hạn cho mỗi luồng mỗi phút. Khóa MySQL tuần tự hóa worker của một website. Cột `revision` giữ yêu cầu cập nhật mới nếu sự kiện đến trong lúc worker đang gửi. |
| [Odoo Studio](../../integrations/odoo/consultation-studio.py) | Kiểm tra payload tư vấn, tuần tự hóa qua Lead kỹ thuật ID 27, đối chiếu UUID kể cả Lead đã lưu trữ và gán Source **Website WordPress**. |
| Odoo JSON-2 | Kiểm tra schema, bảng giá và SKU, ưu tiên dùng lại Contact theo email. Khi thấy khóa đơn đã tồn tại, kiểm tra định danh, dấu vết tài chính và các dòng trước khi cập nhật bằng chứng thanh toán nếu cần. Khi tạo mới, tạo báo giá cùng toàn bộ dòng trong một yêu cầu và đọc lại để đối chiếu. |
| Nghiệp vụ Odoo | Người phụ trách xác nhận báo giá, xử lý giao hàng, hóa đơn và thu tiền theo từng bước. WooCommerce là nguồn giá bán đã chốt tại checkout và nguồn bằng chứng thu tiền của đơn tích hợp. |

Mỗi yêu cầu JSON-2 có giao dịch riêng. Contact có thể đã được tạo trước khi bước tạo báo giá lỗi. Lần thử lại tra Contact và khóa đơn trước, giữ nguyên báo giá đã tìm thấy nếu dữ liệu khớp. Hàng đợi một website giới hạn xử lý đồng thời tại website đó. Các hệ thống khác ghi vào cùng Odoo cần phối hợp quy tắc chống trùng. [Bảng ánh xạ và xử lý lỗi](odoo-website.md)

## Minh chứng nghiệm thu

Lead **29** xác nhận luồng tư vấn A8a. WooCommerce **#525** đã tạo báo giá **S00002**, thử lại giữ nguyên báo giá và Contact, sau đó người phụ trách xác nhận thành đơn bán Odoo ID **2**. [Biên bản K09–K11, A8a, A8b và B6](../testing/odoo-website-validation.md)
