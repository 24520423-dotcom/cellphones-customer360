import frappe
from frappe import _
from frappe.utils import now_datetime

from cellphones_c360.api.access import get_scoped_document
from cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer import lock_customer_identity_writes
from cellphones_c360.loyalty import earn, queries, redeem
from cellphones_c360.loyalty.access import capabilities, readable_customer_fields, require, scoped_customer
from cellphones_c360.loyalty.policy import (
    CUSTOMER_FIELDS, DEFAULTS, REWARD, REWARD_FIELDS, SETTINGS, TIERS, TRANSACTION_TYPES, VOUCHER,
    is_active_customer, membership_progress, points_breakdown, reward_unavailable,
)
from cellphones_c360.permissions import ORDER

_MEMBER_SORT = {
    "name": "customer_name asc, name asc",
    "points": "loyalty_points desc, name asc",
    "spending": "loyalty_total_spending desc, name asc",
    "recent": "loyalty_last_updated desc, name asc",
}


@frappe.whitelist(methods=["GET"])
def get_access():
    return capabilities()


@frappe.whitelist(methods=["GET"])
def get_loyalty_members(search: str = "", tier: str = "", sort: str = "name", page: int = 1):
    require()
    if (tier and tier not in TIERS) or sort not in _MEMBER_SORT:
        frappe.throw(_("Invalid membership filter."))
    return queries.members(search, tier, _MEMBER_SORT[sort], page)


@frappe.whitelist(methods=["GET"])
def get_customer_loyalty(customer_id: str):
    customer = scoped_customer(customer_id)
    customer.apply_fieldlevel_read_permissions()
    access = capabilities()
    settings = frappe.get_single(SETTINGS)
    active = is_active_customer(customer)
    return {
        **{field: customer.get(field) for field in CUSTOMER_FIELDS},
        **points_breakdown(customer.loyalty_points),
        "loyalty_points_reversed": queries.reversed_points(customer.name),
        "membership_tier": customer.get("membership_tier") or "Member",
        "customer": customer.name,
        "customer_name": customer.customer_name,
        "can_redeem": bool(active and access["canRedeem"] and settings.enable_loyalty),
        "can_view_vouchers": access["canRedeem"],
        "progress": membership_progress(customer, settings),
        "transactions": queries.transactions(customer.name, "", "", None, None, 1, access["canRedeem"])["items"],
        "vouchers": queries.vouchers(customer.name, "", "", 1)["items"] if access["canRedeem"] else [],
    }


@frappe.whitelist(methods=["GET"])
def get_membership_progress(customer_id: str):
    customer = scoped_customer(customer_id)
    customer.apply_fieldlevel_read_permissions()
    return membership_progress(customer, frappe.get_single(SETTINGS))


@frappe.whitelist(methods=["GET"])
def get_loyalty_overview():
    require()
    return queries.overview()


@frappe.whitelist(methods=["GET"])
def get_analytics(from_date: str = "", to_date: str = ""):
    require()
    return queries.analytics(*queries.date_range(from_date, to_date))


@frappe.whitelist(methods=["GET"])
def get_loyalty_transactions(
    customer: str = "", transaction_type: str = "", search: str = "", from_date: str = "", to_date: str = "", page: int = 1,
):
    require()
    if customer:
        scoped_customer(customer)
    if transaction_type and transaction_type not in TRANSACTION_TYPES:
        frappe.throw(_("Invalid Loyalty transaction type."))
    start, end = queries.date_range(from_date, to_date)
    return queries.transactions(customer, transaction_type, search, start, end, page, capabilities()["canRedeem"])


@frappe.whitelist(methods=["GET"])
def get_loyalty_rewards(search: str = "", active: str = "", page: int = 1):
    require()
    if active not in ("", "0", "1"):
        frappe.throw(_("Invalid reward status."))
    return queries.rewards(search, active, page)


def checked_fields(values, allowed):
    if not set(values).issubset(allowed):
        frappe.throw(_("Some Loyalty fields cannot be edited."), frappe.PermissionError)
    return values


@frappe.whitelist(methods=["POST"])
def create_loyalty_reward(values: dict):
    require("canManage")
    doc = frappe.get_doc({"doctype": REWARD, **checked_fields(values, REWARD_FIELDS)}).insert()
    return {field: doc.get(field) for field in ("name", *REWARD_FIELDS)}


@frappe.whitelist(methods=["POST"])
def update_loyalty_reward(reward: str, values: dict, modified: str):
    require("canManage")
    doc = frappe.get_doc(REWARD, reward, for_update=True)
    if not modified or frappe.utils.get_datetime(modified) != frappe.utils.get_datetime(doc.modified):
        frappe.throw(_("Reload the reward before editing."), frappe.TimestampMismatchError)
    doc.update(checked_fields(values, REWARD_FIELDS))
    doc.save()
    return {"name": doc.name}


