# NGHIỆM THU ĐỘC LẬP A4.5 — CELLPHONES CUSTOMER 360

## Cập nhật sau sửa theo yêu cầu người dùng — 02/12/2026

**Điểm kỹ thuật cập nhật: 9,0/10. Đủ điều kiện bàn giao/nộp phần mã nguồn A4.5 trong phạm vi kiểm thử đã nêu.** Các lỗi P1 đã có kiểm thử bảo vệ; báo cáo Word của nhóm cần ghép theo đúng mẫu nộp. Không tuyên bố đã kiểm tra mobile/tải lớn.

Người dùng đã cho phép sửa mã và push nhánh sau lượt nghiệm thu đầu. **Kết quả hiện tại: 76/76 test toàn app đạt**, gồm 19 test A4.5 ban đầu, 14 test bảo vệ lỗi nghiệm thu và 43 test nền. Lượt cuối: `Ran 76 tests in 57.026s — OK`; bộ 19 test cũng chạy riêng và đạt trong 9,117 giây trước khi bổ sung test đơn giá lẻ.

| Vấn đề lượt đầu | Xử lý trong bản sửa | Kiểm chứng |
|---|---|---|
| F01: ABC vượt User Permission | Lấy tập khách bằng `get_list`, lọc cả trường hợp không truyền customer và tập rỗng | Test manager chỉ được một khách và trường hợp không có chi phí trong phạm vi đều đạt |
| F02: CAC tương lai | Chỉ cộng CAC đến ngày `as_of`; vẫn giữ CAC trước cửa sổ quan sát | Test CAC 2029 và CAC tháng 7/2031 tại ngày 30/6/2031 đạt |
| F03: đổi category lịch sử | Khóa category/tên/đơn vị driver của activity đã dùng; giữ category snapshot khi lưu lại dòng cũ | Hai test bảo vệ lịch sử đạt |
| F04: tham chiếu sai khách/quyền | Kiểm quyền đọc chứng từ và quan hệ customer; hỗ trợ tham chiếu hồ sơ đã gộp về Golden Record | Test đúng/sai khách và không được đọc nguồn đạt; test merge nền vẫn đạt |
| F05: vượt pool | Khóa activity trước khi ghi, dùng locking read cho tổng driver và chống trùng; chặn vượt driver, loại chính dòng đang sửa khỏi tổng | Test đạt đúng giới hạn, vượt giới hạn và sửa dòng đạt |
| F06: kỳ hai tháng | Seed dùng từng tháng lịch; migration chỉ sửa end-date của kỳ demo cũ có toàn bộ dòng giả lập thuộc tháng đầu | Site hiện tại: CACT-00001 từ 01–31/10/2026; giữ nguyên ngày ghi và số tiền |
| F07: ghi sai phòng ban | CSKH COST-03/04; Vận hành COST-02/04; Marketing COST-01/05/06; kiểm tra trong validate và lọc API danh mục | Test từ chối category ngoài phòng ban và nhận category hợp lệ đạt cho ba role |
| F08: Desk dùng USD | Thêm currency cố định VND vào cả ba DocType, gắn Currency field theo currency; giữ 6 chữ số lẻ ở đơn giá | Test metadata/VND và rate 100/1.000 = 0,1, phân bổ 100 đồng đều đạt |
| F09: triển khai thiếu patch/bootstrap | Luồng New/Update nhận cả hai patch; cài editable app trước lệnh Frappe; tách dòng apps.txt dù file cũ thiếu newline | New từ volume trống, build, migrate, Verify và Update lặp lại đều exit 0 trên project riêng |
| F10: fixture Salutation | Test CRM Lead tự tạo Miss nếu thiếu, trong transaction kiểm thử | Test cũ và toàn app đều đạt; không tạo master vĩnh viễn chỉ để làm xanh test |
| F11: thiếu demo, phân trang | Bổ sung 8 khách, đủ 20 khách/75 chi phí; replay không đổi lịch sử; history phân trang ở SQL và tổng hợp theo quyền | 20/20 khách khớp tính lại SQL/Decimal; test replay và phân trang đạt |

Minh chứng mới: `evidence/a45/06-retest-after-fixes.txt` và `07-demo-clv-after-fixes.json`. Tất cả 12 khách cũ giữ nguyên CLV; 8 khách mới có CLV lần lượt 6.120.000, 3.125.000, 970.000, −490.000, null, null, 5.758.000 và 2.080.000. Có 5 High, 5 Medium, 3 Low, 3 Negative và 4 Insufficient Data. Các Cost Pool đều trong giới hạn driver.

### Triển khai sạch và kiểm tra UI sau sửa

Project riêng `cellphones-c360-a45-verify2`, site `a45-verify.localhost`, cổng 18001: chạy New thành công từ volume trống; cài đúng Frappe 15.126.1/CRM 1.92.0/custom app, áp đủ hai patch, migrate và build. Vite build 21,45 giây, yarn build 31 giây. HTTP ping, login và hai CSS bundle login đều 200. Seed tạo 20 khách, 75 chi phí, 10 hoạt động; Mai nhận ID CUST-00001 nhưng vẫn ABC 255.000/CLV 3.300.000, không bị cộng nhầm chi phí khách dùng chung.

Trên site mới: **76/76 test đạt trong 17,172 giây**. Verify thành công. Chạy Update sau đó cũng exit 0, không áp lại commit patch nào (`Applying:` = 0), CRM HEAD vẫn `8b8ae9658` và cây Git sạch. Lượt cài cô lập đầu phát hiện lỗi nối apps.txt; đã sửa và thử lại từ volume trống khác đến thành công, không sửa chắp vá dữ liệu của site cũ. Minh chứng: `evidence/a45/08-clean-deployment.txt`.

