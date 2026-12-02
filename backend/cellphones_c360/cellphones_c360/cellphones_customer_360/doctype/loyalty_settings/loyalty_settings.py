from frappe.model.document import Document

from cellphones_c360.loyalty.policy import validate_settings


class LoyaltySettings(Document):
    def validate(self):
        validate_settings(self)
