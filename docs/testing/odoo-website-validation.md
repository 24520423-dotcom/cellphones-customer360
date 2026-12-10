# Kiểm thử và demo tích hợp website Odoo · A8 và B6

Ngày kiểm thử tại XAMPP là **10/12/2026**. WordPress sau kiểm tra báo 7.2, WooCommerce 11.2.1, PHP 8.0.30. Odoo công khai báo 20.0+e.

## Kết quả đã chạy

| Hạng mục | Cách thử và kết quả |
| --- | --- |
| K07 · Website hiện có | Trang chủ, cửa hàng, form, giỏ hàng và REST API trả HTTP 200 trên cổng 8080. Logo, ảnh sản phẩm mẫu và hai font trả 200. Thêm sản phẩm WooCommerce ID 451 trong phiên khách và mở checkout trả 200 có COD. Dừng ở checkout. |
| K07 · Dữ liệu và plugin | Xác nhận Flatsome Child, trang chủ 452, 25 sản phẩm công khai, 49 bản nháp, 19 danh mục và hai webhook Frappe đang hoạt động. Plugin Odoo kích hoạt với hai cờ tắt, hàng đợi rỗng và cron có lịch. |
| K08 · Form WordPress | Chạy handler thật với dữ liệu giả và bảng tạm. Shortcode giữ tự điền sản phẩm. Thiếu nonce trả 403, honeypot giữ hàng đợi nguyên, lượt 11 bị giới hạn, số/email sai bị từ chối. Form hợp lệ lưu queue với email và số đã chuẩn hóa. |
| K08/K10 · Replay và mất kết nối | Dùng mô phỏng webhook trong WordPress. Cùng UUID giữ một payload gốc. Lỗi mạng chuyển sang retry. Phản hồi OK ở lần sau chuyển synced và xóa payload. Replay kế tiếp giữ một bản ghi. |
| A8b · Đơn và số tiền | Đã chạy với hai sản phẩm WooCommerce theo SKU A8b và JSON-2 mô phỏng. Số đơn hiển thị `DEMO-41`, mã `WC-DEMO-41` và khóa riêng `woocommerce:fixture:900001`. Kiểm tra sản phẩm, số lượng, đơn giá, coupon, phí, thuế và tổng tiền. Báo giá nháp phục hồi sau khi mất phản hồi vẫn được đối chiếu sản phẩm từng dòng. |
| A8b/A8c · Contact và đơn trùng | Đã kiểm thử dùng lại Contact theo email bất kể số điện thoại, khoảng trắng và chữ hoa/thường. Đơn thứ hai cùng email vẫn dùng Contact đó. Contact archive, thiếu email hoặc nhiều bản ghi trùng email dừng để xử lý. Mô phỏng mất phản hồi khi tạo đơn, tìm lại bằng khóa ổn định và giữ mã của báo giá lịch sử. |
| K09/K10 · COD | COD ở processing có ngày paid nhưng thiếu xác nhận thu tiền được xuất là chưa thu. Thêm xác nhận thu tiền cập nhật đúng cùng báo giá ở trạng thái nháp. |
| A8b · Lỗi dữ liệu và API | Đã kiểm thử SKU thiếu hoặc khác chữ hoa/thường, trường Studio thiếu/sai kiểu, thiếu quyền tạo báo giá, chênh tiền dòng và HTTP 401. Kiểm tra quyền cấp model chỉ đọc. Kết quả mô phỏng áp dụng cho bộ kiểm thử cục bộ. |
| K11 · PHP và Studio | Lint plugin và script kiểm thử PHP đạt. Cả 41 kiểm tra WordPress/WooCommerce mô phỏng đều đạt. Fixture JSON-2 dùng đúng chín tên kỹ thuật và kiểu trả về từ Odoo Education. ORM mô phỏng từ phiên trước đã kiểm tra bốn trường Lead Studio, khóa xử lý trước khi tra UUID, dùng lại Lead đã archive, từ chối nhiều Lead cùng UUID và từ chối UUID sai. Kết quả webhook thật và Lead 29 được ghi bên dưới. |
| K11 · Thuế | Mô phỏng đơn WooCommerce có thuế theo ánh xạ và đơn với thuế tắt. Đơn không thuế gửi danh sách thuế rỗng trên hai dòng sản phẩm. Khi Odoo cộng lại GTGT mặc định 10% làm lệch tổng, gửi lại báo lỗi `reconciliation_order_values` trước mọi thao tác tạo hoặc cập nhật báo giá. |

