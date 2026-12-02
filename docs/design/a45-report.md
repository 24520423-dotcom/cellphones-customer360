# A4.5. Quản lý chi phí và giá trị khách hàng tại CellphoneS

> Nội dung để tích hợp vào `Report - Nhóm XX.docx`. Người thực hiện: Linh. Toàn bộ số liệu chi phí là **dữ liệu giả lập phục vụ đồ án**, không phải dữ liệu nội bộ của CellphoneS.

## 1. Giới thiệu bài toán

**Bối cảnh.** Một doanh nghiệp bán lẻ điện thoại, laptop và phụ kiện như CellphoneS tạo doanh thu từ nhiều khách hàng, nhưng mỗi khách tiêu tốn nguồn lực khác nhau: có người mua một lần rồi thôi, có người liên tục nhờ tư vấn, bảo hành và chăm sóc. Chỉ nhìn tổng doanh thu sẽ đánh giá sai giá trị của khách hàng.

**Vấn đề.** Hệ thống Customer 360 của nhóm đã có hồ sơ khách hàng, đơn hàng, Lead, Deal và hỗ trợ sau bán, nhưng chưa trả lời được: *khách hàng này đem lại bao nhiêu lợi nhuận sau khi trừ chi phí thu hút và chi phí phục vụ?*

**Mục tiêu.** Xây dựng chức năng (1) ghi nhận chi phí gắn với khách hàng, (2) phân bổ chi phí gián tiếp theo hoạt động (ABC), (3) ước tính giá trị vòng đời khách hàng (CLV), (4) hiển thị kết quả trong hồ sơ Customer 360 trên Frappe CRM. Phạm vi chỉ gồm chi phí liên quan đến quản trị quan hệ khách hàng, không phải hệ thống kế toán.

## 2. Cơ sở lý thuyết

**Quản lý chi phí trong CRM.** Là việc nhận diện, ghi nhận và gắn chi phí marketing, bán hàng, dịch vụ với từng khách hoặc nhóm khách để đánh giá khách hàng theo lợi nhuận chứ không chỉ theo doanh thu.

**Customer Acquisition Cost (CAC).** Chi phí để có được một khách hàng mới, ví dụ quảng cáo tạo Lead. Phát sinh chủ yếu một lần, ở đầu quan hệ.

**Activity-Based Costing (ABC).** Phương pháp phân bổ chi phí gián tiếp dựa trên các hoạt động tạo ra chi phí (Cooper & Kaplan, 1988). Các khái niệm: *Activity* (hoạt động, như một lượt tư vấn), *Cost Pool* (tổng chi phí của hoạt động trong kỳ), *Cost Driver* (đơn vị đo mức sử dụng hoạt động, như số lượt tư vấn), *Activity Rate* = Cost Pool / tổng Cost Driver. Chi phí phân bổ cho khách = Activity Rate × số đơn vị hoạt động khách sử dụng. Khác với chia đều cho mọi khách, ABC làm khách dùng nhiều dịch vụ gánh nhiều chi phí hơn.

**Customer Lifetime Value (CLV).** Giá trị hiện tại hoặc dự kiến của toàn bộ dòng lợi nhuận mà khách đem lại trong suốt quan hệ với doanh nghiệp (Gupta và cộng sự, 2006). Khác doanh thu ở chỗ CLV tính lợi nhuận và trừ chi phí.

**Quan hệ giữa chi phí phục vụ và giá trị khách hàng.** ABC cung cấp chi phí phục vụ (Cs) và hệ thống ghi nhận CAC là hai đầu vào trừ vào lợi nhuận gộp trong công thức CLV. Khách có doanh thu cao nhưng chi phí phục vụ lớn vẫn có thể có CLV thấp hoặc âm.

## 3. Áp dụng vào Case Study CellphoneS

| Mã | Nhóm chi phí | Ví dụ | Cách ghi nhận |
|---|---|---|---|
| COST-01 | Thu hút khách hàng | Quảng cáo Facebook tạo Lead | Trực tiếp (CAC) |
| COST-02 | Tư vấn bán hàng | Nhân viên tư vấn điện thoại | ABC, driver: lượt tư vấn |
| COST-03 | Hỗ trợ khách hàng | Xử lý Support Ticket | ABC, driver: Support Ticket |
| COST-04 | Chăm sóc sau bán | Gọi điện hỏi thăm | ABC, driver: cuộc gọi |
| COST-05 | Email Marketing | Email giới thiệu ưu đãi | ABC, driver: email |
| COST-06 | Loyalty | Voucher, ưu đãi thành viên | Trực tiếp |

