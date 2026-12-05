# Nghiệm thu thu hồi điểm Loyalty · 05/12/2026

Trước khi sửa, Customer Order chấp nhận trạng thái Refunded nhưng hook Loyalty chỉ xử lý đơn Completed/Paid. Bản sửa liên kết giao dịch đảo với Earn gốc, cập nhật số dư, chi tiêu và hạng trong cùng transaction với lần ghi nhận hoàn tiền. Việc kiểm thử hoàn tiền dùng dữ liệu QA riêng.

## Kịch bản QA trên giao diện và database

Khách QA **CUST-00117**, đơn **ORD-00098** trị giá **20.000.000 ₫**. Sau khi hoàn tất và thanh toán, khách nhận **2.000 điểm** rồi đổi **500 điểm**. Nhân viên ghi nhận hoàn tiền toàn bộ trên Frappe Desk. CRM tạo **Reverse Earn** `26g90eanf4`, liên kết Earn gốc `0406cdpgis`. Voucher vẫn Active. API từ chối yêu cầu đổi thưởng mới vì thiếu điểm.

| Chỉ tiêu | Trước hoàn tiền | Sau hoàn tiền | Sau đơn mua tiếp ORD-00100 |
| --- | ---: | ---: | ---: |
| Điểm tích gộp | 2.000 | 2.000 | 2.700 |
| Điểm đã đổi | 500 | 500 | 500 |
| Điểm đã thu hồi | 0 | 2.000 | 2.000 |
| Số dư | 1.500 | **−500** | **200** |
| Điểm dùng được | 1.500 | 0 | 200 |
| Điểm thiếu | 0 | 500 | 0 |
| Chi tiêu Loyalty ròng | 20.000.000 ₫ | 0 ₫ | 7.000.000 ₫ |
| Hạng | Gold | Member | Silver |
| Recorded Order Value | 20.000.000 ₫ | 20.000.000 ₫ | 27.000.000 ₫ |
| Confirmed Spend | 20.000.000 ₫ | 0 ₫ | 7.000.000 ₫ |

[Trước hoàn tiền](before-refund.png) · [Customer Order Reversed](order-reversed.png) · [Customer 360 sau hoàn tiền](after-refund.png) · [Lịch sử và bộ lọc](reverse-history.png) · [Customer Analytics](loyalty-analytics.png) · [Sau đơn mua tiếp](after-next-purchase.png)

Tại thời điểm đối chiếu QA sau hai đơn hoàn tiền giả lập và trước lần mua tiếp, Customer Analytics khớp sổ giao dịch với **29.950 Earn − 1.000 Redeem − 3.500 Reverse Earn = 25.450 điểm ròng**. Điểm dùng được là 25.950, điểm thiếu là 500 và chi tiêu Loyalty ròng là 264.500.000 ₫. Ảnh Analytics hiển thị kỳ 30 ngày, toàn bộ giao dịch trong bộ thử đều thuộc kỳ đó. Test theo kỳ riêng xác nhận Gold ở kỳ Earn và Member ở kỳ có Reverse Earn.

## Kết quả từng ca

