# A4.5 – Phân tích nghiệp vụ: Quản lý chi phí, ABC và CLV

> Người phụ trách: Linh. Trạng thái: bản nháp Giai đoạn 2.
> **Toàn bộ số liệu chi phí trong tài liệu này là dữ liệu giả lập phục vụ đồ án, không phải dữ liệu nội bộ chính thức của CellphoneS.**

## 1. Phạm vi và mục tiêu

Hệ thống trả lời câu hỏi: *mỗi khách hàng đem lại bao nhiêu giá trị sau khi trừ chi phí thu hút và chi phí phục vụ?*

Chỉ quản lý **chi phí liên quan đến quản trị quan hệ khách hàng**. Không làm kế toán tổng thể (sổ cái, công nợ, thuế) và không làm Machine Learning.

Dữ liệu sẵn có (khảo sát Giai đoạn 1): `C360 Customer`, `Customer Order` (+ `Customer Order Item`), `Customer Support Ticket`, `CRM Lead`, `CRM Deal`. **Chưa có** giá vốn, chi phí thu hút, chi phí phục vụ, tham số CLV. Phần bổ sung tối thiểu: `C360 Cost Activity`, `C360 Customer Cost`, `C360 CLV Settings`.

## 2. Nhóm chi phí

| Mã | Loại chi phí | Ví dụ tại CellphoneS | Bản chất | Cách ghi nhận |
|---|---|---|---|---|
| COST-01 | Thu hút khách hàng | Quảng cáo Facebook để tạo Lead | **CAC** | Trực tiếp theo khách (số tiền thực) |
| COST-02 | Tư vấn bán hàng | Nhân viên tư vấn iPhone, laptop | Phục vụ, gián tiếp | **ABC**, driver = lượt tư vấn |
| COST-03 | Hỗ trợ khách hàng | Xử lý Support Ticket bảo hành | Phục vụ, gián tiếp | **ABC**, driver = Support Ticket |
| COST-04 | Chăm sóc sau bán | Gọi điện hỏi thăm sau 7 ngày | Phục vụ, gián tiếp | **ABC**, driver = cuộc gọi |
| COST-05 | Email Marketing | Gửi email ưu đãi phụ kiện | Phục vụ, gián tiếp | **ABC**, driver = email |
| COST-06 | Loyalty | Voucher, ưu đãi thành viên | Phục vụ, trực tiếp | Số tiền thực của voucher đã cấp |

### Phân biệt các khái niệm

- **CAC** (Customer Acquisition Cost): chi phí để có được khách *lần đầu*. Chỉ gồm COST-01. Tính **một lần**, không đưa vào chi phí phục vụ hằng năm.
- **Chi phí phục vụ / duy trì** (Cs): COST-02 đến COST-06, phát sinh trong quá trình bán và chăm sóc.
- **Chi phí trực tiếp**: biết chính xác khoản tiền thuộc về khách nào (voucher của chị Mai, CAC của khách đến từ một chiến dịch xác định). Ghi theo giá trị thực, `quantity = 1`.
- **Chi phí gián tiếp**: lương nhân viên tư vấn, chi phí tổng đài... không gán thẳng được cho khách. Gom thành *Cost Pool* và phân bổ theo ABC.

### Quy tắc tránh tính trùng

1. Mỗi khoản chi chỉ thuộc **một** hoạt động: tiền lương nhân viên tư vấn nằm trong pool COST-02, không được đưa tiếp vào COST-03.
2. Voucher (COST-06) ghi trực tiếp, không đưa vào pool nào của ABC.
3. CAC (COST-01) chỉ vào `acquisition_cost`, không cộng vào `service_cost`.
4. Mỗi chứng từ nguồn (ticket, cuộc gọi...) chỉ phát sinh **một** bản ghi chi phí (chống trùng theo `reference_doctype` + `reference_name` + `activity`).

## 3. Quy trình quản lý chi phí

| # | Bước | Vai trò | Nơi thực hiện |
|---|---|---|---|
| 1 | Thiết lập danh mục hoạt động (tên, nhóm, đơn vị driver) | Quản trị viên (System Manager) | `C360 Cost Activity` |
| 2 | Nhập Cost Pool của kỳ (tổng chi phí tháng) | Quản trị viên | `C360 Cost Activity` |
| 3 | Nhập tổng số đơn vị driver của kỳ | Quản trị viên | `C360 Cost Activity` |
| 4 | Hệ thống tính **Activity Rate** = Cost Pool / Total Driver | CRM (tự động) | `validate()` của DocType |
| 5 | Nhân viên phát sinh hoạt động phục vụ khách | Nhân viên tư vấn / CSKH | Ngoài hệ thống hoặc từ ticket |
| 6 | Ghi nhận số lượng hoạt động cho khách | Nhân viên được phân quyền | `C360 Customer Cost` |
| 7 | Hệ thống lấy đơn giá của kỳ, tính `total_cost = quantity × unit_cost`, **lưu đơn giá tại thời điểm ghi** | CRM (tự động) | `C360 Customer Cost` |
| 8 | Tổng hợp chi phí theo khách, theo loại, theo thời gian | CRM (API) | `customer_cost.py` |
| 9 | Dùng chi phí phục vụ + CAC để tính CLV, phân nhóm khách | CRM (API) | `calculate_clv` |

Quyền theo Role sẵn có: Administrator/System Manager cấu hình; Sales Manager xem và quản lý trong phạm vi User Permission. Mọi API tổng hợp cũng lọc tập khách được phép đọc. Không tạo Role mới.

