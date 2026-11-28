import base64
import hashlib
import hmac
import json
import re
from datetime import datetime
from decimal import Decimal

import frappe
from frappe import _

from cellphones_c360.api.intake import process_records
from cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer import (
    lock_customer_identity_writes,
    normalize_email,
    normalize_phone,
)

ORDER = "Customer Order"
MAX_BODY = 512_000
MONEY = re.compile(r"[0-9]{1,12}(?:\.[0-9]{1,2})?")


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
        items.append({
            "product_code": sku,
            "product_name": field_text(line.get("name"), required=True),
            "quantity": quantity,
            "unit_price": float(money(line.get("total")) / quantity),
        })

    shipping = payload.get("shipping_lines", [])
    if not isinstance(shipping, list) or any(not isinstance(line, dict) for line in shipping):
        invalid()
    methods = [field_text(line.get("method_id"), required=True) for line in shipping]
    fulfillment = None
    if methods:
        pickup = all(method in {"local_pickup", "pickup_location"} for method in methods)
        fulfillment = "Pickup" if pickup else "Delivery"
    order = {
        "doctype": ORDER,
        "woocommerce_reference": reference,
        "woocommerce_grand_total": str(money(payload.get("total"))),
        "order_date": created.date().isoformat(),
        "sales_channel": "Website",
        "order_status": "Draft",
        "payment_method": "COD" if field_text(payload.get("payment_method")) == "cod" else None,
        "payment_status": "Unpaid",
        "fulfillment_method": fulfillment,
        "items": items,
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
    if topic != "order.created":
        invalid()
    intake, order = map_order(payload)

    user = frappe.conf.get("c360_woocommerce_integration_user")
    if user in (None, "", "Guest", "Administrator") or not frappe.db.get_value("User", user, "enabled"):
        frappe.throw(_("WooCommerce integration user is unavailable."), frappe.PermissionError)

    original_user = frappe.session.user
    frappe.set_user(user)
    try:
        return save_order(intake, order)
    finally:
        frappe.set_user(original_user)


def save_order(intake, order):
    frappe.has_permission(ORDER, "create", throw=True)
    lock_customer_identity_writes()
    existing = frappe.db.get_value(
        ORDER, {"woocommerce_reference": order["woocommerce_reference"]}, "name", for_update=True,
    )
    if existing:
        frappe.get_doc(ORDER, existing).check_permission("read")
        return {"status": "replay", "order": existing}

    result = process_records([intake])["items"][0]
    if result["status"] == "Needs Review":
        return {"status": "needs_review", "source_document": result["source_document"]}
    if result["status"] not in ("Created", "Linked") or not result["customer"]:
        frappe.throw(_("Customer Intake could not link the WooCommerce order."))

    doc = frappe.get_doc({**order, "customer": result["customer"]})
    doc.flags.woocommerce_import = True
    doc.insert()
    return {"status": "created", "order": doc.name}
