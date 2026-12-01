import hashlib
import hmac
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import frappe
import requests
from frappe import _
from frappe.utils import get_datetime, get_system_timezone, now_datetime

ACCOUNT = "Social Account"
CONVERSATION = "Social Conversation"
MESSAGE = "Social Message"
CHANNEL = "Facebook Messenger"
STATUSES = ("Open", "Pending", "Resolved")
PAGE_ID = re.compile(r"[0-9]{1,40}")
GRAPH_VERSION = re.compile(r"v[0-9]{1,3}\.0")
FBTRACE_ID = re.compile(r"[A-Za-z0-9_-]{10,48}")
PROFILE_FIELDS = "first_name,last_name"
MAX_TEXT = 2000


class GraphError(Exception):
    def __init__(self, uncertain=False, *, reason="rejected", http_status=None, code=None, subcode=None, fbtrace_id=None):
        self.uncertain = uncertain
        self.reason = reason
        self.http_status = http_status
        self.code = code
        self.subcode = subcode
        self.fbtrace_id = fbtrace_id
        super().__init__("Messenger Graph API request failed")

    @classmethod
    def from_response(cls, status, data):
        error = data.get("error") if isinstance(data, dict) else None
        error = error if isinstance(error, dict) else {}
        code = error.get("code") if type(error.get("code")) is int else None
        subcode = error.get("error_subcode") if type(error.get("error_subcode")) is int else None
        message = error.get("message")
        trace = error.get("fbtrace_id")
        reason = _graph_failure_reason(status, code, message.casefold() if isinstance(message, str) else "")
        return cls(uncertain=status >= 500 or 300 <= status < 400,
                   reason=reason, http_status=status, code=code, subcode=subcode,
                   fbtrace_id=trace if isinstance(trace, str) and FBTRACE_ID.fullmatch(trace) else None)

    def public_details(self, *, include_codes=False):
        messages = {
            "token_decryption": _("Meta could not decrypt the Page Access Token. Ask an administrator to generate a new token for this Page."),
            "token_invalid": _("Meta rejected the Page Access Token. Ask an administrator to check the Page connection."),
            "app_proof": _("Meta rejected the app secret proof. Ask an administrator to check that the App Secret and Page Access Token belong to the same Meta app."),
            "app_role": _("Meta restricted this request to app roles. Check that the Facebook test account has accepted its role in the Meta app."),
            "messaging_permission": _("Meta requires pages_messaging for this Page. Ask an administrator to check the Page Access Token and app permission."),
            "page_metadata_permission": _("Meta requires permission to read this Page's metadata."),
            "profile_permission": _("Meta requires Business Asset User Profile Access for this lookup. Ask an administrator to review access for this feature."),
            "profile_consent": _("Meta requires the person to interact with the Page before their profile can be read."),
            "permission": _("Meta denied this operation. Ask an administrator to check the app permissions and access for the Facebook account."),
            "recipient_unavailable": _("Meta reports that this Messenger recipient is unavailable."),
            "reply_window": _("Meta rejected the reply because the messaging window is closed. Wait for a new message from the customer."),
            "rate_limit": _("Meta temporarily limited requests to Messenger. Try again later."),
            "configuration": _("Ask an administrator to check the Messenger account credentials and Graph API version."),
            "unexpected_messenger_profile": _("Meta returned an unexpected response for this Page's Messenger profile."),
            "transport": _("Meta did not confirm the request. Check Messenger before sending the same reply again."),
        }
        fallback = messages["transport"] if self.uncertain else _("Meta rejected this Messenger request.")
        result = {"reason": self.reason, "message": messages.get(self.reason, fallback)}
        if include_codes:
            result.update(http_status=self.http_status, code=self.code, subcode=self.subcode)
            if self.fbtrace_id:
                result["fbtrace_id"] = self.fbtrace_id
        return result


def _graph_failure_reason(status, code, message):
    if status >= 500 or 300 <= status < 400:
        return "transport"
    if "appsecret_proof" in message:
        return "app_proof"
    if status == 401 or code in (102, 190):
        if "could not be decrypted" in message or "cannot parse access token" in message:
            return "token_decryption"
        return "token_invalid"
    if "development mode" in message or "no role on the app" in message or "app roles" in message:
        return "app_role"
    if "user consent" in message:
        return "profile_consent"
    if "business asset user profile access" in message:
        return "profile_permission"
    if "outside" in message and ("window" in message or "24 hour" in message):
        return "reply_window"
    if status == 429 or code in (4, 17, 32, 341, 613, 80006):
        return "rate_limit"
    if code == 551:
        return "recipient_unavailable"
    if "pages_messaging" in message:
        return "messaging_permission"
    if "pages_read_engagement" in message:
        return "page_metadata_permission"
    if status == 403 or code in (3, 10, 200, 230):
        return "permission"
    return "rejected"


def digest(*parts):
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


