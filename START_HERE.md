# START HERE – Hướng dẫn nhanh A4.5 (Quản lý chi phí, ABC, CLV)

Dành cho người không rành lập trình. Toàn bộ số liệu là **dữ liệu giả lập phục vụ đồ án**, không phải của CellphoneS.

## 1. Mọi thứ nằm ở đâu

| Thứ | Đường dẫn |
|---|---|
| Thư mục dự án | `C:\Users\Lenovo\Downloads\CRM-CellphoneS\repo` |
| Nhánh Git | `feature/customer-cost-clv` (nhánh bàn giao A4.5) |
| Website Frappe CRM | http://crm.localhost:8001/crm |
| Trang Customer 360 của chị Mai | http://crm.localhost:8001/crm/customer360/CUST-00009 |
| Giao diện quản trị (Desk) | http://crm.localhost:8001/app |
| Mật khẩu Administrator | file `C:\Users\Lenovo\Downloads\CRM-CellphoneS\MAT-KHAU-ADMIN.txt` (nằm ngoài Git) |

## 2. Bật và tắt hệ thống

1. Mở **Docker Desktop** và đợi biểu tượng cá voi chuyển sang trạng thái chạy.
2. **Bật:** bấm đúp `repo\scripts\a45\Khoi-dong-A45.bat`. Đợi 1–3 phút, trình duyệt tự mở trang chị Mai.
3. **Tắt:** bấm đúp `repo\scripts\a45\Tat-A45.bat`. Dữ liệu **không bị xóa**.

Nếu cửa sổ báo lỗi, đọc dòng `[LOI]` đầu tiên. Lỗi thường gặp: Docker Desktop chưa chạy.
Trình duyệt phải là Chrome hoặc Edge (địa chỉ `crm.localhost` chỉ chạy tự động trên các trình duyệt này).

## 3. Đăng nhập

Tài khoản: `Administrator`. Mật khẩu: mở file `MAT-KHAU-ADMIN.txt` ở bảng trên.
Lần đầu vào CRM có màn hình "Set up Frappe CRM": bấm **Skip setup**. Bảng "Getting started" bên phải có thể đóng bằng dấu X.

## 4. Xem Customer Value & Cost

1. Vào **Customer 360** ở menu trái, bấm tên một khách (hoặc mở thẳng địa chỉ ở mục 1).
2. Bấm tab **Customer Value & Cost** (giữa các tab Overview … Timeline).
3. Bạn sẽ thấy 9 chỉ số, biểu đồ chi phí theo hoạt động, lịch sử chi phí và mục **Assumptions** (giả định).

## 5. Khách hàng demo

| Mã | Tên | CLV | Nhóm | Ý nghĩa để trình bày |
|---|---|---:|---|---|
| CUST-00009 | Nguyễn Thị Mai | 3.300.000 | Medium | **Khách chính của kịch bản**, khớp ví dụ của đề |
| CUST-00010 | Trần Văn Hùng | 12.700.000 | High | Mua nhiều, chi phí thấp |
| CUST-00011 | Lê Thu Hà | 7.535.000 | High | Một đơn laptop lớn |
| CUST-00001 | Khách Demo Trực Tuyến A (của nhóm) | 5.894.000 | High | Khách có sẵn, chỉ thêm chi phí |
| CUST-00012 | Phạm Quốc Bảo | 3.300.000 | Medium | Mua 3 lần |
| CUST-00013 | Lý Hoài Nam | 2.158.000 | Medium | Sát ngưỡng |
| CUST-00014 | Võ Minh Châu | 632.500 | Low | |
| CUST-00015 | Đặng Thanh Tùng | 626.000 | Low | |
| CUST-00016 | Bùi Gia Hân | −1.410.000 | Negative | Chi phí hỗ trợ cao hơn lợi nhuận |
| CUST-00017 | Hoàng Đức Anh | −595.000 | Negative | |
| CUST-00018 | Ngô Khánh Linh | – | Insufficient Data | Chưa có đơn, không gán 0 |
| CUST-00019 | Đỗ Thế Vinh | – | Insufficient Data | Chỉ có đơn bị hủy |
| CUST-00020 | Nguyễn Minh Phúc | 6.120.000 | High | Khách bổ sung sau nghiệm thu |
| CUST-00021 | Trần Tường Vy | 3.125.000 | Medium | |
| CUST-00022 | Lê Anh Khoa | 970.000 | Low | |
| CUST-00023 | Phạm Hải Yến | −490.000 | Negative | |
| CUST-00024 | Vũ Hoàng Sơn | – | Insufficient Data | Chưa có đơn |
| CUST-00025 | Đặng Ngọc Thảo | – | Insufficient Data | Đơn hủy |
| CUST-00026 | Bùi Quốc Duy | 5.758.000 | High | Mua lại |
| CUST-00027 | Hoàng Bình An | 2.080.000 | Medium | |

Bộ A4.5 hiện có 20 khách, 75 dòng chi phí. ID trên thuộc site hiện tại; site mới tìm khách theo tên/email. Kết quả sửa lỗi và nghiệm thu mới nhất ở `NGHIEM_THU_A45.md`.

Các số trên tính ngày 02/12/2026. Vì kỳ quan sát là 12 tháng gần nhất, một số khách sẽ đổi kết quả sau tháng 2/2027 khi đơn cũ ra khỏi kỳ.

## 6. Tạo và quản lý chi phí

