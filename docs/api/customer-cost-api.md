# API Contract – Customer Cost, ABC và CLV (A4.5)

> Module: `cellphones_c360/api/customer_cost.py`. Tất cả số liệu chi phí là **dữ liệu giả lập phục vụ đồ án**.
> Base URL phát triển: `http://crm.localhost:8000` (hoặc `:8001` với site Snapshot/New riêng).
> Xác thực: Frappe Session cùng origin (cookie). Không lưu API Key hay Secret trong Git. Các lệnh POST cần CSRF token
> (`cellphones_c360.api.customer360.get_session_csrf_token`).

## Quyền truy cập

| Vai trò | Quyền |
|---|---|
| System Manager, Administrator | Cấu hình và xem chi phí, ABC, CLV theo quyền Frappe |
| Sales Manager | Tạo/sửa chi phí và hoạt động, xem ABC/CLV trong phạm vi khách được cấp User Permission; chỉ đọc CLV Settings |
| C360 Customer Service / Operations / Marketing | Tạo chi phí và chỉ xem **chi phí do chính mình ghi**; đọc danh mục hoạt động; không gọi được `calculate_clv`, `get_abc_summary`, `get_customer_value_summary`, `get_customer_value_report` |
| Người khác | Không truy cập |

Sales Manager vẫn bị giới hạn bởi User Permission; API ABC không truyền customer cũng chỉ tổng hợp các khách được phép đọc. CSKH ghi COST-03/04; Vận hành ghi COST-02/04; Marketing ghi COST-01/05/06, trên khách có consent. Quyền đọc danh mục không đồng nghĩa quyền ghi mọi hoạt động.

Lỗi trả về theo cơ chế `sanitize_api_error` của nhóm (403 PermissionError, 404 DoesNotExistError, 417 ValidationError).

## Endpoint

| Endpoint | HTTP | Chức năng |
|---|---|---|
| `api.customer_cost.get_access` | GET | `{can_view_value, can_record_cost}` cho giao diện |
| `api.customer_cost.get_cost_activities` | GET | Danh mục hoạt động: `active_only=1`, `on_date=YYYY-MM-DD` |
| `api.customer_cost.create_customer_cost` | POST | Ghi nhận chi phí: `customer, activity, quantity, posting_date, unit_cost (chỉ chi phí Direct), notes, reference_doctype, reference_name` |
| `api.customer_cost.get_customer_costs` | GET | Lịch sử chi phí: `customer, from_date, to_date, page, page_size` |
| `api.customer_cost.get_abc_summary` | GET | Tổng hợp theo hoạt động, nhóm chi phí, khách hàng; đối chiếu với Cost Pool |
| `api.customer_cost.calculate_clv` | GET | CLV một khách: `customer, as_of` |
| `api.customer_cost.get_customer_value_summary` | GET | Dữ liệu cho tab Customer Value & Cost |
| `api.customer_cost.get_customer_value_report` | GET | Mỗi khách một dòng, cho người phụ trách Reporting: `as_of, segment` |

Tiền tệ là số VND (không phải chuỗi). Ngày dạng `YYYY-MM-DD`.

## Ví dụ: `calculate_clv`

```
GET /api/method/cellphones_c360.api.customer_cost.calculate_clv?customer=CUST-00009
```

```json
{
  "message": {
    "customer": "CUST-00009",
    "period_start": "2025-12-03", "period_end": "2026-12-02", "observation_months": 12,
    "total_orders": 2, "total_revenue": 16000000.0, "lifetime_revenue": 16000000.0,
    "average_order_value": 8000000.0, "purchase_frequency": 2.0,
    "gross_margin": 0.1, "retention_years": 3.0,
    "acquisition_cost": 300000.0, "total_abc_cost": 255000.0, "direct_service_cost": 145000.0,
    "annual_service_cost": 400000.0,
    "clv": 3300000.0, "customer_segment": "Medium Value", "status": "OK",
    "assumptions": ["CLV = (AOV x F x M - Cs) x T - CAC; ..."]
  }
}
```

Khách chưa có đơn hợp lệ trả `clv: null`, `customer_segment: "Insufficient Data"`, `status: "Insufficient Data"` và `reason`
(không gán CLV bằng 0).

## Ví dụ: `create_customer_cost`

```
POST /api/method/cellphones_c360.api.customer_cost.create_customer_cost
{"customer": "CUST-00009", "activity": "CACT-00002", "quantity": 3}
```

Đơn giá lấy từ hoạt động tại thời điểm ghi và lưu vào bản ghi (`unit_cost`), `total_cost = quantity × unit_cost`.
Chi phí `Direct` (CAC, voucher) nhập `quantity = 1` và `unit_cost` là số tiền thực tế.

## Quy tắc kiểm tra dữ liệu

- Cost Pool không âm; `total_driver_quantity > 0` khi hoạt động là `Allocated (ABC)`.
- Ngày ghi phải nằm trong kỳ hiệu lực của hoạt động; hoạt động phải đang `is_active`.
- Số lượng > 0. Chi phí `Direct` phải có số tiền > 0 và số lượng = 1.
- Một chứng từ nguồn (`reference_doctype` + `reference_name`) chỉ được tính một lần cho mỗi hoạt động.
- Hoạt động đã có chi phí khách hàng không được đổi Cost Pool, driver, kỳ hay loại; tạo kỳ mới để đổi định mức.
- Category, tên và đơn vị driver của hoạt động đã dùng cũng bị khóa; lưu lại dòng cũ không đổi category lịch sử.
- Tổng số lượng phân bổ không vượt driver tổng của kỳ; ghi cùng activity được khóa giao dịch trước kiểm tra để tránh ghi đồng thời vượt pool/trùng nguồn.
- Chứng từ phải đọc được và thuộc đúng khách nếu có quan hệ customer. CAC chỉ tính đến `as_of`, kể cả CAC trước cửa sổ quan sát; bỏ CAC tương lai.
- Ba DocType chi phí dùng `currency = VND`; history phân trang ngay trong SQL, vẫn trả tổng đầy đủ của tập được phép đọc.
