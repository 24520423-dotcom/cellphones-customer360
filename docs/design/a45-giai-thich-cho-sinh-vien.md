# A4.5 giải thích cho người không chuyên lập trình

> Cập nhật sau nghiệm thu: bộ dữ liệu có 20 khách; toàn app 76 test đạt, trong đó A4.5 có 19 test ban đầu và 14 test sửa lỗi. API ABC tôn trọng User Permission, CAC không lấy ngày tương lai, category lịch sử bị khóa, chứng từ phải cùng khách, ghi vượt driver bị chặn và Desk dùng VND. Các mô tả 19 test bên dưới là bộ cơ sở; xem `NGHIEM_THU_A45.md` cho kết quả cuối.

Số liệu trong tài liệu này là **giả lập phục vụ đồ án**.

## 1. A4.5 giải quyết vấn đề gì

CellphoneS có hàng nghìn khách. Khách A mua một laptop 30 triệu rồi không cần gì thêm. Khách B mua ốp lưng 1,5 triệu nhưng gọi hỏi bảo hành sáu lần. Nếu chỉ nhìn doanh thu, ta tưởng A và B "đáng giá" như nhau theo số tiền. A4.5 trả lời: **sau khi trừ mọi chi phí chăm sóc, mỗi khách đem lại bao nhiêu lợi nhuận về lâu dài**.

## 2. Các khái niệm bằng ví dụ cửa hàng

| Khái niệm | Hiểu đơn giản | Ví dụ |
|---|---|---|
| CAC (chi phí thu hút) | Tiền bỏ ra để có khách lần đầu | 300.000đ quảng cáo Facebook để chị Mai để lại số điện thoại |
| Chi phí phục vụ | Tiền để chăm khách sau đó | Nhân viên tư vấn, xử lý bảo hành, gọi hỏi thăm, email |
| Chi phí trực tiếp | Biết chắc khoản này của khách nào | Voucher 145.000đ tặng chị Mai |
| Chi phí gián tiếp | Chi phí chung, phải chia | Lương cả đội tư vấn tháng này 3.000.000đ |
| ABC | Cách chia chi phí chung theo việc từng khách đã dùng | Mỗi lượt tư vấn tốn 30.000đ; ai tư vấn 3 lượt chịu 90.000đ |
| Cost Pool | Tổng tiền của một hoạt động trong kỳ | 3.000.000đ cho tư vấn tháng này |
| Cost Driver | Đơn vị đếm hoạt động | Số lượt tư vấn (tháng này 100 lượt) |
| Activity Rate | Đơn giá một đơn vị hoạt động | 3.000.000 ÷ 100 = 30.000đ/lượt |
| CLV | Lợi nhuận ước tính khách mang lại suốt thời gian gắn bó, đã trừ chi phí | Mai: 3.300.000đ |

**ABC khác chia đều thế nào?** Chia đều: 100 khách mỗi người chịu 30.000đ dù có hỏi hay không. ABC: người hỏi 10 lượt chịu 300.000đ, người không hỏi không chịu.

## 3. Công thức

- **Chi phí khách:** Số lượng × Đơn giá.
- **ABC:** Đơn giá hoạt động = Cost Pool ÷ Tổng driver; Chi phí phân bổ = Đơn giá × Số lượng của khách.
- **CLV = (AOV × F × M − Cs) × T − CAC**

| Ký hiệu | Nghĩa | Của chị Mai |
|---|---|---|
| AOV | Giá trị đơn trung bình | 8.000.000 |
| F | Số lần mua mỗi năm | 2 |
| M | Biên lợi nhuận gộp | 10% |
| Cs | Chi phí phục vụ mỗi năm | 400.000 |
| T | Số năm giữ khách | 3 |
| CAC | Chi phí thu hút ban đầu | 300.000 |

Tính: (8.000.000 × 2 × 10% − 400.000) × 3 − 300.000 = 3.300.000.

**Phân nhóm:** High từ 5 triệu; Medium từ 2 đến dưới 5 triệu; Low từ 0 đến dưới 2 triệu; Negative nếu âm; Insufficient Data nếu chưa có đơn hợp lệ.

## 4. Hệ thống gồm những phần nào

```
Nhân viên ──▶ Frappe CRM (giao diện web: Customer 360, tab Customer Value & Cost)
                     │ gọi API
                     ▼
           Backend Python (app cellphones_c360)
           ├─ DocType: Cost Activity (danh mục hoạt động, đơn giá)
           ├─ DocType: Customer Cost (chi phí từng khách)
           ├─ DocType: CLV Settings (biên lợi nhuận, số năm, ngưỡng)
           ├─ cost_clv.py (nơi DUY NHẤT chứa công thức)
           └─ api/customer_cost.py (các cổng để giao diện lấy số)
                     │
                     ▼
           MariaDB (dữ liệu) ◀── Customer Order, C360 Customer có sẵn của nhóm
```

DocType là "bảng dữ liệu kèm các quy tắc kiểm tra" của Frappe. API là "cổng" để giao diện xin dữ liệu từ backend.

## 5. Luồng dữ liệu

1. Quản trị viên nhập hoạt động, Cost Pool, tổng driver cho kỳ → hệ thống tự tính đơn giá.
2. Nhân viên ghi "chị Mai được tư vấn 3 lượt" → hệ thống lấy đơn giá của kỳ, **chép lại vào bản ghi** (nên đổi giá sau này không làm sai lịch sử) và tính 90.000đ.
3. Mở hồ sơ Mai, tab Customer Value & Cost → giao diện gọi API → backend lấy đơn hợp lệ, cộng chi phí, tính CLV → trả về → giao diện hiển thị.
4. Không có số nào được viết cứng; đổi dữ liệu thì kết quả đổi theo.

