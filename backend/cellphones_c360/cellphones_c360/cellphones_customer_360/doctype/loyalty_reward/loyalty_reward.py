from frappe.model.document import Document

from cellphones_c360.loyalty.policy import validate_reward


class LoyaltyReward(Document):
    def validate(self):
        validate_reward(self)
