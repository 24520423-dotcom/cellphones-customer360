# A8/B6 · Đối chiếu dữ liệu CellphoneS trước khi chuyển đơn

Tiêu chí được đối chiếu với `De_Bai_Nhom.pdf`, A8 trang 5 và B6 trang 8. Bộ dữ liệu đối chiếu là `CellphoneS_Odoo_Import_Linh.zip`. Đợt kiểm tra ngày 10/12/2026 đọc ZIP và dữ liệu WooCommerce trên XAMPP. Tên, logo, giao diện và danh mục hiển thị của website CellphoneS được giữ theo site hiện có.

## Kết quả đối chiếu cục bộ

| Hạng mục | Bộ dữ liệu Linh | WooCommerce hiện có và kết quả đối chiếu |
| --- | --- | --- |
| Danh mục | 5 nhóm nội bộ Odoo trong `03_Product_Categories.csv` | 19 danh mục WordPress/WooCommerce. Không trùng tên đầy đủ. Nhóm `C360 - Điện thoại` tương ứng nhóm sản phẩm `Điện thoại` cho hai SKU demo. Category nội bộ Odoo và taxonomy website phục vụ hai mục đích khác nhau. |
| Sản phẩm | 25 mẫu trong `04_Products_CHOT_SKU.csv`, mã đề xuất `C360-001` đến `C360-025` | 25 sản phẩm công khai, 49 bản nháp. So toàn bộ 74 sản phẩm cho kết quả 0 SKU và 0 tên đầy đủ trùng. Tài liệu ZIP ghi rõ SKU đề xuất cần xác nhận theo WooCommerce. Các ô xác nhận trong file 09 đang trống. |
| Contact | 10 công ty và 30 Contact cá nhân trong `01_Companies.csv` và `02_Contacts.csv` | Bộ chuẩn có 40 email khác nhau sau chuẩn hóa. So với 11 email khác nhau từ tài khoản khách và đơn WooCommerce hiện có, kết quả là 0 email trùng. Khi đặt demo, dùng một email giả thuộc bộ Linh đã được xác minh có đúng một Contact hoạt động trên Odoo. |
| Bản ghi Odoo | Product Variants, Contacts, schema Studio và quyền JSON-2 tại database Education | Preflight xác nhận 25/25 SKU có thể đặt trên WooCommerce khớp với một biến thể Odoo bán được. Contact mẫu ID 116 dùng External ID `__import__.c360_linh_ct_01`. Xem [kết quả preflight](../testing/odoo-website-validation.md#preflight-chỉ-đọc-trên-odoo-education). |

## Hai sản phẩm đã chốt cho đơn A8b

| External ID trong ZIP | Tên mẫu chuẩn và nhóm Odoo | Biến thể WooCommerce | Internal Reference đích |
| --- | --- | --- | --- |
| `c360_linh_pr_01` | Apple iPhone 15 128GB · `C360 - Điện thoại` | ID 433 · iPhone 15 128GB - Đen | `C360-APL-IP15-128-BK` |
| `c360_linh_pr_02` | Samsung Galaxy S24 256GB · `C360 - Điện thoại` | ID 437 · Samsung Galaxy S24 256GB - Vàng | `C360-SSG-S24-256-YL` |

WooCommerce Store API xác nhận trực tiếp cả hai sản phẩm đang bán được với SKU trong bảng. Trong phạm vi công ty mặc định của tài khoản, Odoo Education trả về đúng một biến thể hoạt động và bán được cho mỗi SKU đích. Truy vấn không thấy `C360-001` hoặc `C360-002`. Trên **Sales → Products → Product Variants**, dùng SKU đích để đối chiếu mẫu máy, dung lượng, màu, Category, Company và External ID của hai bản ghi hiện có. Nếu External ID trỏ tới template, kiểm tra biến thể `product.product` từ template tương ứng. Giữ nhóm nội bộ chuẩn từ bộ Linh và giá bán trên website.

Preflight trước chuyển luồng xác nhận mỗi SKU trong 25 sản phẩm công khai có thể đặt đều khớp một biến thể Odoo bán được. Khi nhập hoặc cập nhật 23 mẫu còn lại trong ZIP, đối chiếu mẫu máy, dung lượng, màu và External ID với bản ghi hiện có. Duy trì SKU chính thức theo biến thể WooCommerce. Tệp 08 và 09 trong ZIP dùng để kiểm tra và xác nhận theo tài liệu kèm bộ dữ liệu.

## Điều kiện chuyển đơn và nghiệm thu

1. **Danh mục và khách hàng.** Xuất Product Variants với External ID, Name, Internal Reference, Category, Active, Can be Sold và Company. Xuất Contacts với External ID, Email và trạng thái lưu trữ. Đối chiếu từng SKU bán được với WooCommerce và kiểm tra email chuẩn hóa trên toàn bộ tập Contact hữu quan. Nếu Contact đã có, dùng lại bản ghi đó. Nếu phát hiện trùng trong dữ liệu hiện hữu, quản trị viên xác định bản ghi chuẩn và xử lý theo nghiệp vụ.
2. **Schema và quyền.** Cấu hình các trường Studio trong [hướng dẫn tích hợp](odoo-website.md), gồm trường Char `x_studio_khoa_ong_bo_on_hang`. Kết quả mong đợi ở **Công cụ → C360 Odoo → Kiểm tra trường và quyền JSON-2** là `schema_and_access_ok`. Đối chiếu quyền theo công ty và record rules trên các sản phẩm, Contact, báo giá liên quan. Có thể cấp thông tin cho kiểm tra chỉ đọc qua `C:\xampp\c360-odoo-preflight.secret.json` trên máy XAMPP. Tệp này nằm ngoài webroot và Git, dùng riêng cho đối chiếu.
3. **A8b.** Sau khi các điều kiện trên đạt và luồng được chuyển, đặt một đơn WooCommerce COD có ID sản phẩm 433 và 437. Dùng email của cùng một Contact từ bộ Linh đã xác minh. Kiểm tra Customer Reference `WC-{order_number}`, khóa kỹ thuật, Contact, hai dòng theo Internal Reference, tổng VND, thuế bằng 0 theo WooCommerce XAMPP và bằng chứng thu tiền trống. Nếu Odoo áp thuế mặc định 10%, xử lý chênh lệch trước khi bấm **Confirm**. Giữ COD chưa thu trong bài demo.
4. **A8a/A8c và B6.** Preflight xác nhận Lead kỹ thuật 27 và Lead đã nghiệm thu 29 cùng dùng nguồn **Website WordPress** và đều có nhóm bán hàng. Dùng Lead 29 để đối chiếu tên nguồn, nhóm bán hàng và thông tin tư vấn. Kiểm tra gửi lại cùng UUID hoặc đặt thêm đơn với email đã có rồi đối chiếu số lượng Contact theo email. Chụp form và Lead, checkout và đơn bán xác nhận, cùng hai SKU và Customer Reference. Che URL webhook và API key trong mọi ảnh và video.

Quyền truy cập API, SKU trên Odoo và đơn bán xác nhận là kết quả riêng trong [biên bản kiểm thử](../testing/odoo-website-validation.md). Trạng thái `synced` của luồng tư vấn là kết quả gửi webhook. Trạng thái `draft` và `sale` của đơn là kết quả của hai bước tạo và xác nhận.

## Kết quả A8b và B6 trên đơn #525

WooCommerce #525 đã đồng bộ sang **S00002**, Odoo ID **2**, Customer Reference `WC-525`. Sau khi thử lại giữ đúng một báo giá và một Contact, người phụ trách xác nhận trên Odoo lúc **21:47 ngày 10/12/2026** (UTC+7). API kiểm tra lại thấy cùng ID 2 ở `state=sale`, Contact mẫu ID **116** và ba dòng gồm hai SKU trong bảng cùng `WC-SHIPPING` ID **51**. Tổng **35.410.000 ₫** gồm 30.000 ₫ phí giao hàng. Thuế và giảm giá bằng 0, COD chưa thu. Biên bản ghi kết quả K09–K11, chín trường Studio và giới hạn giao hàng, hóa đơn, thu COD. [Biên bản nghiệm thu #525](../testing/odoo-website-validation.md#nghiệm-thu-thực-tế-đơn-woocommerce-525)