def signature(secret, body):
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def graph(account, method, path, *, params=None, body=None):
    token = account.get_password("access_token", raise_exception=False)
    secret = account.get_password("app_secret", raise_exception=False)
    if account.is_simulation or not token or not secret or not GRAPH_VERSION.fullmatch(account.graph_version or ""):
        raise GraphError(reason="configuration")
    query = {
        **(params or {}),
        "appsecret_proof": hmac.new(secret.encode(), token.encode(), hashlib.sha256).hexdigest(),
    }
    try:
        response = requests.request(
            method, f"https://graph.facebook.com/{account.graph_version}/{path}",
            headers={"Authorization": f"Bearer {token}"},
            params=query, json=body, timeout=(2, 5), allow_redirects=False,
        )
    except requests.RequestException:
        raise GraphError(uncertain=True, reason="transport") from None
    try:
        data = response.json()
    except ValueError:
        data = None
    if response.status_code != 200 or (isinstance(data, dict) and "error" in data):
        failure = GraphError.from_response(response.status_code, data)
        if failure.fbtrace_id in (token, secret, query["appsecret_proof"]):
            failure.fbtrace_id = None
        raise failure
    if not isinstance(data, dict):
        raise GraphError(uncertain=True, reason="transport", http_status=response.status_code)
    return data


def open_reply_window(value):
    if not value:
        return False
    zone = ZoneInfo(get_system_timezone())
    timestamp = get_datetime(value).replace(tzinfo=zone).astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    return now - timedelta(hours=24) < timestamp <= now


def timestamp_from_milliseconds(value):
    if type(value) is not int or value < 0:
        return None
    try:
        stamp = datetime.fromtimestamp(value / 1000, timezone.utc)
    except (ValueError, OSError, OverflowError):
        return None
    if stamp > datetime.now(timezone.utc):
        return None
    return stamp.astimezone(ZoneInfo(get_system_timezone())).replace(tzinfo=None)


def store_inbound(page_id, sender, mid, timestamp, message):
    conversation_id = digest(page_id, sender)
    message_id = digest(page_id, mid)
    if frappe.db.exists(MESSAGE, message_id):
        return
    # Upsert acquires the row lock even for the first concurrent webhook for this PSID.
    now = now_datetime()
    frappe.db.sql(
        """
        INSERT INTO `tabSocial Conversation`
            (name, owner, creation, modified, modified_by, social_account, external_sender_id,
             status, unread_count, received_count, docstatus, idx)
        VALUES (%s, 'Administrator', %s, %s, 'Administrator', %s, %s, 'Open', 0, 0, 0, 0)
        ON DUPLICATE KEY UPDATE name = name
        """,
        (conversation_id, now, now, page_id, sender),
    )
    conversation = frappe.get_doc(CONVERSATION, conversation_id, for_update=True)
    if frappe.db.get_value(MESSAGE, message_id, "name", for_update=True):
        return
    content = message.get("text")
    content = content[:MAX_TEXT] if isinstance(content, str) else ""
    attachments = message.get("attachments")
    types = []
    if isinstance(attachments, list):
        known = {"image", "audio", "video", "file", "location", "fallback", "template", "sticker"}
        types = [
            entry["type"] if isinstance(entry.get("type"), str) and entry["type"] in known else "other"
            for entry in attachments[:20] if isinstance(entry, dict)
        ]
    message_type = "Attachment" if types else "Text" if content else "Unsupported"
    frappe.get_doc({
        "doctype": MESSAGE,
        "conversation": conversation.name,
        "external_message_id": mid,
        "external_key": message_id,
        "direction": "Inbound",
        "message_type": message_type,
        "content": content,
        "attachment_types": ", ".join(types),
        "sent_at": timestamp,
        "delivery_status": "Received",
    }).insert(ignore_permissions=True, set_name=message_id)
    values = {
        "unread_count": conversation.unread_count + 1,
        "received_count": conversation.received_count + 1,
    }
    if not conversation.last_inbound_at or timestamp >= get_datetime(conversation.last_inbound_at):
        values["last_inbound_at"] = timestamp
        if conversation.status == "Resolved":
            values["status"] = "Open"
    if not conversation.last_message_at or timestamp >= get_datetime(conversation.last_message_at):
        values.update(last_message=content[:220] or f"[{message_type}]", last_message_at=timestamp)
    frappe.db.set_value(CONVERSATION, conversation.name, values)


def fetch_profile(conversation_id):
    conversation = frappe.get_doc(CONVERSATION, conversation_id)
    account = frappe.get_doc(ACCOUNT, conversation.social_account)
    if conversation.display_name or not account.is_active or account.is_simulation:
        return conversation.display_name
    result = graph(account, "GET", conversation.external_sender_id, params={"fields": PROFILE_FIELDS})
    display_name = " ".join(
        result[field].strip() for field in ("first_name", "last_name")
        if isinstance(result.get(field), str) and result[field].strip()
    )[:140]
    if display_name:
        frappe.db.set_value(CONVERSATION, conversation.name, "display_name", display_name, update_modified=False)
    return display_name or None
