"""Customer cost, ABC and CLV API (A4.5). Simulated course data, not official CellphoneS figures."""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import add_days, add_months, flt, getdate, nowdate

from cellphones_c360.api.access import get_scoped_document
from cellphones_c360.cost_permissions import allowed_cost_categories
from cellphones_c360.cost_clv import (
    ACTIVITY, ALLOCATED, COST, activity_names, calculate_customer_clv, cost_rows, get_settings,
    is_management, require_management,
)

MAX_PAGE = 100


def _date(value, default):
    try:
        return getdate(value) if value else default
    except Exception:
        frappe.throw(_("Invalid date: {0}").format(value))


def _customer(customer):
    """Customer the user may read. Hides merged-away profiles from cost reporting."""
    doc = get_scoped_document("C360 Customer", customer)
    if doc.get("merged_into"):
        frappe.throw(_("This profile was merged. Use the current customer profile."))
    return doc


def _range(from_date, to_date):
    end = _date(to_date, getdate(nowdate()))
    start = _date(from_date, add_months(end, -12))
    if start > end:
        frappe.throw(_("From Date cannot be later than To Date."))
    return start, end


@frappe.whitelist(methods=["GET"])
def get_access():
    return {
        "can_view_value": is_management(),
        "can_record_cost": bool(frappe.has_permission(COST, "create")),
    }


@frappe.whitelist(methods=["GET"])
def get_cost_activities(active_only=1, on_date=None):
    if not frappe.has_permission(ACTIVITY, "read"):
        frappe.throw(_("You do not have access to cost activities."), frappe.PermissionError)
    filters = {}
    categories = allowed_cost_categories()
    if categories is not None:
        if not categories:
            return []
        filters["cost_category"] = ["in", sorted(categories)]
    if int(active_only):
        filters["is_active"] = 1
    if on_date:
        filters["effective_from"] = ["<=", _date(on_date, None)]
        filters["effective_to"] = [">=", _date(on_date, None)]
    return frappe.get_list(
        ACTIVITY, filters=filters, order_by="effective_from desc, activity_name asc", limit_page_length=0,
        fields=["name", "activity_name", "cost_category", "cost_type", "driver_unit", "cost_pool",
                "total_driver_quantity", "unit_cost", "effective_from", "effective_to", "is_active"],
    )


@frappe.whitelist(methods=["POST"])
def create_customer_cost(customer, activity, quantity=1, posting_date=None, unit_cost=None, notes=None,
                         reference_doctype=None, reference_name=None):
    if not frappe.has_permission(COST, "create"):
        frappe.throw(_("You do not have permission to record customer costs."), frappe.PermissionError)
    _customer(customer)
    try:
        quantity = float(quantity)
    except (TypeError, ValueError):
        frappe.throw(_("Quantity must be a number."))
    values = {
        "doctype": COST, "customer": customer, "activity": activity, "quantity": quantity,
        "posting_date": _date(posting_date, getdate(nowdate())), "notes": notes,
        "reference_doctype": reference_doctype or None, "reference_name": reference_name or None,
    }
    if unit_cost not in (None, ""):
        values["unit_cost"] = flt(unit_cost)
    doc = frappe.get_doc(values).insert()
    return doc.as_dict(no_nulls=True) | {"activity_name": frappe.db.get_value(ACTIVITY, doc.activity, "activity_name")}


@frappe.whitelist(methods=["GET"])
def get_customer_costs(customer=None, from_date=None, to_date=None, page=1, page_size=20):
    if not frappe.has_permission(COST, "read"):
        frappe.throw(_("You do not have permission to view customer costs."), frappe.PermissionError)
    if customer:
        _customer(customer)
    page = max(int(page), 1)
    page_size = min(max(int(page_size), 1), MAX_PAGE)
    start, end = _range(from_date, to_date)
    filters = {"posting_date": ["between", [start, end]]}
    if customer:
        filters["customer"] = customer
    offset = (page - 1) * page_size
    rows = frappe.get_list(
        COST, filters=filters, order_by="posting_date desc, name desc",
        fields=["name", "customer", "activity", "cost_category", "posting_date", "quantity", "unit_cost",
                "total_cost", "reference_doctype", "reference_name", "notes", "is_simulated"],
        limit_start=offset, limit_page_length=page_size,
    )
    totals = frappe.get_list(
        COST, filters=filters, fields=["count(name) as row_count", "sum(total_cost) as amount"],
        limit_page_length=0,
    )[0]
    names = activity_names()
    items = [dict(row, activity_name=(names.get(row.activity) or {}).get("activity_name")) for row in rows]
    return {"items": items, "page": page, "page_size": page_size, "total": int(totals.row_count),
            "total_cost": flt(totals.amount)}


def _abc_rows(rows):
    names = activity_names()
    by_activity = defaultdict(lambda: {"quantity": 0.0, "total_cost": 0.0, "entries": 0})
    by_category = defaultdict(float)
    for row in rows:
        bucket = by_activity[row.activity]
        bucket["quantity"] += flt(row.quantity)
        bucket["total_cost"] += flt(row.total_cost)
        bucket["entries"] += 1
        by_category[row.cost_category] += flt(row.total_cost)
    activities = []
    for name, bucket in by_activity.items():
        info = names.get(name) or {}
        activities.append({"activity": name, "activity_name": info.get("activity_name"),
                           "cost_category": info.get("cost_category"), "cost_type": info.get("cost_type"), **bucket})
    activities.sort(key=lambda row: -row["total_cost"])
    return activities, dict(by_category)


