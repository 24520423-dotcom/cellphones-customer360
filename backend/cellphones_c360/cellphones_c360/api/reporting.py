"""Customer Analytics reports, scoped by the underlying Frappe permissions."""

from collections import Counter
from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import getdate

from cellphones_c360 import cost_clv
from cellphones_c360.api import analytics
from cellphones_c360.loyalty import access, queries


def _profiles(end, fields):
    if not analytics._readable("C360 Customer", fields):
        return None
    return list(analytics._rows("C360 Customer", fields, [
        ("merged_into", "is", "not set"), ("creation", "<", end),
    ]))


def _customers(start, end):
    return {"customers": analytics._customers(start, end, None), "identity": analytics._identity(start, end)}


def _sales(start, end):
    orders, _ = analytics._orders(start, end)
    leads, lead_names = analytics._leads(start, end)
    profiles = _profiles(end, ["name", "source_channel"])
    sources = Counter(row.source_channel or "Unspecified" for row in profiles or [])
    return {"orders": orders, "leads": leads, "deals": analytics._deals(start, end, lead_names),
            "sources": analytics._counts(sources) if profiles is not None else None,
            "channelMix": analytics._interaction_channels(profiles, end) if profiles is not None else None}


def _value(start, end):
    cost_clv.require_management()
    if not analytics._readable(cost_clv.COST, ["customer", "activity", "posting_date", "total_cost"]):
        frappe.throw(_("You do not have permission to view customer costs."), frappe.PermissionError)
    profiles = _profiles(end, ["name", "customer_name"])
    if profiles is None:
        frappe.throw(_("You do not have permission to view customer profiles."), frappe.PermissionError)

    last_date = (end - timedelta(days=1)).date()
    first_date = start.date() if start else None
    activities = cost_clv.activity_names()
    totals, breakdown, segments = Counter(), Counter(), Counter()
    valued = []
    for offset in range(0, len(profiles), 500):
        batch = profiles[offset:offset + 500]
        names = [row.name for row in batch]
        costs = cost_clv.cost_rows(end=last_date, permitted_customers=names)
        values = cost_clv.calculate_customers_clv(names, last_date, costs=costs, activities=activities)
        for row in costs:
            if first_date and getdate(row.posting_date) < first_date:
                continue
            activity = activities.get(row.activity) or {}
            totals[activity.get("cost_type", "Unspecified")] += row.total_cost or 0
            category = "acquisition" if row.cost_category == cost_clv.ACQUISITION_CATEGORY else "service"
            totals[category] += row.total_cost or 0
            breakdown[activity.get("activity_name") or row.activity] += row.total_cost or 0
        for row in batch:
            value = values[row.name]
            segments[value["customer_segment"]] += 1
            if value["clv"] is not None:
                valued.append({"id": row.name, "name": row.customer_name, "clv": value["clv"],
                               "serviceCost": value["annual_service_cost"], "segment": value["customer_segment"]})

    valued.sort(key=lambda row: (row["clv"], row["id"]))
    bands = (cost_clv.HIGH, cost_clv.MEDIUM, cost_clv.LOW, cost_clv.NEGATIVE, cost_clv.INSUFFICIENT)
    return {
        "directCost": totals[cost_clv.DIRECT], "abcCost": totals[cost_clv.ALLOCATED],
        "acquisitionCost": totals["acquisition"], "serviceCost": totals["service"],
        "averageClv": sum(row["clv"] for row in valued) / len(valued) if valued else None,
        "valuedCustomers": len(valued), "observationMonths": cost_clv.get_settings()["observation_months"],
        "segments": [{"label": label, "count": segments[label]} for label in bands],
        "activities": analytics._counts(breakdown),
        "highest": [row for row in reversed(valued) if row["segment"] == cost_clv.HIGH][:10],
        "negative": [row for row in valued if row["clv"] < 0][:10],
    }


def _loyalty(start, end):
    access.require()
    return queries.analytics(start, end)


TAB_LOADERS = {"customers": _customers, "sales": _sales, "value": _value, "loyalty": _loyalty,
               "after-sales": analytics._tickets}


@frappe.whitelist(methods=["GET"])
def get_tabs():
    return {"customers": bool(analytics.get_access()["canRead"]),
            "sales": any(frappe.has_permission(doc, "read") for doc in ("Customer Order", "CRM Lead", "CRM Deal")),
            "value": cost_clv.is_management() and frappe.has_permission(cost_clv.COST, "read"),
            "loyalty": access.capabilities()["canRead"],
            "after-sales": frappe.has_permission("Customer Support Ticket", "read")}


@frappe.whitelist(methods=["GET"])
def get_report(tab, period="30d", from_date=None, to_date=None):
    if tab not in TAB_LOADERS:
        frappe.throw(_("Unknown analytics tab."), frappe.ValidationError)
    if not get_tabs()[tab]:
        frappe.throw(_("This analytics tab is unavailable for your role."), frappe.PermissionError)
    start, end = analytics.window(period, from_date, to_date)
    return {"data": TAB_LOADERS[tab](start, end), "asOf": (end - timedelta(days=1)).date().isoformat()}