Tái lập kiểm thử WordPress bằng PHP CLI. Script dùng bảng MySQL tạm theo kết nối và chặn HTTP ra ngoài.

```powershell
& C:/xampp/php/php.exe tests/test_odoo_wordpress.php C:/xampp/htdocs/shopdongho
```

## Kịch bản nghiệm thu trên Odoo Education

**Kết luận nghiệm thu.** K09–K11, A8a, A8b và đối soát dữ liệu B6 đạt. XAMPP xử lý cả tư vấn và đơn WooCommerce qua Odoo Education. Lead ID 29 là ca WordPress đã nghiệm thu với Source **Website WordPress**. Hai webhook đơn Frappe đã tạm dừng và plugin WooCommerce Frappe đã được vô hiệu hóa. WooCommerce #525 đồng bộ thành S00002, qua kiểm thử gửi lại và được người phụ trách xác nhận thành đơn bán Odoo ID **2** lúc **21:47 ngày 10/12/2026** (UTC+7).

### Kiểm thử thực tế luồng tư vấn ngày 10/12/2026

Dữ liệu giả **TEST C360 WordPress**, mã `wp:3fc66dca-1b52-4d91-8a9b-f00d40b9e8ca`. Giờ trong bảng dùng múi giờ UTC+7.

| Kiểm tra | Kết quả |
| --- | --- |
| Chuyển handler | WordPress xác nhận chỉ handler tư vấn Odoo đăng ký cho khách và người đã đăng nhập. Cờ đơn Odoo tắt, hàng đợi đơn rỗng. |
| Gửi form thật · 19:25:51 | Trang form trả HTTP 200, POST qua handler WordPress chuyển về `c360_form=success`. Hàng đợi có một mục `pending` mang UUID trên. |
| Phản hồi webhook và mô phỏng mất phản hồi · 19:26:34 | Lần gửi thật tới Odoo trả HTTP 200 và `status=ok`. Bộ lọc chỉ trong tiến trình thử mô phỏng WordPress mất phản hồi cho đúng UUID thử. Hàng đợi chuyển `retry`, ghi `transport:consultation` và giữ payload. |
| Gửi lại form với cùng UUID | WordPress tiếp nhận lại và vẫn có đúng một mục cho UUID trên. |
| WP-Cron thử lại · 19:28:33 | Lần gửi thứ hai chuyển cùng mục sang `synced`, số lần thử là 2, mã lỗi trống và payload đã được xóa. |

