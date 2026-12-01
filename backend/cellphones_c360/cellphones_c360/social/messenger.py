import hashlib
import hmac
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import frappe
import requests
from frappe.utils import get_datetime, get_system_timezone, now_datetime

ACCOUNT = "Social Account"
CONVERSATION = "Social Conversation"
MESSAGE = "Social Message"
CHANNEL = "Facebook Messenger"
STATUSES = ("Open", "Pending", "Resolved")
PAGE_ID = re.compile(r"[0-9]{1,40}")
GRAPH_VERSION = re.compile(r"v[0-9]{1,3}\.0")
PROFILE_FIELDS = "first_name,last_name"
MAX_TEXT = 2000


class GraphError(Exception):
    def __init__(self, uncertain=False):
        self.uncertain = uncertain
        super().__init__("Messenger Graph API request failed")


def digest(*parts):
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


def signature(secret, body):
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def graph(account, method, path, *, params=None, body=None):
    token = account.get_password("access_token", raise_exception=False)
    secret = account.get_password("app_secret", raise_exception=False)
    if account.is_simulation or not token or not secret or not GRAPH_VERSION.fullmatch(account.graph_version or ""):
        raise GraphError()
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
        if response.status_code != 200:
            raise GraphError(uncertain=response.status_code >= 500)
        data = response.json()
    except (requests.RequestException, ValueError):
        raise GraphError(uncertain=True) from None
    if not isinstance(data, dict):
        raise GraphError(uncertain=True)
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
    try:
        result = graph(account, "GET", conversation.external_sender_id, params={"fields": PROFILE_FIELDS})
    except GraphError:
        return None
    display_name = " ".join(
        result[field].strip() for field in ("first_name", "last_name")
        if isinstance(result.get(field), str) and result[field].strip()
    )[:140]
    if display_name:
        frappe.db.set_value(CONVERSATION, conversation.name, "display_name", display_name, update_modified=False)
    return display_name or None