| Phòng ban | Nhóm được ghi nhận |
|---|---|
| C360 Customer Service | COST-03 Support, COST-04 After-sales Care |
| C360 Operations | COST-02 Consulting, COST-04 After-sales Care |
| C360 Marketing | COST-01 Acquisition, COST-05 Email Marketing, COST-06 Loyalty |

Nhân viên chỉ xem dòng chi phí do mình ghi; quyền khách hàng vẫn được kiểm tra, Marketing còn cần consent. Ghi vượt tổng driver của kỳ bị từ chối. Chứng từ nguồn phải đọc được và thuộc đúng khách. Hoạt động đã có chi phí khóa cả định mức, category, tên và đơn vị driver; đơn vị tiền tệ của ba DocType là VND. CAC chỉ tích lũy đến ngày tính CLV, bao gồm CAC trước cửa sổ quan sát.

## 4. Bộ giả định chi phí (giả lập)

### 4.1 Cost Pool theo tháng

| Hoạt động | Nhóm | Cost Pool (VNĐ/tháng) | Cost Driver | Tổng driver | Activity Rate |
|---|---|---:|---|---:|---:|
| Tư vấn bán hàng | COST-02 | 3.000.000 | Lượt tư vấn | 100 | 30.000 |
| Hỗ trợ khách hàng | COST-03 | 2.500.000 | Support Ticket | 50 | 50.000 |
| Gọi điện chăm sóc | COST-04 | 1.500.000 | Cuộc gọi | 100 | 15.000 |
| Email Marketing | COST-05 | 500.000 | Email | 1.000 | 500 |
| Thu hút khách hàng | COST-01 | (trực tiếp) | – | – | số tiền thực |
| Voucher / Loyalty | COST-06 | (trực tiếp) | – | – | số tiền thực |

### 4.2 Tham số CLV (cấu hình trong `C360 CLV Settings`)

| Tham số | Giá trị giả lập | Lý do |
|---|---|---|
| Tỷ suất lợi nhuận gộp M | 10% | Thiết bị điện tử bán lẻ có biên mỏng; trùng ví dụ của đề |
| Số năm duy trì T | 3 | Chu kỳ thay điện thoại khoảng 2–3 năm |
| Kỳ quan sát | 12 tháng gần nhất | Theo yêu cầu đề |
| Ngưỡng High / Medium / Low | ≥ 5 triệu / 2–5 triệu / 0–2 triệu | Theo đề; Negative nếu CLV < 0 |

Ngưỡng và M, T là giả định đồ án, không phải quy định của CellphoneS.

### 4.3 Quy đổi về năm

Kỳ quan sát mặc định là **12 tháng gần nhất** (cấu hình `observation_months`). Hệ thống không suy tần suất từ tuổi quan hệ của từng khách; quy đổi theo độ dài cửa sổ cấu hình:

- Tần suất mua `F = số đơn hợp lệ trong kỳ × 12 / observation_months`. Với kỳ 12 tháng, F chính là số đơn hợp lệ trong 12 tháng gần nhất.
- Chi phí phục vụ năm `Cs = tổng chi phí phục vụ trong kỳ × 12 / observation_months`.
- Hạn chế: khách mới mua chưa đủ 12 tháng bị ước lượng thấp (thận trọng), nhưng không bị phóng đại. Báo cáo phải nêu rõ hạn chế này.

### 4.4 Đơn hàng hợp lệ

Dùng lại hàm `is_confirmed_purchase` của nhóm (`api/orders.py`): đơn `Completed`, `payment_status = Paid` và có `paid_at`. Như vậy đơn Draft, Confirmed, Processing, Cancelled và Refunded đều bị loại.

## 5. Ví dụ kiểm chứng

**ABC – KH001, tháng giả lập:** 3×30.000 + 2×50.000 + 4×15.000 + 10×500 = 90.000 + 100.000 + 60.000 + 5.000 = **255.000 VNĐ**.

**CLV – chị Mai:** AOV 8.000.000, F = 2, M = 10%, Cs = 400.000, T = 3, CAC = 300.000.
(8.000.000 × 2 × 10% − 400.000) × 3 − 300.000 = (1.600.000 − 400.000) × 3 − 300.000 = **3.300.000 VNĐ** → Medium Value.

## 6. Chiến lược chăm sóc theo nhóm (đề xuất)

| Nhóm | Hướng chăm sóc |
|---|---|
| High Value | Ưu tiên tư vấn, ưu đãi nâng cấp, mời tham gia chương trình thành viên |
| Medium Value | Gợi ý phụ kiện, bảo hiểm, nhắc thay thế thiết bị |
| Low Value | Chăm sóc tự động qua email, hạn chế cuộc gọi tốn chi phí |
| Negative Value | Rà soát chi phí phục vụ, tối ưu kênh chăm sóc |
| Insufficient Data | Thu thập thêm dữ liệu, chưa kết luận |

CLV **không** được dùng để từ chối bảo hành hay hỗ trợ chính đáng, và không thay thế hạng thành viên Loyalty.

## 7. Quyết định thiết kế cần thống nhất với nhóm

1. Ghi nhận chi phí tư vấn, gọi điện, email lúc đầu là **nhập thủ công**; tự động từ Support Ticket là phần nâng cao.
2. Giá vốn không có, nên dùng tham số `gross_margin` chung (có thể mở rộng theo sản phẩm sau).
3. Dữ liệu demo A4.5 là bản ghi riêng, đánh dấu giả lập, không trùng bộ dữ liệu chung.
