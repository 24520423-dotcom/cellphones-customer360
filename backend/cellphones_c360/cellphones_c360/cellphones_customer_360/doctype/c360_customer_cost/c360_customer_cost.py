# Copyright (c) 2026, CellphoneS CRM Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer import check_customer_link
from cellphones_c360.cost_clv import ACTIVITY, ALLOCATED, COST


class C360CustomerCost(Document):
    def validate(self):
        if self.has_value_changed("customer"):
            check_customer_link(self.customer)
        activity = frappe.get_doc(ACTIVITY, self.activity)
        self.validate_activity(activity)
        self.validate_amounts(activity)
        self.validate_reference()

    def validate_activity(self, activity):
        if self.is_new() or self.has_value_changed("activity") or self.has_value_changed("posting_date"):
            if not activity.is_active:
                frappe.throw(_("The selected activity is inactive."))
            if not getdate(activity.effective_from) <= getdate(self.posting_date) <= getdate(activity.effective_to):
                frappe.throw(_("The posting date is outside the period of the selected activity ({0} to {1}).").format(
                    activity.effective_from, activity.effective_to))
        self.cost_category = activity.cost_category

    def validate_amounts(self, activity):
        self.quantity = flt(self.quantity)
        if self.quantity <= 0:
            frappe.throw(_("Quantity must be greater than 0."))
        if activity.cost_type == ALLOCATED:
            previous = self.get_doc_before_save()
            if previous and not self.has_value_changed("activity"):
                # Keep the rate saved when the cost was posted, whatever the activity says now.
                self.unit_cost = previous.unit_cost
            else:
                self.unit_cost = activity.unit_cost
        else:
            if self.quantity != 1:
                frappe.throw(_("A direct cost is recorded as one actual amount (Quantity = 1)."))
            if flt(self.unit_cost) <= 0:
                frappe.throw(_("Enter the actual amount of the direct cost."))
        if flt(self.unit_cost) < 0:
            frappe.throw(_("Unit Cost cannot be negative."))
        self.total_cost = flt(self.quantity * flt(self.unit_cost), self.precision("total_cost"))

    def validate_reference(self):
        if bool(self.reference_doctype) != bool(self.reference_name):
            frappe.throw(_("Enter both the reference DocType and the reference name, or neither."))
        if not self.reference_name:
            return
        if not frappe.db.exists(self.reference_doctype, self.reference_name):
            frappe.throw(_("The source document does not exist."))
        duplicate = frappe.db.exists(COST, {
            "reference_doctype": self.reference_doctype, "reference_name": self.reference_name,
            "activity": self.activity, "name": ["!=", self.name or ""],
        })
        if duplicate:
            frappe.throw(_("This source document was already charged for this activity ({0}).").format(duplicate))
