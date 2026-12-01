import frappe
from cellphones_c360.api import complaints
from frappe import _

SERVICE = "C360 Customer Service"
OPERATIONS = "C360 Operations"
MARKETING = "C360 Marketing"
MERGE_APPROVER = "C360 Merge Approver"
DEPARTMENTS = (SERVICE, OPERATIONS, MARKETING)
CUSTOMER = "C360 Customer"
ORDER = "Customer Order"
TICKET = "Customer Support Ticket"
ORDER_STATUS_FIELDS = {"order_status", "fulfillment_status"}
MANAGEMENT_ROLES = {"System Manager", "Sales Manager"}


def install_roles():
    for role in (*DEPARTMENTS, MERGE_APPROVER):
        if not frappe.db.exists("Role", role):
            frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert()
    for role in DEPARTMENTS:
        if not frappe.db.exists("Role Profile", role):
            frappe.get_doc({
                "doctype": "Role Profile", "role_profile": role,
                "roles": [{"role": role}],
            }).insert()


def sync_native_docperms():
    # Frappe uses Custom DocPerm in place of DocPerm for the whole DocType.
    # Add missing native defaults without replacing existing custom grants.
    for doctype in (CUSTOMER, ORDER, TICKET, "C360 Source Record", "CRM Lead"):
        if not frappe.db.exists("Custom DocPerm", {"parent": doctype}):
            continue
        meta = frappe.get_meta("Custom DocPerm")
        columns = set(meta.get_valid_columns()) - {
            "name", "owner", "creation", "modified", "modified_by", "docstatus", "idx",
        }
        for row in frappe.get_all("DocPerm", filters={"parent": doctype}, fields=["*"]):
            key = {field: row.get(field) for field in ("parent", "role", "permlevel", "if_owner")}
            if not frappe.db.exists("Custom DocPerm", key):
                values = {field: row[field] for field in columns.intersection(row)}
                frappe.get_doc({"doctype": "Custom DocPerm", **values}).insert(ignore_permissions=True)
        frappe.clear_cache(doctype=doctype)


def department(user=None):
    user = user or frappe.session.user
    roles = set(frappe.get_roles(user))
    if user == "Administrator" or roles.intersection(MANAGEMENT_ROLES):
        return None
    return next((role for role in DEPARTMENTS if role in roles), None)


def is_operations_order_editor(user=None):
    user = user or frappe.session.user
    roles = set(frappe.get_roles(user))
    return user != "Administrator" and OPERATIONS in roles and not roles.intersection(MANAGEMENT_ROLES)


def _grant(customer, user_sql, doctype):
    return f"""EXISTS (
        SELECT 1 FROM `tabUser Permission` AS grant_row
        WHERE grant_row.user = {user_sql} AND grant_row.allow = 'C360 Customer'
          AND grant_row.for_value = {customer}
          AND COALESCE(grant_row.applicable_for, '') IN ('', '{doctype}')
    )"""


def _assigned_customer(customer, user_sql, doctype, role):
    grant = _grant(customer, user_sql, doctype)
    if role == SERVICE:
        return f"""({grant} OR EXISTS (
            SELECT 1 FROM `tabCustomer Support Ticket` AS work
            WHERE work.customer = {customer}
              AND (work.assigned_to = {user_sql}
                   OR (COALESCE(work.assigned_to, '') = '' AND work.owner = {user_sql}))
        ))"""
    return f"""({grant} OR EXISTS (
        SELECT 1 FROM `tabCustomer Order` AS work
        WHERE work.customer = {customer} AND work.fulfillment_owner = {user_sql}
    ))"""


def _scope(doctype, user):
    role = department(user)
    if not role:
        return None
    user_sql = frappe.db.escape(user)
    table = f"`tab{doctype}`"
    if doctype == CUSTOMER:
        if role == MARKETING:
            return f"{table}.marketing_consent = 1 AND COALESCE({table}.merged_into, '') = ''"
        return _assigned_customer(f"{table}.name", user_sql, doctype, role)
    if role == MARKETING:
        return "1 = 0"
    if doctype == ORDER and is_operations_order_editor(user):
        return f"{table}.fulfillment_owner = {user_sql}"
    if doctype == TICKET and role == SERVICE:
        return (
            f"({table}.assigned_to = {user_sql} OR "
            f"(COALESCE({table}.assigned_to, '') = '' AND {table}.owner = {user_sql}))"
        )
    return _assigned_customer(f"{table}.customer", user_sql, doctype, role)


def customer_query(user=None):
    return _scope(CUSTOMER, user or frappe.session.user)


def order_query(user=None):
    return _scope(ORDER, user or frappe.session.user)


def ticket_query(user=None):
    scope = _scope(TICKET, user or frappe.session.user)
    complaint_scope = complaints.ticket_query(user)
    return " AND ".join(f"({condition})" for condition in (scope, complaint_scope) if condition) or None


def document_permission(doc, user=None, permission_type=None):
    user = user or frappe.session.user
    if doc.doctype == TICKET and complaints.ticket_permission(doc, user) is False:
        return False
    scope = _scope(doc.doctype, user)
    if scope is None:
        return None
    if doc.is_new():
        return None
    allowed = frappe.db.sql(
        f"SELECT 1 FROM `tab{doc.doctype}` WHERE name = %s AND ({scope})",
        doc.name,
    )
    return None if allowed else False


def validate_operations_order(doc):
    if not is_operations_order_editor():
        return
    previous = doc.get_doc_before_save()
    protected_fields = set(doc.meta.get_valid_columns()).intersection(
        {"owner", "docstatus", *(field.fieldname for field in doc.meta.fields)}
    ) - ORDER_STATUS_FIELDS
    if not previous or any(
        doc.has_value_changed(field) for field in protected_fields
    ) or _order_items(doc) != _order_items(previous):
        frappe.throw(_("Operations can change only Order Status and Fulfillment Status."), frappe.PermissionError)


def _order_items(doc):
    items = []
    for item in doc.get("items"):
        values = item.get_valid_dict()
        values.pop("modified", None)
        values.pop("modified_by", None)
        # Desk serializes creation as text, while the stored row uses a datetime.
        values["creation"] = str(values.get("creation") or "")
        items.append(values)
    return items