Đã mở lại record CCOST-00002 bằng trình duyệt sau sửa: Total Cost hiển thị **`VND 90,000`**, không còn `$`. Quay lại tab Mai sau tải trang: ABC 255.000, Cs 400.000, CAC 300.000, CLV 3.300.000, Medium Value. Không lưu hoặc xóa dòng trên UI. Công cụ điều hướng từng timeout khi cài mới chạy song song; đã kiểm chứng lại thành công bằng liên kết trên trang.

Trước migration đã tạo backup trong private/backups của site, không đưa backup/site config/mật khẩu vào Git. Migration không xóa dòng hoặc đổi số tiền/ngày ghi chi phí cũ; seed bổ sung dữ liệu giả lập. Site cũ ở cổng 8001 vẫn trả ping HTTP 200 trong lúc chạy cài sạch riêng.

**Phần từ “Ngày nghiệm thu” bên dưới là hồ sơ lịch sử trước sửa, tại commit fa05ddb, điểm 7,0/10. Những lỗi và kết luận cũ được giữ để truy vết, không đại diện cho trạng thái mã đã sửa.** Chưa tuyên bố đã kiểm tra tải lớn, hoàn tiền một phần, UI mọi role, mobile hay tự ghi chi phí từ ticket. Nội dung `.docx` nhóm vẫn cần ghép theo mẫu nộp thực tế; không có mẫu nhóm trong repo để tự sửa thay.

---

Ngày nghiệm thu: **02/12/2026** (Asia/Saigon). Người kiểm tra: Codex.

**Điểm đánh giá: 7,0/10. Kết luận: CHƯA ĐỦ ĐIỀU KIỆN NGHIỆM THU ĐỂ NỘP BẢN HOÀN CHỈNH.**

Chức năng chính chạy được, 19 test A4.5 đạt, số liệu của 12 khách demo đúng và Golden Record chuyển chi phí đúng. Tuy nhiên, kiểm tra bổ sung đã tái hiện lỗi vượt phạm vi dữ liệu của Sales Manager, tính CAC tương lai vào CLV quá khứ và thay đổi phân loại chi phí lịch sử. Bộ test toàn app cũng chưa xanh; khả năng cài mới hoàn chỉnh chưa được chứng minh. Có thể dùng bản hiện tại để trình diễn chức năng, nhưng không nên tuyên bố đã nghiệm thu toàn bộ.

## 1. Phạm vi, căn cứ và cách kiểm tra

| Nội dung | Thực tế kiểm tra |
|---|---|
| Repository | `C:\Users\Lenovo\Downloads\CRM-CellphoneS\repo` |
| Nhánh | `feature/customer-cost-clv` |
| Commit được nghiệm thu | `fa05ddba250bf8dd0c435cca9ff1dff0a6f04aae` |
| Nhánh đối chiếu | `feature/frappe-crm-native` |
| Diff | 33 file, 2.636 dòng thêm; hai file backend cũ thay đổi là `hooks.py` và `api/merge.py` |
| Frontend thực tế | Repo CRM trong container, HEAD `23f095b043d3fa12d034960f15fc20439247de54` |
| Site | `http://crm.localhost:8001`, site `crm.localhost` |
| Container | `cellphones-c360-source-frappe-1`, MariaDB và Redis cùng project đang chạy |
| Phiên bản trả về từ Bench | Frappe 15.126.1; CRM 1.92.0; cellphones_c360 0.0.1 |

Đã đọc toàn bộ phần mã bổ sung A4.5 trong diff: logic ABC/CLV, API, ba DocType và quyền, seed, 19 test, patch Vue, hai script BAT; đối chiếu đường gọi dùng chung ở access, permissions, orders, merge và các bộ test liên quan. Quét cú pháp toàn app: **66 file Python và 9 file JSON hợp lệ**. Đây không phải tuyên bố mọi chức năng cũ đều đã được kiểm thử trên UI: phần hồi quy thực tế được liệt kê riêng bên dưới.

Các tài liệu A4.5 đã đọc: `START_HERE.md`, `docs/design/a45-cost-abc-clv-analysis.md`, `a45-report.md`, `a45-giai-thich-cho-sinh-vien.md`, `docs/api/customer-cost-api.md`, `docs/testing/a45-test-and-demo.md`, `a45-final-review.md`, `docs/deployment/a45-handover.md`, cùng README, tài liệu triển khai, ma trận quyền, báo cáo test và kịch bản bàn giao liên quan.

Đã xem trực tiếp bốn ảnh trong `evidence/a45/`, đọc README và `05-test-output.txt`. Các kết luận trong tài liệu cũ chỉ là thông tin để đối chiếu; kết quả dưới đây lấy từ lệnh, database, API và trình duyệt của lần nghiệm thu này, không sử dụng kết luận của Claude làm bằng chứng.

Không tìm thấy bản đề A4.5 gốc độc lập trong repository. Ma trận TC01–TC15 bên dưới theo tài liệu test hiện có. Mục “khoảng 20 khách” xuất hiện trong ma trận yêu cầu bàn giao; chưa có căn cứ để khẳng định cách giảng viên xử lý mức thiếu này.

## 2. Chạy lại 19 test tự động A4.5

Lệnh thực tế:

```powershell
docker exec -u frappe -w /home/frappe/frappe-bench cellphones-c360-source-frappe-1 bench --site crm.localhost run-tests --app cellphones_c360 --module cellphones_c360.cellphones_customer_360.doctype.c360_customer_cost.test_c360_customer_cost --skip-test-records --skip-before-tests
```

