# Nghiệm thu đối soát WooCommerce và Frappe CRM · 05/12/2026

Bản phát hành tái sử dụng webhook có chữ ký, Pending Order, Customer Intake, Resolve Identity, Customer Order, quyền theo vai trò và Reverse Earn. Phần bổ sung gồm panel đối soát trên Desk, hai API kiểm tra và xác nhận, audit bằng Frappe Version, bộ lọc Orders native và kiểm soát căn cứ thu COD. Trạng thái đối soát được tính lại từ trạng thái nguồn và CRM hiện hành.

WooCommerce local chỉ bật COD. Plugin cũ có thể nhận hook `payment_complete` do checkout COD tổng bằng 0 phát ra. Plugin mới yêu cầu thao tác thu COD của nhân viên trên đơn có số tiền cần thu. Quy tắc COD, Direct, Installment, hủy và hoàn tiền được mô tả trong [bảng đối soát](../../docs/integration/woocommerce.md#đối-soát-trạng-thái-đơn).

## Kiểm thử trực tiếp trên WooCommerce local

Checkout thử **524** tạo **ORD-00097**, hồ sơ demo **CUST-00105**, tiền hàng **8.890.000 ₫** và tổng WooCommerce **8.920.000 ₫**. Ban đầu WooCommerce là Processing/Unpaid, CRM là Draft/Unpaid. Sau khi xác nhận đơn trong CRM, thao tác **C360 Mobile: Xác nhận đã thu tiền COD** trên WooCommerce tạo bằng chứng thanh toán. Tác vụ webhook đã xếp hàng cập nhật nguồn sang Paid. CRM vẫn là Unpaid và hiển thị Needs Reconciliation. **Confirm Payment** trong Desk chuyển CRM sang Paid và ghi Version trước/sau, người xác nhận, thời gian và lý do.

Sau khi ghi nhận giao nhận giả lập, CRM là **Completed / Paid / Delivered**. Customer 360 hiển thị Recorded Order Value và Confirmed Spend cùng bằng **8.890.000 ₫**. Loyalty có đúng một Earn **889 điểm**. Dashboard và Customer Analytics cùng ghi tiền thu xác nhận toàn kỳ **258.380.000 ₫**, tăng **8.890.000 ₫** so với mốc trước lượt demo. Đơn thử được giữ ở trạng thái đã giao sau khi kết thúc kiểm thử.

[Draft/Unpaid](local-initial.png) · [Chờ đối soát COD](local-payment-pending.png) · [Đã xác nhận Paid](local-payment-reconciled.png) · [Đã giao và phát sinh Earn](local-completed.png)

## Hoàn tiền giả lập và cạnh tranh trên QA

Đơn tổng hợp **ORD-00101** trị giá **9.000.000 ₫** được xác nhận thanh toán bởi Sales Manager và ghi nhận Delivered bởi Operations được phân công. CRM tạo một Earn **900 điểm**. Khi QA gửi webhook có chữ ký báo Refunded, CRM giữ Paid, Confirmed Spend 9.000.000 ₫ và Earn gốc. Sau **Confirm Refund** trên Desk, CRM ghi đúng một Reverse Earn **−900 điểm**, Confirmed Spend về **0 ₫**, Recorded Order Value vẫn **9.000.000 ₫**, số dư Loyalty về **0** và hạng về **Member**.

Hai Sales Manager đối soát đồng thời đơn QA **ORD-00102** đều nhận HTTP 200 và cùng kết quả audit. Database ghi một Version xác nhận. Lượt thử tiếp theo cho nguồn Cancelled của đơn này in ra **Conflict** và giữ CRM **Confirmed/Paid** khi thử hủy trực tiếp trong QA.

[Danh sách Needs attention](qa-worklist.png) · [QA chờ xác nhận Paid](qa-payment-pending.png) · [QA xác nhận Paid](qa-payment-reconciled.png) · [Chờ xác nhận Refunded](qa-refund-pending.png) · [Đã đảo điểm](qa-refund-reconciled.png)

## Đối soát dữ liệu cũ trên CRM local

| WooCommerce | Customer Order | Nguồn | CRM | Đề xuất |
| --- | --- | --- | --- | --- |
| 517 | ORD-00065 | Cancelled / Unpaid | Draft / Unpaid | Xác minh hủy rồi chọn Confirm Cancellation |
| 518 | ORD-00066 | Cancelled / Unpaid | Draft / Unpaid | Xác minh hủy rồi chọn Confirm Cancellation |

Hai đơn trên giữ trạng thái hiện có để nhân viên thực hiện đối soát. WooCommerce **522 / ORD-00095** và **523 / ORD-00096** khớp snapshot trạng thái, số tiền và sổ Loyalty trước triển khai.

## Kết quả từng ca

| # | Ca | Kết quả |
| --- | --- | --- |
| 1 | Đơn mới Draft/Unpaid | Đạt. Frappe QA và checkout local 524. |
| 2 | COD Processing chưa thu tiền | Đạt. QA và local 524. |
| 3 | COD có date_paid chưa xác nhận | Đạt. Frappe QA và kiểm thử plugin PHP. |
| 4 | COD có xác nhận thu tiền | Đạt. Plugin PHP, webhook QA và thao tác COD trên đơn 524. |
| 5 | Nhân viên xác nhận Paid | Đạt. Sales Manager trên QA và Desk local. |
| 6 | Xác nhận Paid nhiều lần | Đạt. Một audit qua Frappe QA và API đồng thời. |
| 7 | Trả thẳng chưa thanh toán | Đạt. Payload BACS giả lập có chữ ký trên QA. |
| 8 | Trả thẳng đã thanh toán | Đạt. Payload BACS có căn cứ và xác nhận CRM trên QA. |
| 9 | Phương thức nguồn chưa biết | Đạt. Conflict, chỉ xem xét thủ công trên QA. |
| 10 | Trả góp chờ kết quả | Đạt. CRM QA giữ Pending và Confirmed Spend bằng 0. |
| 11 | Trả góp thanh toán đầy đủ | Đạt. CRM QA ghi Paid, ghi chi tiêu sau handover. |
| 12 | Delivery chưa hoàn thành | Đạt. Sau Paid, CRM vẫn Awaiting Fulfillment. |
| 13 | Pickup chưa hoàn thành | Đạt. Ready for Pickup chưa ghi chi tiêu xác nhận. |
| 14 | WooCommerce Completed | Đạt. Payload QA giữ trạng thái giao nhận CRM. |
| 15 | Hủy đơn chưa thanh toán | Đạt. API dùng workflow Customer Order và ghi Version. |
| 16 | Hủy đơn đã thanh toán | Đạt. QA vừa kiểm tra cảnh báo Conflict vừa bị từ chối khi thử lưu Cancelled. |
| 17 | Nguồn Refunded, CRM chưa xác nhận | Đạt. QA giữ Earn và thanh toán Paid cho tới lúc xác nhận. |
| 18 | Xác nhận Refunded và Reverse Earn | Đạt. Desk QA tạo đúng một bút toán −900. |
| 19 | Nguồn Refunded, CRM chưa ghi Paid | Đạt. QA ghi audit thủ công, giữ Unpaid và chưa sinh giao dịch điểm. |
| 20 | Webhook đến trễ, trùng, cùng giây và sai chữ ký | Đạt. Unit test và Frappe QA. |
| 21 | Webhook mới sau đối soát | Đạt. QA xuất hiện lại trong bộ lọc khi trạng thái nguồn đổi. |
| 22 | Hai người xác nhận đồng thời | Đạt. Hai HTTP 200, một Version xác nhận. |
| 23 | Thiếu quyền hành động | Đạt. Frappe QA từ chối Integration User và từ chối Operations thực hiện Refund. |
| 24 | Đơn ngoài phạm vi phân công | Đạt. Operations QA bị từ chối đọc/ghi đơn ngoài phạm vi. |
| 25 | Đơn đang chờ xác minh | Đạt. Hồi quy Frappe QA, giữ pending và trạng thái nguồn. |
| 26 | Resolve Identity tự động tạo đơn | Đạt. Hồi quy Frappe QA. |
| 27 | Retry Pending Order | Đạt. Hồi quy Frappe QA, tạo một đơn sau lần thử lại. |
| 28 | Customer 360, Loyalty, Dashboard, Analytics, ABC và CLV | Đạt. Test Frappe QA và đối chiếu chỉ đọc dữ liệu local sau demo. |
| 29 | Consultation, Live Chat và chức năng hiện có | Đạt các bộ hồi quy Frappe, proxy và frontend native. |

**521/521 ca tự động đạt, 0 thất bại**, gồm 144 Frappe, 13 Python WooCommerce/Messenger proxy, 357 Vitest native và 7 kiểm thử callback PHP. Kịch bản website local, Desk QA và kiểm thử HTTP đồng thời được đối chiếu riêng ngoài tổng này. BACS được kiểm thử qua payload có chữ ký trên QA. Installment được kiểm thử trong workflow CRM QA.

## Triển khai và giới hạn

Đã sao lưu database CRM và WooCommerce cùng file ứng dụng, plugin và frontend. CRM local gắn thư mục app từ worktree chính đang có thay đổi của nhóm. Đã đối chiếu file nguồn, chép đúng mã đã kiểm thử, đồng bộ DocType Customer Order, nạp gói native từ QA, xóa cache và khởi động lại container Frappe. Plugin WordPress được cập nhật riêng và kiểm tra cú pháp tại đích.

Phạm vi là ghi nhận nghiệp vụ CRM và hoàn tiền toàn bộ trên QA. Chuyển tiền, giải ngân và hoàn tiền từng phần nằm ngoài kịch bản. [Hướng dẫn hoàn nguyên phần đối soát](../../docs/integration/woocommerce.md#hoàn-nguyên-phần-đối-soát)
