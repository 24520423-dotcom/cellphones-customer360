# Loyalty khi hoàn tiền toàn bộ

Nhân viên có quyền sửa đơn ghi nhận hoàn tiền đã được xác nhận bằng cách chuyển **Payment Status** từ **Paid** sang **Refunded** trong Customer Order. Thao tác này cập nhật quy trình CRM. Việc chuyển tiền thực tế nằm ngoài phạm vi ứng dụng.

CRM lấy giao dịch **Earn** gốc theo mã đối chiếu của đơn. Nếu có Earn, CRM ghi một **Reverse Earn** liên kết với Earn gốc bằng khóa `REVERSE:<original_earn_key>`. Điểm và chi tiêu đảo lấy đúng giá trị của giao dịch gốc, gồm cả trường hợp Earn cấp 0 điểm và vẫn ghi nhận chi tiêu. Giao dịch thu hồi ghi ngày xử lý, người thực hiện, đơn tham chiếu và lý do **Full refund recorded in CRM**. Giao dịch Earn gốc giữ nguyên. Đơn chưa từng tích điểm không sinh giao dịch thu hồi.

Một lỗi ghi sổ sẽ hoàn tác cả lần lưu trạng thái Refunded. Sau khi xử lý nguyên nhân lỗi, người có quyền sửa đơn có thể lưu lại. CRM khóa theo thứ tự chung của đơn và hồ sơ khách để đồng bộ với đổi thưởng. Quy tắc thu hồi vẫn chạy khi Loyalty đang tắt hoặc khách đã Inactive.

## Số dư và hạng

`loyalty_points` là số dư có dấu của Customer 360. Điểm có thể sử dụng là phần dương của số dư. **Points Debt** hiển thị phần thiếu khi số dư âm. Ví dụ, Earn 2.000 và Redeem 500 cho số dư 1.500. Khi hoàn toàn bộ, Reverse Earn trừ 2.000, còn **−500** điểm, có thể dùng **0** điểm. Điểm tích mới bù phần thiếu trước. CRM kiểm tra lại số dư theo sổ tại thời điểm cấp voucher, kể cả khi khách đã xác nhận đổi trước lúc hoàn tiền. Voucher đã phát hành và các giao dịch Redeem tiếp tục theo điều khoản ban đầu.

Chi tiêu Loyalty ròng giảm theo eligible amount gốc. CRM tính lại hạng theo Loyalty Settings hiện hành, giữ nguyên lịch sử các lần thay đổi hạng trong sổ. Các ngưỡng mặc định là Member, Silver từ 5 triệu, Gold từ 15 triệu và Platinum từ 30 triệu đồng.

## Báo cáo

Chỉ tiêu **Recorded Order Value** giữ giá trị đơn đã ghi nhận. **Confirmed Spend**, số thu xác nhận ở Dashboard, Customer Analytics và đầu vào mua hàng xác nhận của CLV sử dụng đơn Completed/Paid. Đơn Refunded ra khỏi tập này. Công thức ABC và CLV được giữ nguyên.

Loyalty Overview và Analytics hiển thị riêng điểm tích, điểm đổi, điểm thu hồi, số dư ròng, điểm dùng được, điểm thiếu và chi tiêu Loyalty ròng. Báo cáo theo kỳ tính Reverse Earn vào ngày giao dịch thu hồi. Hạng tại ngày chốt lấy từ giao dịch gần nhất thuộc Earn hoặc Reverse Earn của từng khách. Phân bổ hạng và số hội viên dựa trên hồ sơ hiện còn Active, do CRM chưa lưu lịch sử trạng thái Active/Inactive theo thời điểm. Các giao dịch của khách Inactive vẫn nằm trong số đối chiếu sổ điểm theo phạm vi quyền đọc.

Môi trường đối chiếu có số dư đầu kỳ bằng 0. Có thể kiểm tra số dư từ tổng Earn trừ Redeem và Reverse Earn, hoặc từ tổng có dấu của trường points.

## WooCommerce và dữ liệu lịch sử

Webhook cập nhật trạng thái **WooCommerce Payment Status**. Nếu nguồn báo Refunded, Desk hiển thị thông tin để nhân viên đối chiếu. CRM không cấp Earn mới cho đơn có nguồn Refunded đang chờ đối chiếu. Điểm đã tích được thu hồi khi nhân viên xác nhận **Payment Status = Refunded** trong CRM. Webhook giữ nguyên quy trình Pending Order và Resolve Identity.

Kiểm tra đơn Refunded cũ bằng cách tìm Earn theo đơn và kiểm tra khóa Reverse Earn tương ứng. CRM hiển thị **Reversal Pending** nếu đã ghi nhận hoàn tiền nhưng thiếu giao dịch đảo. Sau khi đối chiếu sổ và hồ sơ gốc, nhân viên có quyền Loyalty và quyền sửa đơn có thể chọn **Retry Loyalty Reversal** trên từng đơn. Đơn cũ thiếu ngày xác nhận gốc ghi ngày thực hiện đối chiếu vào Reverse Earn. Triển khai không tự chạy đối chiếu hàng loạt.

## Triển khai và hoàn nguyên

Sao lưu database, file app và frontend native. Đưa mã mới vào Bench, đồng bộ DocType **Loyalty Transaction** và **C360 Customer** qua `bench migrate` hoặc `reload-doc` cho hai DocType. Áp patch native, build frontend, xóa cache và restart các tiến trình Frappe. Kiểm tra lại tab Loyalty và một đơn giả lập trên site QA.

Trước khi hoàn nguyên, kiểm tra sổ có giao dịch **Reverse Earn** phát sinh sau phát hành hay chưa. Nếu chưa có, có thể hoàn nguyên commit và phục hồi frontend/app đã sao lưu, xóa cache rồi restart Frappe. Nếu đã phát sinh Reverse Earn, giữ sổ và số dư có dấu. Bản cũ đọc báo cáo thiếu các giao dịch đảo, nên cần sửa tiến và đối chiếu trước khi mở lại nghiệp vụ hoàn tiền hoặc đổi thưởng. Bản sao database phục vụ phục hồi có kiểm soát sau khi đã đối chiếu các giao dịch phát sinh kể từ lúc sao lưu.

[Kết quả nghiệm thu và minh chứng](../../evidence/loyalty-refund/README.md)
