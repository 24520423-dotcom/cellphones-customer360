from html import escape

import frappe
from frappe import _
from frappe.model import get_permitted_fields
from frappe.utils import cint

from cellphones_c360.api.access import get_scoped_document
from cellphones_c360.api.complaints import has_complaint_role

from cellphones_c360.cellphones_customer_360.doctype.customer_support_ticket.customer_support_ticket import TRANSITIONS

DOCTYPE = "Customer Support Ticket"

@frappe.whitelist(methods=["GET"])
def get_capabilities(ticket=None):
    if ticket:
        doc = get_scoped_document(DOCTYPE, ticket)
        writable_fields = set(get_permitted_fields(DOCTYPE, permission_type="write"))
        return {
            "allowedStatuses": [doc.ticket_status, *sorted(TRANSITIONS.get(doc.ticket_status, ()))],
            "canAssign": bool(doc.has_permission("write") and "assigned_to" in writable_fields),
            "canEdit": bool(
                doc.has_permission("write")
                and {"ticket_status", "resolution"}.issubset(writable_fields)
            ),
        }

    readable = frappe.has_permission(DOCTYPE, "read")
    can_create = bool(frappe.has_permission(DOCTYPE, "create"))
    meta = frappe.get_meta(DOCTYPE)
    return {
        "canRead": bool(readable),
        "canCreate": can_create,
        "complaintOnly": not can_create and has_complaint_role(),
        "filters": {
            field: meta.get_field(field).options.splitlines()
            for field in ("ticket_status", "ticket_type", "priority")
        } if readable else {},
    }


@frappe.whitelist(methods=["GET"])
def list_tickets(search="", status="", ticket_type="", priority="", customer="", page=1):
    frappe.has_permission(DOCTYPE, "read", throw=True)
    readable = set(get_permitted_fields(DOCTYPE, permission_type="read"))
    meta = frappe.get_meta(DOCTYPE)
    filters = []
    for field, value in (("ticket_status", status), ("ticket_type", ticket_type), ("priority", priority)):
        if value and field in readable:
            if value not in meta.get_field(field).options.splitlines():
                frappe.throw(_("Invalid ticket filter."))
            filters.append([field, "=", value])
    if customer and "customer" in readable:
        get_scoped_document("C360 Customer", customer)
        filters.append(["customer", "=", customer])
    keyword = f"%{search.strip()[:140]}%" if search and search.strip() else None
    search_by = [[field, "like", keyword] for field in ("name", "subject") if field in readable] if keyword else []
    fields = [
        field for field in ("name", "subject", "customer", "ticket_type", "priority",
                            "ticket_status", "assigned_to", "created_date")
        if field in readable
    ]
    page = max(1, cint(page))
    rows = frappe.get_list(
        DOCTYPE, fields=fields, filters=filters, or_filters=search_by,
        order_by="created_date desc, name desc", start=(page - 1) * 20, page_length=21,
    )
    return {"items": rows[:20], "has_more": len(rows) > 20, "page": page}


@frappe.whitelist(methods=["POST"])
def record_demo_proposal(customer, proposal: str):
    record = get_scoped_document("C360 Customer", customer, for_update=True)
    if "C360 Marketing" not in frappe.get_roles():
        record.check_permission("write")
    record.apply_fieldlevel_read_permissions()
    if record.get("merged_into") or not cint(record.get("marketing_consent")):
        frappe.throw(_("Marketing proposals require recorded customer consent."), frappe.PermissionError)
    if not 1 <= len(proposal.strip()) <= 300:
        frappe.throw(_("Enter a proposal of at most 300 characters."))
    comment = record.add_comment("Comment", _("Demo proposal · {0}").format(escape(proposal.strip())))
    return {"comment": comment.name}
