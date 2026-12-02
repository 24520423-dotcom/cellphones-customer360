from datetime import timedelta
from uuid import UUID

import frappe
from frappe import _
from frappe.model import get_permitted_fields
from frappe.query_builder.functions import Coalesce
from frappe.utils import cint, get_datetime, now_datetime

from cellphones_c360.api.access import get_scoped_document
from cellphones_c360.api.crm_links import can_link, create_linked_lead, link_record, visible_doc
from cellphones_c360.api.timeline import iso_timestamp
from cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer import (
    lock_customer_identity_writes,
)
from cellphones_c360.permissions import CUSTOMER, MANAGEMENT_ROLES, SERVICE, TICKET
from cellphones_c360.social import website
from cellphones_c360.social.messenger import (
    ACCOUNT, CHANNEL, CONVERSATION, MAX_TEXT, MESSAGE, STATUSES as MESSENGER_STATUSES, GraphError, digest,
    fetch_profile, graph, open_reply_window,
)

LEAD = "CRM Lead"
CHANNEL_STATUSES = {CHANNEL: MESSENGER_STATUSES, website.CHANNEL: website.STATUSES}
STATUSES = set().union(*CHANNEL_STATUSES.values())
PAGE_SIZE = 30
SUMMARY_FIELDS = (
    "name", "social_account", "external_sender_id", "display_name", "assigned_to",
    "status", "last_message", "last_message_at", "unread_count",
)
MESSAGE_FIELDS = (
    "name", "direction", "message_type", "content", "attachment_types", "sent_at", "sent_by", "delivery_status",
)
SUPPORT_TYPES = ("Complaint", "Technical Support", "Other")
TICKET_PRIORITIES = ("Low", "Medium", "High", "Urgent")


def _access(user=None):
    user = user or frappe.session.user
    roles = set(frappe.get_roles(user))
    manager = user == "Administrator" or bool(MANAGEMENT_ROLES.intersection(roles))
    return manager, user != "Guest" and (manager or SERVICE in roles)


def _require_access():
    manager, allowed = _access()
    if not allowed:
        frappe.throw(_("You do not have access to Inbox."), frappe.PermissionError)
    return manager


def _missing():
    frappe.throw(_("Conversation is unavailable."), frappe.DoesNotExistError)


def _conversation(name, *, lock=False):
    manager = _require_access()
    if not isinstance(name, str) or len(name) != 64 or not frappe.db.get_value(CONVERSATION, name, "name", for_update=lock):
        _missing()
    doc = frappe.get_doc(CONVERSATION, name, for_update=lock)
    if not manager and doc.assigned_to and doc.assigned_to != frappe.session.user:
        _missing()
    return doc


def _summary(row, accounts):
    account = accounts.get(row.social_account) or {}
    channel = account.get("channel") or CHANNEL
    return {
        **{key: row.get(key) for key in SUMMARY_FIELDS},
        "external_sender_id": row.external_sender_id if channel == CHANNEL else None,
        "last_message_at": iso_timestamp(row.last_message_at),
        "account_name": account.get("account_name"),
        "is_simulation": bool(account.get("is_simulation")),
        "channel": channel,
    }


def _summaries(rows):
    names = {row.social_account for row in rows}
    accounts = {
        row.name: row for row in frappe.get_all(
            ACCOUNT, filters={"name": ("in", sorted(names))}, fields=["name", "account_name", "is_simulation", "channel"],
        )
    } if names else {}
    return [_summary(row, accounts) for row in rows]


def conversation_scope(manager):
    table = frappe.qb.DocType(CONVERSATION)
    assigned = Coalesce(table.assigned_to, "")
    query = frappe.qb.from_(table)
    if not manager:
        query = query.where(assigned.isin(["", frappe.session.user]))
    return table, assigned, query


