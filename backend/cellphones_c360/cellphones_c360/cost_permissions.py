import frappe

from cellphones_c360.cost_clv import COST, is_management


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
