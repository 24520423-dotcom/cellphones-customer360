"""Shared cost, ABC and CLV logic for A4.5 (Customer Cost, ABC and Customer Lifetime Value).

All CLV and ABC formulas live here so the DocTypes, the API and the tests use one method.
Simulated course data: cost figures are not official CellphoneS data.
"""

import frappe
from frappe import _
from frappe.utils import add_days, add_months, flt, getdate, nowdate

ACTIVITY = "C360 Cost Activity"
COST = "C360 Customer Cost"
SETTINGS = "C360 CLV Settings"

ALLOCATED = "Allocated (ABC)"
DIRECT = "Direct"
ACQUISITION_CATEGORY = "COST-01 Acquisition"

HIGH = "High Value"
MEDIUM = "Medium Value"
LOW = "Low Value"
NEGATIVE = "Negative Value"
INSUFFICIENT = "Insufficient Data"

MANAGEMENT_ROLES = {"System Manager", "Sales Manager"}


def is_management(user=None):
    user = user or frappe.session.user
    return user == "Administrator" or bool(MANAGEMENT_ROLES.intersection(frappe.get_roles(user)))


def require_management():
    if not is_management():
        frappe.throw(_("You do not have permission to view customer cost and value."), frappe.PermissionError)


def activity_rate(cost_pool, total_driver_quantity):
    """Activity Rate = Cost Pool / Total Cost Driver. Refuses a zero or negative driver."""
    cost_pool = flt(cost_pool)
    total_driver_quantity = flt(total_driver_quantity)
    if cost_pool < 0:
        frappe.throw(_("Cost Pool cannot be negative."))
    if total_driver_quantity <= 0:
        frappe.throw(_("Total Driver Quantity must be greater than 0 to calculate the Activity Rate."))
    return cost_pool / total_driver_quantity


def compute_clv(aov, frequency, margin, service_cost, retention_years, cac):
    """CLV = (AOV x F x M - Cs) x T - CAC (simple estimate, no discounting, no churn)."""
    return (flt(aov) * flt(frequency) * flt(margin) - flt(service_cost)) * flt(retention_years) - flt(cac)


def classify(clv, high_threshold, medium_threshold):
    if clv is None:
        return INSUFFICIENT
    if clv < 0:
        return NEGATIVE
    if clv >= high_threshold:
        return HIGH
    if clv >= medium_threshold:
        return MEDIUM
    return LOW


def get_settings():
    # Defaults only apply when the Single DocType was never saved on this site.
    doc = frappe.get_doc(SETTINGS)

    def value(field, default):
        stored = doc.get(field)
        return default if stored in (None, "") else stored

    return {
        "gross_margin": flt(value("gross_margin_percent", 10)) / 100,
        "retention_years": flt(value("retention_years", 3)),
        "observation_months": int(value("observation_months", 12)),
        "high_threshold": flt(value("high_value_threshold", 5000000)),
        "medium_threshold": flt(value("medium_value_threshold", 2000000)),
    }


def observation_window(as_of=None, months=12):
    end = getdate(as_of or nowdate())
    return add_months(end, -months), end


def valid_orders(customer, start, end):
    """Completed, paid orders in (start, end]. Cancelled, draft and refunded orders are excluded."""
    from cellphones_c360.api.orders import is_confirmed_purchase

    rows = frappe.get_all(
        "Customer Order",
        filters={"customer": customer, "order_status": "Completed", "payment_status": "Paid",
                 "order_date": ["between", [add_days(start, 1), end]]},
        fields=["name", "order_date", "total_amount", "order_status", "payment_status", "paid_at"],
        order_by="order_date asc, name asc",
        limit_page_length=0,
    )
    return [row for row in rows if is_confirmed_purchase(row)]