**Giả định (giả lập, theo tháng):**

| Hoạt động | Cost Pool | Cost Driver | Tổng driver | Activity Rate |
|---|---:|---|---:|---:|
| Tư vấn bán hàng | 3.000.000 | Lượt tư vấn | 100 | 30.000 |
| Hỗ trợ khách hàng | 2.500.000 | Support Ticket | 50 | 50.000 |
| Gọi điện chăm sóc | 1.500.000 | Cuộc gọi | 100 | 15.000 |
| Email Marketing | 500.000 | Email | 1.000 | 500 |

Tham số CLV: tỷ suất lợi nhuận gộp M = 10%, thời gian duy trì T = 3 năm, kỳ quan sát 12 tháng, ngưỡng phân nhóm 5 triệu và 2 triệu VNĐ. Nhóm không có giá vốn, nên M là tham số cấu hình thay cho giá vốn từng sản phẩm. Để tránh tính trùng: mỗi khoản chi thuộc đúng một hoạt động; CAC chỉ nằm ở `acquisition_cost`, không cộng vào chi phí phục vụ; voucher ghi trực tiếp, không đưa vào Cost Pool; mỗi chứng từ nguồn chỉ tính một lần cho mỗi hoạt động.

## 4. Phân tích và thiết kế hệ thống

**Yêu cầu chức năng.** Quản lý danh mục hoạt động và định mức theo kỳ; ghi nhận chi phí theo khách; tính ABC; tính CLV và phân nhóm; API; tab *Customer Value & Cost* trong Customer 360.

**Quy trình nghiệp vụ.** Quản trị viên thiết lập hoạt động, Cost Pool và tổng driver của kỳ → hệ thống tính Activity Rate → nhân viên phát sinh hoạt động → ghi nhận số lượng cho khách → hệ thống lấy đơn giá của kỳ, lưu đơn giá tại thời điểm ghi và tính tổng tiền → tổng hợp theo khách, theo loại, theo thời gian → dùng chi phí phục vụ và CAC để tính CLV.

**Thiết kế DocType** (tái sử dụng `C360 Customer`, không tạo lại):

| DocType | Vai trò | Trường chính |
|---|---|---|
| `C360 Cost Activity` | Danh mục hoạt động và định mức theo kỳ | `activity_name`, `cost_category`, `cost_type` (Allocated ABC / Direct), `cost_pool`, `total_driver_quantity`, `unit_cost` (tự tính), `effective_from/to`, `is_active` |
| `C360 Customer Cost` | Chi phí gắn khách | `customer` (Link C360 Customer), `activity`, `posting_date`, `quantity`, `unit_cost` (đơn giá lịch sử), `total_cost`, `reference_doctype/name`, `is_simulated` |
| `C360 CLV Settings` (Single) | Tham số CLV cấu hình được | `gross_margin_percent`, `retention_years`, `observation_months`, ngưỡng High/Medium |

Quan hệ: `C360 Customer` 1—n `C360 Customer Cost` n—1 `C360 Cost Activity`; đơn hàng lấy từ `Customer Order` hiện có. Các ràng buộc: Cost Pool không âm, driver > 0, không chồng kỳ, hoạt động đã có chi phí thì không đổi định mức (phải tạo kỳ mới), không ghi trùng chứng từ nguồn, ngày ghi nằm trong kỳ hiệu lực.

**Thiết kế API** (`api/customer_cost.py`): `get_cost_activities`, `create_customer_cost`, `get_customer_costs`, `get_abc_summary`, `calculate_clv`, `get_customer_value_summary`, `get_customer_value_report` (chi tiết ở `docs/api/customer-cost-api.md`). Mọi công thức nằm ở `cost_clv.py` và dùng chung.

**Phân quyền.** Dùng Role sẵn có của nhóm, không tạo Role mới: System Manager cấu hình; Sales Manager quản lý và xem theo User Permission của khách. Các Role phòng ban chỉ ghi category được giao và chỉ thấy chi phí do mình ghi, không xem CLV/ABC tổng hợp. CSKH ghi COST-03/04, Vận hành COST-02/04, Marketing COST-01/05/06. Chứng từ nguồn phải đọc được và cùng khách; driver tổng của kỳ là giới hạn phân bổ, được khóa giao dịch khi ghi nhận.

