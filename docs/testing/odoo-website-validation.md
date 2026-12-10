# Kiểm thử và demo tích hợp website Odoo

Ngày kiểm thử tại XAMPP là **10/12/2026**. WordPress sau kiểm tra báo 7.2, WooCommerce 11.2.1, PHP 8.0.30. Odoo công khai báo 20.0+e.

## Kết quả đã chạy

| Hạng mục | Cách thử và kết quả |
| --- | --- |
| K07 · Website hiện có | Trang chủ, cửa hàng, form, giỏ hàng và REST API trả HTTP 200 trên cổng 8080. Logo, ảnh sản phẩm mẫu và hai font trả 200. Thêm sản phẩm WooCommerce ID 451 trong phiên khách và mở checkout trả 200 có COD. Dừng ở checkout. |
| K07 · Dữ liệu và plugin | Xác nhận Flatsome Child, trang chủ 452, 25 sản phẩm công khai, 49 bản nháp, 19 danh mục và hai webhook Frappe đang hoạt động. Plugin Odoo kích hoạt với hai cờ tắt, hàng đợi rỗng và cron có lịch. |
| K08 · Form WordPress | Chạy handler thật với dữ liệu giả và bảng tạm. Shortcode giữ tự điền sản phẩm. Thiếu nonce trả 403, honeypot giữ hàng đợi nguyên, lượt 11 bị giới hạn, số/email sai bị từ chối. Form hợp lệ lưu queue với email và số đã chuẩn hóa. |
| K08/K10 · Replay và mất kết nối | Dùng mô phỏng webhook trong WordPress. Cùng UUID giữ một payload gốc. Lỗi mạng chuyển sang retry. Phản hồi OK ở lần sau chuyển synced và xóa payload. Replay kế tiếp giữ một bản ghi. |
| K09 · Đơn và số tiền | Dùng đối tượng WooCommerce thật với dữ liệu giả và mô phỏng JSON-2. Kiểm tra request tạo báo giá nháp, dòng hàng, số lượng, đơn giá, coupon, phí, thuế và tổng tiền. Không nộp đơn trên checkout XAMPP. |
| K09/K10 · Contact và đơn trùng | Mô phỏng liên hệ đã có với số định dạng khác, Contact mới, trường hợp nhiều Contact khớp, và mất phản hồi sau khi tạo đơn. Kết quả là dùng lại đúng Contact, tạo được Contact mới theo dữ liệu đã chuẩn hóa, dừng khi trùng và gửi lại cùng mã giữ một báo giá. |
| K09/K10 · COD | COD ở processing có ngày paid nhưng thiếu xác nhận thu tiền được xuất là chưa thu. Thêm xác nhận thu tiền cập nhật đúng cùng báo giá ở trạng thái nháp. |
| K09/K10 · Lỗi dữ liệu và API | Mô phỏng SKU thiếu trước bước tạo Contact, sai kiểu trường Studio, chênh số tiền dòng và HTTP 401. Tất cả được phát hiện; 401 dừng để sửa thông tin xác thực. Kiểm tra HTTPS thật `/json/2/res.partner/fields_get` khi thiếu Bearer trả 401. |
| K11 · PHP và Studio | Lint PHP và kiểm thử WordPress/WooCommerce mô phỏng đạt khi chạy lại sau đổi tên trường. ORM mô phỏng xác nhận đúng bốn trường Studio, khóa trước khi tra UUID, dùng lại Lead đã archive, từ chối nhiều Lead cùng UUID và từ chối UUID sai. Còn bước chạy Automation Rule trên database thật. |

Tái lập kiểm thử WordPress bằng PHP CLI. Script dùng bảng MySQL tạm theo kết nối và chặn HTTP ra ngoài.

```powershell
& C:/xampp/php/php.exe tests/test_odoo_wordpress.php C:/xampp/htdocs/shopdongho
```

## Kịch bản nghiệm thu trên Odoo Education

**Trạng thái hiện tại.** Luồng tư vấn đang gửi sang Automation Rule **C360 Website Consultation** với Target Record `model.browse(27)`. Bài thử Postman trước triển khai của quản trị viên trả `status=ok` và tạo Lead ID 28. Luồng đơn Odoo đang tắt và chờ tạo trường Studio trên Sales Order, cấp quyền tài khoản tích hợp.

### Kiểm thử thực tế luồng tư vấn ngày 10/12/2026

Dữ liệu giả **TEST C360 WordPress**, mã `wp:3fc66dca-1b52-4d91-8a9b-f00d40b9e8ca`. Giờ trong bảng dùng múi giờ UTC+7.

| Kiểm tra | Kết quả |
| --- | --- |
| Chuyển handler | WordPress xác nhận chỉ handler tư vấn Odoo đăng ký cho khách và người đã đăng nhập. Cờ đơn Odoo tắt, hàng đợi đơn rỗng. |
| Gửi form thật · 19:25:51 | Trang form trả HTTP 200, POST qua handler WordPress chuyển về `c360_form=success`. Hàng đợi có một mục `pending` mang UUID trên. |
| Phản hồi webhook và mô phỏng mất phản hồi · 19:26:34 | Lần gửi thật tới Odoo trả HTTP 200 và `status=ok`. Bộ lọc chỉ trong tiến trình thử mô phỏng WordPress mất phản hồi cho đúng UUID thử. Hàng đợi chuyển `retry`, ghi `transport:consultation` và giữ payload. |
| Gửi lại form với cùng UUID | WordPress tiếp nhận lại và vẫn có đúng một mục cho UUID trên. |
| WP-Cron thử lại · 19:28:33 | Lần gửi thứ hai chuyển cùng mục sang `synced`, số lần thử là 2, mã lỗi trống và payload đã được xóa. |

