from secrets import token_hex

from cellphones_c360.loyalty.records import ServiceRecord


class LoyaltyRedemptionRequest(ServiceRecord):
    def autoname(self):
        self.name = token_hex(24)
