import re
from hashlib import sha256

import frappe
from frappe import _
from frappe.utils import now_datetime

from cellphones_c360.api.orders import is_confirmed_purchase
from cellphones_c360.permissions import CUSTOMER, ORDER

from .policy import (
    SETTINGS, TRANSACTION, amount, calculate_earned_points, calculate_membership_tier, is_active_customer,
    points_breakdown,
)
from .records import insert_record

_ORDER_REFERENCE = re.compile(r"woocommerce:[1-9][0-9]*")
_EARN_FIELDS = ("name", "customer", "reference_order", "points", "eligible_amount", "transaction_date", "idempotency_key")
_TRIGGER_FIELDS = (
    "order_status", "payment_status", "customer", "total_amount",
    "loyalty_merchandise_discount", "loyalty_woocommerce_net",
)


def canonical_key(order):
    reference = order.get("woocommerce_reference")
    if reference:
        return "EARN:" + reference if _ORDER_REFERENCE.fullmatch(reference) else None
    return f"EARN:crm:{sha256(order.name.encode('utf-8')).hexdigest()}" if order.name else None


def calculate_eligible_amount(order):
    if order.get("woocommerce_reference"):
        net = order.get("loyalty_woocommerce_net")
        return amount(net) if net not in (None, "") else None
    # Native total_amount is the sum of the merchandise lines. Shipping is not
    # part of that total. Any separate merchandise discount is recorded once.
    total = order.get("total_amount")
    return amount(total) - amount(order.get("loyalty_merchandise_discount")) if total is not None else None


def eligibility(order, customer, settings):
    if not settings.enable_loyalty:
        return None, _("Loyalty is disabled.")
    if not canonical_key(order):
        return None, _("The order does not have a valid canonical reference.")
    if not is_active_customer(customer):
        return None, _("The order needs an active, unmerged Customer 360 profile.")
    if not is_confirmed_purchase(order):
        return None, _("The order must be completed and fully paid.")
    if order.get("woocommerce_payment_status") == "Refunded":
        return None, _("WooCommerce reports a refund. Review the payment in CRM.")
    try:
        eligible = calculate_eligible_amount(order)
    except ValueError:
        eligible = None
    if eligible is None:
        return None, _("The order is missing a verified net merchandise amount.")
    if eligible <= 0:
        return None, _("The net merchandise amount must be positive.")
    return eligible, None


def previous_earn(order, lock=False):
    key = canonical_key(order)
    if not key:
        return None
    return frappe.db.get_value(
        TRANSACTION, {"idempotency_key": key, "transaction_type": "Earn"}, _EARN_FIELDS, as_dict=True, for_update=lock,
    )


def previous_reversal(entry, lock=False):
    return frappe.db.get_value(
        TRANSACTION, {"idempotency_key": "REVERSE:" + entry.idempotency_key, "transaction_type": "Reverse Earn"},
        (*_EARN_FIELDS, "description"), as_dict=True, for_update=lock,
    )


def earn_result(order, customer, status, *, eligible=None, entry=None, reversal=None, reason=None):
    customer = customer or {}
    return {
        "status": status, "reason": reason, "order_id": order.name, "customer_id": order.customer,
        "eligible_amount": entry.eligible_amount if entry else eligible,
        "points_earned": entry.points if entry else None,
        "points_reversed": -reversal.points if reversal else None,
        "reversed_amount": -reversal.eligible_amount if reversal else None,
        "reversal_id": reversal.name if reversal else None,
        "reversed_at": reversal.transaction_date if reversal else None,
        "reversal_reason": reversal.description if reversal else None,
        "current_balance": customer.get("loyalty_points") or 0,
        **points_breakdown(customer.get("loyalty_points")),
        "total_eligible_spending": customer.get("loyalty_total_spending") or 0,
        "membership_tier": customer.get("membership_tier") or "Member",
        "transaction_id": entry.name if entry else None,
        "processed_at": entry.transaction_date if entry else None,
    }


