"""Simulated A4.5 demo data: cost activities, CLV settings, customers, orders and customer costs.

Every figure is synthetic and created for the course project. Run (idempotent):
    bench --site crm.localhost execute cellphones_c360.cost_demo.seed
Customers use the @a45.example.test domain and orders use the A45- product-code prefix, so they
never collide with the shared demo data.
"""

import frappe
from frappe.utils import add_days, add_months, get_first_day, get_last_day, getdate, nowdate

from cellphones_c360.cost_clv import ACTIVITY, COST, SETTINGS

TAG = "A45-DEMO"
SETTINGS_VALUES = {
    "gross_margin_percent": 10, "retention_years": 3, "observation_months": 12,
    "high_value_threshold": 5000000, "medium_value_threshold": 2000000,
    "notes": "Simulated assumptions for the A4.5 course project.",
}

# key: (name, category, type, unit, pool, driver, period) - allocated pools match the assignment brief.
ACTIVITIES = {
    "consult": ("Tư vấn bán hàng", "COST-02 Consulting", "Allocated (ABC)", "Lượt tư vấn", 3000000, 100),
    "ticket": ("Hỗ trợ khách hàng", "COST-03 Support", "Allocated (ABC)", "Support Ticket", 2500000, 50),
    "call": ("Gọi điện chăm sóc", "COST-04 After-sales Care", "Allocated (ABC)", "Cuộc gọi", 1500000, 100),
    "email": ("Email Marketing", "COST-05 Email Marketing", "Allocated (ABC)", "Email", 500000, 1000),
}
# The support rate changes in the current month to demonstrate that history keeps its old rate.
CURRENT_TICKET_POOL = 2750000
DIRECT = {
    "acquisition": ("Chi phí thu hút khách hàng (quảng cáo)", "COST-01 Acquisition", "Khách hàng"),
    "voucher": ("Voucher và ưu đãi thành viên", "COST-06 Loyalty", "Voucher"),
}