## 6. 20 câu hỏi phản biện và gợi ý trả lời

1. **CLV khác tổng doanh thu chỗ nào?** Doanh thu chưa trừ chi phí và chỉ nhìn quá khứ. CLV là lợi nhuận ước tính trong tương lai, đã trừ chi phí phục vụ và thu hút.
2. **Vì sao dùng ABC thay vì chia đều?** Chia đều làm khách ít dùng dịch vụ gánh thay khách dùng nhiều, dẫn đến đánh giá sai khách nào sinh lời.
3. **CAC và chi phí phục vụ khác gì? Sao không gộp?** CAC chỉ phát sinh một lần khi có khách; chi phí phục vụ phát sinh liên tục theo năm. Công thức CLV trừ chúng ở hai chỗ khác nhau nên gộp sẽ tính sai hoặc tính trùng.
4. **Làm sao chắc không tính trùng chi phí?** Mỗi khoản chỉ thuộc một hoạt động; CAC bị loại khỏi chi phí phục vụ; mỗi chứng từ nguồn chỉ được tính một lần cho mỗi hoạt động (hệ thống từ chối ghi lần hai).
5. **Dữ liệu chi phí lấy ở đâu?** Giả lập, vì nhóm không có số liệu nội bộ CellphoneS. Mọi tài liệu và bản ghi đều đánh dấu là giả lập.
6. **Vì sao biên lợi nhuận 10%?** Giả định cho mặt hàng điện thoại, laptop có biên mỏng; chỉnh được trong trang CLV Settings. Nhóm không có giá vốn từng sản phẩm.
7. **Khách chưa có đơn thì CLV là bao nhiêu?** Không có số: hiển thị "Insufficient Data". Gán 0 sẽ gây hiểu nhầm rằng khách vô giá trị.
8. **Đơn nào được tính?** Chỉ đơn Completed và Paid. Đơn hủy, nháp, chưa thanh toán, hoàn tiền bị loại.
9. **Đơn hoàn tiền một phần thì sao?** Dữ liệu hiện chưa hỗ trợ hoàn một phần; hệ thống chỉ loại cả đơn Refunded. Đây là hạn chế đã ghi trong báo cáo.
10. **Vì sao kỳ quan sát 12 tháng?** Để F (số lần mua mỗi năm) và chi phí đều ở đơn vị năm, tránh lệch thời gian. Có thể đổi trong cấu hình; hệ thống tự quy đổi về năm.
11. **Khách mới mua một đơn thì F thế nào?** F bằng số đơn trong kỳ, không ngoại suy nên khách mới bị ước lượng thấp. Đây là lựa chọn thận trọng và là hạn chế.
12. **Nếu đổi đơn giá giữa chừng có sai lịch sử không?** Không: đơn giá được lưu vào từng bản ghi chi phí; hoạt động đã có chi phí không cho sửa định mức, phải tạo kỳ mới.
13. **Nếu Cost Driver bằng 0?** Hệ thống từ chối lưu vì không thể chia cho 0.
14. **Ai được xem chi phí?** System Manager, Sales Manager và Administrator xem tất cả. Nhân viên phòng ban chỉ ghi và chỉ thấy chi phí do mình ghi. Tab và API tổng hợp ẩn với người khác.
15. **Khi gộp hai hồ sơ trùng thì chi phí đi đâu?** Chuyển theo sang hồ sơ giữ lại, cùng giao dịch gộp (lỗi này được phát hiện khi review và đã sửa, có test).
16. **CLV thấp hoặc âm có được từ chối bảo hành không?** Không. CLV chỉ dùng để chọn cách chăm sóc tiết kiệm hơn, không phải lý do từ chối quyền lợi chính đáng. Nó cũng không thay hạng thành viên Loyalty.
17. **Mô hình có xét khách bỏ đi, chiết khấu dòng tiền không?** Không; đây là mô hình đơn giản cho đồ án, đã nêu trong hạn chế. Hướng phát triển: thêm xác suất giữ chân và chiết khấu.
18. **Vì sao không dùng Machine Learning?** Ngoài phạm vi; dữ liệu giả lập ít, và công thức đơn giản dễ giải thích, dễ kiểm chứng bằng tay.
19. **Làm sao chứng minh hệ thống tính đúng?** So khớp tính tay (KH001 = 255.000; Mai = 3.300.000) và 19 kiểm thử tự động, trong đó có các ca lỗi: chia cho 0, đơn hủy, trùng chứng từ, không đủ quyền.
20. **Chức năng này ảnh hưởng gì đến phần của các bạn khác?** Gần như không: chỉ thêm DocType, API và một tab mới; sửa hai chỗ nhỏ ở file chung (2 dòng ở `hooks.py`, 20 dòng ở `merge.py` để chi phí đi theo khi gộp khách). Các kiểm thử cũ của nhóm vẫn đạt.

## 7. Điều nên nói thẳng khi trình bày

Số liệu là giả lập; mô hình CLV đơn giản; chi phí vẫn nhập thủ công; chưa tự ghi nhận chi phí từ Support Ticket; kỳ demo 12 tháng nên một số khách sẽ đổi kết quả sau 02/2027.