Đối chiếu bản ghi trực tiếp trong **Odoo CRM → Leads** bằng bộ lọc **Mã yêu cầu website bằng** UUID trên, theo [hướng dẫn triển khai](../integration/odoo-website.md#4-cấu-hình-wordpress-và-chuyển-luồng). Phản hồi webhook khi đồng bộ chỉ chứa trạng thái, nên ID 28 của phép thử Postman là bằng chứng riêng.

### Kịch bản kiểm thử và demo

| Mã | Thao tác thực hiện | Bằng chứng đạt |
| --- | --- | --- |
| K11-01 | Bật luồng tư vấn theo [hướng dẫn](../integration/odoo-website.md). Mở form từ trang sản phẩm, kiểm tra tự điền. Gửi tên, số Việt Nam hợp lệ, email, ghi chú và lựa chọn đồng ý tiếp thị. | WordPress báo đã nhận, hàng đợi `synced`. Odoo CRM có đúng một Lead với UUID ở `x_studio_ma_yeu_cau_website`, đúng nguồn Website CellphoneS và đúng giá trị sản phẩm, ghi chú, đồng ý tiếp thị. |
| K11-02 | Với đích thử được duyệt, gửi lại cùng payload tư vấn và UUID qua chính webhook từ môi trường kiểm thử, hai lần tuần tự và hai lần đồng thời. Giữ URL bí mật ở cấu hình cục bộ. | Tất cả lần gửi hợp lệ cuối cùng đối chiếu cùng một Lead, kể cả khi Lead đã archive. |
| K11-03 | Xác nhận trường JSON-2, dùng một SKU đã đối chiếu, đặt thử đơn COD. Nếu có coupon hoặc phí vận chuyển, ghi giá trước giảm và sau giảm. | WordPress có đơn. Odoo Sales có báo giá nháp cùng mã, đúng Contact, SKU, số lượng, đơn giá, giảm giá, tổng và COD chưa thu. |
| K11-04 | Tạo một đơn thử bằng thông tin của một Contact đã có hoặc hồ sơ thử được quản trị viên duyệt, nhập số điện thoại bằng dạng khác như `090…` và `+8490…`. | Cùng ID Contact trong báo giá, không sinh thêm bản ghi theo email hoặc điện thoại. |
| K11-05 | Dùng **C360 Odoo: Đồng bộ đơn hàng** hai lần với đơn K11-03. Sau đó dùng **Xác nhận đã thu tiền COD** cho đơn thử đã nhận tiền giả lập. | Vẫn một ID báo giá và cùng mã. Hai trường bằng chứng thu tiền cập nhật từ WooCommerce, báo giá vẫn nháp. |
| K11-06 | Đặt thử với SKU đã được chọn để mô phỏng thiếu mapping Odoo. Kiểm tra hàng đợi. Quản trị viên hoàn tất mapping rồi bấm **Thử lại**. | Trước khi sửa có `missing_odoo_sku`, không có Contact hoặc báo giá mới cho đơn lỗi. Sau khi sửa đối chiếu đúng một báo giá. |
| K11-07 | Trên cấu hình thử, dùng khóa JSON-2 sai hoặc đường dẫn webhook thử không hợp lệ. Khôi phục cấu hình đúng và bấm **Thử lại**. | `http_401:…` hoặc lỗi webhook hiện tại WordPress. Sau khi sửa đồng bộ được đúng một bản ghi. |
| K11-08 | Trên môi trường thử, mô phỏng mất kết nối sau khi xếp hàng rồi khôi phục đường truyền. | Trạng thái đi từ pending/retry tới synced. Đơn và Lead có mã và ID đối chiếu ổn định. |

## Trình tự demo và ảnh minh chứng

1. **01-storefront.png** — Trang chủ CellphoneS, danh mục, ảnh và giá hiện có.
2. **02-consultation-form.png** — Form cũ mở từ một sản phẩm, tên sản phẩm được điền sẵn và thông báo đã tiếp nhận.
3. **03-odoo-lead.png** — Lead cùng UUID, nguồn Website CellphoneS, tên, điện thoại, email, sản phẩm và ghi chú giả.
4. **04-wc-order.png** — Đơn WooCommerce với mã hiển thị, SKU, số lượng, coupon/phí nếu có, tổng tiền và COD.
5. **05-odoo-quotation.png** — Báo giá nháp Odoo cùng mã tham chiếu, Contact, các dòng hàng và tổng tiền. Chụp trường COD chưa thu trước khi làm bước tiếp theo.
6. **06-payment-and-replay.png** — Báo giá cùng ID sau gửi lại và sau khi thu COD, thể hiện giờ UTC và trạng thái nháp. Thêm ảnh danh sách lọc mã tham chiếu nếu cần chứng minh chỉ có một bản ghi.
7. **07-retry-and-reconciliation.png** — Hàng đợi có lỗi SKU hoặc kết nối, rồi hàng đợi đã xử lý cùng mã. Nếu demo lỗi API key, che tham số bí mật, headers và dữ liệu khách thật trước khi lưu ảnh.

Trong biên bản demo, ghi UUID Lead, ID đơn WooCommerce, mã `woocommerce:<store-id>:<id>`, ID Contact, ID báo giá, tiền tệ, thời điểm và kết quả. Chỉ đánh dấu đạt sau khi mở bản ghi của cả hai hệ thống và đối chiếu.