# key: (customer_name, phone, channel, [(days_ago, amount, status, product)], cac, [(activity, qty, period or amount)])
# period "p1" = the calendar month two months ago, "p2" = current month.
CUSTOMERS = {
    "mai": ("Nguyễn Thị Mai", "0900000101", "Store",
            [(200, 8000000, "Completed", "iPhone 15 128GB"), (60, 8000000, "Completed", "AirPods Pro + ốp lưng")],
            300000, [("consult", 3, "p1"), ("ticket", 2, "p1"), ("call", 4, "p1"), ("email", 10, "p1"),
                     ("voucher", 145000, None)]),
    "hung": ("Trần Văn Hùng", "0900000102", "Website",
             [(150, 25000000, "Completed", "MacBook Air M3"), (40, 25000000, "Completed", "iPhone 15 Pro")],
             500000, [("consult", 8, "p1"), ("ticket", 3, "p1"), ("call", 10, "p1"), ("email", 20, "p1"),
                      ("voucher", 50000, None)]),
    "ha": ("Lê Thu Hà", "0900000103", "App", [(90, 30000000, "Completed", "Laptop Dell XPS 13")], 400000,
           [("consult", 6, "p1"), ("call", 8, "p1"), ("ticket", 1, "p2")]),
    "bao": ("Phạm Quốc Bảo", "0900000104", "Facebook",
            [(300, 6000000, "Completed", "Samsung A55"), (120, 6000000, "Completed", "Tai nghe Galaxy Buds"),
             (30, 6000000, "Completed", "Sạc nhanh + cáp")],
            300000, [("consult", 10, "p1"), ("ticket", 4, "p1"), ("call", 6, "p1"), ("email", 20, "p1")]),
    "nam": ("Lý Hoài Nam", "0900000105", "Zalo",
            [(100, 5000000, "Completed", "Xiaomi Redmi Note 13"), (20, 5000000, "Completed", "Smartwatch")],
            200000, [("consult", 5, "p1"), ("call", 4, "p1"), ("email", 8, "p1")]),
    "chau": ("Võ Minh Châu", "0900000106", "Hotline", [(70, 4000000, "Completed", "OPPO A58")], 200000,
             [("consult", 3, "p1"), ("call", 2, "p1"), ("email", 5, "p1")]),
    "tung": ("Đặng Thanh Tùng", "0900000107", "Store",
             [(250, 2000000, "Completed", "Ốp lưng + kính cường lực"), (35, 2000000, "Completed", "Pin dự phòng")],
             250000, [("consult", 2, "p1"), ("call", 3, "p1"), ("email", 6, "p1")]),
    "han": ("Bùi Gia Hân", "0900000108", "App", [(50, 3000000, "Completed", "Tai nghe Bluetooth")], 300000,
            [("consult", 6, "p1"), ("ticket", 4, "p1"), ("ticket", 2, "p2"), ("call", 5, "p1"),
             ("email", 10, "p1"), ("voucher", 100000, None)]),
    "anh": ("Hoàng Đức Anh", "0900000109", "Facebook", [(45, 1500000, "Completed", "Cáp sạc + củ sạc")], 250000,
            [("consult", 4, "p1"), ("ticket", 2, "p1"), ("call", 3, "p1")]),
    "linh": ("Ngô Khánh Linh", "0900000110", "Website", [], 300000, [("consult", 2, "p1")]),
    "vinh": ("Đỗ Thế Vinh", "0900000111", "Zalo", [(60, 12000000, "Cancelled", "iPad Air")], 150000,
             [("consult", 3, "p1")]),
    "phuc": ("Nguyễn Minh Phúc", "0900000112", "Store",
             [(80, 22000000, "Completed", "iPhone 16")], 300000, [("consult", 2, "p1")]),
    "vy": ("Trần Tường Vy", "0900000113", "Website",
           [(45, 12000000, "Completed", "Samsung Galaxy S24")], 250000,
           [("consult", 2, "p1"), ("call", 1, "p1")]),
    "khoa": ("Lê Anh Khoa", "0900000114", "App",
             [(30, 5000000, "Completed", "Màn hình máy tính")], 200000,
             [("consult", 2, "p1"), ("ticket", 1, "p1")]),
    "yen": ("Phạm Hải Yến", "0900000115", "Facebook",
            [(20, 1000000, "Completed", "Tai nghe có dây")], 250000,
            [("ticket", 3, "p1"), ("call", 2, "p1")]),
    "son": ("Vũ Hoàng Sơn", "0900000116", "Zalo", [], 150000, [("consult", 1, "p1")]),
    "thao": ("Đặng Ngọc Thảo", "0900000117", "Hotline",
             [(60, 18000000, "Cancelled", "Laptop HP")], 200000, [("consult", 1, "p1")]),
    "duy": ("Bùi Quốc Duy", "0900000118", "Store",
            [(100, 12000000, "Completed", "iPad"), (25, 9000000, "Completed", "Apple Watch")],
            350000, [("consult", 2, "p1"), ("email", 8, "p1")]),
    "an": ("Hoàng Bình An", "0900000119", "App",
           [(40, 9000000, "Completed", "OPPO Reno")], 200000,
           [("consult", 2, "p1"), ("call", 2, "p1"), ("voucher", 50000, None)]),
}
# Existing shared-demo customer: only cost rows are added, the customer and its orders are untouched.
EXISTING = {"CUST-00001": (None, [("consult", 4, "p1"), ("ticket", 1, "p1"), ("call", 2, "p1"),
                                  ("email", 4, "p1")], 400000)}


def _periods(today):
    first = get_first_day(today)
    return {
        "p1": (add_months(first, -2), get_last_day(add_months(first, -2))),
        "p2": (first, get_last_day(today)),
        "direct": (add_months(first, -13), get_last_day(today)),
    }


def _ensure_settings():
    doc = frappe.get_doc(SETTINGS)
    doc.update(SETTINGS_VALUES)
    doc.save()


def _activity(name, values):
    existing = frappe.db.get_value(ACTIVITY, {"activity_name": name, "effective_from": values["effective_from"]})
    if existing:
        return existing
    return frappe.get_doc({"doctype": ACTIVITY, "activity_name": name, "is_active": 1,
                           "description": "Simulated data for the A4.5 course project.", **values}).insert().name


def seed_activities(today):
    periods = _periods(today)
    names = {}
    for key, (name, category, kind, unit, pool, driver) in ACTIVITIES.items():
        for label in ("p1", "p2"):
            start, end = periods[label]
            current_pool = CURRENT_TICKET_POOL if (key == "ticket" and label == "p2") else pool
            names[(key, label)] = _activity(name, {
                "cost_category": category, "cost_type": kind, "driver_unit": unit, "cost_pool": current_pool,
                "total_driver_quantity": driver, "effective_from": start, "effective_to": end})
    start, end = periods["direct"]
    for key, (name, category, unit) in DIRECT.items():
        names[(key, None)] = _activity(name, {
            "cost_category": category, "cost_type": "Direct", "driver_unit": unit, "cost_pool": 0,
            "total_driver_quantity": 0, "effective_from": start, "effective_to": end})
    return names


