import re
from hashlib import sha256
from secrets import token_hex

import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, get_datetime, now_datetime

from cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer import lock_customer_identity_writes

from .access import scoped_customer
from .policy import REQUEST, REWARD, REWARD_FIELDS, SETTINGS, TRANSACTION, VOUCHER, is_active_customer, reward_unavailable
from .records import insert_record

_REQUEST_ID = re.compile(r"[a-f0-9]{48}")
VOUCHER_FIELDS = (
    "name", "voucher_code", "customer", "reward", "reward_name", "points_used", "discount_value",
    "issued_at", "expires_at", "issued_by", "redemption_request_id",
)


def require_active(customer):
    if not is_active_customer(customer):
        frappe.throw(_("Choose an active, unmerged Customer 360 profile."))


def failure(reason):
    return {"status": "Rejected", "reason": reason}


def verify(customer, verified):
    doc = scoped_customer(customer, capability="canRedeem")
    require_active(doc)
    if verified is not True:
        frappe.throw(_("Confirm that you checked the customer's identity."))
    now = now_datetime()
    request = insert_record(
        REQUEST, customer=doc.name, verified_by=frappe.session.user, verified_at=now,
        verification_expires_at=add_to_date(now, minutes=20),
    )
    return {"request_id": request.name, "customer": doc.name, "verification_expires_at": request.verification_expires_at}


def get_request(request_id, *, lock=False):
    if not isinstance(request_id, str) or not _REQUEST_ID.fullmatch(request_id):
        frappe.throw(_("The request is unavailable."), frappe.DoesNotExistError)
    request = frappe.db.get_value(
        REQUEST, request_id,
        ["name", "customer", "verified_by", "verification_expires_at", "reward", "confirmed_at", "request_fingerprint"],
        as_dict=True, for_update=lock,
    )
    if not request or request.verified_by != frappe.session.user:
        frappe.throw(_("The request is unavailable."), frappe.DoesNotExistError)
    return request


def get_reward(name, *, lock=False):
    if not isinstance(name, str) or not name:
        return None
    return frappe.db.get_value(REWARD, name, ["name", *REWARD_FIELDS], as_dict=True, for_update=lock)


def reward_fingerprint(request, reward):
    parts = [request.name, request.customer, reward.name, *(str(reward.get(key) or "") for key in REWARD_FIELDS)]
    return sha256(frappe.as_json(parts).encode("utf-8")).hexdigest()


def verified_in_time(request, now):
    return get_datetime(request.verification_expires_at) > now


def reward_count(customer, reward, *, lock=False):
    # A current read here honors previously committed redemptions after waiting
    # for the customer's row lock, even under REPEATABLE READ.
    return len(frappe.db.get_values(
        VOUCHER, {"customer": customer, "reward": reward}, "name", for_update=lock,
    ))


def confirm(customer, reward, request_id, confirmed, fingerprint):
    if confirmed is not True:
        return failure(_("Confirm that the customer agrees to redeem these points."))
    lock_customer_identity_writes()
    request = get_request(request_id, lock=True)
    doc = scoped_customer(customer, lock=True, capability="canRedeem")
    if request.customer != doc.name or (request.reward and request.reward != reward):
        return failure(_("This request is already bound to a different customer or reward."))
    if request.confirmed_at:
        return (
            {"status": "Confirmed", "request_id": request.name}
            if fingerprint == request.request_fingerprint else failure(_("Confirm the original reward terms."))
        )
    if not verified_in_time(request, now_datetime()):
        return failure(_("Customer verification has expired."))
    require_active(doc)
    selected = get_reward(reward, lock=True)
    if not selected:
        return failure(_("This reward is unavailable."))
    if fingerprint != reward_fingerprint(request, selected):
        return failure(_("The reward terms changed. Review the current offer and confirm again."))
    if not frappe.get_single(SETTINGS).enable_loyalty:
        return failure(_("Loyalty is disabled."))
    count = reward_count(doc.name, selected.name, lock=True) if selected.redemption_limit_per_customer else 0
    reason = reward_unavailable(selected, doc, count)
    if reason:
        return failure(reason)
    frappe.db.set_value(REQUEST, request.name, {
        "reward": selected.name, "confirmed_at": now_datetime(),
        "request_fingerprint": fingerprint,
    })
    return {"status": "Confirmed", "request_id": request.name}