def _group_by_name(activities):
    """Same activity in several rate periods shows once (the rate may differ between periods)."""
    grouped = {}
    for row in activities:
        key = row["activity_name"]
        if key in grouped:
            grouped[key]["quantity"] += row["quantity"]
            grouped[key]["total_cost"] += row["total_cost"]
            grouped[key]["entries"] += row["entries"]
        else:
            grouped[key] = dict(row)
    return sorted(grouped.values(), key=lambda row: -row["total_cost"])


@frappe.whitelist(methods=["GET"])
def get_abc_summary(from_date=None, to_date=None, customer=None):
    """Cost totals by activity, category and customer, plus a reconciliation with each Cost Pool."""
    require_management()
    if customer:
        _customer(customer)
    start, end = _range(from_date, to_date)
    # A management role does not bypass customer-level User Permissions.
    permitted = [customer] if customer else frappe.get_list(
        "C360 Customer", filters={"merged_into": ["is", "not set"]}, pluck="name",
        limit_page_length=0,
    )
    rows = cost_rows(customer, start, end, permitted_customers=permitted)
    activities, by_category = _abc_rows(rows)
    per_customer = defaultdict(float)
    for row in rows:
        per_customer[row.customer] += flt(row.total_cost)
    pools = []
    for row in frappe.get_all(
        ACTIVITY, filters={"cost_type": ALLOCATED, "effective_from": ["<=", end], "effective_to": [">=", start]},
        fields=["name", "activity_name", "cost_pool", "total_driver_quantity", "unit_cost"],
        limit_page_length=0,
    ):
        used = next((a for a in activities if a["activity"] == row.name), None)
        pools.append({
            "activity": row.name, "activity_name": row.activity_name, "cost_pool": flt(row.cost_pool),
            "total_driver_quantity": flt(row.total_driver_quantity), "unit_cost": flt(row.unit_cost),
            "allocated_quantity": used["quantity"] if used else 0.0,
            "allocated_cost": used["total_cost"] if used else 0.0,
            "unallocated_cost": flt(row.cost_pool) - (used["total_cost"] if used else 0.0),
        })
    return {
        "from_date": str(start), "to_date": str(end), "total_cost": sum(flt(row.total_cost) for row in rows),
        "allocation_scope": "selected customer" if customer else "permitted customers",
        "by_activity": activities, "by_category": by_category, "pools": pools,
        "by_customer": [{"customer": key, "total_cost": value} for key, value in
                        sorted(per_customer.items(), key=lambda pair: -pair[1])],
    }


@frappe.whitelist(methods=["GET"])
def calculate_clv(customer, as_of=None):
    require_management()
    _customer(customer)
    return calculate_customer_clv(customer, _date(as_of, None))


@frappe.whitelist(methods=["GET"])
def get_customer_value_summary(customer, from_date=None, to_date=None, recent=10):
    """Everything the Customer Value & Cost tab needs in one call."""
    require_management()
    _customer(customer)
    clv = calculate_customer_clv(customer, _date(to_date, None))
    start, end = _range(from_date or clv["period_start"], to_date or clv["period_end"])
    rows = cost_rows(customer, start, end)
    activities, by_category = _abc_rows(rows)
    activities = _group_by_name(activities)
    names = activity_names()
    recent_rows = [dict(row, activity_name=(names.get(row.activity) or {}).get("activity_name"))
                   for row in rows[:min(max(int(recent), 1), MAX_PAGE)]]
    return {"clv": clv, "period": {"from_date": str(start), "to_date": str(end)},
            "total_abc_cost": clv["total_abc_cost"], "total_cost_in_period": sum(flt(r.total_cost) for r in rows),
            "by_activity": activities, "by_category": by_category, "recent_costs": recent_rows,
            "settings": get_settings()}


@frappe.whitelist(methods=["GET"])
def get_customer_value_report(as_of=None, segment=None):
    """One row per active customer with revenue, cost and CLV, for the Reporting owner."""
    require_management()
    end = _date(as_of, None)
    rows = []
    for customer in frappe.get_list(
        "C360 Customer", filters={"merged_into": ["is", "not set"]}, fields=["name", "customer_name"],
        order_by="name asc", limit_page_length=0,
    ):
        item = calculate_customer_clv(customer.name, end)
        rows.append({
            "customer": customer.name, "customer_name": customer.customer_name,
            "total_orders": item["total_orders"], "total_revenue": item["total_revenue"],
            "average_order_value": item["average_order_value"], "purchase_frequency": item["purchase_frequency"],
            "acquisition_cost": item["acquisition_cost"], "annual_service_cost": item["annual_service_cost"],
            "total_abc_cost": item["total_abc_cost"], "clv": item["clv"],
            "customer_segment": item["customer_segment"],
        })
    if segment:
        rows = [row for row in rows if row["customer_segment"] == segment]
    counts = defaultdict(int)
    for row in rows:
        counts[row["customer_segment"]] += 1
    return {"as_of": str(end or getdate(nowdate())), "items": rows, "segment_counts": dict(counts),
            "total": len(rows)}
