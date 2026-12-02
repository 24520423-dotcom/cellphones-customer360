import json
from hmac import compare_digest

import frappe
from werkzeug.wrappers import Response

from cellphones_c360.social.messenger import ACCOUNT, CHANNEL, PAGE_ID, signature, store_inbound, timestamp_from_milliseconds

MAX_BODY_BYTES = 1024 * 1024


def _response(status, body):
    return Response(body, status=status, content_type="text/plain; charset=utf-8", headers={"Cache-Control": "no-store"})


def _accounts():
    names = frappe.get_all(ACCOUNT, filters={
        "channel": CHANNEL, "is_active": 1, "is_simulation": 0,
    }, pluck="name")
    return [frappe.get_doc(ACCOUNT, name) for name in names]


def _id(value):
    return isinstance(value, str) and PAGE_ID.fullmatch(value)


def _verification_value(request, field):
    return request.args.get(f"hub.{field}") or request.headers.get(f"X-C360-Hub-{field.replace('_', '-')}", "")


def _messages(payload, allowed_pages):
    entries = payload.get("entry")
    if not isinstance(entries, list):
        return
    for entry in entries:
        if not isinstance(entry, dict) or not _id(entry.get("id")) or entry["id"] not in allowed_pages:
            continue
        page = entry["id"]
        events = entry.get("messaging")
        if not isinstance(events, list):
            continue
        for event in events:
            if not isinstance(event, dict):
                continue
            message = event.get("message")
            if not isinstance(message, dict) or message.get("is_echo"):
                continue
            sender, recipient = event.get("sender"), event.get("recipient")
            psid = sender.get("id") if isinstance(sender, dict) else None
            if not _id(psid) or psid == page or not isinstance(recipient, dict) or recipient.get("id") != page:
                continue
            mid = message.get("mid")
            timestamp = timestamp_from_milliseconds(event.get("timestamp"))
            if isinstance(mid, str) and 0 < len(mid) <= 512 and timestamp:
                yield page, psid, mid, timestamp, message


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
def facebook_webhook(**_ignored):
    request = frappe.request
    if request.method == "GET":
        supplied = _verification_value(request, "verify_token")
        challenge = _verification_value(request, "challenge")
        if _verification_value(request, "mode") != "subscribe" or not 0 < len(challenge) <= 256 or not supplied:
            return _response(403, "Forbidden")
        for account in _accounts():
            expected = account.get_password("verify_token", raise_exception=False)
            if expected and compare_digest(expected.encode(), supplied.encode()):
                return _response(200, challenge)
        return _response(403, "Forbidden")

    if request.content_length and request.content_length > MAX_BODY_BYTES:
        return _response(413, "Payload too large")
    body = request.get_data(cache=True)
    if not body or len(body) > MAX_BODY_BYTES:
        return _response(413 if body else 400, "Invalid body")
    supplied = request.headers.get("X-Hub-Signature-256", "")
    if len(supplied) != 71 or not supplied.startswith("sha256=") or not supplied.isascii():
        return _response(403, "Forbidden")

    allowed_pages = set()
    for account in _accounts():
        secret = account.get_password("app_secret", raise_exception=False)
        if secret and compare_digest(signature(secret, body), supplied):
            allowed_pages.add(account.page_id)
    if not allowed_pages:
        return _response(403, "Forbidden")

    try:
        payload = json.loads(body)
    except (UnicodeError, ValueError, RecursionError):
        return _response(400, "Invalid JSON")
    if not isinstance(payload, dict) or payload.get("object") != "page":
        return _response(404, "Unknown object")

    # Keep retries idempotent and acquire conversation locks in a consistent order.
    try:
        for page, sender, mid, timestamp, message in sorted(
            _messages(payload, allowed_pages), key=lambda row: row[:2] + (row[3], row[2]),
        ):
            store_inbound(page, sender, mid, timestamp, message)
    except Exception as error:
        frappe.db.rollback()
        frappe.logger("social_messenger").error("Webhook write failed: %s", type(error).__name__)
        return _response(503, "Please retry")
    return _response(200, "EVENT_RECEIVED")
