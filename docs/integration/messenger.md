# Social Inbox · Facebook Messenger

Social Inbox chạy trong CRM native tại `/crm/social-inbox`. Nhân viên xử lý tin nhắn tại CRM và chủ động xác minh hồ sơ trước khi liên kết với Customer 360. Tab **Messenger** trong hồ sơ liệt kê hội thoại và mở luồng tin nhắn đầy đủ.

## Triển khai

- Môi trường kiểm tra dùng Frappe 15.126.1, CRM 1.92.0 và app `cellphones_c360`.
- Mã backend nằm trong `backend/cellphones_c360`. Patch CRM native nằm ở cuối `frappe-crm-native/patches/cellphones-c360.patch`, theo quy trình [triển khai hiện có](../deployment/deployment-guide.md).
- Trước khi áp dụng bản cập nhật, chạy `bench --site crm.localhost backup --with-files --ignore-backup-conf`. Giữ database, tệp và site config trong thư mục backup riêng của Bench. Site config chứa khóa mã hóa dùng để đọc các trường Password.
- Trên CRM checkout có các commit gốc của dự án, áp dụng patch native một lần. Sau khi đưa mã backend vào đường mount của app, chạy `bench --site crm.localhost migrate --skip-search-index`, `bench build --app crm` và `bench --site crm.localhost clear-cache`. Khởi động lại dịch vụ web/worker để nạp mã Python mới.
- Migration tạo ba bảng Social Account, Social Conversation và Social Message. Tạo hồ sơ `CRM Lead Source` với tên Facebook Messenger trong giao dịch tạo Lead đầu tiên nếu nguồn chưa có.

## Cấu hình tài khoản Messenger

