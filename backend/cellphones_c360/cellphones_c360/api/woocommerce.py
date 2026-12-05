import base64
import hashlib
import hmac
import json
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

import frappe
from frappe import _

from cellphones_c360.api.access import get_scoped_document
from cellphones_c360.api.intake import CUSTOMER, DOCTYPE as SOURCE, _process_records
from cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer import (
    lock_customer_identity_writes,
    normalize_email,
    normalize_phone,
)

ORDER = "Customer Order"
PENDING = "C360 Pending Order"
REFERENCE = re.compile(r"woocommerce:[1-9][0-9]{0,18}")
LINKED = ("Created", "Linked")
MAX_BODY = 512_000
MONEY = re.compile(r"[0-9]{1,12}(?:\.[0-9]{1,2})?")
WOO_STATUS = re.compile(r"[a-z0-9][a-z0-9-]{0,69}")
PAYMENT_METHODS = {"cod": "COD", "bacs": "Direct"}
STATUS_SEQUENCE = {
    "pending": 0, "on-hold": 1, "processing": 2, "completed": 3,
    "cancelled": 4, "refunded": 5,
}


def invalid():
    frappe.throw(_("Invalid WooCommerce order payload."))


def field_text(value, required=False):
    if value is None:
        value = ""
    if not isinstance(value, str) or len(value) > 140:
        invalid()
    value = value.strip()
    if required and not value:
        invalid()
    return value


def money(value):
    if not isinstance(value, str) or not MONEY.fullmatch(value):
        invalid()
    return Decimal(value)


def source_time(value):
    if not value:
        return None
    try:
        timestamp = datetime.fromisoformat(field_text(value))
    except ValueError:
        invalid()
    if timestamp.tzinfo is not None:
        timestamp = timestamp.astimezone(timezone.utc).replace(tzinfo=None)
    return timestamp.isoformat(sep=" ", timespec="seconds")


def source_fields(payload, created, method):
    status = field_text(payload.get("status"))
    if status and not WOO_STATUS.fullmatch(status):
        invalid()
    confirmed = payload.get("c360_payment_confirmed", False)
    if type(confirmed) is not bool:
        invalid()
    if status == "refunded":
        payment = "Refunded"
    elif confirmed:
        payment = "Paid"
    else:
        payment = "Unpaid"
    return {
        "woocommerce_status": status or None,
        "woocommerce_payment_status": payment,
        "woocommerce_payment_method": method or None,
        "woocommerce_created_at": source_time(payload.get("date_created_gmt")) or (
            source_time(created.isoformat()) if created.tzinfo is not None else None
        ),
        "woocommerce_modified_at": source_time(payload.get("date_modified_gmt")),
    }


def map_order(payload):
    order_id = payload.get("id")
    if type(order_id) is not int or not 0 < order_id <= 2**63 - 1 or payload.get("currency") != "VND":
        invalid()

    billing = payload.get("billing")
    lines = payload.get("line_items")
    if not isinstance(billing, dict) or not isinstance(lines, list) or not 1 <= len(lines) <= 500:
        invalid()
    name = " ".join(filter(None, (field_text(billing.get(key)) for key in ("first_name", "last_name"))))
    name = field_text(name, required=True)
    phone = normalize_phone(field_text(billing.get("phone")))
    email = normalize_email(field_text(billing.get("email")))
    if not (phone or email):
        invalid()

    try:
        created = datetime.fromisoformat(field_text(payload.get("date_created"), required=True))
    except ValueError:
        invalid()
    reference = f"woocommerce:{order_id}"
    intake = {
        "source_channel": "Website",
        "source_record_id": reference,
        "customer_name": name,
        "phone_number": phone,
        "email": email,
        "received_at": created.isoformat(),
    }
    items = []
    merchandise_net = Decimal(0)
    for line in lines:
        if not isinstance(line, dict):
            invalid()
        quantity = line.get("quantity")
        if type(quantity) is not int or not 1 <= quantity <= 1_000_000:
            invalid()
        sku = field_text(line.get("sku"))
        product_id = line.get("product_id")
        if not sku and type(product_id) is int and product_id > 0:
            sku = str(product_id)
        line_total = money(line.get("total"))
        merchandise_net += line_total
        items.append({
            "product_code": sku,
            "product_name": field_text(line.get("name"), required=True),
            "quantity": quantity,
            "unit_price": float(line_total / quantity),
            "amount": str(line_total),
        })

    shipping = payload.get("shipping_lines", [])
    if not isinstance(shipping, list) or any(not isinstance(line, dict) for line in shipping):
        invalid()
    methods = [field_text(line.get("method_id"), required=True) for line in shipping]
    fulfillment = None
    if methods:
        pickup = all(method in {"local_pickup", "pickup_location"} for method in methods)
        fulfillment = "Pickup" if pickup else "Delivery"
    method = field_text(payload.get("payment_method"))
    order = {
        "doctype": ORDER,
        "woocommerce_reference": reference,
        "woocommerce_grand_total": str(money(payload.get("total"))),
        "loyalty_woocommerce_net": str(merchandise_net),
        "order_date": created.date().isoformat(),
        "sales_channel": "Website",
        "order_status": "Draft",
        "payment_method": PAYMENT_METHODS.get(method),
        "payment_status": "Unpaid",
        "fulfillment_method": fulfillment,
        "items": items,
        **source_fields(payload, created, method),
    }
    return intake, order


