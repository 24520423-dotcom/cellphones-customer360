# Tích hợp website CellphoneS với Odoo Education 20

Mã WordPress nằm trong [c360-odoo](../../integrations/wordpress/c360-odoo/). Mã Automation Rule nằm trong [consultation-studio.py](../../integrations/odoo/consultation-studio.py).

## 1. Kiểm tra database thực tế

Mở [tài liệu API của database Education](https://edu-crm-uit-360cellphones.odoo.com/doc) trong phiên đăng nhập. Xác minh các phương thức, trường kỹ thuật, kiểu dữ liệu và quyền trên chính database này. Phiên bản công khai đã xác nhận là 20.0+e. Quyền dùng JSON-2 còn phụ thuộc gói Odoo và tài khoản tích hợp. [Odoo 20 External JSON-2 API](https://www.odoo.com/documentation/20.0/developer/reference/external_api.html)

| Model | Phương thức | Trường chuẩn cần kiểm tra |
| --- | --- | --- |
| `crm.lead` | ORM trong webhook `search`, `create`, `write` | `active`, `name`, `type`, `contact_name`, `phone`, `email_from`, `description`, `source_id`, `company_id`, `team_id`, `user_id` |
| `res.partner` | `fields_get`, `search_read`, `create` | `id`, `name`, `email`, `phone`, `active`, `street`, `street2`, `city`, `zip`, `country_id`. `mobile` được tra khi hiện diện dưới dạng Char. |
| `res.country` | `fields_get`, `search_read` | `id`, `code` |
| `product.product` | `fields_get`, `search_read` | `id`, `default_code`, `active`, `sale_ok`, `company_id`, `type` |
| `product.pricelist` | `fields_get`, `search_read` | `id`, `active`, `currency_id`, `company_id` |
| `res.currency` | `fields_get`, `search_read` | `id`, `name`, `rounding` |
| `sale.order` | `fields_get`, `search_read`, `create(vals_list)`, `write(ids, vals)` | `id`, `partner_id`, `order_line`, `client_order_ref`, `origin`, `company_id`, `pricelist_id`, `currency_id`, `amount_total`, `state` |
| `sale.order.line` | `fields_get`, `search_read`, tạo qua `sale.order.order_line` | `id`, `order_id`, `product_id`, `name`, `product_uom_qty`, `price_unit`, `discount`, `tax_ids`, `price_subtotal`, `price_total` |

Dùng tài khoản riêng có API key giới hạn thời hạn. Cấp quyền đọc các model đơn hàng, tạo Contact, tạo báo giá và dòng báo giá, cập nhật báo giá của cửa hàng. Cấp quyền đúng công ty và bảo đảm record rules cho tài khoản đọc được Contact hiện có và báo giá nó tạo. Kiểm tra CRM, Sales, Contacts và Studio. Nút **Công cụ → C360 Odoo → Kiểm tra trường JSON-2** kiểm tra xác thực và quyền đọc metadata. Kiểm thử báo giá giả xác minh quyền thao tác.

## 2. Cấu hình Studio cho tư vấn

1. Bật **Leads** trong CRM. Chọn công ty, người phụ trách, nhóm bán hàng nếu dùng và nguồn UTM `Website CellphoneS` (`utm.source`).
2. Đối chiếu bốn trường đã tạo trên **Lead** (`crm.lead`) với tên kỹ thuật do Studio sinh trong database Education.

   | Nhãn | Tên kỹ thuật | Kiểu |
   | --- | --- | --- |
   | Mã yêu cầu website | `x_studio_ma_yeu_cau_website` | Text một dòng / Char |
   | Sản phẩm quan tâm | `x_studio_san_pham_quan_tam` | Text một dòng / Char |
   | Đồng ý tiếp thị | `x_studio_dong_y_tiep_thi` | Checkbox / Boolean |
   | Khóa xử lý webhook | `x_studio_khoa_xu_ly_webhook` | Checkbox / Boolean, mặc định False |

3. Tạo Lead kỹ thuật **C360 Website Webhook**. Gán nguồn UTM, công ty, người phụ trách và nhóm nếu dùng. Để trống mã yêu cầu website, lưu rồi **Archive** Lead. Ghi lại ID số. Điều chỉnh các rule CRM sẵn có nếu chúng phản ứng với mọi thay đổi trên Lead kỹ thuật.
4. Tạo Automation Rule **C360 Website Consultation**, model **Lead** (`crm.lead`), trigger **On webhook** hoặc **On webhook event**. Nhập `model.browse(ID_LEAD_KY_THUAT)` ở **Target Record**, thay phần giữ chỗ bằng ID số. Để **Apply on** trống. Thêm đúng một action **Execute Code** với nội dung [consultation-studio.py](../../integrations/odoo/consultation-studio.py). Tắt **Log Calls** khi nhận thông tin khách. Lưu URL webhook vào cấu hình riêng của WordPress vì URL chứa mã truy cập. [Odoo 20 Studio Automation Rules](https://www.odoo.com/documentation/20.0/applications/studio/automated_actions.html) · [Odoo 20 webhook controller](https://raw.githubusercontent.com/odoo/odoo/20.0/addons/base_automation/controllers/main.py)

| Form WordPress | Odoo Lead |
| --- | --- |
| `source_record_id` dạng `wp:<UUID>` | `x_studio_ma_yeu_cau_website`. Tìm cả Lead đã archive trước khi tạo. |
| `customer_name`, `phone_number`, `email` | `contact_name`, `phone` chuẩn hóa `+84`, `email_from` viết thường |
| `interested_product` | `x_studio_san_pham_quan_tam` và tiêu đề `name` |
| `consultation_note` | `description`, mã hóa ký tự HTML và giữ xuống dòng |
| `marketing_consent` | `x_studio_dong_y_tiep_thi`, mặc định False |
| Nguồn website | `type=lead`. Lấy `source_id`, `company_id`, `team_id` và `user_id` từ Lead kỹ thuật. |

Giữ shortcode `[c360_consultation_form]` và thuộc tính `product_id`. Form có nonce, honeypot, giới hạn 10 lượt/IP với thời hạn một giờ kể từ lần đếm gần nhất. Bỏ qua cache toàn trang cho mọi trang có form để mỗi lần mở có UUID riêng. Website báo tiếp nhận sau khi lưu vào hàng đợi. Sau khi webhook trả `status=ok`, đối chiếu Lead trong Odoo theo mã yêu cầu.

## 3. Cấu hình Studio cho WooCommerce

Thêm các trường sau trên **Sales Order** (`sale.order`).

| Nhãn | Tên kỹ thuật | Kiểu |
| --- | --- | --- |
| Tổng WooCommerce | `x_studio_c360_wc_total` | Decimal / Float |
| Giảm giá WooCommerce | `x_studio_c360_wc_discount` | Decimal / Float |
| Dấu vết đối chiếu đơn | `x_studio_c360_wc_fingerprint` | Text một dòng / Char |
| Mã cổng thanh toán | `x_studio_c360_wc_gateway` | Text một dòng / Char |
| Tên cổng thanh toán | `x_studio_c360_wc_gateway_title` | Text một dòng / Char |
| WooCommerce đã ghi nhận thu tiền | `x_studio_c360_wc_paid` | Checkbox / Boolean |
| Thời điểm WooCommerce ghi nhận thu tiền | `x_studio_c360_wc_paid_at` | Datetime |
| Trạng thái WooCommerce | `x_studio_c360_wc_status` | Text một dòng / Char |

Đơn hàng dùng JSON-2 trực tiếp. Kiểm tra các automation hiện có để báo giá tạo qua API có trạng thái nháp và giữ số tiền gửi sang. Chọn bảng giá hoạt động, thuộc đúng công ty hoặc dùng chung. Tiền tệ bảng giá cần khớp đơn WooCommerce. Cửa hàng hiện dùng **VND, 0 chữ số thập phân, thuế WooCommerce đang tắt**.

Đối chiếu SKU với **Internal Reference** trên biến thể Odoo. Mỗi SKU cần đúng một biến thể bán được, đang hoạt động, thuộc đúng công ty hoặc dùng chung. Nếu có phí giao hàng/phụ phí, cấu hình SKU sản phẩm dịch vụ tương ứng. Nếu có thuế, ánh xạ tax-rate ID WooCommerce sang ID thuế bán hàng Odoo có mức thuế và quy tắc làm tròn phù hợp với giá chưa gồm thuế. Kiểm tra độ chính xác **Product Price** và **Discount** khi đơn chia chiết khấu theo dòng. Hàng đợi báo lỗi đối soát nếu sai số tiền đã làm tròn.

| WooCommerce | Odoo |
| --- | --- |
| Tên billing, email, điện thoại | `res.partner.name`, `email`, `phone`. So email viết thường, điện thoại chuẩn hóa `+84` và trường `mobile` nếu có. |
| Địa chỉ billing của Contact mới | `street`, `street2`, `city`, `zip`, `country_id` tra theo ISO. Contact khớp được dùng lại với dữ liệu địa chỉ đang có. |
| ID đơn nội bộ, mã cửa hàng ổn định | `sale.order.client_order_ref = woocommerce:<store-id>:<id>` |
| Mã đơn hiển thị | `sale.order.origin = WooCommerce #<order-number>` |
| Contact, công ty, bảng giá | `partner_id`, `company_id`, `pricelist_id` |
| SKU, tên, số lượng dòng | `sale.order.line.product_id` tra SKU, `name`, `product_uom_qty` |
| Tiền dòng trước coupon, trước thuế | `price_unit = line_subtotal / quantity`. `discount = 100 × (line_subtotal - line_total) / line_subtotal` nếu subtotal dương. |
| Phí giao hàng, phụ phí và thuế | Dòng dịch vụ có số lượng 1 cho phí. `tax_ids` theo tax-rate ID đã cấu hình. |
| Tổng đơn và tổng chiết khấu chưa thuế | `x_studio_c360_wc_total` và `x_studio_c360_wc_discount`. Kiểm tra `amount_total`, `price_subtotal`, `price_total` và số lượng sau khi tạo. |
| Payment method ID, nhãn và trạng thái WooCommerce | `x_studio_c360_wc_gateway`, `x_studio_c360_wc_gateway_title`, `x_studio_c360_wc_status` |
| Bằng chứng thu tiền | `x_studio_c360_wc_paid` và `x_studio_c360_wc_paid_at` UTC. COD cần thao tác nhân viên **C360 Mobile: Xác nhận đã thu tiền COD**. Cổng khác dùng sự kiện WooCommerce payment complete hoặc thời điểm và mã giao dịch cùng hiện diện. |

Plugin tạo báo giá `draft` cùng các dòng trong một yêu cầu. Thanh toán được lưu dưới dạng thông tin đối soát. Khi số liệu tài chính đổi sau lần gửi, hàng đợi báo lỗi để xử lý thủ công. Xác nhận báo giá, xuất hóa đơn, hạch toán, hủy và hoàn tiền thuộc quy trình nghiệp vụ Odoo.

## 4. Cấu hình WordPress và chuyển luồng

### XAMPP hiện tại · Chỉ bật tư vấn

Automation Rule **C360 Website Consultation** đang dùng model `crm.lead` và Lead kỹ thuật đã archive ID 27, với **Target Record** là `model.browse(27)`. Bốn trường Lead trong mục 2 đã có trên database Education. Rule phản hồi `status=ok` trong lần thử Postman do quản trị viên thực hiện, với Lead ID 28.

1. Mở `C:\xampp\c360-odoo-webhook.secret` bằng Notepad. Dán nguyên URL HTTPS của Inbound Webhook trên một dòng và lưu. Tệp nằm ngoài `htdocs` và repository Git, với quyền đọc giới hạn cho tài khoản máy, quản trị viên và SYSTEM. Khi thay URL, chỉnh tệp này trực tiếp.
2. `wp-config.php` đọc tệp bí mật ở mỗi lần nạp WordPress. URL hợp lệ của đúng tenant Odoo bật `C360_ODOO_CONSULTATION_ENABLED`. `C360_ODOO_ORDERS_ENABLED` được đặt thành `false`. Khi tư vấn Odoo bật, cả khách và người đã đăng nhập dùng handler Odoo của shortcode hiện có. Luồng Frappe tiếp tục phục vụ đơn WooCommerce.
3. Mở [form tư vấn](http://localhost:8080/shopdongho/dang-ky-tu-van-san-pham/) và gửi dữ liệu giả có nhãn TEST. Trong **Công cụ → C360 Odoo**, sao chép mã `wp:<UUID>`. Trạng thái `synced` nghĩa là webhook trả HTTP 200 và `status=ok`. Studio trả trạng thái xử lý, nên cột ID Odoo của mục tư vấn có thể hiện dấu gạch.
4. Trong **Odoo CRM → Leads**, thêm bộ lọc **Mã yêu cầu website bằng** UUID trên. Đối chiếu đúng một Lead và kiểm tra loại Lead, nguồn website, tên, điện thoại chuẩn hóa `+84`, email, sản phẩm, ghi chú và đồng ý tiếp thị. Nếu Lead đã archive, dùng bộ lọc bản ghi đã lưu trữ để tìm.
5. Nếu hàng đợi báo `retry`, đợi thời điểm **Lần chạy tiếp** hoặc dùng **Thử lại** sau khi xử lý nguyên nhân. Cùng UUID được giữ qua mọi lần thử. Với site ít truy cập, gọi `http://localhost:8080/shopdongho/wp-cron.php` sau khi tác vụ đến hạn. Hàng đợi xử lý ở lượt WP-Cron tiếp theo, theo lịch mỗi phút.
6. Để quay lại tư vấn Frappe, lưu tệp bí mật ở trạng thái trống. Lần nạp WordPress tiếp theo sẽ dùng lại handler Frappe hiện có. Các mục đang chờ vẫn nằm trong hàng đợi Odoo để đối soát.

### Cấu hình tổng quát cho môi trường khác

Đặt cấu hình trước dòng nạp WordPress trong `wp-config.php` hoặc trong tệp cấu hình riêng ngoài webroot được nạp từ đó. Cấp URL webhook và API key qua cấu hình riêng có giới hạn quyền đọc.

```php
define( 'C360_ODOO_URL', 'https://edu-crm-uit-360cellphones.odoo.com' );
define( 'C360_ODOO_WEBHOOK_URL', getenv( 'C360_ODOO_WEBHOOK_URL' ) ?: '' );
define( 'C360_ODOO_API_KEY', getenv( 'C360_ODOO_API_KEY' ) ?: '' );
define( 'C360_ODOO_DATABASE', '' ); // Tên database nếu cần header X-Odoo-Database.
define( 'C360_ODOO_COMPANY_ID', 0 ); // Điền ID số đã xác minh.
define( 'C360_ODOO_PRICELIST_ID', 0 ); // Điền ID số của bảng giá VND đã xác minh.
define( 'C360_ODOO_STORE_ID', 'shopdongho' ); // Giữ ổn định sau khi chuyển luồng.
define( 'C360_ODOO_SHIPPING_SKU', '' ); // Điền khi có phí giao hàng.
define( 'C360_ODOO_FEE_SKU', '' ); // Điền khi có phụ phí.
define( 'C360_ODOO_TAX_MAP', array() ); // Woo tax-rate ID => Odoo sale-tax ID.
define( 'C360_ODOO_CONSULTATION_ENABLED', false );
define( 'C360_ODOO_ORDERS_ENABLED', false );
```

1. Sao lưu database và cấu hình ngoài repository. Chép thư mục plugin vào `C:\xampp\htdocs\shopdongho\wp-content\plugins\c360-odoo`. Kích hoạt **CellphoneS C360 Odoo Integration** với hai cờ đang tắt. Giữ plugin trang chủ đang chạy.
2. Làm cấu hình Studio cho **Lead** trước. Sau khi quản trị viên duyệt đích thử và dữ liệu giả, bật `C360_ODOO_CONSULTATION_ENABLED`. Plugin dùng lại shortcode và thay handler tư vấn Frappe trong lúc cờ bật. Gửi một form và đối chiếu Lead trong Odoo.
3. Cấu hình Sales và chạy **Kiểm tra trường JSON-2**. Khi chuyển đơn, đặt hai webhook Frappe `order.created` và `order.updated` sang **Paused**, tắt plugin Frappe **CellphoneS C360 WooCommerce**, rồi bật `C360_ODOO_ORDERS_ENABLED`. Plugin Odoo sẽ cung cấp lại kiểm tra số điện thoại và thao tác xác nhận COD.
4. Xem **Công cụ → C360 Odoo**. WP-Cron lên lịch mỗi phút, lấy tối đa một mục đến hạn cho mỗi luồng. Với site ít truy cập, có thể gọi `http://localhost:8080/shopdongho/wp-cron.php` theo lịch hệ điều hành. Kiểm tra trang WordPress có thể gọi WP-Cron bằng địa chỉ cài đặt hiện tại.
5. Quay lui từng luồng bằng cách đặt cờ tương ứng về `false`. Với đơn hàng, kích hoạt lại plugin Frappe WooCommerce và khôi phục trạng thái webhook cũ khi cần. Plugin Odoo giữ hàng đợi khi tắt. Đối chiếu các mục đang chờ trước khi chạy lại tới bất kỳ đích nào.

## 5. Vận hành và đối soát

- **Pending / retry.** Lỗi mạng, giới hạn API và lỗi máy chủ tạm thời được thử lại với khoảng cách tăng dần tới một giờ, tối đa 8 lần tính cả lần đầu. Công cụ hiển thị số lần thử, mã lỗi và ID báo giá nếu đã biết.
- **Failed.** Sửa SKU, quyền, schema hoặc dữ liệu nguồn rồi bấm **Thử lại**. Nếu có báo giá nhưng số liệu lệch, dùng ID Odoo để kiểm tra từng dòng và tổng tiền. Muốn đưa một đơn cũ vào hàng đợi, chọn **C360 Odoo: Đồng bộ đơn hàng** trong thao tác của đơn. Đơn mới tự vào hàng đợi qua checkout cổ điển hoặc Checkout Block.
- **Lead trùng.** WordPress lưu một payload cho mỗi UUID. Rule khóa theo Lead kỹ thuật khi đối chiếu và tạo. Hai yêu cầu độc lập của cùng một khách có hai UUID riêng.
- **Contact hoặc đơn trùng.** WordPress xử lý tuần tự trên cùng site và tra lại Odoo trước mỗi lần tạo. Nhiều hồ sơ khớp, thông tin mâu thuẫn, Contact đã archive hoặc nhiều đơn cùng mã đều dừng để rà soát. JSON-2 dùng một giao dịch cho mỗi cuộc gọi. Contact có thể đã được tạo nếu bước sau gặp lỗi và sẽ được tìm lại. Hàng đợi một site giảm nguy cơ trùng, còn các hệ thống ghi đồng thời vào Odoo cần quy tắc chống trùng riêng. [Odoo 20 JSON-2 transactions](https://www.odoo.com/documentation/20.0/developer/reference/external_api.html#transaction)
- Payload tư vấn được xóa khỏi hàng đợi khi webhook xác nhận thành công. Yêu cầu chưa gửi vẫn nằm trong database WordPress và được bảo vệ theo quy trình sao lưu dữ liệu khách hàng. Trang quản trị chỉ hiện mã và trạng thái.
