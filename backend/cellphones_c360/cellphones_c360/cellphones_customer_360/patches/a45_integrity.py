"""Set explicit VND and normalize only the original synthetic two-month demo periods.

No rows or historical monetary amounts are removed or recalculated.
"""

import frappe
from frappe.utils import add_days, add_months, get_first_day, get_last_day, getdate


def execute():
    for doctype in ("C360 Cost Activity", "C360 Customer Cost"):
        frappe.db.sql(f"UPDATE `tab{doctype}` SET currency='VND' WHERE COALESCE(currency, '')='' ")
    frappe.db.set_single_value("C360 CLV Settings", "currency", "VND")

    for activity in frappe.get_all(
        "C360 Cost Activity",
        filters={"cost_type": "Allocated (ABC)",
                 "description": "Simulated data for the A4.5 course project."},
        fields=["name", "effective_from", "effective_to"],
    ):
        start, end = getdate(activity.effective_from), getdate(activity.effective_to)
        if start != get_first_day(start) or end != add_days(add_months(start, 2), -1):
            continue
        rows = frappe.get_all("C360 Customer Cost", filters={"activity": activity.name},
                              fields=["posting_date", "is_simulated", "notes"])
        month_end = get_last_day(start)
        if any(not row.is_simulated or not (row.notes or "").startswith("A45-DEMO:")
               or not start <= getdate(row.posting_date) <= month_end for row in rows):
            continue
        # All original demo postings are in the first month. Preserve every posting
        # date, rate and amount; only correct the mislabeled period's end date.
        frappe.db.set_value("C360 Cost Activity", activity.name, "effective_to", month_end)