def signature_matches(raw, secret, received):
    expected = base64.b64encode(hmac.digest(secret.encode("utf-8"), raw, hashlib.sha256))
    return hmac.compare_digest(expected, received.encode("utf-8"))


@frappe.whitelist(allow_guest=True, methods=["POST"])
def order_created():
    request = frappe.request
    if request.content_length and request.content_length > MAX_BODY:
        invalid()
    raw = request.get_data()
    if len(raw) > MAX_BODY:
        invalid()
    secret = frappe.conf.get("c360_woocommerce_webhook_secret")
    signature = request.headers.get("X-WC-Webhook-Signature", "")
    if not isinstance(secret, str) or not secret or not signature_matches(raw, secret, signature):
        frappe.throw(_("Invalid WooCommerce webhook signature."), frappe.PermissionError)
    if request.mimetype != "application/json":
        invalid()
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        invalid()
    if not isinstance(payload, dict):
        invalid()

    topic = request.headers.get("X-WC-Webhook-Topic")
    if topic == "c360.ping" and payload == {"ping": True}:
        return {"status": "ok"}
    if topic not in ("order.created", "order.updated"):
        invalid()
    intake, order = map_order(payload)
    if topic == "order.updated" and not (order["woocommerce_modified_at"] and order["woocommerce_status"]):
        invalid()

    with as_integration_user():
        return save_order(intake, order)


@contextmanager
def as_integration_user():
    user = integration_user()
    session = frappe.session
    if session.user == user:
        yield
        return

    previous = session.user, session.sid, session.data, frappe.local.form_dict
    frappe.set_user(user)
    try:
        yield
    finally:
        original_user, sid, data, form_dict = previous
        frappe.set_user(original_user)
        session.sid = sid
        session.data = data
        frappe.local.form_dict = form_dict


def integration_user():
    user = frappe.conf.get("c360_woocommerce_integration_user")
    if user in (None, "", "Guest", "Administrator") or not frappe.db.get_value("User", user, "enabled"):
        frappe.throw(_("WooCommerce integration user is unavailable."), frappe.PermissionError)
    return user


def save_order(intake, order):
    lock_customer_identity_writes()
    reference = order["woocommerce_reference"]
    existing = order_name(reference, for_update=True)
    if existing:
        doc = frappe.get_doc(ORDER, existing, for_update=True)
        doc.check_permission("read")
        result = replay_or_update(doc, order)
        if result["status"] != "stale":
            capture_legacy_merchandise(doc, order)
        return result

    result = _process_records([intake], signed_woocommerce=True)["items"][0]
    source = frappe.get_doc(SOURCE, result["source_document"], for_update=True)
    pending = store_pending(source, order)
    if source.processing_status == "Needs Review":
        return {"status": "needs_review", "source_document": source.name}
    if source.processing_status not in LINKED or not source.customer:
        pending.db_set({"sync_status": "Failed", "last_error": "identity"})
        return {"status": "failed", "source_document": source.name}

    result = process_pending(source, pending)
    if result["order"]:
        return {"status": "created", "order": result["order"]}
    return {"status": "failed", "source_document": source.name}


def order_name(reference, *, for_update=False):
    return frappe.db.get_value(ORDER, {"woocommerce_reference": reference}, "name", for_update=for_update)


def load_pending(reference):
    if frappe.db.get_value(PENDING, reference, "name", for_update=True):
        return frappe.get_doc(PENDING, reference, for_update=True)


