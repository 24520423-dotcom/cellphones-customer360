import frappe
from frappe import _
from frappe.model.document import Document

from .policy import TRANSACTION

_INSERT_TOKEN = object()


def insert_record(doctype, **values):
    doc = frappe.get_doc({"doctype": doctype, **values})
    doc.flags.loyalty_insert_token = _INSERT_TOKEN
    return doc.insert(ignore_permissions=True)


class ServiceRecord(Document):
    def before_insert(self):
        if self.flags.loyalty_insert_token is not _INSERT_TOKEN:
            frappe.throw(_("Use the Loyalty workflow to create this record."), frappe.PermissionError)

    def validate(self):
        if self.flags.loyalty_insert_token is not _INSERT_TOKEN or not self.is_new():
            frappe.throw(_("Loyalty history cannot be edited."), frappe.PermissionError)

    def on_trash(self):
        frappe.throw(_("Loyalty history cannot be deleted."), frappe.PermissionError)

    def before_rename(self, old, new, merge=False):
        frappe.throw(_("Loyalty records cannot be renamed."), frappe.PermissionError)


def customer_has_history(customer):
    return bool(frappe.db.get_value(TRANSACTION, {"customer": customer}, "name", for_update=True))


def guard_merge(*customers):
    if any(customer_has_history(customer) for customer in customers):
        frappe.throw(_("Customers with Loyalty transactions cannot be merged. Their balances and history are kept on the original profile."))