Hai cờ cuối bỏ qua việc tạo fixture toàn cục và hook trước test trên site hiện có; **không bỏ qua bất kỳ test nào trong module A4.5**. Đã đọc cơ chế rollback của `FrappeTestCase` trước khi chạy. Các test tự tạo dữ liệu nghiệp vụ trong giao dịch rồi rollback.

Kết quả chạy thực tế hai lần:

```text
Ran 19 tests in 5.323s
OK

Ran 19 tests in 4.505s
OK
```

19 method gồm **14 method phủ TC01–TC15** (TC01 và TC02 dùng chung method) cộng **5 method bổ sung**. Không phải 15 + 5 = 20 test.

### Đối chiếu 15 test case bắt buộc

| TC | Nội dung đã thực thi | Kết quả thực tế | Đánh giá |
|---|---|---|---|
| TC01 | Tạo hoạt động chi phí bằng ORM trong setup | Hoạt động được tạo; các test đọc được | ĐẠT; không có method độc lập cho TC01 |
| TC02 | Tính bốn Activity Rate | 30.000 / 50.000 / 15.000 / 500 | ĐẠT |
| TC03 | Driver = 0; Cost Pool âm | Đều bị từ chối bằng ValidationError | ĐẠT |
| TC04 | 3 lượt × 30.000 | Lưu đơn giá 30.000, tổng 90.000 | ĐẠT |
| TC05 | Cộng nhiều hoạt động | Tổng 255.000; có bốn hoạt động | ĐẠT |
| TC06 | Đổi định mức và giữ đơn giá cũ | Sửa pool đã dùng bị chặn; kỳ mới 40.000; dòng cũ vẫn 30.000 | ĐẠT trong phạm vi định mức; còn lỗi đổi category ở mục 8 |
| TC07 | Số lượng 0, ngoài kỳ, Direct âm/số lượng khác 1, tham chiếu thiếu | Các ca trong test đều bị từ chối | ĐẠT; chưa bao phủ chứng từ sai khách |
| TC08 | Ghi trùng cùng chứng từ và activity | Lần hai bị chặn; activity khác được phép | ĐẠT tuần tự; chưa chứng minh chống trùng đồng thời |
| TC09 | CLV theo ví dụ Mai | AOV 8.000.000; F = 2; Cs 400.000; CAC 300.000; CLV 3.300.000, Medium | ĐẠT |
| TC10 | Khách không có đơn hợp lệ | `clv = null`, Insufficient Data | ĐẠT |
| TC11 | CLV âm | Giá trị âm và Negative Value đúng | ĐẠT |
| TC12 | Đơn Cancelled | Bị loại khỏi số đơn và doanh thu CLV | ĐẠT |
| TC13 | Đổi biên lợi nhuận, thêm chi phí | Kết quả CLV đổi đúng theo công thức | ĐẠT |
| TC14 | User chỉ có role CSKH | Các API tổng hợp bị PermissionError; `can_view_value = false` | ĐẠT; không đại diện mọi tình huống phân quyền |
| TC15 | Summary Customer 360, lịch sử và report | Summary khớp calculate_clv; có tên hoạt động và dòng report | ĐẠT ở mức backend/API |

Năm test bổ sung đều đạt: loại đơn chưa thanh toán/hoàn tiền; quy năm cửa sổ 6 tháng; CAC không tính vào Cs và đơn cũ bị loại; chi phí theo Golden Record; nhân viên chỉ thấy chi phí do mình ghi.

## 3. Hồi quy và test toàn app

Đã chạy riêng năm module với cùng hai cờ bảo toàn fixture:

| Module | Kết quả |
|---|---|
| `c360_customer.test_merge` | 4/4 đạt, 3,591 giây |
| `c360_customer.test_permissions` | 4/4 đạt, 3,975 giây |
| `c360_customer.test_c360_customer` | 8/8 đạt, 1,104 giây |
| `customer_order.test_customer_order` | 2/2 đạt, 0,858 giây |
| `customer_support_ticket.test_customer_support_ticket` | 3/3 đạt, 1,673 giây |
| **Tổng hồi quy năm module** | **21/21 đạt** |

Đã chạy thêm toàn app:

```powershell
docker exec -u frappe -w /home/frappe/frappe-bench cellphones-c360-source-frappe-1 bench --site crm.localhost run-tests --app cellphones_c360 --skip-test-records --skip-before-tests
```

```text
ERROR: test_native_linked_lead_normalizes_repeated_salutation
frappe.exceptions.LinkValidationError: Could not find Salutation: Miss
Ran 62 tests in 22.059s
FAILED (errors=1)
```

**61/62 đạt, một ERROR, không có assertion failure.** Truy vấn database xác nhận không có `Salutation: Miss`. File `test_crm_links.py` không thay đổi so với nhánh nền. Lỗi thực tế này thuộc fixture/dữ liệu nền của CRM Lead, chưa có bằng chứng là hồi quy do A4.5. Tuy vậy, không được ghi “toàn bộ app đã pass”. Lỗi lần này cũng khác lỗi thiếu user `crm.user1@example.com` được mô tả trong báo cáo cũ.

## 4. Đối chiếu toàn bộ 12 khách demo

Ngày tính cố định **2026-12-02**, cửa sổ **2025-12-03 đến 2026-12-02**, M = 10%, T = 3, ngưỡng High/Medium = 5.000.000/2.000.000 VNĐ.