1. Với System Manager, mở **Social Account** trong Desk, ví dụ `http://crm.localhost:8000/app/social-account`.
2. Tạo tài khoản với **Account Name** là `Nàng Thơ`, **Channel** là `Facebook Messenger`, **Page ID** là `1287737994416310` và **Graph API Version** là `v26.0`. Trường phiên bản có thể cấu hình theo phiên bản Graph API được hỗ trợ cho app. [Phiên bản Graph API](https://developers.facebook.com/docs/graph-api/changelog/versions/)
3. Nhập **Page Access Token** và **App Secret** trực tiếp vào các trường Password. Frappe Desk chấp nhận Page Access Token tối đa 512 ký tự. Tạo **Verify Token** ngẫu nhiên, riêng cho webhook, dùng chuỗi hex 64 ký tự và lưu cùng chỗ quản lý secret của nhóm.
4. Bật **Active**, lưu và chọn **Check Connection**. `Connected` xác nhận token có thể truy cập Messenger Profile của Page ID đã cấu hình. Việc xác nhận webhook và gửi tin thực tế có các bước kiểm thử riêng ở dưới.

## Callback HTTPS

Trên máy Windows chạy CRM, khởi động proxy từ repo bằng PowerShell.

```powershell
python deployment/cellphones-c360/messenger_webhook_proxy.py --port 8765 --frappe-port 8000 --site crm.localhost
```

Trong một terminal khác, mở Quick Tunnel chỉ trỏ vào proxy. URL `trycloudflare.com` tồn tại theo phiên chạy của cloudflared. Khi khởi động tunnel mới, lấy URL mới và cập nhật callback trong Meta. Dùng hostname cố định với Cloudflare Tunnel hoặc ngrok cho phiên triển khai lâu dài. [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

```powershell
cloudflared tunnel --no-autoupdate --protocol http2 --url http://127.0.0.1:8765
```

Callback dùng mẫu `https://<hostname-https>/api/method/cellphones_c360.api.messenger_webhook.facebook_webhook`.

Proxy chấp nhận đúng đường dẫn callback và hai phương thức GET/POST. Proxy chuyển đúng query xác minh thành header nội bộ để Verify Token không đi vào URL access log của Frappe. POST chuyển nguyên bytes và chữ ký, giới hạn payload 1 MiB. Request tới `/crm`, `/login`, REST API và RPC quản trị trả HTTP 404 từ proxy. Frappe vẫn phục vụ CRM qua URL nội bộ. Giữ tunnel trỏ vào cổng 8765.

Khi cần theo dõi một lần **Xác minh và lưu**, thêm `--diagnostic-log <tệp-jsonl-cục-bộ>` lúc khởi động proxy. Log ghi giờ UTC, mã request, Cloudflare Ray ID, số trường query, HTTP status, thời gian xử lý và cờ cho biết body có khớp challenge. Proxy không ghi query string, header xác thực, challenge, IP, User-Agent gốc hay nội dung tin nhắn. Có thể bỏ tùy chọn này sau khi chẩn đoán.

GET của Meta có thể chứa thêm tham số. Proxy yêu cầu mỗi tham số `hub.mode`, `hub.verify_token` và `hub.challenge` xuất hiện đúng một lần rồi chỉ chuyển ba giá trị này qua header nội bộ. Kiểm thử có Verify Token qua proxy để tránh ghi query vào access log của Frappe khi gọi thẳng cổng 8000.

Ngày 01/12/2026, lượt xác minh thực tế đến tunnel nhưng bản proxy cũ trả HTTP 400 trước khi gọi Frappe. Sau khi cập nhật, lượt xác minh qua cùng URL có sáu trường query và ba khóa bổ sung. Frappe và proxy cùng trả HTTP 200. Proxy ghi nhận 10 byte plaintext khớp chính xác challenge sau 36,4 ms, và Meta hiển thị xác minh thành công.

## Meta for Developers

1. Mở ứng dụng **CellphoneS Customer 360**, vào **Use Cases**, phần cấu hình tương tác khách hàng qua Messenger, rồi mở **Webhooks**.
2. Nhập Callback URL HTTPS và cùng Verify Token đã lưu ở Desk. Chọn **Verify and Save**. GET hợp lệ trả HTTP 200 và nguyên nội dung challenge dưới dạng `text/plain`. [Xác minh Webhooks từ Meta](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/)
3. Chọn đối tượng **Page** và đăng ký trường **messages**. Trong phần Page subscriptions, đăng ký app cho Page **Nàng Thơ** và bật **messages** cho Page đó. Quy trình này gồm cả cấu hình trường webhook ở cấp app và gắn app với Page. [Messenger Webhooks](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/webhooks-for-messenger/) · [Đăng ký app với Page](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/webhooks-for-pages/)
4. Xác nhận token Page do người có tác vụ nhắn tin của Page cấp và có quyền `pages_messaging`. Cấp `pages_manage_metadata` cho thao tác quản lý đăng ký Page khi luồng cấp quyền Meta yêu cầu. `pages_show_list` có thể được yêu cầu khi liệt kê Page trong luồng cấp token. [Quyền Page Webhooks](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/webhooks-for-pages/) · [Send API của Meta](https://www.postman.com/meta/messenger-platform-api/collection/iyp204x/messenger-platform-api)
5. Giữ app ở chế độ phát triển. Mời người thử nghiệm đã đồng ý vào vai trò Tester của app và yêu cầu họ chấp nhận lời mời, hoặc dùng tài khoản đã có vai trò Admin/Developer/Tester. Người thử nghiệm chủ động nhắn từ tài khoản đó vào Page. [Standard Access và vai trò thử nghiệm](https://developers.facebook.com/docs/messenger-platform/getting-started/quick-start/)

## Quyền và luồng nghiệp vụ

| Vai trò | Quyền Social Inbox |
| --- | --- |
| Administrator, System Manager, Sales Manager | Xem hàng đợi và hội thoại đã giao, gán hoặc bỏ gán nhân viên có quyền |
| C360 Customer Service | Xem hàng đợi chưa giao và hội thoại của mình, nhận hoặc bỏ giao hội thoại của mình |
| Các vai trò khác | API từ chối truy cập |

Các quyền đọc/ghi Customer 360, tạo CRM Lead và tạo Customer Support Ticket được kiểm tra độc lập. Ticket yêu cầu hồ sơ đã liên kết mà nhân viên có quyền đọc. Các loại ticket cần đơn mua hàng, gồm Warranty, Return và Exchange, tiếp tục dùng luồng After-sales. Sau khi xác minh và gộp hai hồ sơ Customer 360, hội thoại chuyển sang hồ sơ chính cùng các dữ liệu liên quan. Nút **Look up Messenger name** lấy tên khi Meta cấp quyền cho PSID. Khi không có tên, giao diện hiển thị PSID. Liên kết hồ sơ yêu cầu nhân viên xác nhận danh tính.

Reply chỉ gửi text trong 24 giờ tính từ tin nhắn khách gửi gần nhất. `Sent to Messenger` nghĩa là Send API của Meta chấp nhận tin nhắn. `Delivery unconfirmed` nghĩa là kết quả từ Meta không chắc chắn, ví dụ timeout. Kiểm tra hội thoại Messenger trước khi thử gửi một yêu cầu mới. [Send API của Meta](https://www.postman.com/meta/messenger-platform-api/collection/iyp204x/messenger-platform-api)

### Khi gửi hoặc tra tên bị từ chối

- **Check Connection** đọc `GET /{page_id}/messenger_profile?fields=get_started` bằng Page Access Token và App Secret proof. API có thể trả danh sách rỗng nếu app chưa thiết lập nút Get Started. Truy vấn `GET /me?fields=id,name` đọc metadata Page và có thể bị Meta trả HTTP 400, mã 100, khi token chỉ có quyền nhắn tin. Nếu cần kiểm tra token thuộc Page nào và có quyền gì, dùng **Access Token Debugger** của Meta. [Graph API Page](https://developers.facebook.com/docs/graph-api/reference/page/) · [Access Token Debugger](https://developers.facebook.com/tools/debug/accesstoken/)
- Nếu Meta trả HTTP 401, mã 190 với thông báo không giải mã được access token, kiểm tra lại giá trị đã nhập. Nếu token thực sự không hợp lệ, tạo Page Access Token mới trong mục **Generate access tokens** của use case Messenger, chọn đúng Page rồi nhập trực tiếp ở Desk. Chạy **Check Connection** trước khi thử lại. [Mã lỗi Graph API](https://developers.facebook.com/docs/graph-api/guides/error-handling) · [Tạo Page Access Token](https://developers.facebook.com/docs/messenger-platform/getting-started/quick-start/)
- Khi thử trong Development Mode, dùng đúng tài khoản Facebook đã chấp nhận vai trò Administrator, Developer hoặc Tester của app. Token Page cần quyền `pages_messaging` và do người có tác vụ nhắn tin cho Page cấp. Để kiểm tra, tester chủ động gửi một tin nhắn mới rồi xác nhận đã nhận câu trả lời từ CRM. [Thiết lập Messenger](https://developers.facebook.com/docs/messenger-platform/getting-started/quick-start/) · [Messenger Send API](https://developers.facebook.com/docs/messenger-platform/send-messages/)
- **Look up Messenger name** dùng token Page để đọc `first_name,last_name` theo PSID của người đã nhắn vào Page. Nếu Meta từ chối, CRM giữ PSID và hiển thị nguyên nhân có thể xử lý. Chỉ xem xét **Business Asset User Profile Access** khi phản hồi của Meta xác định cần tính năng đó cho thao tác đọc tên. [Business Asset User Profile Access](https://developers.facebook.com/docs/features-reference/business-asset-user-profile-access/)
- Khi Meta xác nhận từ chối gửi, CRM giữ lại bản nháp để nhân viên sửa lỗi rồi gửi lại. Quản trị viên thấy HTTP status, mã lỗi và subcode nếu Meta cung cấp. Nút **Check Connection** cũng hiển thị mã trace hợp lệ. Log `social_messenger` chỉ ghi thao tác, loại lỗi và các mã đã lọc.

## Kiểm thử

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| GET đúng hoặc sai Verify Token | 200 và challenge nguyên văn, hoặc 403 |
| POST đúng chữ ký, sai chữ ký, Page khác, sự kiện echo | Chỉ tin đến của Page được phép tạo bản ghi |
| Meta gửi lại cùng message ID | Một tin nhắn, bộ đếm chưa đọc tăng một lần |
| Tin đến mới sau lần đọc | Tin đến mới vẫn chưa đọc, hội thoại Resolved mở lại |
| Phân quyền | CSKH thấy hàng đợi và hội thoại của mình. Coworker không đọc được hội thoại đã giao người khác. Marketing và Guest bị từ chối |
| Lead, ticket và hồ sơ | Link yêu cầu xác nhận, Lead lấy nguồn Facebook Messenger, ticket dùng đúng C360 Customer, tab Messenger mở đúng hội thoại |
| Send API giả lập | Thành công, từ chối, timeout và gửi lại cùng request ID có trạng thái tương ứng. Reply quá 24 giờ bị chặn |
| Proxy | Login, CRM, API quản trị và phương thức khác bị chặn. Query phụ của GET được bỏ trước khi chuyển tiếp. POST có query bị chặn |
| Tin nhắn thật | Tester đã đồng ý gửi một tin đánh dấu `[C360-MESSENGER-TEST]`. Nhân viên xác nhận tin vào CRM đúng một lần, gửi một reply từ CRM trong 24 giờ và tester xác nhận đã nhận |

Chạy bộ kiểm thử Messenger trên site riêng có `allow_tests` bật.

```bash
bench --site messenger-ci.localhost run-tests --module cellphones_c360.social.test_messenger --skip-test-records
```

### Kết quả kiểm thử với dữ liệu mô phỏng ngày 01/12/2026

- Đạt 5 ca Messenger trên Frappe, 3 ca proxy, 6 ca WooCommerce và 356 ca frontend native trên bản build kết hợp Loyalty.
- Đạt 15 ca hồi quy Frappe về CSKH và phân quyền, Ticket, CRM Lead, gộp hồ sơ và timeline. Site riêng dùng metadata quyền từ môi trường hiện có và các fixture hệ thống cần cho CRM.
- Qua HTTP trên site riêng, 6 callback giống nhau gửi đồng thời đều trả 200 trong vòng một giây và tạo một tin nhắn chưa đọc. Đăng nhập qua HTTP, xác nhận liên kết và đọc lịch sử Customer 360 đều hoạt động.
- Trên Edge với dữ liệu mô phỏng, đã mở Social Inbox từ CRM, mở tin nhắn đến và mở tab Messenger của hồ sơ Customer 360 liên kết.
- Qua URL HTTPS, proxy chặn trang CRM, đăng nhập và API quản trị bằng HTTP 404. Xác minh với Verify Token sai trả HTTP 403.

### Kiểm thử thực tế với Page Nàng Thơ

Ngày 01/12/2026, người vận hành xác nhận tin Facebook Messenger đến Social Inbox, tin trả lời từ CRM đến tài khoản Messenger thử nghiệm và tên Facebook hiển thị đúng. Đối chiếu trên CRM có bản ghi `Received` và `Sent` kèm mã tin nhắn Meta, hội thoại đã có tên hiển thị và tài khoản Page đang ở trạng thái `Connected`.

### Rà soát nghiệp vụ với dữ liệu mô phỏng

- Trên Edge với site thử, đã chạy Link Customer có xác nhận, Create Lead, Create Support Ticket, phân công nhân viên, đổi trạng thái và mở hội thoại từ lịch sử Messenger của Customer 360. Đối chiếu dữ liệu xác nhận Lead có nguồn Messenger và Ticket gắn với đúng hồ sơ khách hàng.
- Social Inbox dùng Dialog hiện tại của Frappe UI. Khi tab đang mở, Inbox tự cập nhật mỗi 20 giây. Tin đến mở lại hội thoại đã xử lý và giữ trạng thái chưa đọc khi khung chat bị ẩn trên màn hình nhỏ.
- Sáu callback giống nhau chạy đồng thời tạo một tin và tăng chưa đọc một lần. Kiểm thử xác nhận PSID và mã tin nhắn theo từng Page, tìm khách hàng theo email đã chuẩn hóa, tạo lại Lead trả về Lead của hội thoại hiện có.
- Kiểm thử xác nhận giới hạn quyền theo vai trò, phân công và quyền đọc hồ sơ Customer 360. Yêu cầu Guest vào Inbox, yêu cầu ghi thiếu CSRF và truy cập trực tiếp bản ghi Social Message từ vai trò CSKH đều bị từ chối.
- Đạt 12 ca Frappe Messenger, 356 ca giao diện CRM và 10 ca proxy/WooCommerce. Sau đợt rà soát, DNS công khai trả `NXDOMAIN` cho hostname Quick Tunnel đã dùng khi xác minh Meta. Kiểm thử nghiệp vụ trong đợt này chạy trên site riêng.

## Tệp và giới hạn

- `backend/cellphones_c360/cellphones_c360/api/social_inbox.py` cung cấp API nội bộ. `api/messenger_webhook.py` tiếp nhận GET/POST từ Meta.
- `backend/cellphones_c360/cellphones_c360/social/` chứa logic Graph API, lưu hội thoại/tin nhắn và kiểm thử.
- Thư mục DocType của app có `social_account`, `social_conversation`, `social_message`. `api/merge.py` giữ liên kết khi gộp hồ sơ đã xác minh.
- Patch CRM native thêm Social Inbox, cập nhật sidebar, router và tab Messenger trong Customer 360. Proxy nằm ở `deployment/cellphones-c360/messenger_webhook_proxy.py`.
- Phạm vi hiện tại gồm Facebook Messenger, văn bản và nhãn loại tệp đính kèm đến. Việc mở/tải tệp, gửi tệp, receipt giao/đọc của Meta và đồng bộ reply gửi từ Meta Business Suite nằm ngoài phạm vi.
- Hội thoại bắt đầu từ sự kiện webhook mới. Mỗi Page có một PSID riêng cho cùng một người. Nhân viên xác minh trước khi ghép hồ sơ giữa các nguồn.
