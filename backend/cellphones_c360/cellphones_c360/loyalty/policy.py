from decimal import Decimal, InvalidOperation

import frappe
from frappe import _
from frappe.utils import getdate, nowdate

SETTINGS = "Loyalty Settings"
REWARD = "Loyalty Reward"
VOUCHER = "Loyalty Voucher"
TRANSACTION = "Loyalty Transaction"
REQUEST = "Loyalty Redemption Request"
CUSTOMER_FIELDS = (
    "loyalty_points", "membership_tier", "loyalty_total_spending",
    "loyalty_points_earned", "loyalty_points_redeemed", "loyalty_last_updated",
)
TIERS = ("Member", "Silver", "Gold", "Platinum")
TRANSACTION_TYPES = ("Earn", "Redeem", "Reverse Earn")
DEFAULTS = {
    "enable_loyalty": 1,
    "spending_per_point": 10000,
    "silver_threshold": 5000000,
    "gold_threshold": 15000000,
    "platinum_threshold": 30000000,
}
REWARD_FIELDS = (
    "reward_name", "required_points", "discount_value", "validity_days",
    "minimum_tier", "is_active", "valid_from", "valid_until",
    "redemption_limit_per_customer", "description",
)


def amount(value):
    try:
        number = Decimal(str(value)) if value is not None and value != "" else Decimal(0)
    except (InvalidOperation, ValueError):
        raise ValueError("Invalid monetary amount") from None
    if not number.is_finite():
        raise ValueError("Invalid monetary amount")
    return number


def thresholds(settings):
    return tuple(amount(settings.get(key)) for key in ("silver_threshold", "gold_threshold", "platinum_threshold"))


def validate_settings(doc):
    try:
        silver, gold, platinum = thresholds(doc)
        if not (0 <= silver < gold < platinum) or amount(doc.spending_per_point) <= 0:
            raise ValueError
    except ValueError:
        frappe.throw(_("Set a positive spending rate and three increasing, non-negative tier thresholds."))


def validate_reward(doc):
    doc.reward_name = (doc.reward_name or "").strip()
    try:
        points, days, limit = map(amount, (doc.required_points, doc.validity_days, doc.redemption_limit_per_customer))
        if (
            not doc.reward_name or not 0 < points <= 2_147_483_647 or not 0 < days <= 36500
            or not 0 <= limit <= 2_147_483_647
            or any(value != int(value) for value in (points, days, limit))
            or not 0 < amount(doc.discount_value) < 10**12 or doc.minimum_tier not in TIERS
        ):
            raise ValueError
    except ValueError:
        frappe.throw(_("Enter a reward name, positive whole points and validity days, a positive discount, and a valid tier and limit."))
    if doc.valid_from and doc.valid_until and getdate(doc.valid_from) > getdate(doc.valid_until):
        frappe.throw(_("The reward end date must be on or after its start date."))


def calculate_earned_points(eligible_amount, settings):
    return int(eligible_amount // amount(settings.spending_per_point))


def calculate_membership_tier(total_spending, settings):
    return TIERS[sum(total_spending >= threshold for threshold in thresholds(settings))]


def points_breakdown(balance):
    balance = balance or 0
    return {"available_points": max(0, balance), "points_debt": max(0, -balance)}


def membership_progress(customer, settings):
    current = customer.get("membership_tier") or TIERS[0]
    spending = amount(customer.get("loyalty_total_spending"))
    index = TIERS.index(current)
    result = {"current_tier": current, "total_spending": spending, "next_tier": None,
              "next_threshold": None, "remaining": 0, "progress": 100}
    if index == len(TIERS) - 1:
        return result
    target = thresholds(settings)[index]
    result.update(
        next_tier=TIERS[index + 1], next_threshold=target,
        remaining=max(Decimal(0), target - spending),
        progress=min(100, round(spending * 100 / target, 1)) if target else 100,
    )
    return result


def is_active_customer(customer):
    return customer and not customer.get("merged_into") and customer.get("customer_status") == "Active"


def reward_unavailable(reward, customer, redeemed_count=0):
    today = getdate(nowdate())
    if not reward.is_active:
        return _("This reward is inactive.")
    if (reward.valid_from and getdate(reward.valid_from) > today) or (
        reward.valid_until and getdate(reward.valid_until) < today
    ):
        return _("This reward is outside its effective dates.")
    if reward.required_points <= 0:
        return _("This reward has an invalid points requirement.")
    if TIERS.index(customer.get("membership_tier") or TIERS[0]) < TIERS.index(reward.minimum_tier):
        return _("The customer has not reached the minimum membership tier.")
    if (customer.get("loyalty_points") or 0) < reward.required_points:
        return _("The customer has insufficient points.")
    if reward.redemption_limit_per_customer and redeemed_count >= reward.redemption_limit_per_customer:
        return _("The customer has reached this reward's redemption limit.")
    return None
