import frappe
from frappe import _

from cellphones_c360.loyalty.records import ServiceRecord


class LoyaltyTransaction(ServiceRecord):
    def validate(self):
        super().validate()
        matched_reference = (
            self.reference_order and not self.reference_voucher and self.points >= 0
            and self.eligible_amount > 0
            if self.transaction_type == "Earn"
            else self.reference_voucher and not self.reference_order and self.points < 0
        )
        if (
            not matched_reference or self.balance_before < 0 or self.balance_after < 0
            or self.balance_before + self.points != self.balance_after
        ):
            frappe.throw(_("Invalid Loyalty transaction."))
