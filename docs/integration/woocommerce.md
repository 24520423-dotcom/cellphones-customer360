# CV11 · Đồng bộ đơn WooCommerce

CV11 nhận đơn từ một cửa hàng WooCommerce dùng VND trên mỗi Frappe site. Mã đơn ổn định là `woocommerce:<id>` với `id` lấy từ WooCommerce REST payload. Đổi tên Customer Order trong Frappe vẫn giữ mã đối chiếu.

## Cài đặt

1. Đưa code app `cellphones_c360` vào Bench trên site thử nghiệm. Từ thư mục Bench, đồng bộ DocType và khởi động lại các tiến trình phục vụ site theo cách triển khai hiện có.

   ```bash
   bench --site <site> migrate
   bench --site <site> clear-cache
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
4. Nếu nhận `needs_review`, mở C360 Source Record theo `message.source_document`. Đơn đã được lưu ở trạng thái **Awaiting Identity**. Chọn **Resolve Identity** và xác minh hồ sơ. CRM tự tạo đơn trong cùng yêu cầu, hiển thị **Synced** và cung cấp nút **View Customer Order** cho người được quyền đọc đơn.
5. Nếu CRM đã liên kết hồ sơ nhưng báo **Sync Failed**, đọc nguyên nhân hiển thị, xử lý lỗi và chọn **Process Pending Order**. Nút này yêu cầu quyền sửa cả Source Record lẫn hồ sơ Customer. CRM tạo đơn bằng tài khoản tích hợp đã cấu hình. Xử lý lại giữ nguyên một Customer Order cho mỗi WooCommerce Reference.

## Xử lý đơn từ phiên bản cũ

Source Record cũ có thể đã **Linked** và hiển thị **Awaiting Webhook**. Dùng chức năng gửi lại của WooCommerce với webhook **Order updated** đã cấu hình để gửi bản hiện hành của đơn đã tồn tại. Nếu vận hành WordPress qua CLI, dùng `WC_Webhook::deliver($order_id)` trên đúng webhook đang hoạt động để WooCommerce lấy và ký payload của đơn. Đối chiếu danh tính, WooCommerce Reference và tổng tiền sau khi nhận. Thao tác gửi lại dùng dữ liệu đã có của đơn, không cần thay đổi thanh toán hoặc giao nhận.

## Lưu trữ và xử lý sự kiện

CRM lưu bản chuẩn hóa trong DocType nội bộ **C360 Pending Order**, gồm các dòng sản phẩm, số tiền, phương thức, trạng thái nguồn và mốc thời gian. Payload nội bộ không chứa thông tin liên hệ từ billing, chữ ký, thông tin đăng nhập hay dữ liệu giao dịch thanh toán. Desk hiển thị trạng thái đồng bộ, nhóm lỗi và liên kết đơn theo quyền đọc. Một lần tạo đơn thất bại được hoàn tác về savepoint, giữ nguyên liên kết danh tính và dữ liệu đơn để xử lý lại.

Khi đơn còn chờ, sự kiện có mốc cập nhật mới hơn có thể thay thế nội dung đã lưu. Sự kiện cùng giây chỉ có thể cập nhật bước tiến hợp lệ của trạng thái nguồn hoặc thanh toán, vì WooCommerce không cung cấp thứ tự chi tiết hơn trong payload. Sau khi CRM tạo đơn, webhook chỉ cập nhật các trường trạng thái WooCommerce trên Customer Order. CRM giữ Paid khi nhận bản Unpaid và hỗ trợ chuyển sang Refunded theo nguồn.

## Hoàn nguyên

Hoàn nguyên commit ứng dụng, triển khai lại mã trước đó, xóa cache site và khởi động lại các tiến trình Frappe. Giữ bảng đơn chờ và các đơn đã nhập để có thể triển khai lại và đối chiếu theo WooCommerce Reference. Khi cần phục hồi cả database, xác định thời điểm sao lưu và các giao dịch phát sinh sau thời điểm đó trước khi áp dụng bản sao.

## Quy tắc mapping

| Dữ liệu WooCommerce | Dữ liệu Frappe |
| --- | --- |
| Tên, điện thoại và email trong billing | Customer Intake với nguồn Website. Yêu cầu tên và ít nhất một kênh liên hệ hợp lệ. |
| Ngày tạo tại cửa hàng | Ngày đơn theo phần ngày trong `date_created`. |
| Trạng thái và giờ nguồn | Các trường WooCommerce ghi trạng thái đơn, thanh toán, phương thức và mốc giờ UTC. Sự kiện gửi lại hoặc đến trễ giữ nguyên trạng thái mới hơn. |
| `cod` | COD. Cổng khác cần chọn phương thức trong Frappe. Tất cả đơn mới bắt đầu ở Draft/Unpaid. |
| Shipping lines | Pickup nếu mọi dòng dùng local pickup. Có dòng giao hàng thì dùng Delivery; không có dòng thì để trống. |
| SKU, tên, số lượng, `line_items[].total` | SKU hoặc product ID khi thiếu SKU. Đơn giá bằng tiền hàng sau chiết khấu, trước thuế, chia số lượng. Thành tiền của dòng nhập lấy trực tiếp từ WooCommerce và dùng độ chính xác tiền tệ của site. |
| `total` | WooCommerce Grand Total, gồm các khoản ở cấp đơn như phí vận chuyển và thuế. Total Amount của C360 vẫn là tổng các dòng sản phẩm. |

Customer Intake tiếp tục xử lý hồ sơ cần xác minh. Webhook có chữ ký cập nhật các trường nguồn WooCommerce. Quy trình giao nhận, thanh toán và Loyalty trong CRM dùng trạng thái nghiệp vụ Customer Order. Với COD, tác vụ **C360 Mobile: Xác nhận đã thu tiền COD** trên đơn WooCommerce gửi xác nhận thu tiền.