- **Danh mục hoạt động:** Desk → `http://crm.localhost:8001/app/c360-cost-activity`. Mỗi dòng là một hoạt động trong một kỳ (ví dụ Tư vấn bán hàng: Cost Pool 3.000.000 ÷ 100 lượt = 30.000 một lượt). Muốn đổi đơn giá: **tạo kỳ mới**, không sửa kỳ đã có chi phí.
- **Ghi chi phí cho khách:** mở tab Customer Value & Cost, bấm **Record Cost**, chọn hoạt động, nhập số lượng, bấm Save. Đơn giá được lấy tự động. Với voucher hoặc chi phí quảng cáo (CAC) nhập số tiền thực.
- **Xem tất cả chi phí:** `http://crm.localhost:8001/app/c360-customer-cost`.
- **Đổi tham số CLV** (biên lợi nhuận 10%, số năm 3, ngưỡng): `http://crm.localhost:8001/app/c360-clv-settings`.

## 7. Kiểm chứng ABC và CLV bằng tay

Chị Mai, công thức: CLV = (Giá trị đơn TB × Số lần mua/năm × Biên lợi nhuận − Chi phí phục vụ/năm) × Số năm − CAC.

1. Giá trị đơn trung bình: 16.000.000 ÷ 2 đơn = 8.000.000.
2. ABC của Mai: 3 lượt tư vấn × 30.000 + 2 ticket × 50.000 + 4 cuộc gọi × 15.000 + 10 email × 500 = **255.000**.
3. Chi phí phục vụ: 255.000 + voucher 145.000 = 400.000.
4. CLV = (8.000.000 × 2 × 10% − 400.000) × 3 − 300.000 = **3.300.000**.

So khớp với 9 chỉ số trong tab. Để chạy 19 kiểm thử tự động (cần hệ thống đang bật):

```powershell
docker exec -u frappe -w /home/frappe/frappe-bench cellphones-c360-source-frappe-1 bench --site crm.localhost run-tests --app cellphones_c360 --module cellphones_c360.cellphones_customer_360.doctype.c360_customer_cost.test_c360_customer_cost
```

Kết quả đúng: `Ran 19 tests … OK`.

Kiểm tra toàn bộ app sau sửa: thay `--module ...` bằng `--skip-test-records --skip-before-tests`. Lượt kiểm tra hiện tại đạt **76/76**; gồm cả 14 test mới bảo vệ các lỗi nghiệm thu.

## 8. Trình diễn trước giảng viên (5–7 phút)

1. Bật hệ thống, mở trang chị Mai, đăng nhập.
2. Nói 1 câu về bài toán: "Doanh thu cao chưa chắc là khách tốt; cần trừ chi phí thu hút và chi phí phục vụ".
3. Mở **C360 Cost Activity**: chỉ dòng Tư vấn bán hàng, giải thích Cost Pool ÷ Cost Driver = đơn giá 30.000.
4. Mở tab **Customer Value & Cost** của Mai: đọc ABC 255.000, chi phí phục vụ 400.000, CLV 3.300.000, nhóm Medium.
5. Bấm **Record Cost**, ghi thêm 1 lượt tư vấn: ABC thành 285.000, CLV thành 3.210.000. Xóa bản ghi vừa tạo (Desk → C360 Customer Cost) để trả về số cũ.
6. So sánh với **Bùi Gia Hân** (CLV âm) và **Ngô Khánh Linh** (Insufficient Data): giải thích vì sao không gán 0.
7. Kết luận chiến lược chăm sóc và hạn chế (dữ liệu giả lập, mô hình đơn giản, chưa có xác suất rời bỏ).
Chuẩn bị 20 câu hỏi phản biện trong `docs/design/a45-giai-thich-cho-sinh-vien.md`.

## 9. Danh sách file báo cáo và minh chứng

| File | Nội dung |
|---|---|
| `docs/design/a45-report.md` | Nội dung báo cáo A4.5 (10 mục) để dán vào `Report - Nhóm XX.docx` |
| `docs/design/a45-giai-thich-cho-sinh-vien.md` | Giải thích dễ hiểu + 20 câu hỏi phản biện |
| `docs/design/a45-cost-abc-clv-analysis.md` | Phân tích nghiệp vụ và giả định |
| `docs/api/customer-cost-api.md` | Tài liệu API |
| `docs/testing/a45-test-and-demo.md` | Dữ liệu demo, test case, kịch bản demo |
| `docs/testing/a45-final-review.md` | Ma trận truy vết yêu cầu và review độc lập |
| `docs/deployment/a45-handover.md` | Hướng dẫn bàn giao, migrate cho nhóm |
| `evidence/a45/` | Ảnh chụp giao diện và kết quả test |

## 10. Khi có sự cố

- Trang trắng hoặc không vào được: chạy `Tat-A45.bat` rồi `Khoi-dong-A45.bat`, đợi 3 phút.
- Không thấy tab Customer Value & Cost: bạn đang đăng nhập bằng tài khoản không có quyền xem chi phí (chỉ System Manager, Sales Manager và Administrator thấy).
- Quên mật khẩu: đọc `MAT-KHAU-ADMIN.txt`; mất file thì nhờ người hỗ trợ đặt lại bằng lệnh `bench set-admin-password`.
- **Đừng** chạy `docker compose down -v` hoặc xóa volume Docker: sẽ mất dữ liệu.