Đã kiểm tra bằng ba đường: API backend; truy vấn SQL trực tiếp và tính lại bằng Python `Decimal` không gọi hàm tính CLV của sản phẩm; mở từng hồ sơ trên trình duyệt và đọc chín chỉ số của tab Customer Value & Cost.

| Mã | Khách | Đơn hợp lệ | Doanh thu | ABC | Cs/năm | CAC | CLV | Nhóm |
|---|---|---:|---:|---:|---:|---:|---:|---|
| CUST-00001 | Khách Demo Trực Tuyến A | 2 | 23.000.000 | 202.000 | 202.000 | 400.000 | 5.894.000 | High |
| CUST-00009 | Nguyễn Thị Mai | 2 | 16.000.000 | 255.000 | 400.000 | 300.000 | 3.300.000 | Medium |
| CUST-00010 | Trần Văn Hùng | 2 | 50.000.000 | 550.000 | 600.000 | 500.000 | 12.700.000 | High |
| CUST-00011 | Lê Thu Hà | 1 | 30.000.000 | 355.000 | 355.000 | 400.000 | 7.535.000 | High |
| CUST-00012 | Phạm Quốc Bảo | 3 | 18.000.000 | 600.000 | 600.000 | 300.000 | 3.300.000 | Medium |
| CUST-00013 | Lý Hoài Nam | 2 | 10.000.000 | 214.000 | 214.000 | 200.000 | 2.158.000 | Medium |
| CUST-00014 | Võ Minh Châu | 1 | 4.000.000 | 122.500 | 122.500 | 200.000 | 632.500 | Low |
| CUST-00015 | Đặng Thanh Tùng | 2 | 4.000.000 | 108.000 | 108.000 | 250.000 | 626.000 | Low |
| CUST-00016 | Bùi Gia Hân | 1 | 3.000.000 | 570.000 | 670.000 | 300.000 | −1.410.000 | Negative |
| CUST-00017 | Hoàng Đức Anh | 1 | 1.500.000 | 265.000 | 265.000 | 250.000 | −595.000 | Negative |
| CUST-00018 | Ngô Khánh Linh | 0 | 0 | 60.000 | 60.000 | 300.000 | null | Insufficient Data |
| CUST-00019 | Đỗ Thế Vinh | 0 | 0 | 90.000 | 90.000 | 150.000 | null | Insufficient Data |

**12/12 khớp** kết quả mong đợi, SQL/Decimal và UI. Có đủ năm nhóm: 3 High, 3 Medium, 2 Low, 2 Negative, 2 Insufficient. Hai khách thiếu dữ liệu hiển thị dấu “—” cho CLV/AOV/F, không biến thành CLV = 0.

Database có **19 hồ sơ tổng cộng**, **20 đơn**, **53 dòng chi phí**, **10 hoạt động**; cả 53 dòng chi phí được đánh dấu `is_simulated = 1`. Chỉ 12 hồ sơ có dữ liệu chi phí A4.5. Report toàn site trả 19 khách, trong đó 9 Insufficient Data; không nhầm số này với hai khách Insufficient của riêng bộ A4.5.

Ví dụ tính lại độc lập: Mai `(16.000.000 × 10% − 400.000) × 3 − 300.000 = 3.300.000`; Hà `(30.000.000 × 10% − 355.000) × 3 − 400.000 = 7.535.000`; Hân `(3.000.000 × 10% − 670.000) × 3 − 300.000 = −1.410.000`.

### Đối chiếu ABC và Cost Pool

| Activity/kỳ | Cost Pool | Driver tổng | Đơn giá | Driver đã ghi | Đã phân bổ |
|---|---:|---:|---:|---:|---:|
| Tư vấn 01/10–30/11 | 3.000.000 | 100 | 30.000 | 56 | 1.680.000 |
| Hỗ trợ 01/10–30/11 | 2.500.000 | 50 | 50.000 | 16 | 800.000 |
| Gọi điện 01/10–30/11 | 1.500.000 | 100 | 15.000 | 47 | 705.000 |
| Email 01/10–30/11 | 500.000 | 1.000 | 500 | 83 | 41.500 |
| Tư vấn 01/12–31/12 | 3.000.000 | 100 | 30.000 | 0 | 0 |
| Hỗ trợ 01/12–31/12 | 2.750.000 | 50 | 55.000 | 3 | 165.000 |
| Gọi điện 01/12–31/12 | 1.500.000 | 100 | 15.000 | 0 | 0 |
| Email 01/12–31/12 | 500.000 | 1.000 | 500 | 0 | 0 |

Số liệu demo hiện tại không vượt pool. Tổng ABC = **3.391.500**, CAC = **3.550.000**, voucher = **295.000**, tổng chi phí = **7.236.500 VNĐ**. Cần xử lý sự không nhất quán tháng/kỳ và trường hợp phân bổ vượt pool ở mục 8.

Đã kiểm tra ngưỡng riêng: null → Insufficient; −1 → Negative; 0 và 1.999.999 → Low; 2.000.000 và 4.999.999 → Medium; 5.000.000 → High.

## 5. API và phân quyền

### HTTP và API đang chạy

Trong trình duyệt với phiên Administrator thật, đã truy cập bảy API GET; tất cả trả JSON có `message` hợp lệ:

| API | Kết quả quan sát |
|---|---|
| `get_access` | `can_view_value = true`, `can_record_cost = true` |
| `get_cost_activities` | 10 hoạt động |
| `get_customer_costs(customer=Mai)` | 6 dòng chi phí |
| `get_abc_summary(customer=Mai)` | Có dữ liệu tổng hợp |
| `calculate_clv(customer=Mai, as_of=2026-12-02)` | CLV 3.300.000 |
| `get_customer_value_summary(customer=Mai)` | CLV 3.300.000 |
| `get_customer_value_report(as_of=2026-12-02)` | 19 hồ sơ |