def _list(page, manager, *, customer=None, status=None, assigned_to=None, search=None, channel=None):
    table, assigned, query = conversation_scope(manager)
    query = query.select(*(table[field] for field in SUMMARY_FIELDS))
    if assigned_to:
        query = query.where(assigned == ("" if assigned_to == "unassigned" else assigned_to))
    if customer:
        query = query.where(table.customer == customer)
    if status:
        query = query.where(table.status == status)
    if channel:
        accounts = frappe.get_all(ACCOUNT, filters={"channel": channel}, pluck="name")
        if not accounts:
            return {"items": [], "has_more": False}
        query = query.where(table.social_account.isin(accounts))
    if search:
        match = (table.display_name.like(search) | table.external_sender_id.like(search)
                 | table.contact_phone.like(search) | table.contact_email.like(search))
        if frappe.has_permission(CUSTOMER, "read"):
            readable = set(get_permitted_fields(CUSTOMER, permission_type="read"))
            fields = [field for field in ("name", "customer_name") if field in readable]
            if fields:
                names = frappe.get_list(
                    CUSTOMER, or_filters=[[field, "like", search] for field in fields], pluck="name", page_length=200,
                )
                if names:
                    match |= table.customer.isin(names)
        query = query.where(match)
    rows = query.orderby(table.last_message_at, table.name, order=frappe.qb.desc).offset(
        (max(1, cint(page)) - 1) * PAGE_SIZE,
    ).limit(PAGE_SIZE + 1).run(as_dict=True)
    return {"items": _summaries(rows[:PAGE_SIZE]), "has_more": len(rows) > PAGE_SIZE}


def _employees(manager):
    if not manager:
        return frappe.get_all("User", filters={"name": frappe.session.user}, fields=["name", "full_name"])
    members = frappe.get_all("Has Role", filters={
        "parenttype": "User", "role": ("in", sorted(MANAGEMENT_ROLES | {SERVICE})),
    }, pluck="parent")
    return frappe.get_all("User", filters={
        "name": ("in", sorted(set(members) | {"Administrator"})),
        "enabled": 1, "user_type": "System User",
    }, fields=["name", "full_name"], order_by="full_name asc, name asc")


def _linked_customer(doc):
    return visible_doc(CUSTOMER, doc.customer) if doc.customer else None


def _detail(doc, account):
    customer = _linked_customer(doc)
    lead = visible_doc(LEAD, doc.lead) if doc.lead else None
    web = account.channel == website.CHANNEL
    identity = frappe.db.get_value("C360 Source Record", doc.intake_record, "processing_status") if web and doc.intake_record else None
    active = account.is_active and not account.is_simulation
    return {
        **_summary(doc, {account.name: account}),
        "customer": {"name": customer.name, "display_name": customer.get("customer_name")} if customer else None,
        "lead": lead.name if lead else None,
        "identity_status": identity,
        "contact_phone": doc.contact_phone if web else None,
        "contact_email": doc.contact_email if web else None,
        "interested_product": doc.interested_product if web else None,
        "can_link": bool(frappe.has_permission(CUSTOMER, "read") and (
            (identity == "Needs Review" and frappe.has_permission("C360 Source Record", "write"))
            if web else (not doc.customer or customer)
        )),
        "can_create_lead": bool(
            not doc.lead and frappe.has_permission(LEAD, "create")
            and (not web or customer)
            and (not doc.customer or (customer and can_link(customer)))
        ),
        "can_create_ticket": bool(customer and frappe.has_permission(TICKET, "create")),
        "can_send": bool(active and (doc.status != "Resolved" if web else open_reply_window(doc.last_inbound_at))),
        "can_fetch_profile": bool(not web and active and not doc.display_name),
        "received_count": doc.received_count,
    }


def _message(row):
    result = {key: row.get(key) for key in MESSAGE_FIELDS}
    if row.delivery_status == "Sending" and get_datetime(row.sent_at) < now_datetime() - timedelta(seconds=30):
        result["delivery_status"] = "Unknown"
    result["sent_at"] = iso_timestamp(row.sent_at)
    return result


def _graph_failure(operation, error, *, include_codes=False):
    frappe.logger("social_messenger").warning(
        "Graph API %s failed: reason=%s http=%s code=%s subcode=%s fbtrace_id=%s",
        operation, error.reason, error.http_status, error.code, error.subcode, error.fbtrace_id,
    )
    return error.public_details(include_codes=include_codes)


