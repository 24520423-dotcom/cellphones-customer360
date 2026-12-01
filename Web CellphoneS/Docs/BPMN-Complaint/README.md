# Tích hợp BPMN khiếu nại trải nghiệm phục vụ — Frappe + React

**Nguồn BPMN:** file Camunda do nhóm cung cấp (19 task, 7 gateway, 3 lane nội bộ, 1 pool khách).

## Phạm vi triển khai

- **BPMN:** Giữ nguyên sơ đồ cho báo cáo/thiết kế; **không deploy Camunda Engine**.
- **Frappe:** `Customer Support Ticket` loại `Complaint`, 5 Custom Field và API quản lý trạng thái riêng.
- **React:** Module Hậu mãi có chọn phiếu cũ khi cùng một sự việc, hiển thị bước và các nút chuyển bước.
- **Không ảnh hưởng:** Warranty / Return / Exchange / Technical Support và các bảng Customer, Lead, Deal, Order, Intake có sẵn.
- **Ghi nhật ký:** Comment trên Ticket; chưa tự động gửi email/SMS hoặc tạo phê duyệt điện tử.

## Ánh xạ BPMN sang Frappe

| Cụm hoạt động gốc trong BPMN | Triển khai thực tế |
| --- | --- |
| Nhận phản ánh; Tiếp nhận phản ánh | Chọn loại `Complaint` trong Hậu mãi, tạo Ticket |
| Tra Customer 360; đối chiếu lịch sử tư vấn, cam kết, phiếu mở | Link Customer trong Ticket + tra thông tin; ghi chú tư vấn; gọi `list_open_cases` |
| Đã có phiếu? → Bổ sung / Tạo mới | Người dùng chọn cùng sự việc; `open_case` thêm Comment vào phiếu cũ hoặc tạo mới |
| Đã đủ thông tin? → Yêu cầu / Nhận bổ sung | `request_info` / `receive_info` |
| Phân loại; phân công | `classify` — cập nhật `priority`, `assigned_to` |
| Vượt thẩm quyền? → Chuyển quản lý | `escalate` → bước `Manager Review` |
| CSKH xác minh, đề xuất | `propose` (phương án ghi vào `resolution`) |
| Quản lý xác minh, quyết định | `manager_decide` (chỉ Administrator/System Manager/Complaint Manager) |
| Thông báo phương án; Tiếp nhận phản hồi | `Offer Sent` + ghi nhận phản hồi khách bằng tay, KHÔNG tự gửi tin |
| Khách đồng ý? → Không: xem xét lại | `reject` → `Assessing`, hoặc quay về `Manager Review` nếu đã chuyển cấp |
| Khách đồng ý? → Có: ghi nhận, đóng | `accept` → `Closed` (có phương án, feedback, resolved_date) |

Bốn gateway nghiệp vụ của BPMN được thể hiện bằng nhánh `open_case`, `request_info`/`receive_info`, `escalate` và `accept`/`reject`. Các gateway hội tụ chỉ mang vai trò vẽ biểu đồ.

## Cài đặt (PowerShell Windows — đúng folder repository)

**1. Backup trước** (không chạy khi có lệnh import/console chưa kết thúc):

```powershell
docker exec crm-frappe-1 bash -lc "cd /home/frappe/frappe-bench && bench --site crm.localhost backup --with-files"
New-Item -ItemType Directory -Force "$HOME\Downloads\frappe-backups" | Out-Null
docker cp "crm-frappe-1:/home/frappe/frappe-bench/sites/crm.localhost/private/backups/." "$HOME\Downloads\frappe-backups"
```

**2. Cập nhật mã Backend trong container đang chạy** (không restart/recreate `crm-frappe-1`):

```powershell
docker cp ".\Web CellphoneS\backend\cellphones_c360\cellphones_c360\api\complaints.py" "crm-frappe-1:/home/frappe/frappe-bench/apps/cellphones_c360/cellphones_c360/api/complaints.py"
docker cp ".\Web CellphoneS\backend\cellphones_c360\cellphones_c360\complaint_setup.py" "crm-frappe-1:/home/frappe/frappe-bench/apps/cellphones_c360/cellphones_c360/complaint_setup.py"
docker exec -u root crm-frappe-1 chown -R frappe:frappe /home/frappe/frappe-bench/apps/cellphones_c360/cellphones_c360
```

