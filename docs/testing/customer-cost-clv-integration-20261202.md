# Nghiệm thu tích hợp Customer Cost và CLV

Kiểm thử ngày 02/12/2026 trên nhánh local `integration/customer-cost-clv-20261202`. Mã nguồn gốc và các bản sao lưu được lưu riêng khỏi nhánh tích hợp.

## Nguồn và checkpoint

| Nguồn | Commit |
| --- | --- |
| Workspace trước khi tích hợp | `047f4cb` trên `feature/cv11-woocommerce-integration` |
| Checkpoint local đã kiểm tra 69 đường dẫn thay đổi | `4952788` trên `checkpoint/a45-before-integration-20261202` |
| `origin/feature/cv11-woocommerce-integration` | `619dc92` |
| `origin/feature/cv11-consultation-workflow` | `ee97024` |
| `origin/feature/cv11-website-live-chat` | `4187764` |
| `origin/feature/customer-cost-clv` | `c6eb4b4` |
| Hợp nhất CV11 và Loyalty | `2fef835` |
| Hợp nhất Customer Cost và CLV | `5ecdb81` |

Mô phỏng từ checkpoint cho WooCommerce phát hiện hai xung đột ở API WooCommerce và DocType Customer Order. Mô phỏng Consultation phát hiện thêm `api/intake.py`, `c360_customer.py`, `hooks.py` và `patches.txt`. Nhánh Live Chat chứa hai nhánh CV11 trước đó. Khi hợp nhất từ nhánh Live Chat, Git ghép được `api/intake.py` và báo bảy xung đột dưới đây. Mô phỏng với `c6eb4b4` cho cùng hai xung đột trước và sau merge CV11.

## Xử lý xung đột

| Nhánh | File | Kết quả |
| --- | --- | --- |
| Website Live Chat | `api/woocommerce.py` | Giữ đồng bộ CV11 cùng metadata hàng hóa ròng của Loyalty và backfill từ replay hợp lệ. |
| Website Live Chat | `c360_customer.py` | Giữ liên kết Lead tư vấn và các kiểm tra số dư, hạng thành viên và hợp nhất của Loyalty. |
| Website Live Chat | `customer_order.json` | Giữ trường WooCommerce và các trường tính Loyalty cho mặt hàng, chiết khấu và lỗi xử lý. |
| Website Live Chat | `hooks.py` | Giữ hook Consultation và Website Chat, quyền và hook tính điểm Loyalty. Giữ các quyền hiện có và lịch chăm sóc sau bán. |
| Website Live Chat | `patches.txt` | Giữ cả ba migration CV11 và Loyalty ở `post_model_sync`. |
| Website Live Chat | `social/test_messenger.py` | Giữ 12 ca từ nhánh CV11, bao gồm năm ca có sẵn local và các ca bảo mật, quyền truy cập và lỗi Meta. |
| Website Live Chat | `frappe-crm-native/patches/cellphones-c360.patch` | Đối chiếu Inbox của Docker với chuỗi CV11, tích hợp branding và Loyalty từ Docker rồi thêm giao diện A45. |
| Customer Cost | `api/merge.py` | Chuyển chứng từ phụ thuộc và Social Conversation trước, sau đó đổi liên kết các chứng từ chi phí. Một savepoint bảo vệ toàn bộ giao dịch. Giữ `costs_moved`, kiểm tra quyền ghi và giữ chốt bảo vệ lịch sử Loyalty. |
| Customer Cost | `patches.txt` | Thêm `a45_integrity` sau ba migration có sẵn. `hooks.py` tự ghép quyền đọc và quyền tài liệu của Customer Cost với tất cả hook hiện có. |

CRM native dùng nền `638bf3d` với các commit Customer 360. Patch gốc của Linh áp được trên `1e041b3`, nơi blob `Customer360Detail.vue` là `c5c253a1b`. Bản native đang chạy dựa trên `998be5d` với thay đổi local cho Inbox và Loyalty. Bản xuất `frappe-crm-native/patches/cellphones-c360.patch` đã được phát lại từ nền sạch và cho tree `b5aca8a332d35093f2646fce7f75a01d15234c43`, trùng checkout dùng để tích hợp. Script release dùng chuỗi chung duy nhất.

