# A4.5 – Final Review & Acceptance (review độc lập)

> **Bản review lịch sử, trước đợt sửa của Codex.** Các nhãn PASS, số khách, tình trạng triển khai và kết luận bên dưới không phải trạng thái cuối. Xem `NGHIEM_THU_A45.md` ở gốc repo và tài liệu test hiện tại: đã bổ sung 14 test, toàn app 76/76 đạt, seed có 20 khách. Giữ phần dưới để truy vết nhận định ban đầu.

> Ngày review: 02/12/2026. Phạm vi: nhánh `feature/customer-cost-clv` so với `feature/frappe-crm-native`. Site kiểm thử: `crm.localhost:8001` (site riêng, dữ liệu giả lập).
> Người review không mặc định kết quả trước đó là đúng: đã chạy lại test, đọc lại diff và viết thêm test cho các trường hợp bị bỏ sót.

## 1. Lỗi phát hiện trong review và đã sửa

| # | Mức | Lỗi | Hậu quả | Sửa | Kiểm chứng |
|---|---|---|---|---|---|
| 1 | Cao | Khi gộp khách (Golden Record), chi phí của hồ sơ bị gộp **không được chuyển** sang hồ sơ giữ lại | Mất toàn bộ chi phí và CAC trong CLV của khách gộp; chi phí treo ở hồ sơ đã lưu trữ | `api/merge.py`: thêm `_cost_dependencies` và chuyển chi phí cùng giao dịch gộp (rollback chung). Không đưa vào `MERGE_DOCTYPES` để không phá test hiện có của nhóm | `test_costs_follow_customer_merge` đạt; `test_merge` của nhóm vẫn đạt |
| 2 | Thấp | Tab hiển thị cùng một hoạt động hai lần khi hoạt động có hai kỳ đơn giá (ví dụ Hỗ trợ khách hàng 50.000 và 55.000) | Biểu đồ cơ cấu chi phí gây hiểu nhầm | `get_customer_value_summary` gộp theo tên hoạt động | Kiểm tra trên giao diện (khách CUST-00016) |
| 3 | Thông tin | Báo cáo trước đó ghi 14 test, một số trường hợp chưa có test (đơn hoàn tiền, đơn chưa thanh toán, cửa sổ ≠ 12 tháng, merge, quyền theo người dùng) | Thiếu bằng chứng | Thêm 5 test (lớp `TestCustomerCostReview`) | 19/19 đạt |
| 4 | Thông tin | Tài liệu tham khảo ghi volume/issue 66(5) cho bài HBR 1988 và chưa kiểm tra | Có thể sai thông tin | Đối chiếu nguồn, bỏ chi tiết chưa xác minh, thêm DOI/URL (mục 6) | – |

Không phát hiện lỗi công thức ABC hay CLV.

## 2. Requirement Traceability Matrix

Trạng thái: PASS = đã có test hoặc kiểm chứng thực tế; PARTIAL = làm một phần; NOT TESTED = có code nhưng chưa kiểm chứng; N/A = ngoài phạm vi bắt buộc.

