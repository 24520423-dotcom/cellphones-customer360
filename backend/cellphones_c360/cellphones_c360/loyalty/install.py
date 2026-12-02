import frappe
from frappe.permissions import rights

from cellphones_c360.permissions import CUSTOMER, ORDER

from .access import LOYALTY_ROLES

_INTEGRATION_ROLES = {"C360 WooCommerce Integration", "C360 Website Form Integration"}
_INTEGRATION_DOCTYPES = (CUSTOMER, ORDER, "C360 Source Record", "CRM Lead")


def after_sync():
    from cellphones_c360.patches.install_loyalty import execute

    execute()
    ensure_permissions()


def ensure_permissions():
    # A DocType inherits its standard permissions only when it has no Custom
    # DocPerms. The integration fixtures contain additive grants but Frappe
    # treats them as a full replacement. Preserve every explicit custom grant.
    fields = ("role", "permlevel", "if_owner", *rights)
    for doctype in _INTEGRATION_DOCTYPES:
        custom = frappe.get_all("Custom DocPerm", filters={"parent": doctype}, fields=fields)
        if not custom:
            continue
        desired = frappe.get_all("DocPerm", filters={"parent": doctype}, fields=fields)
        integration_only = all(row.role in _INTEGRATION_ROLES for row in custom)
        granted = {(row.role, row.permlevel, row.if_owner) for row in custom}
        readers = {row.role for row in custom if row.read and row.permlevel == 0}
        for row in desired:
            if not integration_only and not (doctype == CUSTOMER and row.permlevel == 2 and row.role in readers & LOYALTY_ROLES):
                continue
            key = (row.role, row.permlevel, row.if_owner)
            if key not in granted:
                frappe.get_doc({
                    "doctype": "Custom DocPerm", "parent": doctype, "parenttype": "DocType",
                    "parentfield": "permissions", **row,
                }).insert(ignore_permissions=True)
                granted.add(key)
        frappe.clear_cache(doctype=doctype)
