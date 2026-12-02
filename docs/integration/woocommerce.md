# CV11 · Đồng bộ đơn WooCommerce

CV11 nhận đơn từ một cửa hàng WooCommerce dùng VND trên mỗi Frappe site. Mã đơn ổn định là `woocommerce:<id>` với `id` lấy từ WooCommerce REST payload. Đổi tên Customer Order trong Frappe vẫn giữ mã đối chiếu.

## Cài đặt

1. Đưa code app `cellphones_c360` vào Bench trên site thử nghiệm. Từ thư mục Bench, đồng bộ DocType và khởi động lại các tiến trình phục vụ site theo cách triển khai hiện có.

   ```bash
   bench --site <site> reload-doc cellphones_customer_360 doctype customer_order
   ```

2. Tạo một System User đang bật với role **C360 WooCommerce Integration**. Role này đọc và tạo trên Customer Order, C360 Source Record và C360 Customer. Cấu hình hai khóa sau trong `sites/<site>/site_config.json`, giữ các khóa cấu hình hiện có.

   ```json
   {
     "c360_woocommerce_integration_user": "woocommerce-integration@example.test",
     "c360_woocommerce_webhook_secret": "<chuỗi hex ngẫu nhiên 64 ký tự>"
   }
   ```

   Dùng cùng secret ngẫu nhiên cho kết nối này ở cả hai đầu. Giữ secret trong cấu hình site và WooCommerce. Endpoint nhận HTTPS và kiểm chữ ký trước khi dùng tài khoản tích hợp. Plugin dùng chữ ký WooCommerce nên chỉ cần cấu hình URL ở WordPress.

3. Chép thư mục [c360-woocommerce](../../integrations/wordpress/c360-woocommerce/) vào `wp-content/plugins/` và kích hoạt **CellphoneS C360 WooCommerce**. Thêm vào `wp-config.php` trước dòng kết thúc phần chỉnh sửa.

   ```php
   define( 'C360_WOOCOMMERCE_WEBHOOK_URL', 'https://crm.example.test/api/method/cellphones_c360.api.woocommerce.order_created' );
   ```

4. Trong **WooCommerce → Settings → Advanced → Webhooks**, thêm **Order created** và **Order updated**. Chọn **Active** và **WP REST API v3**. Dùng cùng URL ở bước 3 và secret ở bước 2 cho cả hai webhook. Khi lưu lần đầu, plugin ký ping kiểm tra kết nối. [Mã nguồn WooCommerce về chữ ký và ping](https://github.com/woocommerce/woocommerce/blob/trunk/plugins/woocommerce/includes/class-wc-webhook.php)

## Thử một đơn

1. Trên WooCommerce thử nghiệm, đặt một đơn VND bằng COD, có một sản phẩm thực, chọn giao hàng, điền tên và thông tin liên hệ thử hợp lệ. Chờ WooCommerce chạy tác vụ gửi webhook. Xem **WooCommerce → Status → Logs** với nguồn `webhooks-delivery`. Kết quả tạo mới là HTTP 200 và `message.status = created`.
2. Mở Customer Order theo mã trong `message.order`. Kiểm tra hồ sơ khách, dòng sản phẩm, kênh Website, mã `woocommerce:<id>`, phương thức COD, Delivery, trạng thái Draft/Unpaid và `paid_at` trống. Đối chiếu số tiền WooCommerce trong **WooCommerce Grand Total** và giá trị hàng trong **Total Amount**.
3. Trên site thử nghiệm, gửi lại cùng POST với nguyên body, `Content-Type: application/json`, `X-WC-Webhook-Topic: order.created` và chữ ký gốc. Kết quả là HTTP 200, `message.status = replay` và cùng mã Customer Order. Thay đổi một byte trong body nhưng giữ chữ ký cũ để kiểm tra HTTP 403. Log có dữ liệu thanh toán và liên hệ của đơn nên chỉ dùng đơn giả khi sao chép yêu cầu thử.
4. Nếu nhận `needs_review`, mở C360 Source Record theo `message.source_document` và xử lý liên kết bằng luồng Customer Intake. Sau khi resolve, gửi lại POST gốc để tạo đơn. Phản hồi `needs_review` là HTTP 200 để WooCommerce ghi nhận đã chuyển giao; bước gửi lại do người vận hành thực hiện.

## Quy tắc mapping

| Dữ liệu WooCommerce | Dữ liệu Frappe |
| --- | --- |
| Tên, điện thoại và email trong billing | Customer Intake với nguồn Website. Yêu cầu tên và ít nhất một kênh liên hệ hợp lệ. |
| Ngày tạo tại cửa hàng | Ngày đơn theo phần ngày trong `date_created`. |
| Trạng thái và giờ nguồn | Các trường WooCommerce ghi trạng thái đơn, thanh toán, phương thức và mốc giờ UTC. Sự kiện gửi lại hoặc đến trễ giữ nguyên trạng thái mới hơn. |
| `cod` | COD. Cổng khác cần chọn phương thức trong Frappe. Tất cả đơn mới bắt đầu ở Draft/Unpaid. |
| Shipping lines | Pickup nếu mọi dòng dùng local pickup. Có dòng giao hàng thì dùng Delivery; không có dòng thì để trống. |
| SKU, tên, số lượng, `line_items[].total` | SKU hoặc product ID khi thiếu SKU. Đơn giá bằng tiền hàng sau chiết khấu, trước thuế, chia số lượng. Controller áp dụng độ chính xác tiền tệ của site khi tính thành tiền. |
| `total` | WooCommerce Grand Total, gồm các khoản ở cấp đơn như phí vận chuyển và thuế. Total Amount của C360 vẫn là tổng các dòng sản phẩm. |

Customer Intake tiếp tục xử lý hồ sơ cần xác minh. Webhook có chữ ký cập nhật các trường nguồn WooCommerce. Quy trình giao nhận, thanh toán và Loyalty trong CRM dùng trạng thái nghiệp vụ Customer Order. Với COD, tác vụ **C360 Mobile: Xác nhận đã thu tiền COD** trên đơn WooCommerce gửi xác nhận thu tiền.