def _customer(key, name, phone, channel):
    email = f"{key}@a45.example.test"
    found = frappe.db.get_value("C360 Customer", {"email": email})
    if found:
        return found
    return frappe.get_doc({
        "doctype": "C360 Customer", "customer_name": name, "phone_number": phone, "email": email,
        "customer_type": "Individual", "customer_status": "Active", "source_channel": channel,
    }).insert().name


def _order(customer, key, index, days_ago, amount, status, product, today):
    code = f"A45-{key}-{index}"
    if frappe.db.exists("Customer Order Item", {"product_code": code, "parenttype": "Customer Order"}):
        return
    order = frappe.get_doc({
        "doctype": "Customer Order", "customer": customer, "order_date": add_days(today, -days_ago),
        "sales_channel": "Store", "items": [{"product_code": code, "product_name": product, "quantity": 1,
                                             "unit_price": amount}],
    }).insert()
    if status == "Cancelled":
        order.order_status = "Cancelled"
        order.save()
        return
    order.update({"order_status": "Confirmed", "payment_method": "Direct", "fulfillment_method": "Pickup",
                  "payment_status": "Unpaid"})
    order.save()
    order.order_status = "Processing"
    order.save()
    order.payment_status = "Paid"
    order.save()
    order.update({"order_status": "Completed", "fulfillment_status": "Picked Up"})
    order.save()


def _cost(customer, activity, quantity, posting_date, amount=None, tag=""):
    note = f"{TAG}:{tag}"
    existing = frappe.db.get_value(COST, {"customer": customer, "activity": activity, "notes": note})
    if existing:
        # Replay never rewrites a historical posting date or amount.
        return
    values = {"doctype": COST, "customer": customer, "activity": activity, "quantity": quantity,
              "posting_date": posting_date, "notes": note, "is_simulated": 1}
    if amount is not None:
        values["unit_cost"] = amount
    frappe.get_doc(values).insert()


def _costs(customer, key, plan, cac, activities, periods, today):
    n = 0
    n += 1
    _cost(customer, activities[("acquisition", None)], 1, add_days(periods["p1"][0], -20), cac, f"{key}-{n}")
    for activity, quantity, period in plan:
        n += 1
        if activity == "voucher":
            _cost(customer, activities[("voucher", None)], 1, add_days(periods["p1"][0], 10), quantity, f"{key}-{n}")
        else:
            start, end = periods[period]
            _cost(customer, activities[(activity, period)], quantity, min(add_days(start, 5), today), None, f"{key}-{n}")


def seed(commit=True):
    frappe.set_user("Administrator")
    today = getdate(nowdate())
    periods = _periods(today)
    _ensure_settings()
    activities = seed_activities(today)
    shared = [name for name in EXISTING if frappe.db.get_value(
        "C360 Customer", name, "customer_name") == "Khách Demo Trực Tuyến A"]
    customers = []
    for key, (name, phone, channel, orders, cac, plan) in CUSTOMERS.items():
        customer = _customer(key, name, phone, channel)
        customers.append(customer)
        for index, (days_ago, amount, status, product) in enumerate(orders, 1):
            _order(customer, key, index, days_ago, amount, status, product, today)
        _costs(customer, key, plan, cac, activities, periods, today)
    for customer in shared:
        _unused, plan, cac = EXISTING[customer]
        _costs(customer, customer.lower(), plan, cac, activities, periods, today)
        customers.append(customer)
    if not shared:
        # A clean site has no shared group demo. Create the twentieth synthetic
        # profile instead of accidentally charging the newly assigned CUST-00001.
        customer = _customer("omnichannel", "Khách Demo Đa Kênh A4.5", "0900000120", "Website")
        for index, amount in enumerate((8000000, 15000000), 1):
            _order(customer, "omnichannel", index, 30 * index, amount, "Completed", "Demo đa kênh", today)
        _unused, plan, cac = EXISTING["CUST-00001"]
        _costs(customer, "omnichannel", plan, cac, activities, periods, today)
        customers.append(customer)
    if commit:
        frappe.db.commit()
    return {"customers": len(customers), "costs": frappe.db.count(COST),
            "activities": frappe.db.count(ACTIVITY)}
