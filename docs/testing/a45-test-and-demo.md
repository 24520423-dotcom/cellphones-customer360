# A4.5 – Dữ liệu demo, Test Case và kịch bản demo

> Dữ liệu giả lập phục vụ đồ án, không phải dữ liệu của CellphoneS. Ngày kiểm thử: 02/12/2026, site riêng `crm.localhost:8001`.

## 1. Dữ liệu demo

Nạp bằng (idempotent, chạy lại không tạo trùng):

```powershell
docker exec -u frappe -w /home/frappe/frappe-bench <container> bench --site crm.localhost execute cellphones_c360.cost_demo.seed
```

- 11 khách hàng mới dùng email `@a45.example.test` và 1 khách của bộ demo chung (`CUST-00001`, chỉ **thêm** dòng chi phí, không sửa khách hay đơn).
- Đơn hàng dùng mã sản phẩm tiền tố `A45-`, đi qua đúng luồng Draft → Confirmed → Processing → Paid → Completed.
- 10 hoạt động chi phí: 4 hoạt động ABC × 2 kỳ (2 tháng trước và tháng hiện tại; đơn giá Support Ticket đổi từ 50.000 lên 55.000 ở kỳ hiện tại) và 2 hoạt động Direct (CAC, voucher).
- Tham số CLV: M = 10%, T = 3 năm, kỳ quan sát 12 tháng, ngưỡng 5 triệu / 2 triệu.

### Kết quả hệ thống (tính ngày 02/12/2026)

| Khách | Đơn hợp lệ | Doanh thu | F | Cs/năm | CAC | CLV | Nhóm |
|---|---:|---:|---:|---:|---:|---:|---|
| CUST-00001 Khách Demo Trực Tuyến A | 2 | 23.000.000 | 2 | 202.000 | 400.000 | 5.894.000 | High |
| CUST-00009 Nguyễn Thị Mai | 2 | 16.000.000 | 2 | 400.000 | 300.000 | **3.300.000** | Medium |
| CUST-00010 Trần Văn Hùng | 2 | 50.000.000 | 2 | 600.000 | 500.000 | 12.700.000 | High |
| CUST-00011 Lê Thu Hà | 1 | 30.000.000 | 1 | 355.000 | 400.000 | 7.535.000 | High |
| CUST-00012 Phạm Quốc Bảo | 3 | 18.000.000 | 3 | 600.000 | 300.000 | 3.300.000 | Medium |
| CUST-00013 Lý Hoài Nam | 2 | 10.000.000 | 2 | 214.000 | 200.000 | 2.158.000 | Medium |
| CUST-00014 Võ Minh Châu | 1 | 4.000.000 | 1 | 122.500 | 200.000 | 632.500 | Low |
| CUST-00015 Đặng Thanh Tùng | 2 | 4.000.000 | 2 | 108.000 | 250.000 | 626.000 | Low |
| CUST-00016 Bùi Gia Hân | 1 | 3.000.000 | 1 | 670.000 | 300.000 | −1.410.000 | Negative |
| CUST-00017 Hoàng Đức Anh | 1 | 1.500.000 | 1 | 265.000 | 250.000 | −595.000 | Negative |
| CUST-00018 Ngô Khánh Linh | 0 | 0 | – | 60.000 | 300.000 | – | Insufficient Data |
| CUST-00019 Đỗ Thế Vinh (chỉ có đơn Cancelled) | 0 | 0 | – | 90.000 | 150.000 | – | Insufficient Data |

### Đối chiếu tính thủ công

Công thức: CLV = (AOV × F × 10% − Cs) × 3 − CAC.

- **Mai:** (8.000.000 × 2 × 10% − 400.000) × 3 − 300.000 = (1.600.000 − 400.000) × 3 − 300.000 = **3.300.000** ✔.
  Cs = 255.000 (ABC: 3×30.000 + 2×50.000 + 4×15.000 + 10×500) + 145.000 (voucher) = 400.000 ✔.
- **Hà:** Cs = 6×30.000 + 8×15.000 + 1×55.000 = 355.000; CLV = (3.000.000 − 355.000) × 3 − 400.000 = 7.535.000 ✔.
- **Hân:** Cs = 180.000 + 4×50.000 + 2×55.000 + 75.000 + 5.000 + 100.000 = 670.000; CLV = (300.000 − 670.000) × 3 − 300.000 = −1.410.000 ✔.

Đối chiếu Cost Pool (`get_abc_summary`): chi phí phân bổ của các khách demo luôn **nhỏ hơn hoặc bằng** Cost Pool tháng
(ví dụ Tư vấn kỳ 1: 1.680.000 / 3.000.000), phần còn lại thuộc các khách hàng khác chưa được nhập trong demo.

## 2. Test Case và kết quả

Chạy tự động (19 test, tất cả đạt: TC01–TC15 và 5 trường hợp review độc lập):

```powershell
docker exec -u frappe -w /home/frappe/frappe-bench <container> bench --site crm.localhost run-tests --app cellphones_c360 --module cellphones_c360.cellphones_customer_360.doctype.c360_customer_cost.test_c360_customer_cost
```