## Kết quả kiểm thử

QA dùng bản sao database Frappe, MariaDB và Redis riêng. Chỉ preview HTTP qua loopback và worker/scheduler không chạy trong QA. Chạy hai lần `migrate --skip-search-index`, xác minh mỗi migration có đúng một Patch Log và chạy trực tiếp `a45_integrity` hai lần trên bản sao để đối chiếu số dòng, số tiền và ngày hiệu lực. Vite build thành công trong 28,09 giây. Tổng cộng 129 ca tự động đạt.

| Phạm vi | Đạt |
| --- | ---: |
| Customer Cost, phân quyền, ABC, CLV, merge chi phí và hội thoại, rollback và chốt Loyalty | 36/36 |
| Consultation | 5/5 |
| Messenger backend | 12/12 |
| Website Live Chat | 4/4 |
| Loyalty backend, gồm ca `datetime/str` trước đây | 25/25 |
| Customer Intake, hồ sơ, CRM links, merge, quyền, timeline và phân nhóm | 25/25 |
| Analytics, Orders và After-sales | 7/7 |
| WooCommerce và Messenger proxy | 13/13 |
| Loyalty frontend | 2/2 |

Trên trình duyệt thật, hồ sơ QA hiển thị doanh thu 12.000.000 ₫, ABC 90.000 ₫ và CLV ước tính 3.330.000 ₫. Các tab Orders, After-sales, Inbox, Timeline và Loyalty có mặt. Tài khoản Vận hành được cấp phạm vi khách hàng thử nghiệm thấy nút ghi chi phí. Cùng tài khoản đó bị từ chối khi gọi API CLV và khi mở chứng từ của người khác. Ảnh chỉ dùng khách hàng tổng hợp.

- [Tab Customer Value & Cost](../../evidence/a45-integration/customer-value-and-cost.png)
- [Form Customer Cost native](../../evidence/a45-integration/customer-cost-form.png)

Ca có đủ chi phí, hội thoại và giao dịch Loyalty kiểm tra rằng yêu cầu merge bị từ chối mà không đổi số dư hoặc liên kết. Đây là chính sách Loyalty hiện có. Khi cả hai hồ sơ đủ điều kiện merge, chứng từ và hội thoại chuyển sang hồ sơ giữ lại mà không tạo bản ghi mới. Test ép lỗi sau khi lưu chứng từ xác nhận rollback cả hồ sơ, hội thoại và chi phí.

Meta trả về `Connected` cho truy vấn Messenger chỉ đọc trên site hiện tại. Kiểm thử nội bộ bao gồm webhook, phân kênh, quyền và phản hồi. Một lượt nhắn mới với người dùng Meta bên ngoài chưa được thực hiện trong lần tích hợp này.

## Cập nhật site hiện tại

Sau khi QA đạt, đã triển khai 18 file runtime đã đối chiếu với checkpoint và patch A45 hai file của CRM native. Migration trên `crm.localhost` chạy xong. Build native trên site hiện tại hoàn tất trong 24,55 giây. Site đã thoát chế độ bảo trì. Giữ cấu hình cổng và code WordPress hiện có. Dữ liệu minh họa chỉ nằm trong QA.

Kiểm tra sau triển khai xác nhận ba DocType về chi phí và CLV, quyền quản trị, bundle native mới và kiểu chuỗi của timestamp Loyalty. WooCommerce trả 200 cho ping có chữ ký. Website Chat chấp nhận poll có chữ ký và từ chối request thiếu chữ ký. Consultation xác thực chữ ký và chạy tới bước kiểm tra dữ liệu. Các request này không tạo đơn hàng, Lead hay hội thoại mới trên site hiện tại.

## Rollback

Thư mục `C:\Users\Giang\C360Backups\CustomerCostCLV-20261202_221809` chứa source snapshot, bản sao WordPress và Frappe. Thư mục con `pre-live` chứa frontend trước cập nhật, site config lưu lúc 22:39 và database lưu lúc 22:41 sau khi bật bảo trì. Nếu phải hoàn nguyên, đưa site vào bảo trì, khôi phục các file runtime đã thay đổi từ checkpoint, đảo patch A45 hai file của CRM native và khôi phục gói frontend trước cập nhật. Kiểm tra lại API, rồi tắt bảo trì. Khi cần phục hồi database, đối chiếu thời điểm backup với các giao dịch sau lần cập nhật và bảo toàn dữ liệu phát sinh trước khi thực hiện restore.