Gọi độc lập cả bảy endpoint trên qua HTTP không có cookie: **7/7 trả 403**. `ping` trả `pong`.

API POST `create_customer_cost` được kiểm tra bằng lời gọi Python thật trong transaction, không gửi POST lưu vĩnh viễn qua HTTP: ghi thêm một lượt tư vấn 30.000 cho Mai → ABC **255.000 → 285.000**, CLV **3.300.000 → 3.210.000**. Rollback trả dữ liệu về trạng thái cũ. Không tuyên bố đã kiểm thử lại vòng Save/Delete trên UI trong đợt này.

### Kiểm tra role thực tế ở backend

Đã tạo user kiểm tra trong giao dịch cho từng role rồi rollback, không kích hoạt các tài khoản demo đang bị vô hiệu hóa.

| Role | Xem CLV/ABC/summary/report | Tạo chi phí | Đọc danh mục hoạt động | Sửa CLV Settings |
|---|---|---|---|---|
| System Manager | Cho phép | Có | Có | Có |
| Sales Manager | Cho phép | Có | Có | Không |
| Sales User | Bốn API đều PermissionError | Không | Không | Không |
| C360 Customer Service | Bốn API đều PermissionError | Có | Có | Không |
| C360 Operations | Bốn API đều PermissionError | Có | Có | Không |
| C360 Marketing | Bốn API đều PermissionError | Có | Có | Không |

Guest có hai cờ access = false. Test owner của CSKH/Vận hành đạt: user khác không thấy dòng chi phí của người tạo, kể cả kiểm quyền document trực tiếp. Tuy nhiên, kiểm tra role đơn thuần không chứng minh tuân thủ User Permission; lỗi này đã tái hiện ở F01.

Các user demo Sales/Manager/CSKH/Vận hành/Marketing đều đang `enabled = 0`. Chưa diễn tập UI bằng các tài khoản này; không thay trạng thái tài khoản chỉ để tạo minh chứng. Quyền ẩn tab ở frontend được đối chiếu source và cờ API, không ghi là đã E2E mọi role.

## 6. Golden Record

`test_costs_follow_customer_merge` đạt: hai dòng chi phí chuyển từ source sang target; `costs_moved = 2`; CAC xuất hiện ở target; API ghi thêm chi phí vào source đã merged bị từ chối.

Đã kiểm tra thêm lỗi giữa lúc chuyển chi phí bằng dữ liệu mới trong transaction: cho `_move` chuyển dòng thứ nhất và ném ValidationError ở dòng thứ hai. Sau rollback nội bộ của merge: **đã thử chuyển 2 dòng; source vẫn có 2 dòng; target có 0 dòng; `source.merged_into = null`**. Như vậy nhánh lỗi khi chuyển chi phí cũng giữ nguyên Golden Record và quan hệ. Sau đó rollback toàn bộ dữ liệu kiểm tra.

Các test merge cũ về chuyển chứng từ, quyền duyệt và rollback đều đạt. Không dùng khách demo hiện có để thực hiện merge vĩnh viễn.

## 7. Frontend patch và khả năng triển khai

| Kiểm tra | Kết quả thực tế |
|---|---|
| Patch trên cây nguồn nền `ab6cfc7b3` | Xuất source nền vào thư mục tạm; `git apply --check` trả 0 |
| Patch khớp bản đang chạy | `git apply --reverse --check` trên CRM hiện tại trả 0; không áp/xóa patch thật |
| Build frontend | Xuất `git archive HEAD` vào `/tmp/a45-build-check-...`, dùng dependency đã có và chạy `yarn build` trên bản tạm: exit 0, tổng 38,57 giây; Vite build 27,29 giây |
| Cảnh báo build | Có cảnh báo chunk lớn hơn 500 kB và thời gian plugin; không làm build thất bại |
| Source đang chạy | Git CRM sạch trước/sau; không build đè thư mục source/asset phục vụ site hiện tại |
| UI 12 khách | Mở cả 12 hồ sơ, đọc chỉ số; đủ năm nhóm; số tiền tab CRM là VNĐ |
| Gộp activity trên biểu đồ | Hân gộp hỗ trợ thành 6 lượt, 310.000; lịch sử vẫn thể hiện đơn giá 50.000/55.000 |
| Giả định | Mở mục Assumptions, thấy công thức, M/T/ngưỡng và giới hạn mô hình |
| Record Cost | Form mới mở được và tự điền `CUST-00009`; không bấm Save |
| Desk currency | Bản ghi `CCOST-00002` hiển thị **`$ 90,000.00`**, khác VNĐ ở tab CRM |
| Docker Compose | `config --quiet` thành công; ba container đang chạy |
| Script PowerShell | Cả `setup.ps1`, `setup-source.ps1`, `import-demo.ps1`: 0 lỗi parse |
| Script Bash | `release.sh` qua `bash -n` sau chuẩn hóa CRLF giống cách wrapper PowerShell xử lý |
| Verify deployment | `setup-source.ps1 -Mode Verify` thành công; in đúng ba app và phiên bản |
| Metadata site | Ba DocType A4.5 tồn tại; không thiếu field nào so với JSON nguồn |
| Cài mới/migrate/restore sạch | **Chưa kiểm chứng end-to-end** trên site mới; không migrate/restore đè site đang chạy |

