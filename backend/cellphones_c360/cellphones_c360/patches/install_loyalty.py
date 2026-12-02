import frappe

from cellphones_c360.loyalty.policy import DEFAULTS, REWARD, SETTINGS, TRANSACTION, VOUCHER

DEFAULT_REWARD = "C360-DEFAULT-200K"


def execute():
    if not frappe.db.get_singles_dict(SETTINGS):
        doc = frappe.get_single(SETTINGS)
        doc.update(DEFAULTS)
        doc.save()
    if not frappe.db.exists(REWARD, DEFAULT_REWARD):
        frappe.get_doc({
            "doctype": REWARD,
            "reward_name": "Voucher giảm 200.000 VNĐ",
            "required_points": 1000,
            "discount_value": 200000,
            "validity_days": 30,
            "minimum_tier": "Member",
            "is_active": 1,
        }).insert(set_name=DEFAULT_REWARD)
    frappe.db.add_index(TRANSACTION, ["customer", "transaction_date"], "c360_ledger_customer_date")
    frappe.db.add_index(TRANSACTION, ["reference_order"], "c360_ledger_order")
    frappe.db.add_index(TRANSACTION, ["reference_voucher"], "c360_ledger_voucher")
    frappe.db.add_index(TRANSACTION, ["transaction_date"], "c360_ledger_date")
    frappe.db.add_index(VOUCHER, ["customer", "reward"], "c360_voucher_customer_reward")
    frappe.db.add_index(VOUCHER, ["expires_at"], "c360_voucher_expiry")
