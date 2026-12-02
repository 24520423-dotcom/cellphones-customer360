"""Shared cost, ABC and CLV logic for A4.5 (Customer Cost, ABC and Customer Lifetime Value).

All CLV and ABC formulas live here so the DocTypes, the API and the tests use one method.
Simulated course data: cost figures are not official CellphoneS data.
"""

from collections import defaultdict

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
    return [row for row in _purchases([customer], end) if getdate(row.order_date) > start]


def lifetime_revenue(customer, end):
    return sum(flt(row.total_amount) for row in _purchases([customer], end))


def _purchases(customers, end):
    from cellphones_c360.api.orders import is_confirmed_purchase

    rows = frappe.get_all(
        "Customer Order",
        filters={"customer": ("in", customers), "order_status": "Completed", "payment_status": "Paid",
                 "order_date": ["<=", end]},
        fields=["name", "customer", "order_date", "total_amount", "order_status", "payment_status", "paid_at"],
        order_by="order_date asc, name asc",
        limit_page_length=0,
    )
    return [row for row in rows if is_confirmed_purchase(row)]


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
    return calculate_customers_clv([customer], as_of)[customer]


def calculate_customers_clv(customers, as_of=None, *, costs=None, activities=None):
    """Calculate with the same inputs and formula as a profile. Pass only permitted customer IDs."""
    if not customers:
        return {}
    settings = get_settings()
    months = settings["observation_months"]
    start, end = observation_window(as_of, months)
    purchases = defaultdict(list)
    postings = defaultdict(list)
    for row in _purchases(customers, end):
        purchases[row.customer].append(row)
    for row in cost_rows(end=end, permitted_customers=customers) if costs is None else costs:
        if getdate(row.posting_date) <= end:
            postings[row.customer].append(row)
    rates = activity_names() if activities is None else activities
    return {customer: _value(customer, purchases[customer], postings[customer], rates, settings, start, end)
            for customer in customers}


def _value(customer, purchases, postings, activities, settings, start, end):
    months = settings["observation_months"]
    annual_factor = 12 / months
    orders = [row for row in purchases if getdate(row.order_date) > start]
    acquisition = sum(
        flt(row.total_cost) for row in postings
        if row.cost_category == ACQUISITION_CATEGORY
    )
    service = [row for row in postings if row.cost_category != ACQUISITION_CATEGORY and getdate(row.posting_date) > start]
    abc = sum(flt(row.total_cost) for row in service if (activities.get(row.activity) or {}).get("cost_type") == ALLOCATED)
    direct_service = sum(flt(row.total_cost) for row in service) - abc
    annual_service_cost = (abc + direct_service) * annual_factor

    result = {
        "customer": customer,
        "period_start": str(add_days(start, 1)),
        "period_end": str(end),
        "observation_months": months,
        "total_orders": len(orders),
        "total_revenue": sum(flt(row.total_amount) for row in orders),
        "lifetime_revenue": sum(flt(row.total_amount) for row in purchases),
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