Đối chiếu Lead ID 29 trong **Odoo CRM → Leads** bằng bộ lọc **Mã yêu cầu website bằng** UUID trên, theo [hướng dẫn triển khai](../integration/odoo-website.md#4-cấu-hình-wordpress-và-chuyển-luồng). Kiểm tra lại hàng đợi WordPress cho thấy mục này vẫn `synced`, có hai lần gửi và payload đã được xóa. Phản hồi webhook chứa trạng thái xử lý.

### Preflight chỉ đọc trên Odoo Education

Ngày 10/12/2026 đã xác thực JSON-2 bằng tệp cấu hình cục bộ ngoài webroot và chạy lại preflight trên bản plugin K09–K10 đang triển khai tại XAMPP. Kết quả cuối trước chuyển luồng như sau.

| Kiểm tra | Kết quả | Việc cần làm |
| --- | --- | --- |
| Công ty và quyền API | Công ty **ID 1 · CellphoneS** đọc được bằng tài khoản tích hợp, dùng tiền tệ VND. Cả 11 kiểm tra `has_access` cấp model với công ty này đã đạt. | XAMPP dùng `company_id=1` và `pricelist_id=2`. |
| Schema Sales Order | `fields_get` xác nhận đủ chín trường Studio trên `sale.order`, gồm 5 Char, 2 Float, 1 Boolean và 1 Datetime. Tất cả đều là trường lưu trên bản ghi, cho phép sửa theo metadata và không bắt buộc. Chạy lại trình kiểm tra schema và quyền của plugin với Company ID 1 cho kết quả `schema_and_access_ok`. | Ánh xạ đã cập nhật trong plugin theo [bảng tên kỹ thuật và kiểu dữ liệu](../integration/odoo-website.md#3-cấu-hình-studio-cho-woocommerce). Bảng giá và dữ liệu demo có kết quả đối chiếu riêng bên dưới. |
| Bảng giá | Bảng giá **ID 2 · CellphoneS – WooCommerce VND** hoạt động, thuộc Company 1 và dùng tiền tệ **VND ID 23**, làm tròn tới 1 đồng. | Đã xác nhận bảng giá từ chính plugin đang chạy tại XAMPP. |
| Sản phẩm và phí | 25/25 SKU có thể đặt trên WooCommerce khớp mỗi SKU với một biến thể Odoo bán được. Cặp demo dùng biến thể ID 32 và 36. Dịch vụ bán được `WC-SHIPPING` có ID 51, giá 30.000 ₫, hóa đơn theo số lượng đã đặt, thuế bán hàng trống. | Preflight mô phỏng giao miễn phí và giao có phí cho tổng lần lượt 35.380.000 ₫ và 35.410.000 ₫, thuế bằng 0. |
| Contact | Sau khi nhập Contact mẫu từ bộ Linh, truy vấn email `customer01@c360.example.com` kể cả Contact đã lưu trữ trả đúng một bản ghi hoạt động ID 116. | External ID `__import__.c360_linh_ct_01` trỏ đến chính ID 116. |
| Lead 27 và 29 | JSON-2 thấy cả hai Lead, có nhóm bán hàng và cùng Source **Website WordPress**. | Dùng Lead 29 làm bằng chứng nghiệm thu tư vấn. |
| Thuế | Công ty ID 1 và hai SKU Odoo có GTGT mặc định 10% (ID 26), tính ngoài giá, làm tròn theo dòng. Đơn bán `S00001` có 18.990.000 ₫ trước thuế, 1.899.000 ₫ thuế và 20.889.000 ₫ tổng. WooCommerce XAMPP tắt thuế và có 0 tax rate. | Đối chiếu báo giá demo khi thuế WooCommerce còn tắt với thuế bằng 0 và tổng khớp checkout. `S00001` chỉ được truy vấn đọc. [Cấu hình thuế và cách đối chiếu](../integration/odoo-website.md#3-cấu-hình-studio-cho-woocommerce) |

### Nghiệm thu thực tế đơn WooCommerce #525

Ngày **10/12/2026** (UTC+7). Người kiểm thử đặt đơn COD #525 lúc **21:33:26** từ website. Mục hàng đợi **ID 3** ghi lần xử lý đầu lúc **21:33:34**, kết thúc `synced` sau một lần thử và lưu Odoo ID **2**. Báo giá **S00002** được tạo lúc **21:33:39**. Sau khi kiểm thử chống trùng đạt, người phụ trách bấm **Confirm** lúc **21:47** và thấy Chatter ghi nhận báo giá đã xác nhận. Truy vấn chỉ đọc xác nhận cùng ID 2 ở `state=sale` và `date_order=2026-12-10 14:47:00` UTC.

Customer Reference là `WC-525`, origin là `WooCommerce #525`, Company **1**, Pricelist **2**, tiền tệ **VND ID 23**. `partner_id`, `partner_invoice_id` và `partner_shipping_id` đều tham chiếu Contact **116**. Đơn WooCommerce vẫn ở `processing` và mục hàng đợi vẫn `synced`.

| Dòng | SKU | ID biến thể Odoo | Số lượng | Đơn giá và thành tiền |
| --- | --- | ---: | ---: | ---: |
| iPhone 15 128GB Đen | `C360-APL-IP15-128-BK` | 32 | 1 | 17.790.000 ₫ |
| Galaxy S24 256GB Vàng | `C360-SSG-S24-256-YL` | 36 | 1 | 17.590.000 ₫ |
| Giao hàng tiêu chuẩn | `WC-SHIPPING` | 51 | 1 | 30.000 ₫ |
| **Tổng** | | | | **35.410.000 ₫** |

Đối chiếu tên dòng, SKU, số lượng, đơn giá, chiết khấu, thuế và thành tiền trên cả ba dòng. Thuế và giảm giá đều bằng 0. Tổng trước thuế và tổng thanh toán đều bằng **35.410.000 ₫**.

Khi dùng lại Contact 116, Odoo lấy địa chỉ từ Contact cho cả hóa đơn và giao hàng. Số điện thoại và dòng địa chỉ đường đã nhập ở checkout vẫn được lưu trên WooCommerce #525. Hai trường tương ứng trên Contact 116 đang trống. Thời điểm sửa đơn WooCommerce vẫn là **21:33:31** sau khi gửi lại và mục xác nhận thu COD vẫn trống.

| Trường Studio | Giá trị đã đối chiếu |
| --- | --- |
| `x_studio_khoa_ong_bo_on_hang` | `woocommerce:shopdongho:525` |
| `x_studio_tong_woocommerce` | `35410000` |
| `x_studio_giam_gia_woocommerce` | `0` |
| `x_studio_dau_vet_oi_chieu_on` | `66190fe977f343c4588b935268c1f9d4033247365f2974906a9d41709af721b6`, khớp khi tính lại từ đơn WooCommerce |
| `x_studio_ma_cong_thanh_toan` | `cod` |
| `x_studio_ten_cong_thanh_toan` | Thanh toán khi nhận hàng (COD) |
| `x_studio_woocommerce_a_ghi_nhan_thu_tien` | `false` |
| `x_studio_thoi_iem_woocommerce_ghi_nhan_thu_tien` | Trống, JSON-2 trả `false` |
| `x_studio_trang_thai_woocommerce` | `processing` |

| Tiêu chí | Kết quả thực tế |
| --- | --- |
| K09 · Tạo và đối chiếu báo giá | **Đạt.** Đơn #525 tạo đúng một báo giá ID 2 và liên kết đúng Contact **Nguyễn Minh Anh [C360-01]**, ID **116**. |
| K10 / A8c · Gửi lại và chống trùng | **Đạt.** Đưa lại chính đơn #525 vào hàng đợi qua hàm enqueue của plugin và chạy cùng worker dưới khóa xử lý của site. Mốc xử lý **21:42:46**. Cùng mục ID 3 chuyển từ revision 2 sang 3 và trở lại `synced` sau một lần thử. Trước và sau đều có đúng một báo giá ID 2 theo mã tham chiếu và khóa kỹ thuật, đúng một Contact ID 116 theo email, 0 Contact đã lưu trữ. Dữ liệu và `write_date` của S00002 trùng khớp trước và sau. Worker chỉ gọi `fields_get` và `search_read`, với 0 yêu cầu ghi Odoo. |
| K11 · Tuyến gửi và tư vấn | **Đạt.** Hai webhook đơn Frappe vẫn Paused và plugin cũ đã vô hiệu hóa. Action Scheduler và WP-Cron đều có 0 tác vụ gửi Frappe cho #525 trước và sau thử lại và ở lần đọc sau xác nhận. Mục hàng đợi đơn giữ ID 3, revision 3, `synced` và Odoo ID 2. |
| A8a · Tư vấn | **Đạt.** Form trả HTTP 200 với handler Odoo và nonce. Lead 29 là bản ghi hoạt động duy nhất theo mã yêu cầu, có nhóm bán hàng và Source **Website WordPress**. Mục tư vấn trong hàng đợi `synced`. |
| A8b · COD và xác nhận đơn bán | **Đạt.** Người phụ trách xác nhận S00002 lúc **21:47**. API thấy `state=sale`, đúng một đơn theo mã tham chiếu và khóa kỹ thuật, đúng một Contact hoạt động theo email. Ba dòng, chín trường Studio và tổng tiền vẫn khớp WooCommerce. COD vẫn chưa thu. |
| B6 · Minh chứng | **Đạt đối soát dữ liệu.** Biên bản có mã Lead, số WooCommerce, khóa đơn, ID Odoo và Contact, đối chiếu từng dòng và chín trường Studio, bằng chứng gửi lại và trạng thái `sale` sau xác nhận. Dùng S00002 và Chatter để chụp minh chứng giao diện khi nộp. |

### Giới hạn đã xác minh sau khi xác nhận

- Contact ID 116 còn trống số điện thoại và dòng địa chỉ đường. WooCommerce #525 giữ thông tin đã nhập ở checkout. Báo giá dùng lại thông tin hiện có của Contact.
- Tồn thực tế và tồn khả dụng trên Odoo đều bằng **0** cho hai SKU thiết bị. `delivery_status=pending` và `qty_delivered=0` trên cả ba dòng.
- `invoice_ids` rỗng, `invoice_status=to invoice`. WooCommerce và chín trường Studio vẫn thể hiện COD chưa thu. Xác nhận đơn bán là bước đã nghiệm thu, còn giao hàng, lập hóa đơn và thu COD thuộc quy trình nghiệp vụ tiếp theo.

### Kịch bản kiểm thử và demo A8/B6

| Mã | Thao tác thực hiện | Bằng chứng đạt |
| --- | --- | --- |
| A8a / B6a | Đối chiếu Lead 29 với UUID đã ghi ở trên. Khi cần trình diễn lại, mở form từ trang sản phẩm và gửi tên, điện thoại, email, ghi chú, đồng ý tiếp thị. | WordPress báo đã nhận, hàng đợi `synced`. Odoo có đúng một Lead theo UUID, Source **Website WordPress**, đúng nhóm bán hàng và thông tin liên hệ, nhu cầu. |
| A8c · Gửi lại form | Gửi lại cùng payload và UUID, thử tuần tự và đồng thời trên đích thử đã duyệt. | Cùng một Lead, kể cả khi Lead đã archive. Số Contact của email đó không tăng. |
| A8b / B6a | Đối chiếu đơn COD #525 với hai SKU thiết bị và phí giao hàng. | Báo giá nháp S00002 có `WC-525`, đúng Contact ID 116, đủ ba dòng, đúng số lượng, giá, tổng, thuế 0 và COD chưa thu. |
| A8b · Xác nhận đơn bán | Từ báo giá của ca A8b, đối chiếu dữ liệu và bấm **Confirm** trong Odoo. | Cùng ID ở trạng thái đơn bán đã xác nhận. Thông tin thu tiền WooCommerce vẫn chưa ghi nhận. |
| A8c · Dùng lại Contact | Dùng cùng email của ca A8b ở một đơn khác hoặc phát lại cùng đơn từ thao tác **C360 Odoo: Đồng bộ đơn hàng**. So số lượng Contact trước và sau theo email. | Đơn khác dùng cùng ID Contact dù số điện thoại hiển thị khác. Phát lại cùng đơn giữ một đơn bán và một khóa kỹ thuật. |
| K11-06 | Đặt thử với SKU đã được chọn để mô phỏng thiếu mapping Odoo. Kiểm tra hàng đợi. Quản trị viên hoàn tất mapping rồi bấm **Thử lại**. | Trước khi sửa có `missing_odoo_sku`, không có Contact hoặc báo giá mới cho đơn lỗi. Sau khi sửa đối chiếu đúng một báo giá. |
| K11-07 | Trên cấu hình thử, dùng khóa JSON-2 sai hoặc đường dẫn webhook thử không hợp lệ. Khôi phục cấu hình đúng và bấm **Thử lại**. | `http_401:…` hoặc lỗi webhook hiện tại WordPress. Sau khi sửa đồng bộ được đúng một bản ghi. |
| K11-08 | Trên môi trường thử, mô phỏng mất kết nối sau khi xếp hàng rồi khôi phục đường truyền. | Trạng thái đi từ pending/retry tới synced. Đơn và Lead có mã và ID đối chiếu ổn định. |
| B6b | Rà soát ảnh và video trước khi nộp. | URL webhook và API key được che ở màn hình cấu hình, công cụ thử API, thanh địa chỉ và log. |

## Trình tự demo và ảnh minh chứng

1. **01-storefront.png** — Trang chủ CellphoneS, danh mục, ảnh và giá hiện có.
2. **02-consultation-form.png** — Form cũ mở từ một sản phẩm, tên sản phẩm được điền sẵn và thông báo đã tiếp nhận.
3. **03-odoo-lead.png** — Lead cùng UUID, nguồn Website WordPress, sales team, tên, điện thoại, email và nhu cầu giả.
4. **04-wc-order.png** — Đơn WooCommerce với mã hiển thị, hai sản phẩm khác nhau, SKU, số lượng, tổng tiền và COD.
5. **05-odoo-quotation.png** — Báo giá nháp S00002 có Customer Reference `WC-525`, Contact ID 116, hai dòng sản phẩm và một dòng phí giao hàng, tổng tiền và COD chưa thu.
6. **06-odoo-sales-order.png** — Cùng ID sau khi dùng Confirm trong Odoo, thể hiện đơn đã xác nhận và bằng chứng COD chưa thu. Chụp danh sách Contact lọc theo email demo để minh chứng A8c.
7. **07-retry-and-reconciliation.png** — Hàng đợi có lỗi SKU hoặc kết nối, rồi hàng đợi đã xử lý cùng mã. Nếu demo lỗi API key, che tham số bí mật, headers và dữ liệu khách thật trước khi lưu ảnh.

Trong mục B6, đưa bảng ánh xạ, ảnh và đoạn demo B11 đã che thông tin bí mật. Ghi UUID Lead, số đơn WooCommerce hiển thị, Customer Reference `WC-{order_number}`, khóa kỹ thuật `woocommerce:<store-id>:<id>`, ID Contact, ID báo giá/đơn bán, hai SKU, tổng tiền, thời điểm và kết quả. Chỉ đánh dấu nghiệm thu đạt sau khi đối chiếu bản ghi của cả hai hệ thống.