def read_customer(order, lock=False):
    if order.customer:
        return frappe.db.get_value(
            CUSTOMER, order.customer,
            ["name", "merged_into", "customer_status", "loyalty_points", "loyalty_total_spending",
             "loyalty_points_earned", "membership_tier"],
            as_dict=True, for_update=lock,
        )


def order_status(order, customer):
    entry = previous_earn(order)
    if entry:
        reversal = previous_reversal(entry)
        if reversal:
            return earn_result(order, customer, "Reversed", entry=entry, reversal=reversal)
        if order.payment_status == "Refunded":
            return earn_result(order, customer, "Reversal Pending", entry=entry,
                               reason=_("A full refund was recorded. Review the original earn before retrying."))
        return earn_result(order, customer, "Already Processed", entry=entry)
    if order.payment_status == "Refunded":
        return earn_result(order, customer, "Not Eligible", reason=_("This order did not earn Loyalty points."))
    eligible, reason = eligibility(order, customer, frappe.get_single(SETTINGS))
    if reason:
        return earn_result(order, customer, "Not Eligible", reason=reason)
    if order.loyalty_processing_error:
        return earn_result(order, customer, "Error", eligible=eligible, reason=_("Loyalty processing failed. Try again."))
    return earn_result(order, customer, "Not Processed", eligible=eligible)


def process_order(order):
    if order.payment_status == "Refunded":
        return order_status(order, read_customer(order))
    # Callers hold the project identity lock before the order row. This keeps
    # order changes and customer merges in the same lock order.
    savepoint = "c360_loyalty_earn"
    message_count = len(frappe.local.message_log or ())
    frappe.db.savepoint(savepoint)
    try:
        customer = read_customer(order, lock=True)
        entry = previous_earn(order, lock=True)
        if entry:
            return earn_result(order, customer, "Already Processed", entry=entry)
        settings = frappe.get_single(SETTINGS)
        eligible, reason = eligibility(order, customer, settings)
        if reason:
            return earn_result(order, customer, "Not Eligible", reason=reason)

        points = calculate_earned_points(eligible, settings)
        balance = customer.loyalty_points or 0
        spending = amount(customer.loyalty_total_spending) + eligible
        tier = calculate_membership_tier(spending, settings)
        now = now_datetime()
        entry = insert_record(
            TRANSACTION, customer=customer.name, transaction_type="Earn", reference_order=order.name,
            points=points, balance_before=balance, balance_after=balance + points,
            eligible_amount=eligible, transaction_date=now, idempotency_key=canonical_key(order),
            membership_tier_after=tier,
            performed_by=frappe.session.user, description="Points earned on a completed order",
        )
        updated = {
            "loyalty_points": balance + points,
            "loyalty_points_earned": (customer.loyalty_points_earned or 0) + points,
            "loyalty_total_spending": spending,
            "membership_tier": tier,
            "loyalty_last_updated": now,
        }
        frappe.db.set_value(CUSTOMER, customer.name, updated)
        if order.loyalty_processing_error:
            frappe.db.set_value(ORDER, order.name, "loyalty_processing_error", 0, update_modified=False)
        customer.update(updated)
        return earn_result(order, customer, "Processed", entry=entry)
    except frappe.QueryDeadlockError:
        # InnoDB has already rolled back the entire outer transaction.
        raise
    except Exception:
        frappe.db.rollback(save_point=savepoint)
        if frappe.local.message_log:
            del frappe.local.message_log[message_count:]
        frappe.logger("c360_loyalty", allow_site=True).exception("Could not process Loyalty Earn for %s", order.name)
        frappe.db.set_value(ORDER, order.name, "loyalty_processing_error", 1, update_modified=False)
        return earn_result(order, read_customer(order), "Error", reason=_("Loyalty processing failed. Try again."))