Nhánh tích hợp và checkpoint chỉ ở Git local, đang chờ nghiệm thu trước khi push hoặc hợp nhất vào `main`.

## File thay ??i so v?i checkpoint

```text
A	NGHIEM_THU_A45.md
M	README.md
A	START_HERE.md
A	backend/cellphones_c360/cellphones_c360/api/customer_cost.py
M	backend/cellphones_c360/cellphones_c360/api/loyalty.py
M	backend/cellphones_c360/cellphones_c360/api/merge.py
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_clv_settings/__init__.py
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_clv_settings/c360_clv_settings.json
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_clv_settings/c360_clv_settings.py
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_cost_activity/__init__.py
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_cost_activity/c360_cost_activity.json
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_cost_activity/c360_cost_activity.py
M	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_customer/test_crm_links.py
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_customer_cost/__init__.py
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_customer_cost/c360_customer_cost.json
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_customer_cost/c360_customer_cost.py
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_customer_cost/test_acceptance_fixes.py
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/c360_customer_cost/test_c360_customer_cost.py
A	backend/cellphones_c360/cellphones_c360/cellphones_customer_360/patches/a45_integrity.py
A	backend/cellphones_c360/cellphones_c360/cost_clv.py
A	backend/cellphones_c360/cellphones_c360/cost_demo.py
A	backend/cellphones_c360/cellphones_c360/cost_permissions.py
M	backend/cellphones_c360/cellphones_c360/hooks.py
M	backend/cellphones_c360/cellphones_c360/patches.txt
M	backend/cellphones_c360/cellphones_c360/social/test_messenger.py
A	deployment/cellphones-c360/messenger_webhook_proxy.py
M	deployment/cellphones-c360/release.sh
M	deployment/cellphones-c360/setup-source.ps1
M	deployment/cellphones-c360/setup.ps1
A	deployment/cellphones-c360/start-messenger-tunnel.ps1
A	docs/api/customer-cost-api.md
A	docs/deployment/a45-handover.md
M	docs/deployment/installation-guide.md
A	docs/design/a45-cost-abc-clv-analysis.md
A	docs/design/a45-giai-thich-cho-sinh-vien.md
A	docs/design/a45-report.md
M	docs/integration/consultation.md
A	docs/integration/messenger.md
A	docs/integration/website-live-chat.md
M	docs/integration/woocommerce.md
A	docs/testing/a45-final-review.md
A	docs/testing/a45-test-and-demo.md
M	docs/testing/test-report.md
A	evidence/a45/01-customer-value-cost-mai-medium.jpg
A	evidence/a45/02-desk-cost-activity-list.jpg
A	evidence/a45/03-customer-value-cost-han-negative.jpg
A	evidence/a45/04-customer-value-cost-linh-insufficient.jpg
A	evidence/a45/05-test-output.txt
A	evidence/a45/06-retest-after-fixes.txt
A	evidence/a45/07-demo-clv-after-fixes.json
A	evidence/a45/08-clean-deployment.txt
A	evidence/a45/README.md
M	frappe-crm-native/patches/cellphones-c360.patch
A	integrations/wordpress/c360-config.example.php
M	integrations/wordpress/c360-consultation/c360-consultation.php
M	integrations/wordpress/c360-mobile-home/c360-mobile-home.php
A	integrations/wordpress/c360-mobile-home/storefront.css
A	integrations/wordpress/c360-mobile-home/storefront.php
M	integrations/wordpress/c360-woocommerce/c360-woocommerce.php
A	integrations/wordpress/mu-plugins/c360-crm-chat.php
A	scripts/a45/Khoi-dong-A45.bat
A	scripts/a45/Tat-A45.bat
A	scripts/cv11_repair_vietnamese.php
M	tests/test_cv11_woocommerce.py
A	tests/test_messenger_webhook_proxy.py
A	docs/testing/customer-cost-clv-integration-20261202.md
A	evidence/a45-integration/customer-cost-form.png
A	evidence/a45-integration/customer-value-and-cost.png
```
