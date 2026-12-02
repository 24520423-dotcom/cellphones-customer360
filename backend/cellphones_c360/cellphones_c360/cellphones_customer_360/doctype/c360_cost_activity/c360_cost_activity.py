# Copyright (c) 2026, CellphoneS CRM Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from cellphones_c360.cost_clv import ACTIVITY, ALLOCATED, COST, DIRECT, activity_rate

# Fields that define the rate of a period. They are frozen once a customer cost uses the activity,
# so historical totals keep matching the Cost Pool. Open a new period to change a rate.
FROZEN_FIELDS = ("cost_pool", "total_driver_quantity", "effective_from", "effective_to", "cost_type",
                 "cost_category", "activity_name", "driver_unit")


class C360CostActivity(Document):
    def validate(self):
        self.currency = "VND"
        self.activity_name = " ".join((self.activity_name or "").split())
        self.validate_period()
        self.calculate_unit_cost()
        self.validate_overlap()
        self.validate_frozen_fields()

    def validate_period(self):
        if getdate(self.effective_to) < getdate(self.effective_from):
            frappe.throw(_("Effective To cannot be earlier than Effective From."))

    def calculate_unit_cost(self):
        if self.cost_type == ALLOCATED:
            self.unit_cost = flt(activity_rate(self.cost_pool, self.total_driver_quantity), self.precision("unit_cost"))
        else:
            self.unit_cost = 0
            if flt(self.cost_pool) < 0:
                frappe.throw(_("Cost Pool cannot be negative."))

    def validate_overlap(self):
        if not self.is_active:
            return
        clash = frappe.db.sql(
            f"""SELECT name FROM `tab{ACTIVITY}`
            WHERE name != %(name)s AND is_active = 1 AND activity_name = %(activity)s
              AND effective_from <= %(to)s AND effective_to >= %(from)s LIMIT 1""",
            {"name": self.name or "", "activity": self.activity_name,
             "to": self.effective_to, "from": self.effective_from},
        )
        if clash:
            frappe.throw(_("Another active period of this activity overlaps these dates ({0}).").format(clash[0][0]))

    def validate_frozen_fields(self):
        if self.is_new() or not frappe.db.exists(COST, {"activity": self.name}):
            return
        if any(self.has_value_changed(field) for field in FROZEN_FIELDS):
            frappe.throw(_("Customer costs already use this period. Create a new period to change the rate."))

    def on_trash(self):
        if frappe.db.exists(COST, {"activity": self.name}):
            frappe.throw(_("This activity has customer costs and cannot be deleted. Deactivate it instead."))
