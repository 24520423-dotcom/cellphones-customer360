from datetime import date

import frappe
from frappe import _
from frappe.model import get_permitted_fields
from frappe.utils import cint

DOCTYPE = "Customer Order"
CUSTOMER = "C360 Customer"


def is_confirmed_purchase(order):
    return (
        order.get("order_status") == "Completed"
        and order.get("payment_status") == "Paid"
        and bool(order.get("paid_at"))
    )


@frappe.whitelist(methods=["GET"])
def get_access():
    from cellphones_c360.api.order_reconciliation import can_read_fields

    readable = frappe.has_permission(DOCTYPE, "read")
    writable = frappe.has_permission(DOCTYPE, "create")
    metadata = frappe.get_meta(DOCTYPE)
    fields = {
        name: metadata.get_field(name).options.splitlines()
        for name in ("order_status", "sales_channel")
    } if readable else {}
    if readable and can_read_fields(get_permitted_fields(DOCTYPE, permission_type="read")):
        fields["reconciliation"] = ["attention"]
    return {"canRead": bool(readable), "canCreate": bool(writable), "filters": fields}


@frappe.whitelist(methods=["GET"])
def list_orders(search="", status="", channel="", from_date="", to_date="", page=1, reconciliation=""):
    frappe.has_permission(DOCTYPE, "read", throw=True)
    readable = set(get_permitted_fields(DOCTYPE, permission_type="read"))
    meta = frappe.get_meta(DOCTYPE)
    filters = []
    search_fields = []
    if search and search.strip():
        keyword = f"%{search.strip()[:140]}%"
        search_fields.append(["name", "like", keyword])
        if "customer" in readable and frappe.has_permission(CUSTOMER, "read"):
            customer_fields = get_permitted_fields(CUSTOMER, permission_type="read")
            conditions = {"name": ("like", keyword)}
            if "customer_name" in customer_fields:
                conditions["customer_name"] = ("like", keyword)
            names = frappe.get_list(CUSTOMER, or_filters=conditions, pluck="name", page_length=500)
            if names:
                search_fields.append(["customer", "in", names])
    for field, value in (("order_status", status), ("sales_channel", channel)):
        if value and field in readable:
            if value not in meta.get_field(field).options.splitlines():
                frappe.throw(_("Invalid order filter."))
            filters.append([field, "=", value])
    if "order_date" in readable:
        try:
            start = date.fromisoformat(from_date) if from_date else None
            end = date.fromisoformat(to_date) if to_date else None
        except ValueError:
            frappe.throw(_("Use a valid order date."))
        if start and end and start > end:
            frappe.throw(_("The start date must precede the end date."))
        if start:
            filters.append(["order_date", ">=", start])
        if end:
            filters.append(["order_date", "<=", end])

    page = max(1, cint(page))
    fields = [
        name for name in ("name", "customer", "order_date", "sales_channel", "order_status",
                          "payment_status", "fulfillment_status", "total_amount")
        if name in readable
    ]
    if reconciliation:
        from cellphones_c360.api.order_reconciliation import can_read_fields

        if reconciliation != "attention":
            frappe.throw(_("Invalid reconciliation filter."))
        if not can_read_fields(readable):
            frappe.throw(_("You do not have access to WooCommerce reconciliation."), frappe.PermissionError)
        rows = reconciliation_worklist(fields, filters, search_fields, page)
        return {"items": rows[:20], "has_more": len(rows) > 20, "page": page}
    rows = frappe.get_list(
        DOCTYPE, fields=fields, filters=filters, or_filters=search_fields,
        order_by="order_date desc, name desc", start=(page - 1) * 20, page_length=21,
    )
    return {"items": rows[:20], "has_more": len(rows) > 20, "page": page}


def reconciliation_worklist(fields, filters, search_fields, page):
    from cellphones_c360.api.order_reconciliation import (
        ATTENTION, NEEDS_REVIEW, RECONCILIATION_FIELDS, assess, latest_audits, snapshot, view_state,
    )

    filters = [*filters, ["woocommerce_reference", "is", "set"]]
    selected = list(dict.fromkeys([*fields, *RECONCILIATION_FIELDS]))
    remaining = (page - 1) * 20
    matches = []
    start = 0
    while len(matches) < 21:
        rows = frappe.get_list(
            DOCTYPE, fields=selected, filters=filters, or_filters=search_fields,
            order_by="order_date desc, name desc", start=start, page_length=100,
        )
        candidates = [(row, snapshot(row)) for row in rows]
        assessed = [(row, state, assess(state)) for row, state in candidates]
        audits = latest_audits([row.name for row, _, (status, action, _) in assessed
                               if status == NEEDS_REVIEW and action == "review"])
        for row, state, (status, _, _) in assessed:
            if row.name in audits:
                status, _, _ = view_state(state, audits[row.name])
            if status in ATTENTION:
                if remaining:
                    remaining -= 1
                    continue
                matches.append({**{field: row.get(field) for field in fields}, "reconciliation_status": status})
                if len(matches) == 21:
                    break
        if len(rows) < 100:
            break
        start += len(rows)
    return matches