def _text(value, maximum):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        frappe.throw(_("Enter text of at most {0} characters.").format(maximum))
    return value.strip()


@frappe.whitelist(methods=["GET"])
def get_access(include_employees=0):
    manager, allowed = _access()
    return {
        "can_read": allowed,
        "can_assign_any": manager,
        "employees": _employees(manager) if allowed and cint(include_employees) else [],
    }


@frappe.whitelist(methods=["GET"])
def get_conversations(search="", channel="", status="", assigned_to="", page=1):
    manager = _require_access()
    if (channel and channel not in CHANNEL_STATUSES) or (status and status not in STATUSES):
        frappe.throw(_("Invalid Inbox filter."))
    if not manager and assigned_to not in ("", "unassigned", frappe.session.user):
        frappe.throw(_("Choose an available assignee."))
    keyword = f"%{search.strip()[:140]}%" if isinstance(search, str) and search.strip() else None
    return _list(page, manager, status=status, assigned_to=assigned_to, search=keyword, channel=channel)


@frappe.whitelist(methods=["GET"])
def get_messages(conversation, before=None):
    doc = _conversation(conversation)
    message = frappe.qb.DocType(MESSAGE)
    query = frappe.qb.from_(message).select(*(message[field] for field in MESSAGE_FIELDS)).where(
        message.conversation == doc.name,
    )
    if before:
        key = frappe.db.get_value(MESSAGE, {"name": before, "conversation": doc.name}, ["name", "sent_at"], as_dict=True)
        if not key:
            frappe.throw(_("Message is unavailable."), frappe.DoesNotExistError)
        query = query.where(
            (message.sent_at < key.sent_at) | ((message.sent_at == key.sent_at) & (message.name < key.name))
        )
    rows = query.orderby(message.sent_at, message.name, order=frappe.qb.desc).limit(PAGE_SIZE + 1).run(as_dict=True)
    recent = rows[:PAGE_SIZE]
    return {
        "conversation": _detail(doc, frappe.get_doc(ACCOUNT, doc.social_account)),
        "items": [_message(row) for row in reversed(recent)],
        "before": recent[-1].name if len(rows) > PAGE_SIZE else None,
    }


@frappe.whitelist(methods=["POST"])
def mark_as_read(conversation, through):
    doc = _conversation(conversation, lock=True)
    unread = min(doc.unread_count, doc.received_count - max(0, min(doc.received_count, cint(through))))
    frappe.db.set_value(CONVERSATION, doc.name, "unread_count", unread, update_modified=False)
    return {"unread_count": unread}


@frappe.whitelist(methods=["POST"])
def assign_conversation(conversation, assigned_to=""):
    doc = _conversation(conversation, lock=True)
    manager = _access()[0]
    if not manager and assigned_to not in ("", frappe.session.user):
        frappe.throw(_("You can only assign this conversation to yourself."), frappe.PermissionError)
    if assigned_to and not any(row.name == assigned_to for row in _employees(manager)):
        frappe.throw(_("Choose an active Inbox employee."))
    values = {"assigned_to": assigned_to or None}
    if assigned_to and doc.status == "New":
        values["status"] = "Open"
    frappe.db.set_value(CONVERSATION, doc.name, values)
    return {"assigned_to": assigned_to}


@frappe.whitelist(methods=["POST"])
def update_status(conversation, status):
    doc = _conversation(conversation, lock=True)
    channel = frappe.db.get_value(ACCOUNT, doc.social_account, "channel")
    if status not in CHANNEL_STATUSES.get(channel, ()):
        frappe.throw(_("Choose a status available for this channel."))
    frappe.db.set_value(CONVERSATION, doc.name, "status", status)
    return {"status": status}


