import base64
import hmac
import json
import time
from uuid import UUID

import frappe
from frappe import _

from cellphones_c360.api.intake import process_records
from cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer import lock_customer_identity_writes
from cellphones_c360.social.messenger import CONVERSATION, digest
from cellphones_c360.social.website import (
    MAX_TEXT, SOURCE_PREFIX, TOKEN, account_name, append_text, conversation_name, history,
)

MAX_BODY = 12_000
ROLE = "C360 Website Form Integration"


def _deny():
    frappe.throw(_("The chat session is unavailable."), frappe.PermissionError)


def _authenticate():
    request = frappe.request
    secret = frappe.conf.get("c360_chat_secret")
    if not isinstance(secret, str) or len(secret) < 40 or request.mimetype != "application/json":
        _deny()
    if request.content_length and request.content_length > MAX_BODY:
        _deny()
    raw = request.get_data()
    timestamp = request.headers.get("X-C360-Timestamp", "")
    signature = request.headers.get("X-C360-Signature", "")
    if not raw or len(raw) > MAX_BODY or not (timestamp.isascii() and timestamp.isdecimal() and len(timestamp) <= 12):
        _deny()
    if abs(int(time.time()) - int(timestamp)) > 300 or not signature.isascii():
        _deny()
    expected = base64.b64encode(hmac.digest(secret.encode(), timestamp.encode() + b"." + raw, "sha256"))
    if not hmac.compare_digest(expected, signature.encode()):
        _deny()
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        _deny()
    if not isinstance(payload, dict):
        _deny()
    return payload


def _text(data, key, maximum, required=False):
    value = data.get(key, "")
    if not isinstance(value, str) or len(value.strip()) > maximum or (required and not value.strip()):
        frappe.throw(_("Invalid chat field: {0}").format(key))
    return value.strip()


def _request_id(data):
    try:
        return str(UUID(_text(data, "request_id", 36, required=True)))
    except ValueError:
        frappe.throw(_("Invalid message request ID."))


def _open(data, name, account):
    customer_name = _text(data, "customer_name", 140, required=True)
    phone = _text(data, "phone_number", 32, required=True)
    email = _text(data, "email", 140)
    product = _text(data, "interested_product", 140)
    content = _text(data, "content", MAX_TEXT, required=True)
    request_id = _request_id(data)
    username = frappe.conf.get("c360_chat_integration_user") or frappe.conf.get("c360_consultation_integration_user")
    if not username or not frappe.db.get_value("User", username, "enabled") or ROLE not in frappe.get_roles(username):
        _deny()

    previous = frappe.session.user
    frappe.set_user(username)
    try:
        lock_customer_identity_writes()
        if frappe.db.get_value(CONVERSATION, name, "name", for_update=True):
            return history(frappe.get_doc(CONVERSATION, name, for_update=True))

        result = process_records([{
            "source_channel": "Website", "source_record_id": SOURCE_PREFIX + name,
            "customer_name": customer_name, "phone_number": phone, "email": email,
        }])["items"][0]
        if result["status"] not in ("Created", "Linked", "Needs Review"):
            frappe.throw(_("Enter valid contact information."))
        intake = frappe.get_doc("C360 Source Record", result["source_document"])
        doc = frappe.get_doc({
            "doctype": CONVERSATION, "social_account": account,
            "external_sender_id": name, "display_name": intake.customer_name,
            "contact_phone": intake.phone_number, "contact_email": intake.email,
            "interested_product": product, "intake_record": intake.name,
            "customer": result.get("customer"), "status": "New",
            "received_count": 0, "unread_count": 0,
        }).insert(ignore_permissions=True, set_name=name)
        if doc.name != name:
            frappe.throw(_("The chat could not be opened."))
        append_text(doc, digest(name, "visitor", request_id), content, inbound=True)
        return history(frappe.get_doc(CONVERSATION, doc.name))
    finally:
        frappe.set_user(previous)


@frappe.whitelist(allow_guest=True, methods=["POST"])
def bridge(**_ignored):
    data = _authenticate()
    token = _text(data, "token", 64, required=True)
    operation = _text(data, "action", 10, required=True)
    if not TOKEN.fullmatch(token) or operation not in ("open", "poll", "send"):
        _deny()
    account = account_name()
    if not account:
        _deny()
    name = conversation_name(token)
    if operation == "open":
        return _open(data, name, account)
    if not frappe.db.get_value(CONVERSATION, {"name": name, "social_account": account}, "name", for_update=operation == "send"):
        if operation == "poll" and not data.get("before"):
            return {"status": "Not Started", "messages": [], "before": None}
        _deny()
    doc = frappe.get_doc(CONVERSATION, name, for_update=operation == "send")
    if operation == "send":
        content = _text(data, "content", MAX_TEXT, required=True)
        append_text(doc, digest(name, "visitor", _request_id(data)), content, inbound=True)
        doc = frappe.get_doc(CONVERSATION, name)
    return history(doc, _text(data, "before", 64))