def voucher_payload(voucher, *, include_balance=False, lock=False):
    result = {key: voucher.get(key) for key in VOUCHER_FIELDS}
    result["status"] = "Active" if get_datetime(result["expires_at"]) > now_datetime() else "Expired"
    if include_balance:
        result.update(frappe.db.get_value(
            TRANSACTION, {"reference_voucher": result["name"], "transaction_type": "Redeem"},
            ["balance_before", "balance_after"], as_dict=True, for_update=lock,
        ) or {})
    return result


def saved_voucher(request, *, lock=False):
    return frappe.db.get_value(
        VOUCHER, {"redemption_request_id": request.name}, VOUCHER_FIELDS, as_dict=True, for_update=lock,
    )


def redeem(customer, reward, request_id):
    # The existing identity lock orders all Loyalty writes before their
    # indexed lookups. At REPEATABLE READ, concurrent missing-row lookups
    # could otherwise hold overlapping gap locks until the insert.
    lock_customer_identity_writes()
    request = get_request(request_id, lock=True)
    doc = scoped_customer(customer, lock=True, capability="canRedeem")
    if request.customer != doc.name or (request.reward and request.reward != reward):
        return failure(_("This request is already bound to a different customer or reward."))

    existing = saved_voucher(request, lock=True)
    if existing:
        return {"status": "Processed", "voucher": voucher_payload(existing, include_balance=True, lock=True)}

    now = now_datetime()
    if not verified_in_time(request, now):
        return failure(_("Customer verification has expired."))
    if not request.confirmed_at or not request.reward:
        return failure(_("This redemption has not been confirmed."))
    require_active(doc)
    if not frappe.get_single(SETTINGS).enable_loyalty:
        return failure(_("Loyalty is disabled."))
    selected = get_reward(reward, lock=True)
    if not selected:
        return failure(_("This reward is unavailable."))
    if request.request_fingerprint != reward_fingerprint(request, selected):
        return failure(_("The reward terms changed. Verify and confirm a new request."))

    count = reward_count(doc.name, selected.name, lock=True) if selected.redemption_limit_per_customer else 0
    reason = reward_unavailable(selected, doc, count)
    if reason:
        return failure(reason)

    points = selected.required_points
    balance = doc.loyalty_points or 0
    savepoint = "c360_loyalty_redeem"
    frappe.db.savepoint(savepoint)
    try:
        voucher = insert_record(
            VOUCHER, voucher_code=f"C360-{token_hex(16).upper()}", customer=doc.name, reward=selected.name,
            reward_name=selected.reward_name, points_used=points, discount_value=selected.discount_value,
            issued_at=now, expires_at=add_days(now, selected.validity_days), status="Active",
            issued_by=frappe.session.user, redemption_request_id=request.name,
            request_fingerprint=request.request_fingerprint,
        )
        insert_record(
            TRANSACTION, customer=doc.name, transaction_type="Redeem", reference_voucher=voucher.name,
            points=-points, balance_before=balance, balance_after=balance - points,
            eligible_amount=0, transaction_date=now, idempotency_key=f"REDEEM:{request.name}",
            performed_by=frappe.session.user, description="Points redeemed for a voucher",
        )
        frappe.db.set_value(doc.doctype, doc.name, {
            "loyalty_points": balance - points,
            "loyalty_points_redeemed": (doc.loyalty_points_redeemed or 0) + points,
            "loyalty_last_updated": now,
        })
        return {"status": "Processed", "voucher": voucher_payload(voucher, include_balance=True, lock=True)}
    except frappe.QueryDeadlockError:
        raise
    except Exception:
        frappe.db.rollback(save_point=savepoint)
        raise


def redemption_status(request_id):
    request = get_request(request_id, lock=True)
    scoped_customer(request.customer, capability="canRedeem")
    existing = saved_voucher(request, lock=True)
    if existing:
        return {"status": "Processed", "voucher": voucher_payload(existing, include_balance=True)}
    if not verified_in_time(request, now_datetime()):
        return {"status": "Expired", "reason": _("Customer verification has expired.")}
    return {"status": "Pending" if request.confirmed_at else "Verified", "customer": request.customer, "reward": request.reward}