**3. Cài Custom Fields vào Frappe (chỉ chạy khi các bench console cũ đã thoát/commit)**:

```powershell
docker exec crm-frappe-1 bash -lc "cd /home/frappe/frappe-bench && bench --site crm.localhost execute cellphones_c360.complaint_setup.install"
docker exec crm-frappe-1 bash -lc "cd /home/frappe/frappe-bench && bench --site crm.localhost clear-cache"
docker exec crm-frappe-1 bash -lc "cd /home/frappe/frappe-bench && bench --site crm.localhost execute cellphones_c360.complaint_setup.check"
```

Kết quả `check` mong đợi: `"installed": true`, 5 fields đều true.

**4. Build lại riêng Web React đang ở cổng 8080:**

```powershell
docker compose -f "Web CellphoneS/docker-compose.web.yml" up -d --build web
```

Không dùng `docker compose down -v`, `--force-recreate` cho Frappe. Lệnh Web ở trên chỉ cập nhật container Nginx/React, không đụng container Frappe/MariaDB. Chỉ áp dụng nếu máy mày vẫn chạy theo `docker-compose.web.yml` của project.

## Demo nghiệm thu

1. Mở `http://localhost:8080/after-sales`; tạo Ticket loại `Complaint` cho `CUST-00001` về nhân viên tư vấn sai chương trình ưu đãi. Để `Đơn hàng liên quan` trống nếu khiếu nại không gắn với đơn.
2. Mở Ticket: bước **Mới tiếp nhận** → **Phân loại và giao xử lý** → **Thông báo phương án** → **Khách đồng ý - đóng phiếu**. Kiểm tra trạng thái `Closed` và phần lịch sử xử lý.
3. Với Ticket khác: **Yêu cầu bổ sung** → **Đã nhận bổ sung** → **Phân loại** → **Chuyển quản lý**. Đăng nhập tài khoản System Manager để thực hiện **Quản lý quyết định**.
4. Với phương án khách không đồng ý: **Khách không đồng ý - xem xét lại**; nếu đã escalated thì bước tiếp theo quay về **Chờ quản lý**.
5. Tạo một Complaint mới cùng Customer, chọn phiếu cũ trong combobox **Phiếu cùng sự việc** → hệ thống ghi Comment vào phiếu đang mở, không tạo Ticket mới.
6. Xác minh Ticket `Warranty` vẫn cập nhật bằng chức năng Hậu mãi cũ.

## Lưu ý về tính sẵn sàng

- **Chưa chạy Frappe trong môi trường máy của người dùng:** phải thực hiện cài, build và kiểm thử trên site của nhóm trước khi xem là hoàn tất.
- Không nên bật Workflow chung cho `Customer Support Ticket`: các Ticket khác sẽ bị ảnh hưởng. Patch này dùng state machine riêng cho `Complaint`.
- Phân quyền: DocType hiện tại chỉ cấp quyền mặc định `System Manager`. Muốn CSKH thường dùng được, thêm quyền Read/Create/Write trong **Role Permission Manager** cho role thích hợp, và cấp `Complaint Manager` hoặc `System Manager` cho quản lý; không tự động nới quyền trong patch.
- User có quyền chỉnh sửa DocType trực tiếp qua API có thể vượt qua quy tắc workflow này nếu tự sửa trường trạng thái. Muốn triển khai production cần bổ sung validation tại controller, bảo vệ read-only fields và audit/quyền chặt hơn. Phiên bản này là **tích hợp demo có validation qua các endpoint BPMN**, không phải engine BPMN hay hệ thống phê duyệt pháp lý.
- Đồng bộ đội: GitHub chỉ lưu mã, sơ đồ và tài liệu; thay đổi Frappe Custom Field là bước setup riêng trên mỗi site.