Đã thử đặt viewport 390 × 844 bằng công cụ trình duyệt nhưng DOM vẫn báo `innerWidth = 995`, ảnh vẫn là bố cục desktop. Do override không có hiệu lực, **không tính đây là mobile PASS hoặc mobile FAIL**. Chưa có kết quả mobile A4.5 đủ tin cậy. Công cụ đọc console bị từ chối nên không tuyên bố “console không lỗi”. Chưa mô phỏng lỗi mạng hay tải lớn.

Luồng source deployment hiện chỉ chọn `cellphones-c360.patch`; chưa tự áp `customer-cost-clv.patch`. Hướng dẫn A4.5 có bước áp patch bổ sung thủ công, nhưng `New/Update` của script chung không tự hoàn tất tính năng này. Handover còn ghi lỗi bootstrap `No module named 'cellphones_c360'` ở máy mới; đợt này **chưa tái hiện riêng lỗi đó**, nên ghi nhận là blocker đã được tài liệu báo cáo, không phải kết quả chạy cài mới của Codex.

Không dừng/bật lại container đang phục vụ chỉ để thử BAT. Đã đọc hai script: script tắt dùng `compose stop`, không xóa volume; script bật dùng `up -d` và kiểm tra ping. Đây là kiểm tra source, không phải diễn tập restart thực tế.

## 8. Lỗi và thiếu sót phát hiện độc lập

Mức P1: cần sửa trước khi nghiệm thu. P2: lỗi hoặc thiếu kiểm soát cần xử lý/giải trình. Các gợi ý dưới đây chưa được áp dụng vì yêu cầu không sửa source.

### F01 — P1: API ABC vượt phạm vi User Permission của Sales Manager

Vị trí: `api/customer_cost.py`, `get_abc_summary`; `cost_clv.py`, `cost_rows` dùng `frappe.get_all`.

Tái hiện bằng user mới có role Sales Manager và đúng một User Permission cho `CUST-00009`:

```text
get_customer_value_report: chỉ trả CUST-00009
get_customer_costs: 6 dòng của Mai
calculate_clv(CUST-00010): DoesNotExistError
get_abc_summary(không truyền customer): trả cả 12 customer
abc_total: 7.236.500
```

API đã xác nhận role quản lý nhưng bỏ qua phạm vi khách khi tổng hợp, làm lộ mã khách và chi phí ngoài quyền. Đây là mâu thuẫn thực tế giữa các API và ma trận User Permission của nền Customer 360. Cần lọc tập khách được phép đọc trước khi tổng hợp, kể cả Cost Pool có yêu cầu hạn chế phạm vi; thêm test manager chỉ có quyền trên một khách.

### F02 — P1: CAC tương lai làm thay đổi CLV tại ngày quá khứ

Vị trí: `cost_clv.py:144–146`. Phần acquisition cộng `cost_rows(customer)` trọn đời, không giới hạn `posting_date <= as_of`.

Trong transaction, thêm CAC 123.456 cho Mai, ngày **20/12/2026**, rồi vẫn tính tại **02/12/2026**:

```text
CAC: 300.000 → 423.456
CLV: 3.300.000 → 3.176.544
```

Ngày tương lai được activity Direct hiện tại cho phép ghi nhận, vì còn trong kỳ hiệu lực. Kết quả báo cáo tại ngày 02/12 không được chịu khoản chi ngày 20/12. Cần lấy CAC tích lũy đến ngày tính; không giới hạn CAC vào riêng cửa sổ quan sát vì có CAC lịch sử hợp lệ trước cửa sổ.

### F03 — P1: Chưa bảo vệ đầy đủ phân loại chi phí lịch sử

Vị trí: `c360_cost_activity.py:13` không khóa `cost_category`; `c360_customer_cost.py:29` gán lại category khi save.

Trong transaction, đổi `CACT-00001` từ Consulting sang Acquisition rồi lưu lại `CCOST-00002` mà không đổi số lượng/đơn giá:

```text
category: COST-02 Consulting → COST-01 Acquisition
CAC Mai: 300.000 → 390.000
Cs Mai: 400.000 → 310.000
CLV Mai: 3.300.000 → 3.480.000
```

Đơn giá cũ được giữ nhưng ý nghĩa chi phí cũ đổi, làm sai lịch sử và làm số liệu phụ thuộc việc dòng nào được save lại. Cần khóa category khi activity đã được dùng, hoặc có cơ chế điều chỉnh có chủ đích và lưu vết; không tự ghi đè category lịch sử.

### F04 — P2: Tham chiếu chứng từ không kiểm tra cùng khách

Vị trí: `c360_customer_cost.py:51`, `validate_reference` chỉ kiểm tra tồn tại và trùng activity.

Tạo chi phí cho **Mai/CUST-00009** tham chiếu `Customer Support Ticket` của **CUST-00006**: **được chấp nhận**. Điều này làm mất độ tin cậy của truy xuất nguồn và có thể tính chi phí sai khách. Cần kiểm quyền đọc và đối chiếu customer khi reference là Order/Ticket hay chứng từ có quan hệ khách hàng.

### F05 — P2: Phân bổ vượt Cost Pool được lưu mà không cảnh báo

Trong transaction, thêm 101 lượt tư vấn vào kỳ đã có 56 lượt, driver tổng 100:

```text
allocated_quantity = 157
allocated_cost = 4.710.000
cost_pool = 3.000.000
unallocated_cost = -1.710.000
```