def lifetime_revenue(customer, end):
    from cellphones_c360.api.orders import is_confirmed_purchase

    rows = frappe.get_all(
        "Customer Order",
        filters={"customer": customer, "order_status": "Completed", "payment_status": "Paid",
                 "order_date": ["<=", end]},
        fields=["total_amount", "order_status", "payment_status", "paid_at"],
        limit_page_length=0,
    )
    return sum(flt(row.total_amount) for row in rows if is_confirmed_purchase(row))


def cost_rows(customer=None, start=None, end=None, permitted_customers=None):
    filters = {}
    if customer:
        filters["customer"] = customer
    if start and end:
        filters["posting_date"] = ["between", [start, end]]
    elif end:
        filters["posting_date"] = ["<=", end]
    if permitted_customers is not None:
        if not permitted_customers:
            return []
        filters["customer"] = ["in", permitted_customers]
    return frappe.get_all(
        COST, filters=filters,
        fields=["name", "customer", "activity", "cost_category", "posting_date", "quantity",
                "unit_cost", "total_cost", "reference_doctype", "reference_name", "notes", "is_simulated"],
        order_by="posting_date desc, name desc", limit_page_length=0,
    )


def activity_names():
    return {row.name: row for row in frappe.get_all(
        ACTIVITY, fields=["name", "activity_name", "cost_category", "cost_type", "driver_unit"], limit_page_length=0)}


def calculate_customer_clv(customer, as_of=None):
    """Return the CLV breakdown for one customer. The caller must already have checked access."""
    settings = get_settings()
    months = settings["observation_months"]
    start, end = observation_window(as_of, months)
    annual_factor = 12 / months

    orders = valid_orders(customer, start, end)
    window_costs = cost_rows(customer, add_days(start, 1), end)
    acquisition = sum(
        flt(row.total_cost) for row in cost_rows(customer, end=end)
        if row.cost_category == ACQUISITION_CATEGORY
    )
    service = [row for row in window_costs if row.cost_category != ACQUISITION_CATEGORY]
    abc = sum(flt(row.total_cost) for row in service if _is_allocated(row))
    direct_service = sum(flt(row.total_cost) for row in service if not _is_allocated(row))
    annual_service_cost = (abc + direct_service) * annual_factor

    result = {
        "customer": customer,
        "period_start": str(add_days(start, 1)),
        "period_end": str(end),
        "observation_months": months,
        "total_orders": len(orders),
        "total_revenue": sum(flt(row.total_amount) for row in orders),
        "lifetime_revenue": lifetime_revenue(customer, end),
        "average_order_value": None,
        "purchase_frequency": None,
        "gross_margin": settings["gross_margin"],
        "retention_years": settings["retention_years"],
        "acquisition_cost": acquisition,
        "total_abc_cost": abc,
        "direct_service_cost": direct_service,
        "annual_service_cost": annual_service_cost,
        "clv": None,
        "customer_segment": INSUFFICIENT,
        "status": INSUFFICIENT,
        "assumptions": [
            "CLV = (AOV x F x M - Cs) x T - CAC; no discounting and no churn probability.",
            "Only Completed and Paid orders in the observation window are counted.",
            "F is the number of valid orders in the window scaled to one year; Cs is the service cost in the window scaled to one year.",
            "CAC (COST-01) is counted once and is not included in the service cost.",
            "Cost figures and parameters are simulated for the course project.",
        ],
    }
    if not orders:
        result["reason"] = "No completed and paid order in the observation window."
        return result

    aov = result["total_revenue"] / len(orders)
    frequency = len(orders) * annual_factor
    clv = compute_clv(aov, frequency, settings["gross_margin"], annual_service_cost,
                      settings["retention_years"], acquisition)
    result.update({
        "average_order_value": aov,
        "purchase_frequency": frequency,
        "clv": clv,
        "customer_segment": classify(clv, settings["high_threshold"], settings["medium_threshold"]),
        "status": "OK",
    })
    return result


def _is_allocated(row):
    return bool(frappe.db.get_value(ACTIVITY, row.activity, "cost_type") == ALLOCATED)
