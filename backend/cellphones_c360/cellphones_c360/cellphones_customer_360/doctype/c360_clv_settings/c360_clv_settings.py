# Copyright (c) 2026, CellphoneS CRM Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class C360CLVSettings(Document):
    def validate(self):
        self.currency = "VND"
        if not 0 <= flt(self.gross_margin_percent) <= 100:
            frappe.throw(_("Gross Margin must be between 0 and 100."))
        if flt(self.retention_years) <= 0:
            frappe.throw(_("Expected Retention must be greater than 0."))
        if not 1 <= int(self.observation_months or 0) <= 36:
            frappe.throw(_("Observation Window must be between 1 and 36 months."))
        if flt(self.medium_value_threshold) < 0 or flt(self.high_value_threshold) <= flt(self.medium_value_threshold):
            frappe.throw(_("The High Value threshold must be greater than the Medium Value threshold, which cannot be negative."))
