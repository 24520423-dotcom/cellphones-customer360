import frappe
from frappe import _
from frappe.model import get_permitted_fields

from cellphones_c360.api.access import get_scoped_document
from cellphones_c360.permissions import CUSTOMER, SERVICE

from .policy import CUSTOMER_FIELDS

LOYALTY_ROLES = {"Sales User", "Sales Manager", "System Manager", SERVICE}


def capabilities():
    user = frappe.session.user
    roles = set(frappe.get_roles()) if user and user != "Guest" else set()
    manage = user == "Administrator" or "System Manager" in roles
    can_read = (
        (manage or bool(roles & LOYALTY_ROLES)) and frappe.has_permission(CUSTOMER, "read")
        and set(CUSTOMER_FIELDS).issubset(readable_customer_fields())
    )
    operate = bool(can_read and (manage or SERVICE in roles))
    return {"canRead": bool(can_read), "canRedeem": operate, "canRetry": operate, "canManage": bool(can_read and manage)}


def require(capability="canRead"):
    if not capabilities()[capability]:
        frappe.throw(_("You do not have permission for this Loyalty action."), frappe.PermissionError)


def scoped_customer(name, *, lock=False, capability="canRead"):
    require(capability)
    return get_scoped_document(CUSTOMER, name, for_update=lock)


def readable_customer_fields():
    return set(get_permitted_fields(CUSTOMER, permission_type="read"))