| ID | Nội dung | Kết quả mong đợi | Kết quả thực tế |
|---|---|---|---|
| TC01 | Tạo hoạt động chi phí | Lưu thành công | Đạt |
| TC02 | Tính đơn giá ABC | 30.000 / 50.000 / 15.000 / 500 | Đạt |
| TC03 | Cost Driver bằng 0 hoặc Cost Pool âm | Từ chối, không chia cho 0 | Đạt |
| TC04 | Ghi nhận chi phí 3 × 30.000 | total_cost = 90.000 | Đạt |
| TC05 | Khách có nhiều hoạt động | Tổng ABC = 255.000 | Đạt |
| TC06 | Đổi định mức | Chi phí cũ giữ 30.000; sửa pool của hoạt động đã dùng bị từ chối; kỳ mới 40.000 | Đạt |
| TC07 | Chi phí không hợp lệ (số lượng 0, ngoài kỳ, âm, Direct số lượng ≠ 1, tham chiếu thiếu) | Từ chối | Đạt |
| TC08 | Ghi trùng chứng từ nguồn | Từ chối lần hai; hoạt động khác vẫn được | Đạt |
| TC09 | CLV của Mai | 3.300.000, Medium | Đạt |
| TC10 | Khách chưa có đơn | `clv = null`, Insufficient Data | Đạt |
| TC11 | CLV âm | −(...) và Negative Value | Đạt |
| TC12 | Đơn bị hủy | Không tính vào CLV | Đạt |
| TC13 | Đổi tham số hoặc thêm chi phí | CLV cập nhật đúng | Đạt |
| TC14 | Người dùng chỉ có Role CSKH | PermissionError ở API tổng hợp, `can_view_value = false` | Đạt |
| TC15 | Tích hợp Customer 360 | Summary khớp `calculate_clv`; lịch sử có tên hoạt động | Đạt |

**Kiểm thử tích hợp trên giao diện (trình duyệt):** mở `/crm/customer360/CUST-00009` → tab *Customer Value & Cost* hiển thị
ABC 255.000, CLV 3.300.000, Medium Value. Ghi thêm 1 lượt tư vấn (30.000) → ABC 285.000, CLV 3.210.000; xóa bản ghi → về lại 255.000 và 3.300.000.

Các trường hợp review độc lập (lớp `TestCustomerCostReview`): đơn chưa thanh toán và đơn hoàn tiền không được tính; cửa sổ quan sát 6 tháng quy về năm đúng (F và Cs nhân đôi); CAC không lọt vào chi phí phục vụ và đơn ngoài cửa sổ bị bỏ qua; **chi phí đi theo khách khi gộp Golden Record** (`costs_moved`); nhân viên phòng ban chỉ thấy chi phí do mình ghi.

Hồi quy: các test hiện có của nhóm `test_merge`, `test_permissions`, `test_c360_customer`, `test_customer_order`, `test_customer_support_ticket` vẫn đạt.
Chạy toàn bộ `--app cellphones_c360` trên site mới báo lỗi do thiếu user `crm.user1@example.com` khi tạo test record của CRM Lead; lỗi này thuộc môi trường, không liên quan A4.5.

Chưa kiểm thử: tự động ghi nhận chi phí từ Support Ticket (phần nâng cao, chưa làm), trình duyệt di động, tải lớn.

Minh chứng: thư mục `evidence/a45/` (xem `evidence/a45/README.md`).

## 3. Kịch bản demo (chị Mai)

1. Đăng nhập Frappe CRM bằng tài khoản System Manager.
2. Mở Desk → **C360 Cost Activity** (`/app/c360-cost-activity`): xem Cost Pool, Cost Driver và Unit Cost từng hoạt động (Tư vấn: 3.000.000 / 100 = 30.000).
3. Mở danh sách **C360 Customer Cost** lọc khách `CUST-00009`.
4. Mở CRM → **Customer 360** → *Nguyễn Thị Mai* → tab **Customer Value & Cost**.
5. Xem 9 chỉ số: doanh thu 16.000.000, 2 đơn, AOV 8.000.000, F = 2, CAC 300.000, chi phí phục vụ 400.000, ABC 255.000, CLV 3.300.000, nhóm Medium Value.
6. Nhấn **Record Cost**, ghi 1 lượt tư vấn → quay lại tab: ABC 285.000, CLV 3.210.000.
7. Mở tab **Orders** để xem 2 đơn hợp lệ làm cơ sở AOV và F.
8. Nhận xét: Mai ở nhóm Medium; đề xuất gợi ý phụ kiện, bảo hiểm thiết bị, nhắc thay thế sau 2–3 năm; giữ chăm sóc qua email để kiểm soát chi phí cuộc gọi.
9. So sánh với Hân (Negative −1.410.000): chi phí hỗ trợ cao so với doanh thu 3.000.000 → rà soát kênh chăm sóc, **không** giảm quyền bảo hành.