@frappe.whitelist(methods=["POST"])
def link_customer(conversation, customer, verified: bool = False, verification_reason=""):
    _require_access()
    if verified is not True:
        frappe.throw(_("Confirm the customer's identity before linking."))
    lock_customer_identity_writes()
    doc = _conversation(conversation, lock=True)
    if frappe.db.get_value(ACCOUNT, doc.social_account, "channel") == website.CHANNEL:
        from cellphones_c360.api.intake import resolve_record

        resolve_record(doc.intake_record, customer, _text(verification_reason, 1000))
        return {"customer": customer}
    if doc.customer and not _linked_customer(doc):
        frappe.throw(_("You cannot change this customer link."), frappe.PermissionError)
    target = get_scoped_document(CUSTOMER, customer, for_update=True)
    if target.get("merged_into"):
        frappe.throw(_("Choose the current customer profile."))
    if doc.lead and doc.customer and doc.customer != target.name:
        frappe.throw(_("This conversation already has a Lead linked to its customer."))
    if doc.lead and not doc.customer:
        link_record(target.name, LEAD, doc.lead)
    frappe.db.set_value(CONVERSATION, doc.name, "customer", target.name)
    return {"customer": target.name}


@frappe.whitelist(methods=["POST"])
def create_lead(conversation, first_name, last_name=""):
    _require_access()
    lock_customer_identity_writes()
    doc = _conversation(conversation, lock=True)
    frappe.has_permission(LEAD, "create", throw=True)
    if doc.lead:
        lead = visible_doc(LEAD, doc.lead)
        return {"name": lead.name if lead else None}
    web = frappe.db.get_value(ACCOUNT, doc.social_account, "channel") == website.CHANNEL
    if web and not doc.customer:
        frappe.throw(_("Verify the customer before creating a website Lead."))
    origin = "Website" if web else CHANNEL
    fields = {
        "first_name": _text(first_name, 100),
        "last_name": _text(last_name, 100) if last_name else "",
        "source": origin,
    }
    if web:
        fields.update(lead_owner=frappe.session.user, email=doc.contact_email, mobile_no=doc.contact_phone)
    if not frappe.db.exists("CRM Lead Source", origin):
        frappe.get_doc({"doctype": "CRM Lead Source", "source_name": origin}).insert(
            ignore_permissions=True, ignore_if_duplicate=True,
        )
    if doc.customer:
        name = create_linked_lead(doc.customer, fields)["name"]
    else:
        name = frappe.get_doc({"doctype": LEAD, **fields}).insert().name
    frappe.db.set_value(CONVERSATION, doc.name, "lead", name)
    return {"name": name}


@frappe.whitelist(methods=["POST"])
def create_support_ticket(conversation, subject, description, ticket_type="Other", priority="Medium"):
    _require_access()
    lock_customer_identity_writes()
    doc = _conversation(conversation, lock=True)
    frappe.has_permission(TICKET, "create", throw=True)
    if not _linked_customer(doc):
        frappe.throw(_("Link a visible Customer 360 profile before creating a ticket."))
    if ticket_type not in SUPPORT_TYPES or priority not in TICKET_PRIORITIES:
        frappe.throw(_("Invalid ticket category or priority."))
    ticket = frappe.get_doc({
        "doctype": TICKET,
        "customer": doc.customer,
        "subject": _text(subject, 140),
        "description": _text(description, 2000),
        "ticket_type": ticket_type,
        "priority": priority,
    }).insert()
    return {"name": ticket.name}


@frappe.whitelist(methods=["GET"])
def get_customer_interactions(customer, page=1):
    manager = _require_access()
    get_scoped_document(CUSTOMER, customer)
    return _list(page, manager, customer=customer)


@frappe.whitelist(methods=["POST"])
def refresh_profile(conversation):
    doc = _conversation(conversation)
    if frappe.db.get_value(ACCOUNT, doc.social_account, "channel") != CHANNEL:
        return {"display_name": doc.display_name}
    cache = frappe.cache()
    key = f"social-profile:{doc.name}"
    if doc.display_name or cache.get_value(key):
        return {"display_name": doc.display_name}
    cache.set_value(key, 1, expires_in_sec=60)
    try:
        return {"display_name": fetch_profile(doc.name)}
    except GraphError as error:
        return {"display_name": None, "failure": _graph_failure("profile", error, include_codes=_access()[0])}