| # | Ca | Kết quả |
| --- | --- | --- |
| 1 | Đơn Completed/Paid | Đạt. Suite Frappe và ORD-00098 tích 2.000 điểm. |
| 2 | Đơn chưa thanh toán bị hủy | Đạt. Giữ số dư và không có bút toán. |
| 3 | Hoàn tiền sau Earn | Đạt. Desk QA tạo Reverse Earn −2.000 cho ORD-00098. |
| 4 | Ghi nhận lại hoàn tiền | Đạt. Một Reverse Earn trên mỗi đơn. |
| 5 | Retry nhiều lần | Đạt. Hai lượt HTTP 200 trả cùng mã giao dịch đảo. |
| 6 | Khách vẫn đủ điểm | Đạt. Thu hồi đúng 900, số dư còn 1.200. |
| 7 | Khách đã dùng một phần điểm | Đạt. Sau thu hồi, số dư QA là −500. |
| 8 | Khách đã dùng toàn bộ điểm | Đạt. Ghi nhận đủ −1.000 điểm. |
| 9 | Khách thiếu điểm muốn đổi thưởng | Đạt. API từ chối vì không đủ điểm, nút đổi điểm bị vô hiệu hóa. |
| 10 | Khách thiếu điểm mua tiếp | Đạt. ORD-00100 thêm 700, bù 500, còn 200. |
| 11 | Chi tiêu xuống dưới ngưỡng | Đạt. Frappe kiểm tra Gold xuống Silver, demo QA ghi Gold xuống Member. |
| 12 | Thay đổi tỷ lệ tích điểm sau Earn | Đạt. Thu hồi theo số điểm gốc. |
| 13 | Lỗi sau khi ghi giao dịch và số dư | Đạt. Giả lập lỗi trong suite rollback cả đơn, bút toán và số dư. |
| 14 | Người dùng thiếu quyền | Đạt. API retry từ chối Guest, API thực tế kiểm tra quyền đọc hồ sơ và quyền sửa đơn. |
| 15 | Sửa hoặc xóa Reverse Earn trực tiếp | Đạt. Cả hai thao tác bị chặn. |
| 16 | Hai yêu cầu đồng thời | Đạt. Hai cập nhật HTTP cho ORD-00099 trả 200 và 417 do tài liệu đã đổi. Hai retry sau đó trả cùng mã đảo, sổ chỉ có một dòng Reverse Earn −1.500. |
| 17 | Loyalty tắt và khách Inactive sau Earn | Đạt. Vẫn thu hồi đủ điểm. |
| 18 | Báo cáo theo kỳ | Đạt. Số dư, eligible amount và hạng tại ngày chốt khớp sổ. |
| 19 | WooCommerce báo Refunded | Đạt. CRM giữ Draft/Unpaid khi nhận cập nhật nguồn, chặn Earn mới và chỉ xử lý hoàn tiền khi CRM ghi nhận. |
| 20 | WooCommerce Resolve Identity | Đạt. Chạy lại các ca chữ ký, chờ xác minh, tiếp tục xử lý và chống trùng. |
| 21 | Customer Cost, ABC, CLV | Đạt. Suite Frappe và đối chiếu chỉ đọc CRM local. Dashboard và Customer Analytics có cùng 249.490.000 ₫ tiền thu xác nhận toàn kỳ trên local. |
| 22 | Website Consultation, Live Chat và chức năng cũ | Đạt. Hồi quy Frappe, webhook/proxy và frontend native. |

**502/502 ca tự động đạt** gồm 132 Frappe, 13 WooCommerce/Messenger proxy và 357 Vitest native. Lượt QA trực tiếp trên Desk, CRM native, kiểm tra HTTP đồng thời và đối chiếu database nằm ngoài tổng trên.

## Triển khai và đối chiếu local

CRM chạy từ bind mount của thư mục chính đang chứa thay đổi nhóm. Đã đối chiếu checksum các file cần sửa trước khi chép từ QA, đồng bộ hai DocType, áp patch native và dùng đúng bản frontend đã build trên QA. Sau khi xóa cache và restart, CRM local phục vụ HTTP 200. Snapshot trước và sau xác nhận Loyalty Settings và các đơn **ORD-00095 / ORD-00096** giữ đúng giá trị đã nghiệm thu.

Kiểm tra lịch sử trên database CRM local trước triển khai ghi nhận **0** đơn Refunded còn Earn chưa đảo, **0** số dư đầu kỳ khác 0 và **0** sai lệch số dư so với sổ. Bản sao database được tạo trong thư mục backup riêng của site. Backend và gói frontend cũ được sao lưu để phục vụ [hoàn nguyên an toàn](../../docs/integration/loyalty.md#triển-khai-và-hoàn-nguyên).
