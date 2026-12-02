import frappe

from cellphones_c360.social.messenger import ACCOUNT
from cellphones_c360.social.website import ACCOUNT_KEY, CHANNEL


def execute():
    if not frappe.db.exists(ACCOUNT, {"page_id": ACCOUNT_KEY}):
        frappe.get_doc({
            "doctype": ACCOUNT,
            "account_name": "C360 Mobile Website",
            "channel": CHANNEL,
            "page_id": ACCOUNT_KEY,
            "is_active": 1,
        }).insert()