@frappe.whitelist(methods=["GET"])
def get_loyalty_reward(reward: str):
    require("canManage")
    doc = get_scoped_document(REWARD, reward)
    return {"modified": str(doc.modified), **{field: doc.get(field) for field in ("name", *REWARD_FIELDS)}}


@frappe.whitelist(methods=["GET"])
def get_loyalty_vouchers(customer: str = "", status: str = "", search: str = "", page: int = 1):
    require("canRedeem")
    if status not in ("", "Active", "Expired"):
        frappe.throw(_("Invalid voucher status."))
    if customer:
        scoped_customer(customer, capability="canRedeem")
    return queries.vouchers(customer, status, search, page)


@frappe.whitelist(methods=["GET"])
def get_loyalty_voucher_detail(voucher: str):
    require("canRedeem")
    row = frappe.db.get_value(VOUCHER, voucher, redeem.VOUCHER_FIELDS, as_dict=True)
    if not row:
        frappe.throw(_("The voucher is unavailable."), frappe.DoesNotExistError)
    scoped_customer(row.customer, capability="canRedeem")
    return redeem.voucher_payload(row, include_balance=True)


@frappe.whitelist(methods=["GET"])
def get_loyalty_settings():
    require("canManage")
    doc = frappe.get_single(SETTINGS)
    return {"modified": str(doc.modified), **{field: doc.get(field) for field in DEFAULTS}}


@frappe.whitelist(methods=["POST"])
def update_loyalty_settings(values: dict, modified: str):
    require("canManage")
    doc = frappe.get_doc(SETTINGS, SETTINGS, for_update=True)
    if not modified or frappe.utils.get_datetime(modified) != frappe.utils.get_datetime(doc.modified):
        frappe.throw(_("Reload Loyalty Settings before editing."), frappe.TimestampMismatchError)
    doc.update(checked_fields(values, DEFAULTS))
    doc.save()
    return get_loyalty_settings()


@frappe.whitelist(methods=["GET"])
def get_customer_identity(customer_id: str):
    customer = scoped_customer(customer_id, capability="canRedeem")
    redeem.require_active(customer)
    return {field: customer.get(field) for field in ("name", "customer_name", "phone_number", "email")
            if field in readable_customer_fields()}


@frappe.whitelist(methods=["POST"])
def verify_loyalty_customer(customer: str, verified: bool):
    return redeem.verify(customer, verified)


@frappe.whitelist(methods=["GET"])
def get_eligible_rewards(request_id: str, page: int = 1):
    require("canRedeem")
    request = redeem.get_request(request_id)
    customer = scoped_customer(request.customer, capability="canRedeem")
    redeem.require_active(customer)
    if not redeem.verified_in_time(request, now_datetime()):
        frappe.throw(_("Customer verification has expired."))
    result = queries.rewards("", "", page)
    enabled = frappe.get_single(SETTINGS).enable_loyalty
    for reward in result["items"]:
        count = redeem.reward_count(customer.name, reward.name) if reward.redemption_limit_per_customer else 0
        reason = reward_unavailable(reward, customer, count) if enabled else _("Loyalty is disabled.")
        reward.update(eligible=not reason, reason=reason, fingerprint=redeem.reward_fingerprint(request, reward))
    result.update(customer=customer.name, membership_tier=customer.membership_tier or "Member",
                  customer_name=customer.customer_name, **points_breakdown(customer.loyalty_points))
    return result


@frappe.whitelist(methods=["POST"])
def confirm_redemption(customer: str, reward: str, request_id: str, confirmed: bool, fingerprint: str = ""):
    require("canRedeem")
    return redeem.confirm(customer, reward, request_id, confirmed, fingerprint)


@frappe.whitelist(methods=["POST"])
def redeem_reward(customer: str, reward: str, request_id: str):
    require("canRedeem")
    return redeem.redeem(customer, reward, request_id)


@frappe.whitelist(methods=["GET"])
def get_redemption_status(request_id: str):
    require("canRedeem")
    return redeem.redemption_status(request_id)


def order_customer(order, *, lock=False):
    if order.customer:
        if lock:
            return scoped_customer(order.customer, lock=True)
        if frappe.has_permission("C360 Customer", "read", doc=order.customer):
            return scoped_customer(order.customer)
    return None


@frappe.whitelist(methods=["GET"])
def get_order_loyalty_status(order_id: str):
    require()
    order = get_scoped_document(ORDER, order_id)
    customer = order_customer(order)
    if order.customer and not customer:
        frappe.throw(_("The requested record is unavailable."), frappe.DoesNotExistError)
    return {
        **earn.order_status(order, customer),
        "can_retry": capabilities()["canRetry"] and (order.payment_status != "Refunded" or order.has_permission("write")),
    }


@frappe.whitelist(methods=["POST"])
def process_order_loyalty(order_id: str):
    require("canRetry")
    lock_customer_identity_writes()
    order = get_scoped_document(ORDER, order_id, for_update=True)
    order_customer(order, lock=True)
    if order.payment_status == "Refunded":
        order.check_permission("write")
        return earn.reverse_order(order)
    return earn.process_order(order)