## 5. Phương pháp tính toán

- **Chi phí khách hàng:** `total_cost = quantity × unit_cost`.
- **ABC:** `Activity Rate = Cost Pool / Total Cost Driver`; `Allocated Cost = Activity Rate × Quantity`; `Total ABC Cost = Σ Allocated Cost`.
- **CLV:** `CLV = (AOV × F × M − Cs) × T − CAC`, trong đó AOV = doanh thu / số đơn hợp lệ, F = số đơn hợp lệ trong kỳ quan sát quy về năm, Cs = chi phí phục vụ (ABC cộng chi phí trực tiếp ngoài CAC) trong kỳ quy về năm, CAC = tổng chi phí COST-01.
- **Đơn hợp lệ:** `Completed`, `Paid` và có thời điểm thanh toán (hàm `is_confirmed_purchase` của nhóm); loại đơn hủy, nháp và hoàn tiền.
- **Phân nhóm:** High ≥ 5.000.000; Medium từ 2.000.000 đến dưới 5.000.000; Low từ 0 đến dưới 2.000.000; Negative nếu CLV < 0; Insufficient Data nếu chưa có đơn hợp lệ (không gán 0).

**Ví dụ chi tiết.** Khách KH001 trong tháng: 3 lượt tư vấn × 30.000 = 90.000; 2 ticket × 50.000 = 100.000; 4 cuộc gọi × 15.000 = 60.000; 10 email × 500 = 5.000; tổng ABC = **255.000 VNĐ**.
Chị Nguyễn Thị Mai: AOV 8.000.000, F = 2, M = 10%, Cs = 255.000 (ABC) + 145.000 (voucher) = 400.000, T = 3, CAC = 300.000. Lợi nhuận gộp năm = 1.600.000; sau chi phí phục vụ = 1.200.000; CLV = 1.200.000 × 3 − 300.000 = **3.300.000 VNĐ** (Medium Value).

## 6. Hiện thực trên Frappe CRM

- Giao diện quản lý hoạt động và ghi nhận chi phí dùng CRUD chuẩn của Frappe Desk: `/app/c360-cost-activity`, `/app/c360-customer-cost`, `/app/c360-clv-settings`.
- Tính ABC: `validate()` của `C360 Cost Activity` tự tính đơn giá; `C360 Customer Cost` tự lấy đơn giá của kỳ, lưu lại và tính tổng.
- Tính CLV: hàm `calculate_customer_clv` đọc đơn hợp lệ, chi phí và tham số, trả kết quả cho API.
- Tích hợp: tab **Customer Value & Cost** trong trang chi tiết Customer 360 (component Vue `CustomerValueCost.vue`) hiển thị 9 chỉ số, biểu đồ cơ cấu chi phí theo hoạt động, lịch sử chi phí, kỳ tính và các giả định; có trạng thái đang tải, lỗi và chưa đủ dữ liệu; chỉ hiện cho người có quyền. Màu đỏ, trắng, đen theo giao diện của nhóm. Hình minh họa: `evidence/a45/01-customer-value-cost-mai-medium.jpg`.

## 7. Dữ liệu và kết quả thực nghiệm

Bộ dữ liệu demo gồm 20 khách có chi phí, 10 hoạt động và 75 bản ghi chi phí. Trên site hiện có: 19 khách A4.5 và 1 khách dùng chung của nhóm; trên site mới chưa có khách dùng chung, seed tự tạo hồ sơ đa kênh thay thế. Hai kỳ ABC là tháng 10 và tháng 12/2026 khi seed ngày 02/12/2026. Kết quả chính (đầy đủ ở `docs/testing/a45-test-and-demo.md`):

| Khách | Doanh thu | Chi phí phục vụ/năm | CAC | CLV | Nhóm |
|---|---:|---:|---:|---:|---|
| Trần Văn Hùng | 50.000.000 | 600.000 | 500.000 | 12.700.000 | High |
| Lê Thu Hà | 30.000.000 | 355.000 | 400.000 | 7.535.000 | High |
| Nguyễn Thị Mai | 16.000.000 | 400.000 | 300.000 | 3.300.000 | Medium |
| Võ Minh Châu | 4.000.000 | 122.500 | 200.000 | 632.500 | Low |
| Bùi Gia Hân | 3.000.000 | 670.000 | 300.000 | −1.410.000 | Negative |
| Ngô Khánh Linh | 0 | 60.000 | 300.000 | không có | Insufficient Data |

