import frappe

from cellphones_c360.cost_clv import COST, is_management


DEPARTMENT_CATEGORIES = {
    "C360 Customer Service": {"COST-03 Support", "COST-04 After-sales Care"},
    "C360 Operations": {"COST-02 Consulting", "COST-04 After-sales Care"},
    "C360 Marketing": {"COST-01 Acquisition", "COST-05 Email Marketing", "COST-06 Loyalty"},
}


def allowed_cost_categories(user=None):
    """None means management; department users get the union of their assigned roles."""
    user = user or frappe.session.user
    if is_management(user):
        return None
    roles = set(frappe.get_roles(user))
    return set().union(*(categories for role, categories in DEPARTMENT_CATEGORIES.items() if role in roles))


def require_activity_category(category):
    allowed = allowed_cost_categories()
    if allowed is not None and category not in allowed:
        frappe.throw("This cost activity is outside your department's recording permissions.",
                     frappe.PermissionError)


def cost_query(user=None):
    """Management sees every cost. Department staff only see the costs they recorded."""
    user = user or frappe.session.user
    if is_management(user):
        return None
    return f"`tab{COST}`.owner = {frappe.db.escape(user)}"


def cost_document_permission(doc, user=None, permission_type=None):
    user = user or frappe.session.user
    if is_management(user) or doc.is_new():
        return None
    return None if doc.owner == user else False
