# A4.5 – Hướng dẫn bàn giao, migrate và kiểm tra

Nhánh: `feature/customer-cost-clv` (tách từ `feature/frappe-crm-native`). Chưa merge vào `main`; cần nhóm kiểm tra trước.

## Thay đổi

| Nhóm | File |
|---|---|
| DocType | `backend/cellphones_c360/cellphones_c360/cellphones_customer_360/doctype/{c360_cost_activity, c360_customer_cost, c360_clv_settings}/` |
| Logic dùng chung | `cellphones_c360/cost_clv.py`, `cost_permissions.py` |
| API | `cellphones_c360/api/customer_cost.py` |
| Dữ liệu demo | `cellphones_c360/cost_demo.py` |
| Gộp khách (Golden Record) | `api/merge.py` chuyển hội thoại và chi phí trong cùng giao dịch. Kết quả có số hội thoại và chi phí đã chuyển, đồng thời giữ khóa `costs_moved`. |
| Hooks | `hooks.py`: thêm 2 dòng cho `C360 Customer Cost` ở `permission_query_conditions` và `has_permission` (không sửa dòng của thành viên khác) |
| Giao diện | `frappe-crm-native/patches/cellphones-c360.patch` chứa patch A45, Inbox và Loyalty. |
| Script Windows | `scripts/a45/Khoi-dong-A45.bat`, `Tat-A45.bat` |
| Minh chứng | `evidence/a45/` |
| Tài liệu | `docs/design/a45-*.md`, `docs/api/customer-cost-api.md`, `docs/testing/a45-test-and-demo.md` |

## Cài trên máy thành viên khác

`setup-source.ps1 -Mode New` và `-Mode Update` dùng chuỗi `cellphones-c360.patch` đã hợp nhất. Script đối chiếu patch-id trước khi áp các commit. Chế độ New cài editable custom app ngay sau `bench init` để Frappe có thể nạp hook của app. Có thể truyền `-AdministratorPassword` dạng SecureString khi tự động kiểm tra.

Phần lệnh thủ công dưới đây dành cho khôi phục hoặc môi trường chưa dùng luồng tự động. Không áp lại patch đã tồn tại. Sau migrate, chạy seed để có 20 khách demo; seed giữ nguyên ngày/số tiền các dòng cũ. Mã khách trên site mới khác site hiện tại, nên tìm theo email `mai@a45.example.test`.

Thư mục `backend/cellphones_c360` được bind-mount vào container nên backend có sẵn ngay. Từ container Frappe (thay `<container>` bằng tên thật, ví dụ `crm-frappe-1`):

1. Dùng `setup-source.ps1` để áp chuỗi giao diện đã hợp nhất. Với checkout CRM có thay đổi local, lưu checkpoint và kiểm tra các commit đã có trước khi cập nhật.
2. Đồng bộ DocType và build giao diện:
   ```powershell
   docker exec -u frappe -w /home/frappe/frappe-bench <container> bench --site crm.localhost migrate
   docker exec -u frappe -w /home/frappe/frappe-bench <container> bench build --app crm
   ```
3. Nạp dữ liệu demo (tùy chọn, site demo): `bench --site crm.localhost execute cellphones_c360.cost_demo.seed`.
4. Kiểm tra: mở `/crm/customer360/CUST-00009` (nếu đã nạp demo), tab *Customer Value & Cost* phải hiện CLV 3.300.000.

## Lưu ý

- Đã sửa bootstrap app bind-mount và bổ sung patch A4.5 vào release tự động; kết quả triển khai sạch và kiểm thử được cập nhật trong `NGHIEM_THU_A45.md`.
- Migration `a45_integrity` thêm VND và chỉ thu hẹp kỳ demo hai tháng thành tháng đầu khi mọi chi phí của activity đều là A45-DEMO giả lập, có ngày thuộc tháng đầu. Không xóa hoặc đổi số tiền/ngày ghi lịch sử; period không đủ điều kiện được giữ nguyên để người quản lý xem xét.
- Trước khi cập nhật site, tạo backup; không dùng `down -v`. Quyền phòng ban ghi COST-03/04 (CSKH), COST-02/04 (Vận hành), COST-01/05/06 (Marketing); hoạt động khác bị chặn ở validate, kể cả truy cập Desk trực tiếp.
- Không có mật khẩu, API Key hay Secret nào trong source. Dữ liệu demo toàn bộ là giả lập.
- Chưa kiểm thử: tự động ghi nhận chi phí từ Support Ticket (phần nâng cao, chưa làm).
