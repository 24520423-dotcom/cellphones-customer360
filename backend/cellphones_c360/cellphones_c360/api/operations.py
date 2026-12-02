"""Current work queues and period-based activity for the native CRM Dashboard."""

from itertools import islice

import frappe
from frappe import _
from frappe.utils import cint, now_datetime

from cellphones_c360.api import analytics, social_inbox
from cellphones_c360.api.segments import UNRESOLVED_TICKET_STATES


OPEN_DEAL_TYPES = {"Open", "Ongoing", "On Hold"}
PENDING_TASKS = ("Backlog", "Todo", "In Progress")
KPI_KEYS = ("new_leads", "open_deals", "new_orders", "unread", "open_tickets", "pending_tasks",
            "receipts", "pipeline")
QUEUE_KEYS = ("unassigned_leads", "deals_follow_up", "awaiting_reply", "identity_review",
              "unconfirmed_orders", "open_tickets", "care_due")
PAGE_SIZE = 25


def _rows(doctype, fields, filters):
    required = set(fields) | {field for field, _, _ in filters}
    if not analytics._readable(doctype, required):
        return None
    return analytics._rows(doctype, list(dict.fromkeys(["name", *fields])), filters)


def _tasks(now=None, reference=None, names=None):
    filters = [("status", "in", PENDING_TASKS)]
    fields = ["title", "status", "due_date"]
    if now is not None:
        filters += [("due_date", "is", "set"), ("due_date", "<=", now)]
    if reference:
        filters.append(("reference_doctype", "=", reference))
        fields.append("reference_docname")
    if names is not None:
        filters.append(("name", "in", names))
    return _rows("CRM Task", fields, filters)


def _open_deals(now, follow_up=False, fields=("status",)):
    states = _rows("CRM Deal Status", ["type"], [("type", "in", sorted(OPEN_DEAL_TYPES))])
    if states is None:
        return None
    filters = [("status", "in", [row.name for row in states])]
    if follow_up:
        tasks = _tasks(now, "CRM Deal")
        if tasks is None:
            return None
        filters.append(("name", "in", sorted({row.reference_docname for row in tasks if row.reference_docname})))
    return _rows("CRM Deal", fields, filters)


def _inbox(unread):
    manager, allowed = social_inbox._access()
    if not allowed:
        return None
    table, _, query = social_inbox.conversation_scope(manager)
    query = query.select(table.name, table.status, table.unread_count, table.last_inbound_at, table.display_name)
    if unread:
        return query.where(table.unread_count > 0).orderby(table.name).run(as_dict=True)
    # Failed, unknown and still-sending replies do not count as a successful reply.
    message = frappe.qb.DocType(social_inbox.MESSAGE)
    query = query.left_join(message).on(
        (message.conversation == table.name) & (message.direction == "Outbound")
        & (message.delivery_status == "Sent") & (message.sent_at >= table.last_inbound_at)
    )
    return query.where((table.status != "Resolved") & table.last_inbound_at.notnull()
                       & message.name.isnull()).orderby(table.name).run(as_dict=True)


def _care_due(now):
    orders = _rows("Customer Order", ["care_task"], [("care_task", "is", "set")])
    if orders is None:
        return None
    return _tasks(now, "Customer Order", names=[row.care_task for row in orders])


def _work(key, start, end, now):
    lead = "CRM Lead"
    order = "Customer Order"
    if key == "new_leads":
        return lead, _rows(lead, ["status", "creation"], analytics._window("creation", start, end))
    if key == "unassigned_leads":
        return lead, _rows(lead, ["status", "creation"], [("lead_owner", "is", "not set"), ("converted", "=", 0)])
    if key in ("open_deals", "deals_follow_up"):
        return "CRM Deal", _open_deals(now, key == "deals_follow_up")
    if key == "pipeline":
        return "CRM Deal", _open_deals(now, fields=("status", "expected_deal_value", "currency"))
    if key == "new_orders":
        return order, _rows(order, ["order_status", "creation"], analytics._window("creation", start, end))
    if key == "unconfirmed_orders":
        return order, _rows(order, ["order_status", "creation"], [("order_status", "=", "Draft")])
    if key == "receipts":
        return order, _rows(order, ["order_status", "total_amount", "paid_at"], analytics.receipt_filters(start, end))
    if key in ("unread", "awaiting_reply"):
        return "Social Conversation", _inbox(unread=key == "unread")
    if key == "identity_review":
        source = "C360 Source Record"
        return source, _rows(source, ["processing_status", "received_at"], [("processing_status", "=", "Needs Review")])
    if key == "open_tickets":
        ticket = "Customer Support Ticket"
        return ticket, _rows(ticket, ["ticket_status", "subject", "created_date"],
                             [("ticket_status", "in", sorted(UNRESOLVED_TICKET_STATES))])
    if key == "pending_tasks":
        return "CRM Task", _tasks()
    return "CRM Task", _care_due(now)


def _metric(key, rows):
    if key == "unread":
        return sum(row.unread_count or 0 for row in rows)
    if key == "receipts":
        return analytics.receipt_value(rows)
    if key == "pipeline":
        if any(row.expected_deal_value is None or (row.expected_deal_value and row.currency != "VND") for row in rows):
            return None
        return sum(row.expected_deal_value for row in rows)
    return len(rows)


@frappe.whitelist(methods=["GET"])
def get_overview(period="30d", from_date=None, to_date=None):
    start, end = analytics.window(period, from_date, to_date)
    now = now_datetime()
    metrics = {}
    for key in dict.fromkeys(KPI_KEYS + QUEUE_KEYS):
        _, rows = _work(key, start, end, now)
        if rows is not None:
            metrics[key] = _metric(key, list(rows))
    return {"metrics": metrics, "asOf": now.isoformat()}


@frappe.whitelist(methods=["GET"])
def get_worklist(key, period="30d", from_date=None, to_date=None, page=1):
    if key not in KPI_KEYS + QUEUE_KEYS:
        frappe.throw(_("Unknown dashboard list."), frappe.ValidationError)
    start, end = analytics.window(period, from_date, to_date)
    doctype, rows = _work(key, start, end, now_datetime())
    if rows is None:
        frappe.throw(_("This work list is unavailable for your role."), frappe.PermissionError)
    page = max(1, min(10000, cint(page)))
    offset = (page - 1) * PAGE_SIZE
    batch = list(islice(rows, offset, offset + PAGE_SIZE + 1))
    return {"doctype": doctype, "items": batch[:PAGE_SIZE], "hasMore": len(batch) > PAGE_SIZE}
