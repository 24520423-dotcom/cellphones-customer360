# API Dashboard và Customer Analytics

Các phương thức dùng GET và yêu cầu phiên Frappe. Đường dẫn chung là `/api/method/cellphones_c360.api.<module>.<method>`. Thời gian dùng `period` với `all`, `7d`, `30d` hoặc `90d`. Truyền cùng `from_date` và `to_date` dạng `YYYY-MM-DD` khi chọn kỳ tùy chỉnh.

| Phương thức | Phản hồi `message` |
| --- | --- |
| `operations.get_overview` | `metrics` ánh xạ mã công việc sang số hoặc `null` khi không đủ dữ liệu. Mã thiếu biểu thị không có quyền. `asOf` là thời điểm truy vấn tồn đọng. |
| `operations.get_worklist` | Nhận `key` và tùy chọn `page`. Trả `doctype`, `items`, `hasMore`. Mỗi trang tối đa 25 bản ghi. Cùng cách lọc với KPI. |
| `reporting.get_tabs` | Khả dụng của `customers`, `sales`, `value`, `loyalty`, `after-sales`. |
| `reporting.get_report` | Nhận `tab` và tham số thời gian. Trả `data` và `asOf` là ngày cuối kỳ. Chart dạng mảng `{label, count}`. Xếp hạng CLV trả `id`, `name`, `clv`, `serviceCost`, `segment`. |

Mã Dashboard gồm `new_leads`, `open_deals`, `new_orders`, `unread`, `open_tickets`, `pending_tasks`, `receipts`, `pipeline`, `unassigned_leads`, `deals_follow_up`, `awaiting_reply`, `identity_review`, `unconfirmed_orders` và `care_due`. Tham số không hợp lệ trả lỗi validation. Gọi trực tiếp một tab hoặc danh sách bị giới hạn trả lỗi quyền. `analytics.get_analytics_overview` và các API hồ sơ hiện tại vẫn dùng được.

Tab `value` yêu cầu vai trò quản lý chi phí hiện có và giới hạn khách theo quyền Frappe. CLV xử lý theo lô khách và dùng chung phép tính với từng hồ sơ. [KPI Definition](../design/reporting-kpi-definition.md)
