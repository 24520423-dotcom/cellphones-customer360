# Tích hợp website CellphoneS với Odoo Education 20 · A8 và B6

Mã WordPress nằm trong [c360-odoo](../../integrations/wordpress/c360-odoo/). Mã Automation Rule nằm trong [consultation-studio.py](../../integrations/odoo/consultation-studio.py). Xem thêm [kiến trúc và luồng dữ liệu](odoo-website-plan.md) và [biên bản nghiệm thu](../testing/odoo-website-validation.md).

## 1. Kiểm tra database thực tế

Mở [tài liệu API của database Education](https://edu-crm-uit-360cellphones.odoo.com/doc) trong phiên đăng nhập. Xác minh các phương thức, trường kỹ thuật, kiểu dữ liệu và quyền trên chính database này. Phiên bản công khai đã xác nhận là 20.0+e. Quyền dùng JSON-2 còn phụ thuộc gói Odoo và tài khoản tích hợp. [Odoo 20 External JSON-2 API](https://www.odoo.com/documentation/20.0/developer/reference/external_api.html)

| Model | Phương thức | Trường chuẩn cần kiểm tra |
| --- | --- | --- |
| `crm.lead` | ORM trong webhook `search`, `create`, `write` | `active`, `name`, `type`, `contact_name`, `phone`, `email_from`, `description`, `source_id`, `company_id`, `team_id`, `user_id` |
| `res.partner` | `fields_get`, `search_read`, `create` | `id`, `name`, `email`, `phone`, `active`, `street`, `street2`, `city`, `zip`, `country_id` |
| `res.country` | `fields_get`, `search_read` | `id`, `code` |
| `product.product` | `fields_get`, `search_read` | `id`, `default_code`, `active`, `sale_ok`, `company_id`, `type` |
| `product.pricelist` | `fields_get`, `search_read` | `id`, `active`, `currency_id`, `company_id` |
| `res.currency` | `fields_get`, `search_read` | `id`, `name`, `rounding` |
| `sale.order` | `fields_get`, `search_read`, `create(vals_list)`, `write(ids, vals)` | `id`, `partner_id`, `order_line`, `client_order_ref`, `origin`, `company_id`, `pricelist_id`, `currency_id`, `amount_total`, `state` |
| `sale.order.line` | `fields_get`, `search_read`, tạo qua `sale.order.order_line` | `id`, `order_id`, `product_id`, `name`, `product_uom_qty`, `price_unit`, `discount`, `tax_ids`, `price_subtotal`, `price_total` |

Dùng tài khoản riêng có API key giới hạn thời hạn. Cấp quyền đọc các model đơn hàng, tạo Contact, tạo báo giá và dòng báo giá, cập nhật báo giá của cửa hàng. Cấp quyền đúng công ty và bảo đảm record rules cho tài khoản đọc được Contact hiện có, kể cả hồ sơ đã lưu trữ, cùng báo giá do tài khoản tạo. Kiểm tra CRM, Sales, Contacts và Studio. Nút **Công cụ → C360 Odoo → Kiểm tra trường và quyền JSON-2** dùng `fields_get` và `has_access(operation)` để kiểm tra schema và quyền cấp model bằng thao tác chỉ đọc. Việc đối chiếu bản ghi thật vẫn cần kiểm tra record rules và phạm vi công ty.

## 2. Cấu hình Studio cho tư vấn

1. Preflight đã xác nhận Lead kỹ thuật ID 27 và Lead đã nghiệm thu ID 29 cùng gắn với nguồn UTM **Website WordPress** và đều có nhóm bán hàng. Trên môi trường mới, gán nguồn này vào Lead kỹ thuật. Giữ tên website CellphoneS, logo và giao diện WordPress.
2. Đối chiếu bốn trường đã tạo trên **Lead** (`crm.lead`) với tên kỹ thuật do Studio sinh trong database Education.

   | Nhãn | Tên kỹ thuật | Kiểu |
   | --- | --- | --- |
   | Mã yêu cầu website | `x_studio_ma_yeu_cau_website` | Text một dòng / Char |
   | Sản phẩm quan tâm | `x_studio_san_pham_quan_tam` | Text một dòng / Char |
   | Đồng ý tiếp thị | `x_studio_dong_y_tiep_thi` | Checkbox / Boolean |
   | Khóa xử lý webhook | `x_studio_khoa_xu_ly_webhook` | Checkbox / Boolean, mặc định False |

3. Trên môi trường mới, tạo Lead kỹ thuật **C360 Website Webhook**. Gán nguồn UTM, công ty, người phụ trách và nhóm bán hàng. Để trống mã yêu cầu website, lưu rồi **Archive** Lead. Môi trường Education hiện dùng Lead kỹ thuật ID 27.
4. Tạo Automation Rule **C360 Website Consultation**, model **Lead** (`crm.lead`), trigger **On webhook** hoặc **On webhook event**. Nhập `model.browse(ID_LEAD_KY_THUAT)` ở **Target Record**, thay phần giữ chỗ bằng ID số. Để **Apply on** trống. Thêm đúng một action **Execute Code** với nội dung [consultation-studio.py](../../integrations/odoo/consultation-studio.py). Tắt **Log Calls** khi nhận thông tin khách. Lưu URL webhook vào cấu hình riêng của WordPress vì URL chứa mã truy cập. [Odoo 20 Studio Automation Rules](https://www.odoo.com/documentation/20.0/applications/studio/automated_actions.html) · [Odoo 20 webhook controller](https://raw.githubusercontent.com/odoo/odoo/20.0/addons/base_automation/controllers/main.py)

| Form WordPress | Odoo Lead |
| --- | --- |
| `source_record_id` dạng `wp:<UUID>` | `x_studio_ma_yeu_cau_website`. Tìm cả Lead đã archive trước khi tạo. |
| `customer_name`, `phone_number`, `email` | `contact_name`, `phone` chuẩn hóa `+84`, `email_from` viết thường |
| `interested_product` | `x_studio_san_pham_quan_tam` và tiêu đề `name` |
| `consultation_note` | `description`, mã hóa ký tự HTML và giữ xuống dòng |
| `marketing_consent` | `x_studio_dong_y_tiep_thi`, mặc định False |
| Nguồn website, nhóm bán hàng | `type=lead`. Lấy `source_id` (**Website WordPress**), `company_id`, `team_id` và `user_id` từ Lead kỹ thuật. |
| Điều phối yêu cầu gửi lại | Automation Rule đổi giá trị `x_studio_khoa_xu_ly_webhook` trên Lead kỹ thuật trước khi tra UUID. Trường này dùng nội bộ trong Odoo. |

Giữ shortcode `[c360_consultation_form]` và thuộc tính `product_id`. Form có nonce, honeypot, giới hạn 10 lượt/IP với thời hạn một giờ kể từ lần đếm gần nhất. Bỏ qua cache toàn trang cho mọi trang có form để mỗi lần mở có UUID riêng. Website báo tiếp nhận sau khi lưu vào hàng đợi. Sau khi webhook trả `status=ok`, đối chiếu Lead trong Odoo theo mã yêu cầu.

## 3. Cấu hình Studio cho WooCommerce

Trên Odoo Education, `sale.order/fields_get` đã xác nhận tên kỹ thuật và kiểu dữ liệu sau cho tab **Thông tin đơn hàng WooCommerce** trên **Sales Order** (`sale.order`). Khi cấu hình môi trường khác, dùng đúng các tên kỹ thuật này.

| Nhãn | Tên kỹ thuật | Kiểu |
| --- | --- | --- |
| Khóa đồng bộ đơn hàng | `x_studio_khoa_ong_bo_on_hang` | Text một dòng / Char, giữ trống cho đơn ngoài tích hợp |
| Tổng WooCommerce | `x_studio_tong_woocommerce` | Decimal / Float |
| Giảm giá WooCommerce | `x_studio_giam_gia_woocommerce` | Decimal / Float |
| Dấu vết đối chiếu đơn | `x_studio_dau_vet_oi_chieu_on` | Text một dòng / Char |
| Mã cổng thanh toán | `x_studio_ma_cong_thanh_toan` | Text một dòng / Char |
| Tên cổng thanh toán | `x_studio_ten_cong_thanh_toan` | Text một dòng / Char |
| WooCommerce đã ghi nhận thu tiền | `x_studio_woocommerce_a_ghi_nhan_thu_tien` | Checkbox / Boolean |
| Thời điểm WooCommerce ghi nhận thu tiền | `x_studio_thoi_iem_woocommerce_ghi_nhan_thu_tien` | Datetime |
| Trạng thái WooCommerce | `x_studio_trang_thai_woocommerce` | Text một dòng / Char |

Đơn hàng dùng JSON-2 trực tiếp. Kiểm tra các automation hiện có để báo giá tạo qua API có trạng thái nháp và giữ số tiền gửi sang. Chọn bảng giá hoạt động, thuộc đúng công ty hoặc dùng chung. Tiền tệ bảng giá cần khớp đơn WooCommerce. Cửa hàng hiện dùng **VND, 0 chữ số thập phân, thuế WooCommerce đang tắt**.

Đối chiếu với [bộ dữ liệu Linh và biên bản SKU A8](odoo-a8-b6-reconciliation.md). **Internal Reference** là SKU chính xác của biến thể WooCommerce, kể cả chữ hoa/thường. Mỗi SKU bán được cần đúng một biến thể Odoo đang hoạt động, thuộc công ty phù hợp hoặc dùng chung. Nếu có phí giao hàng/phụ phí, cấu hình SKU sản phẩm dịch vụ tương ứng. Nếu có thuế, ánh xạ tax-rate ID WooCommerce sang ID thuế bán hàng Odoo có mức thuế và quy tắc làm tròn phù hợp với giá chưa gồm thuế. Kiểm tra độ chính xác **Product Price** và **Discount** khi đơn chia chiết khấu theo dòng. Hàng đợi báo lỗi đối soát nếu sai số tiền đã làm tròn.

**Thuế trên Education.** Công ty ID 1 và hai SKU demo đặt thuế bán mặc định là GTGT 10% (ID 26), tính ngoài giá và làm tròn theo dòng. WooCommerce XAMPP đang tắt thuế và có 0 tax rate, nên cấu hình `C360_ODOO_TAX_MAP` hiện để rỗng. Dòng không có thuế gửi lệnh `tax_ids: [[6, 0, []]]` để xóa thuế mặc định trên báo giá tích hợp. Ca nghiệm thu phải kiểm tra thuế Odoo bằng 0, tiền trước thuế bằng tổng và tổng khớp WooCommerce. Nếu Odoo tự thêm thuế, hàng đợi báo lỗi đối soát. S00001 là đơn tham chiếu cho cách tính GTGT, với tổng trước thuế 18.990.000 ₫, thuế 1.899.000 ₫ và tổng 20.889.000 ₫. [Cách tính thuế của Odoo](https://www.odoo.com/documentation/20.0/applications/finance/accounting/taxes/tax_computation.html)

| WooCommerce | Odoo |
| --- | --- |
| Tên billing, email, điện thoại | `res.partner.name`, `email`, `phone`. Dùng lại Contact theo email đã cắt khoảng trắng và viết thường. Điện thoại chuẩn hóa `+84` là thông tin liên lạc khi tạo Contact mới. |
| Địa chỉ billing của Contact mới | `res.partner.street`, `street2`, `city`, `zip`, `country_id` tra theo ISO. Khi dùng lại Contact, Odoo lấy địa chỉ hóa đơn và giao hàng từ Contact. WooCommerce giữ điện thoại và địa chỉ đã nhập ở checkout. |
| Mã đơn WooCommerce hiển thị, lấy từ `get_order_number()` | `sale.order.client_order_ref = WC-<order_number>`. Ví dụ số đơn hiển thị `1234` tạo tham chiếu `WC-1234`. |
| ID đơn nội bộ, mã cửa hàng ổn định | `sale.order.x_studio_khoa_ong_bo_on_hang = woocommerce:<store-id>:<id>`, trùng khóa trong hàng đợi WordPress |
| Mã đơn hiển thị trong nguồn đơn | `sale.order.origin = WooCommerce #<order_number>` |
| Contact, công ty, bảng giá, tiền tệ | `sale.order.partner_id`, `company_id`, `pricelist_id`. `currency_id` theo bảng giá và phải khớp tiền tệ WooCommerce. |
| SKU, tên, số lượng dòng | `sale.order.line.product_id` tra SKU, `name`, `product_uom_qty` |
| Tiền dòng trước coupon, trước thuế | `price_unit = line_subtotal / quantity`. `discount = 100 × (line_subtotal - line_total) / line_subtotal` nếu subtotal dương. |
| Phí giao hàng, phụ phí và thuế | Dòng dịch vụ có số lượng 1, SKU từ `C360_ODOO_SHIPPING_SKU` hoặc `C360_ODOO_FEE_SKU`. Dòng phí bằng 0 và thuế bằng 0 được bỏ qua. `tax_ids` theo tax-rate ID đã cấu hình. |
| Tổng thanh toán WooCommerce và chiết khấu trước thuế | `x_studio_tong_woocommerce` lưu tổng có thuế nếu WooCommerce đã tính thuế. `x_studio_giam_gia_woocommerce` lưu chiết khấu trước thuế. Kiểm tra `amount_total`, `price_subtotal`, `price_total` và số lượng. Khi tạo hoặc thử lại báo giá nháp đã liên kết bằng khóa kỹ thuật, đối chiếu cả `product_id` của từng dòng. |
| Dữ liệu tài chính của đơn đã đặt | `x_studio_dau_vet_oi_chieu_on` lưu SHA-256 của tiền tệ, tổng, chiết khấu và dữ liệu tài chính theo dòng. Giá trị được tính lại để phát hiện thay đổi khi gửi lại. |
| Payment method ID, nhãn và trạng thái WooCommerce | `x_studio_ma_cong_thanh_toan`, `x_studio_ten_cong_thanh_toan`, `x_studio_trang_thai_woocommerce` |
| Bằng chứng thu tiền | `x_studio_woocommerce_a_ghi_nhan_thu_tien` và `x_studio_thoi_iem_woocommerce_ghi_nhan_thu_tien` UTC. COD cần thao tác nhân viên **C360 Mobile: Xác nhận đã thu tiền COD**. Cổng khác dùng sự kiện WooCommerce payment complete hoặc thời điểm và mã giao dịch cùng hiện diện. |

Plugin tạo báo giá `draft` cùng các dòng trong một yêu cầu. Khi nghiệm thu A8b, kiểm tra Contact, dòng sản phẩm, phí giao hàng, số tiền và mã tham chiếu rồi dùng **Confirm** trong Odoo để chuyển sang đơn bán. Đối chiếu lại `state=sale` cùng ID và kiểm tra COD vẫn chưa thu. Xác nhận báo giá và ghi nhận thanh toán là hai thao tác riêng. Plugin đồng bộ bằng chứng thu tiền từ WooCommerce. Khi số liệu tài chính đổi sau lần gửi, hàng đợi báo lỗi để xử lý thủ công.

## 4. Cấu hình WordPress và chuyển luồng

### XAMPP hiện tại · Tư vấn và đơn WooCommerce

Automation Rule **C360 Website Consultation** đang dùng model `crm.lead` và Lead kỹ thuật đã archive ID 27, với **Target Record** là `model.browse(27)`. Bốn trường Lead trong mục 2 đã có trên database Education. Lead ID 29 là ca WordPress đã nghiệm thu. Lead ID 28 là ca Postman do quản trị viên thực hiện.

1. Mở `C:\xampp\c360-odoo-webhook.secret` bằng Notepad. Dán nguyên URL HTTPS của Inbound Webhook trên một dòng và lưu. Tệp nằm ngoài `htdocs` và repository Git, với quyền đọc giới hạn cho tài khoản máy, quản trị viên và SYSTEM. Khi thay URL, chỉnh tệp này trực tiếp.
2. `wp-config.php` đọc cấu hình cục bộ ngoài webroot. URL webhook hợp lệ của đúng tenant bật `C360_ODOO_CONSULTATION_ENABLED` cho cả khách và người đã đăng nhập. Tệp `C:\xampp\c360-odoo-preflight.secret.json` chứa các khóa cấu hình `api_key`, `database`, `company_id`, `pricelist_id`, `shipping_sku` và `fee_sku` nếu dùng phí riêng. Giá trị đã nghiệm thu là Company **1**, Pricelist **2**, `shipping_sku=WC-SHIPPING` và Store ID `shopdongho`. `C360_ODOO_ORDERS_ENABLED` đang bật. Hai webhook WooCommerce Frappe ở trạng thái Paused và plugin tích hợp đơn Frappe đã được vô hiệu hóa. [Nghiệm thu thực tế đơn #525](../testing/odoo-website-validation.md#nghiệm-thu-thực-tế-đơn-woocommerce-525)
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

1. Sao lưu cấu hình và ghi trạng thái các webhook, plugin và hàng đợi trong thư mục riêng ngoài webroot và Git. Chép thư mục plugin vào `C:\xampp\htdocs\shopdongho\wp-content\plugins\c360-odoo`. Kích hoạt **CellphoneS C360 Odoo Integration** với hai cờ đang tắt trên môi trường mới.
2. Làm cấu hình Studio cho **Lead** trước. Sau khi quản trị viên duyệt đích thử và dữ liệu giả, bật `C360_ODOO_CONSULTATION_ENABLED`. Plugin dùng lại shortcode và thay handler tư vấn Frappe trong lúc cờ bật. Gửi một form và đối chiếu Lead trong Odoo.
3. Giữ cờ đơn Odoo ở `false` trong khi đối chiếu Contact, toàn bộ SKU có thể bán, SKU dịch vụ, thuế và bảng giá. Chạy **Kiểm tra trường và quyền JSON-2** trong **Công cụ → C360 Odoo** và đối chiếu thử số tiền checkout.
4. Tại thời điểm đã thống nhất, tạm khóa gửi checkout. Kiểm tra hàng đợi Odoo và các tác vụ gửi WooCommerce Webhooks trong Action Scheduler và WP-Cron. Chờ tác vụ đang chạy hoàn tất và ghi mã đơn cuối cùng. Đặt `order.created` và `order.updated` Frappe sang **Paused**, vô hiệu hóa plugin **CellphoneS C360 WooCommerce**, rồi bật `C360_ODOO_ORDERS_ENABLED`.
5. Kiểm tra trong phiên WordPress mới rằng hai hook checkout Odoo đã đăng ký, hai webhook Frappe đã Paused và form tư vấn Odoo vẫn hoạt động. Kiểm tra mốc đơn và mở lại checkout. Theo dõi hàng đợi trong **Công cụ → C360 Odoo**. WP-Cron lấy tối đa một mục tới hạn cho mỗi luồng mỗi phút. Với site ít truy cập, có thể gọi `http://localhost:8080/shopdongho/wp-cron.php` theo lịch hệ điều hành.
6. Nghiệm thu một đơn mới với mã tham chiếu và Contact, kiểm tra gửi lại cùng đơn, rồi đối chiếu trạng thái sau khi người phụ trách dùng **Confirm**. [Biên bản kiểm thử mô phỏng và thực tế](../testing/odoo-website-validation.md)

## 5. Vận hành và đối soát

- **Pending / retry.** Lỗi mạng, giới hạn API và lỗi máy chủ tạm thời được thử lại với khoảng cách tăng dần tới một giờ, tối đa 8 lần tính cả lần đầu. Công cụ hiển thị số lần thử, mã lỗi và ID báo giá nếu đã biết.
- **Failed.** Sửa SKU, quyền, schema hoặc dữ liệu nguồn rồi bấm **Thử lại**. Nếu có báo giá nhưng số liệu lệch, dùng ID Odoo để kiểm tra từng dòng và tổng tiền. Muốn đưa một đơn cũ vào hàng đợi, chọn **C360 Odoo: Đồng bộ đơn hàng** trong thao tác của đơn. Đơn mới tự vào hàng đợi qua checkout cổ điển hoặc Checkout Block.
- **Lead trùng.** WordPress lưu một payload cho mỗi UUID. Rule khóa theo Lead kỹ thuật khi đối chiếu và tạo. Hai yêu cầu độc lập của cùng một khách có hai UUID riêng.
- **Contact hoặc đơn trùng.** WordPress xử lý tuần tự trên cùng site và tra lại Odoo trước mỗi lần tạo. Thiếu email hợp lệ, nhiều Contact cùng email, Contact chỉ còn bản ghi đã lưu trữ hoặc báo giá có mã `WC-` nhưng thiếu khóa liên kết đều dừng để rà soát. Đơn lịch sử đã lưu khóa cũ ngay trong Customer Reference được tìm lại theo khóa cũ và giữ nguyên mã lịch sử. JSON-2 dùng một giao dịch cho mỗi cuộc gọi. Contact có thể đã được tạo nếu bước sau gặp lỗi và sẽ được tìm lại. Hàng đợi một site giảm nguy cơ trùng, còn các hệ thống ghi đồng thời vào Odoo cần quy tắc chống trùng riêng. [Odoo 20 JSON-2 transactions](https://www.odoo.com/documentation/20.0/developer/reference/external_api.html#transaction)
- Payload tư vấn được xóa khỏi hàng đợi khi webhook xác nhận thành công. Yêu cầu chưa gửi vẫn nằm trong database WordPress và được bảo vệ theo quy trình sao lưu dữ liệu khách hàng. Trang quản trị chỉ hiện mã và trạng thái.

## 6. Rollback luồng đơn hàng

1. Tạm khóa checkout. Ghi mốc đơn WooCommerce và rà các mục `pending`, `retry`, `failed` của Odoo, tác vụ webhook đang chạy và những đơn đã đến Odoo sau cutover. Đối chiếu `WC-{order_number}`, khóa kỹ thuật và ID Odoo để xác định đích xử lý của từng đơn.
2. Tắt `C360_ODOO_ORDERS_ENABLED`. Giữ cờ tư vấn hiện hành. Xử lý các mục đơn đang chờ và các đơn đã ghi sang Odoo trước khi bật lại luồng cũ. Đơn #525 đã có trên Odoo, cần giữ liên kết này khi xử lý các cập nhật về sau để tránh tạo bản ghi Frappe từ `order.updated`.
3. Kích hoạt lại plugin **CellphoneS C360 WooCommerce** và khôi phục trạng thái đã ghi của webhook `order.created` và `order.updated`. Dùng bản sao cấu hình ngoài webroot nếu cần, sau khi đối chiếu các sửa đổi cấu hình website phát sinh sau cutover.
4. Trong phiên WordPress mới, kiểm tra Frappe là đích duy nhất của đơn WooCommerce, tư vấn Odoo vẫn hoạt động, các mục đang chờ đã được đối soát và các tác vụ lịch sử không bị đưa vào hàng đợi lại. Mở lại checkout sau khi kiểm tra đạt.

Bản sao cấu hình XAMPP, trạng thái trước và sau chuyển luồng cùng trình tự rollback thực tế được lưu ngoài webroot tại `C:\xampp\c360-order-cutover-20261210-212508-de2a2dd8`. Quy trình này giữ lịch sử đơn và không yêu cầu khôi phục toàn bộ database.
