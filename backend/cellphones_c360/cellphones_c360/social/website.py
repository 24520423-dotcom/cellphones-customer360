import re

import frappe
from frappe import _
from frappe.utils import now_datetime

from cellphones_c360.api.timeline import iso_timestamp
from cellphones_c360.social.messenger import ACCOUNT, CONVERSATION, MESSAGE, digest

CHANNEL = "Website Live Chat"
ACCOUNT_KEY = "website-c360-mobile"
SOURCE_PREFIX = "website-chat:"
STATUSES = ("New", "Open", "Resolved")
MAX_TEXT = 1500
TOKEN = re.compile(r"[a-f0-9]{64}")


def account_name():
    return frappe.db.get_value(ACCOUNT, {"channel": CHANNEL, "page_id": ACCOUNT_KEY, "is_active": 1}, "name")


def conversation_name(token):
    return digest(ACCOUNT_KEY, token)


def append_text(doc, name, content, *, inbound):
    direction = "Inbound" if inbound else "Outbound"
    previous = frappe.db.get_value(MESSAGE, name, ["content", "direction"], as_dict=True, for_update=True)
    if previous:
        if previous.content != content or previous.direction != direction:
            frappe.throw(_("This message request has already been used."))
        return name

    sent_at = now_datetime()
    frappe.get_doc({
        "doctype": MESSAGE, "conversation": doc.name, "direction": direction,
        "message_type": "Text", "content": content, "sent_at": sent_at,
        "sent_by": None if inbound else frappe.session.user,
        "delivery_status": "Received" if inbound else "Sent",
    }).insert(ignore_permissions=True, set_name=name)
    values = {"last_message_at": sent_at, "last_message": content[:220]}
    if inbound:
        values.update(last_inbound_at=sent_at, unread_count=doc.unread_count + 1, received_count=doc.received_count + 1)
    if (inbound and doc.status == "Resolved") or (not inbound and doc.status == "New"):
        values["status"] = "Open"
    frappe.db.set_value(CONVERSATION, doc.name, values)
    return name


def history(doc, before=None):
    table = frappe.qb.DocType(MESSAGE)
    messages = frappe.qb.from_(table).select(table.name, table.direction, table.content, table.sent_at).where(
        (table.conversation == doc.name) & (table.message_type == "Text")
    )
    if before:
        edge = frappe.db.get_value(MESSAGE, {"name": before, "conversation": doc.name}, "sent_at")
        if not edge:
            frappe.throw(_("Message is unavailable."), frappe.DoesNotExistError)
        messages = messages.where((table.sent_at < edge) | ((table.sent_at == edge) & (table.name < before)))
    rows = messages.orderby(table.sent_at, table.name, order=frappe.qb.desc).limit(51).run(as_dict=True)
    recent = rows[:50]
    return {
        "status": doc.status,
        "before": recent[-1].name if len(rows) > 50 else None,
        "messages": [
            {"id": row.name, "sender": "Customer" if row.direction == "Inbound" else "Agent",
             "content": row.content, "sent_at": iso_timestamp(row.sent_at)}
            for row in reversed(recent)
        ],
    }


def sync_intake_link(record):
    if record.source_channel != "Website" or not (record.source_record_id or "").startswith(SOURCE_PREFIX):
        return
    if not frappe.get_meta(CONVERSATION).has_field("intake_record"):
        return
    name = frappe.db.get_value(CONVERSATION, {"intake_record": record.name}, "name", for_update=True)
    if name:
        frappe.db.set_value(CONVERSATION, name, "customer", record.customer)