Không có chặn hoặc cảnh báo khi tạo. API có hiển thị số dư âm, nhưng tab khách không trình bày kiểm soát này. Nếu tổng driver là công suất dự toán thì cần cảnh báo và giải thích vượt định mức; nếu là tổng driver thực tế để phân bổ pool cố định thì cần chặn hoặc tái phân bổ có kiểm soát. Không coi việc demo hiện tại chưa vượt là chứng minh invariant luôn đúng.

### F06 — P2: Kỳ Cost Pool demo không nhất quán với mô tả theo tháng

`cost_demo.py`, `_periods` tạo kỳ p1 từ **01/10/2026 đến 30/11/2026**, nhưng dùng đúng một bộ pool/driver được tài liệu gọi là “theo tháng”. Đây là một kỳ hai tháng chứ không phải hai kỳ tháng. Các phép chia hiện vẫn cho ra ví dụ mong muốn, nhưng diễn giải tổng chi phí tháng và đối chiếu pool chưa nhất quán. Cần thống nhất pool theo kỳ hay tách dữ liệu từng tháng, rồi cập nhật minh chứng.

### F07 — P2: Quyền ghi theo loại hoạt động chưa khớp mô tả phòng ban

Tài liệu phân tích nói nhân viên chỉ ghi hoạt động thuộc phòng ban mình. Thực tế user **chỉ có C360 Customer Service**, được cấp đúng khách Mai, vẫn tạo được **COST-01 Acquisition**, số tiền 123.456. Mã chỉ kiểm quyền tạo cost và quyền khách, không có ràng buộc activity/category theo phòng ban. Cần bổ sung quy tắc nếu đây là yêu cầu nghiệp vụ, hoặc sửa tài liệu cho đúng chính sách đã thống nhất. Giới hạn “chỉ thấy dòng do mình ghi” là một quy tắc khác và đã đạt.

### F08 — P2: Desk dùng ký hiệu USD cho số liệu VNĐ

Đọc trực tiếp `CCOST-00002`: Total Cost hiện `$ 90,000.00`; cùng số tiền ở CRM là 90.000đ. Form mới cũng hiện `$ 0.00`. Field Currency không có đơn vị tiền cụ thể và default currency đọc được là None. Cần cấu hình/khai báo VNĐ nhất quán tại tầng dữ liệu/Desk; không chỉ format VNĐ ở Vue.

### F09 — P2: Bàn giao triển khai chưa có bằng chứng cài mới hoàn chỉnh

Build, patch check và Verify đều đạt, nhưng script chung chưa chứa patch A4.5 và hướng dẫn còn ghi lỗi New. Chưa có lượt cài mới sạch, migrate, seed và UI smoke test liên tục. Cần kiểm chứng trên môi trường mới, sử dụng đúng hai patch và ghi lại kết quả; không đồng nhất “site hiện có chạy” với “máy khác triển khai được”.

### F10 — P2: Suite toàn app thiếu fixture và chưa đạt 100%

Thiếu `Salutation: Miss` làm một trong 62 test lỗi. Cần làm rõ fixture bắt buộc của test và cách chuẩn bị site kiểm thử, sau đó chạy lại suite. Không sửa dữ liệu thật hoặc bỏ test để làm báo cáo xanh.

### F11 — Thiếu sót tài liệu/dữ liệu và giới hạn kiểm chứng

- Bộ A4.5 chỉ có 12 khách có chi phí, ít hơn mục khoảng 20 trong ma trận bàn giao; 19 hồ sơ toàn site không thay thế được 20 hồ sơ demo A4.5 có nội dung.
- Báo cáo A4.5 có đủ 10 mục ở Markdown, nhưng chưa thấy file báo cáo nhóm `.docx` đã tích hợp trong repository. Cần hoàn tất nếu đó là định dạng nộp.
- Tài liệu cũ không thống nhất trạng thái phân quyền đã áp dụng hay còn chờ, tên container/cổng và hướng dẫn nhánh nền. Cần cập nhật theo đúng site, nhánh và kết quả nghiệm thu này.
- `git diff --check` báo whitespace ở mailbox patch. Các vị trí gồm dòng context/footer của format-patch; patch check và build vẫn đạt, không coi đây là lỗi chức năng.
- Chống trùng nguồn hiện là truy vấn rồi insert, chưa thấy unique constraint cho bộ khóa tham chiếu; chưa chạy tranh chấp hai giao dịch nên chỉ ghi nhận rủi ro, không kết luận đã tái hiện race.
- `get_customer_value_report` tính lần lượt từng khách; `get_customer_costs` lấy toàn bộ rồi mới cắt trang trong Python. Chưa benchmark tải lớn, không đưa ra ngưỡng hiệu năng chưa đo.
- Hoàn tiền một phần, tự sinh chi phí từ ticket, lịch cập nhật CLV và cảnh báo chủ động là giới hạn/định hướng đã được tài liệu nêu; không tự coi là lỗi bắt buộc khi không có đề gốc chứng minh.
- Chưa xác minh lại thông tin thư mục tham khảo trên website nhà xuất bản trong đợt này. Có DOI/URL trong báo cáo; không kế thừa nhãn “đã xác minh” từ báo cáo trước thành kết quả độc lập.

## 9. Minh chứng cũ và bảo toàn hiện trạng

