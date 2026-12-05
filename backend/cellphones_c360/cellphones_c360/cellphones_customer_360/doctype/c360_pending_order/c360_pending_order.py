import frappe
from frappe import _
from frappe.model.document import Document

SIGNED_WEBHOOK = object()


class C360PendingOrder(Document):
    def validate(self):
        if not self.is_new() or self.flags.signed_woocommerce is not SIGNED_WEBHOOK:
            self.reject_manual_changes()

    def on_trash(self):
        self.reject_manual_changes()

    @staticmethod
    def reject_manual_changes():
        frappe.throw(_("Pending orders are managed by the WooCommerce integration."), frappe.PermissionError)