**Kiểm thử sau sửa nghiệm thu:** toàn app 76/76 đạt, gồm 19 test A4.5 ban đầu, 14 test bảo vệ lỗi nghiệm thu và 43 test chức năng nền. Bộ mới kiểm tra scope Sales Manager, CAC tương lai, category lịch sử, chứng từ đúng khách/quyền đọc, giới hạn pool, mapping phòng ban, số không hữu hạn, VND, phân trang và replay 20 khách. Kết quả 12 khách cũ không đổi; bảng 8 khách bổ sung ở tài liệu test. Xem kết quả tái nghiệm thu trong `NGHIEM_THU_A45.md`.

## 8. Phân tích và đánh giá

- **Khách giá trị cao** (Hùng, Hà): mua sản phẩm giá trị lớn, chi phí phục vụ thấp so với lợi nhuận. Nên ưu tiên tư vấn nâng cấp và ưu đãi thành viên.
- **Khách chi phí phục vụ cao** (Hân): chi phí hỗ trợ và voucher vượt lợi nhuận gộp của một đơn 3.000.000. CLV âm cho thấy cần xem lại kênh chăm sóc (chuyển bớt sang email, hướng dẫn tự phục vụ), **không** được dùng để từ chối bảo hành hay hỗ trợ chính đáng.
- **Khách CLV thấp:** nhóm Low chủ yếu mua phụ kiện giá trị nhỏ; chăm sóc tự động chi phí thấp là phù hợp.
- **Giá trị cho doanh nghiệp:** nhìn khách theo lợi nhuận thay vì doanh thu, ra quyết định ngân sách chăm sóc, nhận diện khách tiêu tốn nhiều chi phí. Phân nhóm CLV không thay thế hạng thành viên Loyalty.

## 9. Hạn chế và hướng phát triển

- Dữ liệu chi phí là giả lập; Cost Pool và tham số không phản ánh CellphoneS thật.
- CLV theo mô hình đơn giản, dùng một tỷ suất lợi nhuận chung thay cho giá vốn từng sản phẩm.
- Chưa dự báo xác suất rời bỏ và chưa chiết khấu dòng tiền; khách mới (dưới 12 tháng) bị ước lượng thấp vì F không ngoại suy.
- Chi phí vẫn nhập thủ công. Hướng phát triển: tự ghi nhận chi phí khi Support Ticket hoàn tất (cơ chế chống trùng theo chứng từ nguồn đã có sẵn), tự cập nhật CLV định kỳ, biểu đồ theo thời gian, cảnh báo khách CLV âm, giá vốn theo sản phẩm.

## 10. Tài liệu tham khảo

Các nguồn dưới đây đã được đối chiếu với mục lục thư viện hoặc trang nhà xuất bản ngày 02/12/2026 (thông tin thư mục, không phải toàn văn).

1. Cooper, R. và Kaplan, R. S. (1988). *Measure Costs Right: Make the Right Decisions*. Harvard Business Review, số tháng 9–10/1988, trang 96–103. https://store.hbr.org/product/measure-costs-right-make-the-right-decisions/88503
2. Kaplan, R. S. và Cooper, R. (1998). *Cost & Effect: Using Integrated Cost Systems to Drive Profitability and Performance*. Harvard Business School Press. ISBN 0-87584-788-9.
3. Gupta, S., Hanssens, D., Hardie, B., Kahn, W., Kumar, V., Lin, N., Ravishanker, N. và Sriram, S. (2006). *Modeling Customer Lifetime Value*. Journal of Service Research, 9(2), 139–155. DOI: 10.1177/1094670506293810.
4. Kumar, V. và Reinartz, W. (2012). *Customer Relationship Management: Concept, Strategy, and Tools* (ấn bản 2). Springer. DOI: 10.1007/978-3-642-20110-3.
5. Frappe Framework Documentation: *Controllers* (https://frappeframework.com/docs/user/en/basics/doctypes/controllers), *Hooks* (https://frappeframework.com/docs/user/en/python-api/hooks) và *REST API* (https://docs.frappe.io/framework/user/en/api/rest).

Ghi chú: volume/số phát hành của bài báo (1) và nội dung chi tiết từng chương của các sách chưa được đối chiếu toàn văn, nên báo cáo chỉ trích dẫn ở mức khái niệm (định nghĩa ABC, CLV), không trích số trang hay câu chữ cụ thể.