| Minh chứng đã đọc/xem | Đánh giá độc lập |
|---|---|
| `01-customer-value-cost-mai-medium.jpg` | Đúng ABC 255.000, CLV 3.300.000; khớp UI và DB lần này |
| `02-desk-cost-activity-list.jpg` | Thấy 10 activity; ảnh danh sách không tự chứng minh công thức/rate/khả năng cài mới |
| `03-customer-value-cost-han-negative.jpg` | Đúng −1.410.000; hỗ trợ gộp 6 lượt/310.000; khớp dữ liệu lần này |
| `04-customer-value-cost-linh-insufficient.jpg` | Đúng CLV “—”, lý do thiếu đơn; khớp lần này |
| `05-test-output.txt` | Bản lưu cũ ghi 19 test/5,672 giây; đã chạy lại và dùng kết quả mới ở mục 2 |

Không thay thế ảnh cũ bằng ảnh mới hay sửa báo cáo cũ. Không đọc/in mật khẩu, token hoặc site config vào báo cáo; không đăng nhập bằng cách thay mật khẩu. Dùng phiên quản trị trình duyệt đang có. Kiểm tra Git xác nhận `.env` triển khai được ignore và không được track; quét mẫu token/private key có độ tin cậy cao không tìm thấy candidate trong các file mã/cấu hình được kiểm tra. Đây không phải bảo đảm tuyệt đối không tồn tại mọi dạng secret.

Một snapshot hash được lấy **sau lượt chạy A4.5 đầu tiên**, rồi đối chiếu sau lượt thứ hai và sau các kiểm tra bổ sung. Sau lượt thứ hai cả 12 bảng theo dõi đều khớp. Cuối đợt:

| Bảng | Số dòng | So với snapshot |
|---|---:|---|
| C360 Customer | 19 | SHA-256 khớp |
| Customer Order / Customer Order Item | 20 / 20 | SHA-256 khớp |
| Customer Support Ticket | 3 | SHA-256 khớp |
| C360 Source Record | 12 | SHA-256 khớp |
| C360 Customer Cost / C360 Cost Activity | 53 / 10 | SHA-256 khớp |
| User Permission / Has Role | 0 / 65 | SHA-256 khớp |
| Singles / Series | 583 / 10 | SHA-256 khớp |
| User | 16 | Hash thay đổi; không giảm/tăng số tài khoản |

Ở bảng User, Administrator có `last_active` cập nhật trong phiên duyệt web, còn `modified` vẫn là thời điểm trước đợt kiểm tra; các tài khoản demo vẫn disabled. Không có snapshot từng field ban đầu để khẳng định tuyệt đối chỉ riêng `last_active` thay đổi, vì vậy không ghi “toàn bộ database byte-for-byte không đổi”. Không cố khôi phục telemetry phiên đăng nhập. Không xóa dòng dữ liệu; các dữ liệu nghiệp vụ thăm dò đều rollback. Không phát hiện khách/hoạt động test A4.5 còn tồn đọng sau chạy test.

Không sửa source repository hoặc source CRM đang chạy; không push, merge, checkout nhánh khác, seed lại, migrate, restore hay xóa volume. Thư mục tạm trong container được dùng cho patch check/build và script kiểm tra. File bàn giao mới duy nhất trong repository của đợt này là **`NGHIEM_THU_A45.md`**.

## 10. Chấm điểm và điều kiện nộp bài

Đây là thang đánh giá kỹ thuật do người nghiệm thu đề xuất, không thay thế rubric của giảng viên.

| Hạng mục | Tối đa | Điểm | Lý do |
|---|---:|---:|---|
| Nghiệp vụ, ABC và CLV | 2,5 | 2,1 | Công thức/demo đúng; còn CAC tương lai, category lịch sử và kỳ pool |
| Kiểm thử và hồi quy | 1,5 | 1,3 | 19/19 và 21/21 đạt; toàn app 61/62; các ca mới phát hiện chưa có test bảo vệ |
| Phân quyền và toàn vẹn dữ liệu | 1,5 | 0,6 | Chặn role/Guest tốt; còn lộ ABC ngoài scope và tham chiếu sai khách |
| UI và tích hợp | 1,0 | 0,8 | 12 hồ sơ đúng, form/tính lại hoạt động; Desk sai ký hiệu tiền; mobile chưa xác nhận |
| Demo và kiểm chứng độc lập | 1,0 | 0,8 | 12/12 SQL/Decimal/UI khớp, đủ năm nhóm; chưa đạt mốc khoảng 20 |
| Khả năng triển khai | 1,5 | 0,6 | Build/check patch/Verify đạt; cài mới và pipeline đủ patch chưa chứng minh |
| Báo cáo và minh chứng | 1,0 | 0,8 | Nội dung và ảnh hữu ích; cần sửa kết luận quá rộng, cập nhật trạng thái và định dạng nộp |
| **Tổng** | **10,0** | **7,0** | **Chưa nghiệm thu bản hoàn chỉnh** |

Trước khi nộp bản được tuyên bố hoàn chỉnh, cần tối thiểu: sửa và bổ sung test cho **F01–F03**; xử lý/giải trình nguồn chứng từ, quy tắc phân bổ và phòng ban; thống nhất VNĐ và kỳ Cost Pool; chạy xanh suite trên môi trường test đủ fixture; chứng minh một lượt triển khai mới có đủ patch và UI A4.5. Xác nhận yêu cầu số khách và hoàn tất báo cáo theo định dạng nộp của nhóm.

**Kết luận cuối: chưa đủ điều kiện nộp dưới nhãn “đã nghiệm thu toàn bộ A4.5”.** Bản hiện tại đủ chạy demo các luồng cơ bản và minh họa ABC/CLV, nhưng kết quả 19/19 không loại trừ các lỗi đã tái hiện ngoài bộ test. Các lỗi trong báo cáo này chưa được sửa theo đúng giới hạn người dùng yêu cầu.