def store_pending(source, order):
    reference = order["woocommerce_reference"]
    pending = load_pending(reference)
    if not pending:
        from cellphones_c360.cellphones_customer_360.doctype.c360_pending_order.c360_pending_order import SIGNED_WEBHOOK

        pending = frappe.get_doc({
            "doctype": PENDING,
            "woocommerce_reference": reference,
            "source_record": source.name,
            "order_data": json.dumps(order, ensure_ascii=False),
            "sync_status": "Awaiting Identity",
        })
        # The queue is internal. Only the signed webhook can insert its validated data.
        pending.flags.signed_woocommerce = SIGNED_WEBHOOK
        return pending.insert(ignore_permissions=True)

    current = json.loads(pending.order_data)
    status, updates = source_updates(current, order)
    if status == "updated":
        # When dates tie, accept source state progression only. Keep the captured order details.
        snapshot = order if current["woocommerce_modified_at"] != order["woocommerce_modified_at"] else current
        pending.db_set("order_data", json.dumps({**snapshot, **updates}, ensure_ascii=False))
    return pending


def process_pending(source, pending):
    if pending.source_record != source.name or not source.customer or source.processing_status not in LINKED:
        frappe.throw(_("A verified WooCommerce source record is required."), frappe.PermissionError)

    savepoint = "c360_woocommerce_order"
    frappe.db.savepoint(savepoint)
    attempts = (pending.attempts or 0) + 1
    try:
        with as_integration_user():
            source.check_permission("read")
            target = get_scoped_document(CUSTOMER, source.customer, for_update=True)
            if target.get("merged_into"):
                frappe.throw(_("Choose the current customer profile. This profile was merged."))

            existing = order_name(pending.woocommerce_reference, for_update=True)
            if existing:
                doc = get_scoped_document(ORDER, existing, for_update=True)
                if doc.customer != target.name:
                    frappe.throw(_("The WooCommerce reference is already linked to a different customer."))
            else:
                order = json.loads(pending.order_data)
                doc = frappe.get_doc({**order, "customer": target.name})
                doc.flags.woocommerce_import = True
                doc.insert()
            pending.db_set({
                "sync_status": "Synced", "customer_order": doc.name, "last_error": None, "attempts": attempts,
            })
            return {"order_sync_status": "Synced", "order": doc.name}
    except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
        # A database transaction may have been invalidated. Let the request fail rather than acknowledge it.
        raise
    except Exception as exc:
        frappe.db.rollback(save_point=savepoint)
        frappe.clear_messages()
        if isinstance(exc, (frappe.PermissionError, frappe.DoesNotExistError)):
            error = "permission"
        elif isinstance(exc, frappe.ValidationError):
            error = "validation"
        else:
            error = "processing"
            frappe.logger("woocommerce").error(
                "WooCommerce order %s could not be saved (%s)", pending.woocommerce_reference, type(exc).__name__,
            )
        pending.db_set({"sync_status": "Failed", "last_error": error, "attempts": attempts})
        return {"order_sync_status": "Failed", "order": None, "order_sync_error": error_message(error)}


def error_message(error):
    return {
        "identity": _("Customer Intake could not link the WooCommerce source record."),
        "permission": _("The WooCommerce integration user could not access or create the order."),
        "validation": _("Customer Order validation failed. Check the order configuration before retrying."),
        "processing": _("Customer Order could not be saved. Check the integration log before retrying."),
    }.get(error)


def is_woocommerce_source(source):
    return source.source_channel == "Website" and REFERENCE.fullmatch(source.source_record_id or "")


def visible_order(name):
    return name if name and frappe.has_permission(ORDER, "read", doc=name) else None


def sync_result(source):
    pending = frappe.db.get_value(
        PENDING, {"name": source.source_record_id, "source_record": source.name},
        ["sync_status", "customer_order", "last_error"], as_dict=True,
    )
    if pending:
        return {
            "order_sync_status": pending.sync_status,
            "order": visible_order(pending.customer_order),
            "order_sync_error": error_message(pending.last_error),
        }
    existing = order_name(source.source_record_id)
    return {"order_sync_status": "Synced" if existing else "Awaiting Webhook", "order": visible_order(existing)}


def complete_reviewed_order(source):
    if not is_woocommerce_source(source):
        return {}
    pending = load_pending(source.source_record_id)
    if not pending or pending.sync_status == "Synced":
        return sync_result(source)
    result = process_pending(source, pending)
    result["order"] = visible_order(result["order"])
    return result


