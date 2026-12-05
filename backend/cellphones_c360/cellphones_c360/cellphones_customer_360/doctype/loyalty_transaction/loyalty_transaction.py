import frappe
from frappe import _

from cellphones_c360.loyalty.policy import TRANSACTION, amount
from cellphones_c360.loyalty.records import ServiceRecord


class LoyaltyTransaction(ServiceRecord):
    def validate(self):
        super().validate()
        if self.balance_before + self.points != self.balance_after or not self.has_valid_reference():
            frappe.throw(_("Invalid Loyalty transaction."))

    def has_valid_reference(self):
        if self.transaction_type == "Reverse Earn":
            original = frappe.db.get_value(
                TRANSACTION, self.original_earn,
                ["transaction_type", "customer", "reference_order", "points", "eligible_amount", "idempotency_key"],
                as_dict=True,
            ) if self.original_earn else None
            return (
                original and original.transaction_type == "Earn" and self.reference_order and not self.reference_voucher
                and (self.customer, self.reference_order) == (original.customer, original.reference_order)
                and self.points == -original.points and amount(self.eligible_amount) == -amount(original.eligible_amount)
                and self.idempotency_key == "REVERSE:" + original.idempotency_key
            )
        if self.original_earn:
            return False
        if self.transaction_type == "Earn":
            return self.reference_order and not self.reference_voucher and self.points >= 0 and self.eligible_amount > 0
        return (
            self.transaction_type == "Redeem" and self.reference_voucher and not self.reference_order
            and self.points < 0 and self.balance_after >= 0
        )
