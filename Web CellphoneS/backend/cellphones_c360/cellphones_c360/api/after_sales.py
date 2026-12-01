import frappe
from cellphones_c360.api.complaints import has_complaint_role
from frappe.model import get_permitted_fields


@frappe.whitelist(methods=["GET"])
def get_capabilities(ticket=None):
    doctype = "Customer Support Ticket"
    if ticket:
        doc = frappe.get_doc(doctype, ticket)
        doc.check_permission("read")
        writable_fields = set(get_permitted_fields(doctype, permission_type="write"))
        return {
            "canEdit": bool(
                doc.has_permission("write")
                and {"ticket_status", "resolution"}.issubset(writable_fields)
            ),
        }

    can_create = bool(frappe.has_permission(doctype, "create"))
    return {"canCreate": can_create, "complaintOnly": not can_create and has_complaint_role()}