@frappe.whitelist(methods=["POST"])
def check_connection(account):
    account = frappe.get_doc(ACCOUNT, account)
    account.check_permission("write")
    if not account.is_active or account.is_simulation:
        return {"status": account.connection_status}
    if account.channel == website.CHANNEL:
        key = frappe.conf.get("c360_chat_secret")
        return {"status": "Configured" if isinstance(key, str) and len(key) >= 40 else "Error"}
    result = {}
    try:
        profile = graph(account, "GET", f"{account.page_id}/messenger_profile", params={"fields": "get_started"})
        if not isinstance(profile.get("data"), list):
            raise GraphError(reason="unexpected_messenger_profile")
        result["status"] = "Connected"
    except GraphError as error:
        result = {"status": "Error", "failure": _graph_failure("connection", error, include_codes=True)}
    frappe.db.set_value(ACCOUNT, account.name, "connection_status", result["status"])
    return result


@frappe.whitelist(methods=["POST"])
def send_message(conversation, content, request_id):
    doc = _conversation(conversation, lock=True)
    content = _text(content, MAX_TEXT)
    try:
        request_id = str(UUID(request_id))
    except (AttributeError, ValueError, TypeError):
        frappe.throw(_("Invalid message request ID."))
    name = digest(doc.name, frappe.session.user, request_id)
    previous = frappe.db.get_value(MESSAGE, name, MESSAGE_FIELDS, as_dict=True, for_update=True)
    if previous:
        if previous.content != content:
            frappe.throw(_("This message request has already been used."))
        return _message(previous)

    account = frappe.get_doc(ACCOUNT, doc.social_account)
    if account.channel == website.CHANNEL:
        if not account.is_active or doc.status == "Resolved":
            frappe.throw(_("Open the website conversation before replying."))
        website.append_text(doc, name, _text(content, website.MAX_TEXT), inbound=False)
        return _message(frappe.db.get_value(MESSAGE, name, MESSAGE_FIELDS, as_dict=True))

    if not account.is_active or account.is_simulation:
        frappe.throw(_("This Messenger account cannot send messages."))
    if not open_reply_window(doc.last_inbound_at):
        frappe.throw(_("The Messenger 24-hour reply window is closed."))

    sent_at = now_datetime()
    frappe.get_doc({
        "doctype": MESSAGE,
        "conversation": doc.name,
        "direction": "Outbound",
        "message_type": "Text",
        "content": content,
        "sent_at": sent_at,
        "sent_by": frappe.session.user,
        "delivery_status": "Sending",
    }).insert(ignore_permissions=True, set_name=name)
    # Persist the idempotency key before calling Meta. A replay cannot send twice.
    frappe.db.commit()

    values = {"delivery_status": "Unknown"}
    failure = None
    try:
        response = graph(account, "POST", f"{account.page_id}/messages", body={
            "recipient": {"id": doc.external_sender_id},
            "messaging_type": "RESPONSE",
            "message": {"text": content},
        })
        mid = response.get("message_id")
        if isinstance(mid, str) and 0 < len(mid) <= 512:
            values.update(delivery_status="Sent", external_message_id=mid, external_key=digest(account.page_id, mid))
    except GraphError as error:
        failure = _graph_failure("send", error, include_codes=_access()[0])
        if not error.uncertain:
            values["delivery_status"] = "Failed"

    current = frappe.get_doc(CONVERSATION, doc.name, for_update=True)
    frappe.db.set_value(MESSAGE, name, values)
    if values["delivery_status"] == "Sent" and (
        not current.last_message_at or sent_at >= get_datetime(current.last_message_at)
    ):
        frappe.db.set_value(CONVERSATION, doc.name, {"last_message": content[:220], "last_message_at": sent_at})
    result = _message(frappe.db.get_value(MESSAGE, name, MESSAGE_FIELDS, as_dict=True))
    if failure:
        result["failure"] = failure
    return result