@frappe.whitelist(methods=["GET"])
def pending_order_status(source_document):
    source = get_scoped_document(SOURCE, source_document)
    if not is_woocommerce_source(source):
        frappe.throw(_("The WooCommerce source record is unavailable."), frappe.DoesNotExistError)
    customer = get_scoped_document(CUSTOMER, source.customer) if source.customer else None
    result = sync_result(source)
    result["can_retry"] = bool(
        result["order_sync_status"] == "Failed" and source.processing_status in LINKED
        and customer and not customer.get("merged_into") and source.has_permission("write")
        and customer.has_permission("write")
    )
    return result


@frappe.whitelist(methods=["POST"])
def retry_pending_order(source_document):
    lock_customer_identity_writes()
    source = get_scoped_document(SOURCE, source_document, for_update=True)
    source.check_permission("write")
    if not is_woocommerce_source(source) or source.processing_status not in LINKED or not source.customer:
        frappe.throw(_("A verified WooCommerce source record is required."), frappe.PermissionError)
    customer = get_scoped_document(CUSTOMER, source.customer, for_update=True)
    customer.check_permission("write")
    if customer.get("merged_into"):
        frappe.throw(_("Choose the current customer profile. This profile was merged."))
    return complete_reviewed_order(source)


def source_updates(current, order):
    received = order["woocommerce_modified_at"]
    modified = current.get("woocommerce_modified_at")
    modified = source_time(str(modified)) if modified else None
    if not received:
        return ("stale" if modified else "replay"), {}
    if modified and received < modified:
        return "stale", {}

    status = current.get("woocommerce_status")
    payment = current.get("woocommerce_payment_status")
    updates = {
        "woocommerce_status": order["woocommerce_status"] or status,
        "woocommerce_payment_status": order["woocommerce_payment_status"],
        "woocommerce_payment_method": order["woocommerce_payment_method"] or current.get("woocommerce_payment_method"),
        "woocommerce_created_at": current.get("woocommerce_created_at") or order["woocommerce_created_at"],
        "woocommerce_modified_at": received,
    }
    if payment == "Refunded" or (payment == "Paid" and updates["woocommerce_payment_status"] == "Unpaid"):
        updates["woocommerce_payment_status"] = payment
    if modified == received:
        old_method = current.get("woocommerce_payment_method")
        new_status = updates["woocommerce_status"]
        status_regressed = new_status != status and STATUS_SEQUENCE.get(new_status, -1) <= STATUS_SEQUENCE.get(status, -1)
        if status_regressed:
            updates["woocommerce_status"] = status
        if old_method and old_method != updates["woocommerce_payment_method"]:
            # Same-second deliveries cannot associate a payment with a different captured method.
            updates["woocommerce_payment_method"] = old_method
            if updates["woocommerce_payment_status"] != "Refunded":
                updates["woocommerce_payment_status"] = payment
        if (updates["woocommerce_status"], updates["woocommerce_payment_status"], updates["woocommerce_payment_method"]) == (
            status, payment, old_method
        ):
            return ("stale" if status_regressed else "replay"), {}

    return "updated", updates


def replay_or_update(doc, order):
    status, updates = source_updates(doc, order)
    if updates:
        # A signed delivery can only update source fields of the readable WooCommerce order.
        frappe.db.set_value(ORDER, doc.name, updates)
    return {"status": status, "order": doc.name}


def capture_legacy_merchandise(doc, order):
    # A signed replay may complete the amount metadata of an older import.
    # It never changes its order state, lines or previously captured amount.
    items = getattr(doc, "items", None)
    if not items or doc.loyalty_woocommerce_net or len(items) != len(order["items"]):
        return
    if doc.woocommerce_grand_total is None or Decimal(str(doc.woocommerce_grand_total)) != Decimal(order["woocommerce_grand_total"]):
        return

    def signature(line):
        price = Decimal(str(line.get("unit_price"))).quantize(Decimal("0.000000001"))
        return line.get("product_code") or "", line.get("product_name"), line.get("quantity"), price

    try:
        matches = all(signature(stored) == signature(source) for stored, source in zip(items, order["items"]))
    except (InvalidOperation, TypeError, ValueError):
        return
    if matches:
        frappe.db.set_value(ORDER, doc.name, "loyalty_woocommerce_net", order["loyalty_woocommerce_net"])
