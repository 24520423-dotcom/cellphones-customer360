# Copyright (c) 2026, CellphoneS CRM Team and contributors
# For license information, please see license.txt

import math

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer import check_customer_link
from cellphones_c360.cost_clv import ACTIVITY, ALLOCATED, COST
from cellphones_c360.cost_permissions import require_activity_category


class C360CustomerCost(Document):
    def validate(self):
        self.currency = "VND"
        if self.has_value_changed("customer"):
            check_customer_link(self.customer)
        # Serialize posting for this period: both pool limits and duplicate-source checks
        # must see the previous transaction's committed rows before accepting a cost.
        activity = frappe.get_doc(ACTIVITY, self.activity, for_update=True)
        self.validate_activity(activity)
        self.validate_amounts(activity)
        self.validate_reference()
        self.validate_allocation(activity)

    def validate_activity(self, activity):
        require_activity_category(activity.cost_category)
        if self.is_new() or self.has_value_changed("activity") or self.has_value_changed("posting_date"):
            if not activity.is_active:
                frappe.throw(_("The selected activity is inactive."))
            if not getdate(activity.effective_from) <= getdate(self.posting_date) <= getdate(activity.effective_to):
                frappe.throw(_("The posting date is outside the period of the selected activity ({0} to {1}).").format(
                    activity.effective_from, activity.effective_to))
        previous = self.get_doc_before_save()
        self.cost_category = (previous.cost_category if previous and not self.has_value_changed("activity")
                              else activity.cost_category)

    def validate_amounts(self, activity):
        self.quantity = flt(self.quantity)
        if not math.isfinite(self.quantity) or self.quantity <= 0:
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
        if not math.isfinite(flt(self.unit_cost)) or flt(self.unit_cost) < 0:
            frappe.throw(_("Unit Cost cannot be negative."))
        self.total_cost = flt(self.quantity * flt(self.unit_cost), self.precision("total_cost"))

    def validate_allocation(self, activity):
        if activity.cost_type != ALLOCATED:
            return
        used = sum(flt(row[0]) for row in frappe.db.get_values(
            COST, {"activity": self.activity, "name": ["!=", self.name or ""]},
            "quantity", for_update=True,
        ))
        if flt(used) + self.quantity > flt(activity.total_driver_quantity) + 1e-9:
            frappe.throw(_("The allocated quantity exceeds this period's total cost driver. "
                           "Review the period before recording more costs."))

    def validate_reference(self):
        if bool(self.reference_doctype) != bool(self.reference_name):
            frappe.throw(_("Enter both the reference DocType and the reference name, or neither."))
        if not self.reference_name:
            return
        if not frappe.db.exists(self.reference_doctype, self.reference_name):
            frappe.throw(_("The source document does not exist."))
        source = frappe.get_doc(self.reference_doctype, self.reference_name)
        source.check_permission("read")
        source_customer = ((source.get("merged_into") or source.name) if source.doctype == "C360 Customer"
                           else source.get("customer"))
        if source_customer and source_customer != self.customer:
            frappe.throw(_("The source document belongs to a different customer."))
        duplicate = frappe.db.get_value(COST, {
            "reference_doctype": self.reference_doctype, "reference_name": self.reference_name,
            "activity": self.activity, "name": ["!=", self.name or ""],
        }, "name", for_update=True)
        if duplicate:
            frappe.throw(_("This source document was already charged for this activity ({0}).").format(duplicate))