| Mã | Yêu cầu (từ brief) | File triển khai | Test / kiểm chứng | Minh chứng | Trạng thái |
|---|---|---|---|---|---|
| R01 | Khảo sát repo, DocType, API hiện có (GĐ1) | `docs/design/a45-cost-abc-clv-analysis.md` §1, bảng mapping trong báo cáo | Đọc source nhánh native | Phiên làm việc GĐ1 | PASS |
| R02 | Phân tích nghiệp vụ, 6 nhóm chi phí COST-01..06, phân biệt CAC/chi phí phục vụ, chống tính trùng (GĐ2) | `docs/design/a45-cost-abc-clv-analysis.md` | Review tài liệu | – | PASS |
| R03 | Quy trình ghi nhận và phân bổ chi phí 9 bước | như trên §3 | Review | – | PASS |
| R04 | Dữ liệu giả lập ghi rõ là giả lập | `cost_demo.py`, mọi tài liệu, cờ `is_simulated`, `notes` demo | Review | `04-…jpg` | PASS |
| R05 | DocType `C360 Cost Activity`, đủ field, tính đơn giá, chặn âm/0, kỳ rõ ràng | `doctype/c360_cost_activity/*` | TC01–TC03 | `02-…jpg` | PASS |
| R06 | Không ghi đè đơn giá lịch sử khi đổi định mức | `c360_cost_activity.py` (đóng băng khi đã có chi phí), `c360_customer_cost.py` (lưu `unit_cost`) | TC06 | – | PASS |
| R07 | DocType `C360 Customer Cost`, Link khách, lấy đơn giá, tính tổng, kiểm tra hợp lệ, truy xuất chứng từ nguồn | `doctype/c360_customer_cost/*` | TC04, TC05, TC07 | – | PASS |
| R08 | Chống ghi trùng khi lấy từ chứng từ | `validate_reference` | TC08 | – | PASS (cơ chế); tự động lấy từ ticket: N/A |
| R09 | Phân quyền: Admin/Manager quản lý; nhân viên ghi nhận; người khác bị chặn; không tạo Role mới | JSON permissions, `cost_permissions.py`, `hooks.py`, `cost_clv.require_management` | TC14, `test_department_user_only_sees_own_costs` | – | PASS |
| R10 | DocType thuộc Custom App, đồng bộ bằng migrate, bàn giao qua Git | `backend/cellphones_c360/...`, `docs/deployment/a45-handover.md` | `bench migrate` thành công; patch áp trên bản sạch | – | PASS (migrate trên site khác chưa thử) |
| R11 | ABC: Activity Rate, Allocated Cost, tổng theo khách/loại/kỳ, lịch sử | `cost_clv.activity_rate`, `api/customer_cost.py` | TC02, TC05; KH001 = 255.000 | `05-test-output.txt` | PASS |
| R12 | Kiểm chứng ABC: 1 hoạt động, nhiều hoạt động, driver = 0, đổi đơn giá, ghi trùng, tổng phân bổ so với Cost Pool | `get_abc_summary.pools` | TC03, TC05, TC06, TC08; đối chiếu pool trên dữ liệu demo | `docs/testing/a45-test-and-demo.md` | PASS |
| R13 | Công thức CLV = (AOV×F×M − Cs)×T − CAC, ví dụ Mai = 3.300.000 | `cost_clv.compute_clv`, `calculate_customer_clv` | TC09 | `01-…jpg` | PASS |
| R14 | Chỉ đơn hợp lệ; bỏ đơn hủy; xử lý hoàn trả; kỳ 12 tháng; quy năm | `valid_orders` (dùng `is_confirmed_purchase`) | TC12, `test_unpaid_and_refunded…`, `test_observation_window…` | – | PASS (hoàn tiền một phần: dữ liệu không hỗ trợ, chỉ loại cả đơn Refunded) |
| R15 | Không tính trùng CAC với chi phí phục vụ | `calculate_customer_clv` | TC09, `test_cac_is_not_double_counted…` | – | PASS |
| R16 | Khách chưa đủ dữ liệu: hiển thị "Insufficient Data", không gán 0 | `calculate_customer_clv` | TC10 | `04-…jpg` | PASS |
| R17 | Tham số CLV cấu hình, không hardcode rải rác | `C360 CLV Settings`, `get_settings` | TC13 | – | PASS (giá trị mặc định dự phòng nằm tập trung ở `get_settings`) |
| R18 | Phân nhóm High / Medium / Low / Negative / Insufficient | `classify` | TC09, TC10, TC11, dữ liệu demo | `03-…jpg`, `04-…jpg` | PASS |
| R19 | API `customer_cost.py` (7 phương thức theo brief) | `api/customer_cost.py` | TC14, TC15, gọi thật qua trình duyệt | `docs/api/customer-cost-api.md` | PASS |
| R20 | API: kiểm quyền, kiểm đầu vào, xử lý lỗi, không hardcode, không lộ khóa, dùng chung công thức | như trên; không có API key trong repo | TC14; `git grep` bí mật (mục 4) | – | PASS |
| R21 | Giao diện quản lý chi phí (CRUD Desk) | DocType Desk | Mở danh sách Desk | `02-…jpg` | PASS |
| R22 | Tab *Customer Value & Cost*: 9 chỉ số, lịch sử, biểu đồ, màu đỏ-trắng-đen, VNĐ, loading/lỗi/trống, kỳ và giả định, kiểm quyền | `CustomerValueCost.vue` (patch) | Trình duyệt: Mai, Hân, Linh; TC15 | `01`, `03`, `04` | PASS (trạng thái lỗi mạng chưa chụp) |
| R23 | Tích hợp: tạo chi phí → hồ sơ cập nhật | – | Thử trên giao diện: ABC 255.000→285.000→255.000 | `docs/testing/a45-test-and-demo.md` | PASS |
| R24 | Dữ liệu demo ~20 khách, đa dạng nhóm CLV | `cost_demo.py` | Chạy seed, đối chiếu tay Mai/Hà/Hân | `docs/testing/a45-test-and-demo.md` | PARTIAL: 12 khách có chi phí (11 mới + 1 của nhóm), đủ 5 nhóm, ít hơn 20 |
| R25 | 15 Test Case TC01–TC15 | `test_c360_customer_cost.py` | 19/19 đạt | `05-test-output.txt` | PASS |
| R26 | Kịch bản demo | `docs/testing/a45-test-and-demo.md` §3, `START_HERE.md` | Diễn tập các bước trên trình duyệt | – | PASS |
| R27 | Báo cáo A4.5 đủ 10 mục | `docs/design/a45-report.md` | Review | – | PASS (cần gộp vào `Report - Nhóm XX.docx`) |
| R28 | Tài liệu tham khảo có thật | mục 6 bên dưới | Tra cứu thư mục | – | PASS (ở mức thông tin thư mục) |
| R29 | Git: nhánh riêng, commit theo nhóm, không lên GitHub, không merge main | `feature/customer-cost-clv` | `git log` | – | PASS (chưa push, đúng yêu cầu) |
| R30 | Không ảnh hưởng chức năng của nhóm | diff chỉ cộng thêm, 2 dòng `hooks.py`, 20 dòng `merge.py` | Test hồi quy của nhóm | – | PASS |
| R31 | Gộp khách: chi phí đi theo Golden Record | `api/merge.py` | `test_costs_follow_customer_merge` | – | PASS (sau khi sửa lỗi #1) |
| R32 | Tự động ghi nhận chi phí từ Support Ticket, tự cập nhật CLV định kỳ, cảnh báo CLV âm, biểu đồ | – | – | – | N/A (nâng cao, không làm); biểu đồ cơ cấu chi phí đã có |
| R33 | Patch frontend ổn định khi triển khai lại | `customer-cost-clv.patch` | `git am` thành công trên bản sạch `ab6cfc7b3` | – | PASS với điều kiện: áp **một lần** (áp lần hai sẽ lỗi, đã ghi trong hướng dẫn); script `setup.ps1 -Mode New` của nhóm không tự áp patch thứ hai |

## 3. Kiểm tra chuyên sâu

| Hạng mục | Kết quả |
|---|---|
| Công thức ABC | `Activity Rate = Cost Pool / Driver`; `Allocated = Rate × Quantity`; đối chiếu KH001 = 255.000. Đạt |
| Công thức CLV | `compute_clv` là hàm thuần, ví dụ Mai = 3.300.000; Hà, Hân khớp tính tay. Đạt |
| Đơn vị thời gian | Cost Pool tính theo **tháng**; CLV dùng **năm**. F và Cs đều nhân `12 / observation_months` (cùng hệ số), test cửa sổ 6 tháng cho kết quả nhân đôi đúng. Lưu ý: chi phí trong một kỳ ABC là theo tháng, còn Cs lấy tổng chi phí thực tế **ghi nhận trong cửa sổ**, không nhân thêm số tháng. Đạt |
| CAC và Service Cost | CAC lấy theo nhóm COST-01 trọn đời, loại khỏi Cs; voucher (COST-06) tính vào Cs. Đạt |
| Đơn hủy, hoàn tiền, chưa thanh toán | Chỉ đơn `Completed` + `Paid` + `paid_at`. Test cho hủy, hoàn tiền, chưa thanh toán. Đạt. Hạn chế: hoàn tiền một phần không có dữ liệu |
| Khách thiếu dữ liệu | `clv = null`, nhóm Insufficient Data, kèm lý do. Đạt |
| Phân quyền | API tổng hợp chỉ Management; nhân viên phòng ban chỉ thấy chi phí do mình ghi (cả `get_list` lẫn `check_permission`); tab ẩn khi `can_view_value = false`. Đạt. Chưa kiểm thử trên trình duyệt với tài khoản phòng ban (chỉ ở mức API) |
| Merge Golden Record | Có lỗi, đã sửa (mục 1) |
| Patch frontend | Áp sạch trên `ab6cfc7b3`; cần áp thủ công sau `cellphones-c360.patch` |
| Dữ liệu demo theo thời gian | Ngày đơn tính tương đối so với ngày chạy seed (02/12/2026). Đơn 300 ngày trước của Bảo ra khỏi cửa sổ 12 tháng khoảng 05/02/2027, đơn 200 ngày của Mai khoảng 16/05/2027; sau đó CLV thay đổi. Cần chạy lại trên site mới hoặc dùng tham số `as_of` |

## 4. Review Git diff

- 23 file mới và 2 file sửa so với nhánh nền, toàn bộ là phần cộng thêm; sửa file cũ chỉ ở `hooks.py` (+2 dòng) và `api/merge.py` (+20 dòng).
- Không có thay đổi ngoài phạm vi A4.5, không xóa dòng nào của nhóm.
- Không có mật khẩu, API key hay `.env` trong commit (`.env` bị `.gitignore` chặn). Kiểm tra bằng `git grep` các từ khóa password, secret, api_key trong các file mới: không có kết quả nào.
- File không cần thiết: không còn. Ảnh minh chứng nằm trong `evidence/a45/`.
- Cảnh báo LF/CRLF của Git trên Windows chỉ là cảnh báo.

## 5. Đã kiểm chứng và chưa kiểm chứng

**Đã kiểm chứng:** 19 test tự động; tính tay Mai, Hà, Hân; tab Customer Value & Cost trên trình duyệt với khách Medium, Negative, Insufficient; vòng tích hợp tạo/xóa chi phí; hồi quy 5 module test của nhóm; patch áp sạch; bật/tắt bằng script `.bat`.

**Chưa kiểm chứng:** cài lại trên máy thành viên khác; kiểm thử trên trình duyệt với tài khoản phòng ban; giao diện di động; trạng thái lỗi mạng của tab; hiệu năng với hàng nghìn khách (`get_customer_value_report` tính từng khách một); toàn bộ test suite của app (lỗi môi trường thiếu user `crm.user1@example.com` có từ trước).

## 6. Tài liệu tham khảo – kết quả xác minh

| Nguồn | Xác minh |
|---|---|
| Cooper & Kaplan (1988), *Measure Costs Right*, HBR 9–10/1988, tr. 96–103 | Xác nhận tiêu đề, tác giả, số tháng và trang từ nhà xuất bản HBR và danh mục thư mục. Volume/issue chưa xác minh nên đã bỏ khỏi báo cáo |
| Kaplan & Cooper (1998), *Cost & Effect*, HBS Press | Xác nhận qua danh mục thư viện (ISBN 0-87584-788-9) |
| Gupta và cộng sự (2006), *Modeling Customer Lifetime Value*, JSR 9(2), 139–155 | Xác nhận trang nhà xuất bản/HBS, DOI 10.1177/1094670506293810 |
| Kumar & Reinartz (2012), *CRM: Concept, Strategy, and Tools*, ấn bản 2, Springer | Xác nhận trang Springer, DOI 10.1007/978-3-642-20110-3 |
| Frappe Framework docs (Controllers, Hooks, REST API) | Xác nhận các trang tồn tại |

Báo cáo chỉ trích dẫn ở mức khái niệm, không trích số trang hay câu chữ.