def reverse_order(order):
    if order.payment_status != "Refunded":
        frappe.throw(_("Record the full refund in CRM before reversing Loyalty points."))

    customer = read_customer(order, lock=True)
    entry = previous_earn(order, lock=True)
    if not entry:
        return earn_result(order, customer, "Not Eligible", reason=_("This order did not earn Loyalty points."))
    reversal = previous_reversal(entry, lock=True)
    if reversal:
        return earn_result(order, customer, "Reversed", entry=entry, reversal=reversal)
    if not customer or entry.customer != customer.name or entry.reference_order != order.name:
        frappe.throw(_("The original Loyalty transaction does not match this order and customer."))

    balance = customer.loyalty_points or 0
    eligible = amount(entry.eligible_amount)
    spending = amount(customer.loyalty_total_spending) - eligible
    if spending < 0:
        frappe.throw(_("The customer's Loyalty spending does not cover the original transaction. Reconcile the ledger before retrying."))
    tier = calculate_membership_tier(spending, frappe.get_single(SETTINGS))
    now = now_datetime()
    savepoint = "c360_loyalty_reverse"
    message_count = len(frappe.local.message_log or ())
    frappe.db.savepoint(savepoint)
    try:
        reversal = insert_record(
            TRANSACTION, customer=customer.name, transaction_type="Reverse Earn", reference_order=order.name,
            original_earn=entry.name, points=-entry.points, balance_before=balance, balance_after=balance - entry.points,
            eligible_amount=-eligible, transaction_date=now, idempotency_key="REVERSE:" + entry.idempotency_key,
            membership_tier_after=tier, performed_by=frappe.session.user, description="Full refund recorded in CRM",
        )
        updated = {
            "loyalty_points": balance - entry.points,
            "loyalty_total_spending": spending,
            "membership_tier": tier,
            "loyalty_last_updated": now,
        }
        frappe.db.set_value(CUSTOMER, customer.name, updated)
        customer.update(updated)
        return earn_result(order, customer, "Reversed", entry=entry, reversal=reversal)
    except frappe.QueryDeadlockError:
        raise
    except Exception:
        frappe.db.rollback(save_point=savepoint)
        if frappe.local.message_log:
            del frappe.local.message_log[message_count:]
        frappe.logger("c360_loyalty", allow_site=True).exception("Could not reverse Loyalty Earn for %s", order.name)
        frappe.throw(_("Loyalty points could not be reversed. Retry the refund after resolving the Loyalty error."))


def on_order_update(doc, method=None):
    if not doc.meta.has_field("loyalty_processing_error") or doc.flags.merging_customer:
        return
    previous = doc.get_doc_before_save()
    if doc.payment_status == "Refunded" and previous and previous.payment_status == "Paid":
        reverse_order(doc)
        return
    if not is_confirmed_purchase(doc):
        return
    if previous is not None and not any(doc.has_value_changed(field) for field in _TRIGGER_FIELDS):
        return
    order = frappe.get_doc(ORDER, doc.name, for_update=True)
    process_order(order)


def validate_order_fields(order):
    previous = order.get_doc_before_save() or {}
    if (order.get("loyalty_processing_error") or 0) != (previous.get("loyalty_processing_error") or 0):
        frappe.throw(_("The Loyalty processing status is managed by the order workflow."), frappe.PermissionError)
    if (order.get("loyalty_woocommerce_net") or "") != (previous.get("loyalty_woocommerce_net") or "") and not (
        not previous and order.flags.woocommerce_import and order.get("woocommerce_reference")
    ):
        frappe.throw(_("WooCommerce merchandise totals are managed by the integration."), frappe.PermissionError)

    try:
        discount = amount(order.get("loyalty_merchandise_discount"))
        invalid = (
            discount < 0 or discount > amount(order.total_amount)
            or bool(discount and order.get("woocommerce_reference"))
            or (previous.get("order_status") not in (None, "Draft") and
                discount != amount(previous.get("loyalty_merchandise_discount")))
        )
    except ValueError:
        invalid = True
    if invalid:
        frappe.throw(_("Enter a merchandise discount between zero and the order subtotal before confirming a native order."))
