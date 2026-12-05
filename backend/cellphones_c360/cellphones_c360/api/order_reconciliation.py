import json
from hashlib import sha256

import frappe
from frappe import _
from frappe.model import get_permitted_fields

from cellphones_c360.api.access import get_scoped_document
from cellphones_c360.api.woocommerce import PAYMENT_METHODS, REFERENCE
from cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer import lock_customer_identity_writes
from cellphones_c360.permissions import ORDER, is_operations_order_editor

SOURCE_FIELDS = (
    "woocommerce_status", "woocommerce_payment_status", "woocommerce_payment_method", "woocommerce_modified_at",
    "woocommerce_created_at",
)
CRM_FIELDS = ("order_status", "payment_status", "payment_method", "fulfillment_method", "fulfillment_status")
RECONCILIATION_FIELDS = ("woocommerce_reference", *SOURCE_FIELDS, *CRM_FIELDS)
KNOWN_WOO_STATUSES = {"pending", "on-hold", "processing", "completed", "cancelled", "refunded", "failed", "checkout-draft"}
NO_ACTION = "No Action Required"
NEEDS_REVIEW = "Needs Reconciliation"
CONFLICT = "Conflict"
RECONCILED = "Reconciled"
ATTENTION = (NEEDS_REVIEW, CONFLICT)
AUDIT_KEY = "c360_woocommerce_reconciliation"
CHANGES = {"payment": ("payment_status", "Paid"), "cancellation": ("order_status", "Cancelled"),
           "refund": ("payment_status", "Refunded")}
ACTIONS = (*CHANGES, "review")


def can_read_fields(readable):
    return set(RECONCILIATION_FIELDS).issubset(readable)


def snapshot(order):
    return {
        "reference": order.get("woocommerce_reference"),
        "source": {key.removeprefix("woocommerce_"): str(order.get(key) or "") for key in SOURCE_FIELDS},
        "crm": {key: order.get(key) or "" for key in CRM_FIELDS},
    }


def assess(state):
    from cellphones_c360.cellphones_customer_360.doctype.customer_order.customer_order import ORDER_TRANSITIONS

    woo, crm = state["source"], state["crm"]
    source_status, source_payment = woo["status"], woo["payment_status"]
    crm_status, crm_payment = crm["order_status"], crm["payment_status"]
    if source_payment == "Refunded":
        if crm_payment == "Refunded":
            return NO_ACTION, None, _("The full refund is recorded in both systems.")
        if crm_payment == "Paid":
            return NEEDS_REVIEW, "refund", _("Verify the full refund and record it in CRM.")
        return CONFLICT, "review", _("WooCommerce reports a refund without a recorded CRM payment. Review the evidence and record the outcome.")
    if crm_payment == "Refunded":
        return NEEDS_REVIEW, "review", _("CRM has recorded a refund. Verify the WooCommerce status separately.")
    if source_status not in KNOWN_WOO_STATUSES or source_payment not in {"Unpaid", "Paid"}:
        return CONFLICT, "review", _("The WooCommerce status or payment evidence needs manual review.")
    if source_status == "cancelled":
        if "Paid" in (source_payment, crm_payment):
            return CONFLICT, "review", _("Review the refund obligation before cancelling an order with a recorded payment.")
        if crm_status == "Cancelled":
            return NO_ACTION, None, _("The order is cancelled in both systems.")
        if "Cancelled" in ORDER_TRANSITIONS.get(crm_status, ()) and crm_payment in {"Unpaid", "Pending"}:
            return NEEDS_REVIEW, "cancellation", _("Verify the unpaid cancellation before recording it in CRM.")
        return CONFLICT, "review", _("This order cannot be cancelled in CRM. Review the after-sales workflow.")
    if source_payment == "Paid":
        if crm_status == "Cancelled" or source_status == "failed":
            return CONFLICT, "review", _("A confirmed payment conflicts with the order status. Verify the payment and any refund obligation.")
        mapped_method = PAYMENT_METHODS.get(woo["payment_method"])
        if not mapped_method or crm["payment_method"] not in ("", mapped_method):
            return CONFLICT, "review", _("Verify the payment method before reconciling the payment.")
        if crm_payment == "Paid":
            return NO_ACTION, None, _("Payment is confirmed in both systems.")
        if crm_status == "Draft":
            return NEEDS_REVIEW, None, _("Confirm the order in CRM before confirming payment.")
        if crm_payment in {"Unpaid", "Pending"} and crm_status in {"Confirmed", "Processing", "Completed"}:
            return NEEDS_REVIEW, "payment", _("WooCommerce has evidence of payment. Verify the receipt before recording payment in CRM.")
        return CONFLICT, "review", _("The CRM payment state requires manual review.")
    if source_status == "completed" and crm_status not in {"Completed", "Cancelled"}:
        return NO_ACTION, None, _("Confirm fulfilment in CRM when the customer has received the goods.")
    return NO_ACTION, None, _("There is no WooCommerce payment, cancellation, or refund action to confirm.")


def fingerprint(state):
    return sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()


def business_state(state):
    return state["reference"], state["crm"], tuple(state["source"][key] for key in ("status", "payment_status", "payment_method"))


def latest_audits(names, *, lock=False):
    if not names:
        return {}
    rows = frappe.db.get_values(
        "Version",
        filters={"ref_doctype": ORDER, "docname": ("in", names), "data": ("like", f'%"{AUDIT_KEY}":%')},
        fieldname=["name", "docname", "owner", "creation", "data"],
        order_by="creation desc, name desc",
        as_dict=True, for_update=lock,
    )
    result = {}
    for row in rows:
        if row.docname not in result:
            audit = json.loads(row.data).get(AUDIT_KEY)
            if audit:
                result[row.docname] = {**audit, "at": row.creation, "by": row.owner}
    return result


def view_state(state, last):
    status, action, reason = assess(state)
    if last and business_state(last["after"]) == business_state(state):
        if status == NO_ACTION:
            return RECONCILED, None, reason
        if status == NEEDS_REVIEW and last["action"] == "review" and action == "review":
            return RECONCILED, None, _("The current discrepancy was reviewed in CRM.")
        if status == CONFLICT and last["action"] == "review":
            return status, None, reason
    return status, action, reason


def allowed_actions(order):
    if not order.has_permission("write") or frappe.session.user == frappe.conf.get("c360_woocommerce_integration_user"):
        return set()
    writable = set(get_permitted_fields(ORDER, permission_type="write"))
    if is_operations_order_editor():
        return {"cancellation"} if order.fulfillment_owner == frappe.session.user and "order_status" in writable else set()
    if frappe.session.user != "Administrator" and not set(frappe.get_roles()).intersection(
        {"Sales User", "Sales Manager", "System Manager"}
    ):
        return set()
    return {"review", *(
        action for action, (field, _) in CHANGES.items()
        if field in writable and (action != "payment" or order.payment_method or "payment_method" in writable)
    )}


def order_for_reconciliation(order_id, *, lock=False):
    order = get_scoped_document(ORDER, order_id, for_update=lock)
    if not can_read_fields(get_permitted_fields(ORDER, permission_type="read")):
        frappe.throw(_("You do not have access to WooCommerce reconciliation."), frappe.PermissionError)
    if not REFERENCE.fullmatch(order.woocommerce_reference or ""):
        frappe.throw(_("This order does not have a WooCommerce reference."), frappe.DoesNotExistError)
    return order


def reconciliation_result(order, state, last):
    status, action, reason = view_state(state, last)
    return {
        **state, "status": status, "reason": reason, "expected_state": fingerprint(state),
        "action": action if action and action in allowed_actions(order) else None,
        "last_review": {key: last[key] for key in ("action", "reason", "by", "at")} if last else None,
    }


@frappe.whitelist(methods=["GET"])
def get_order_reconciliation(order_id: str):
    order = order_for_reconciliation(order_id)
    return reconciliation_result(order, snapshot(order), latest_audits([order.name]).get(order.name))


@frappe.whitelist(methods=["POST"])
def confirm_order_reconciliation(order_id: str, action: str, expected_state: str, reason: str):
    if action not in ACTIONS or not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 1000:
        frappe.throw(_("Choose a reconciliation action and enter a reason of up to 1,000 characters."))
    lock_customer_identity_writes()
    order = order_for_reconciliation(order_id, lock=True)
    order.check_permission("write")
    if action not in allowed_actions(order):
        frappe.throw(_("You do not have permission to perform this reconciliation action."), frappe.PermissionError)
    before = snapshot(order)
    last = latest_audits([order.name], lock=True).get(order.name)
    if (
        last and last["action"] == action and last["expected_state"] == expected_state
        and business_state(last["after"]) == business_state(before)
    ):
        return reconciliation_result(order, before, last)
    if expected_state != fingerprint(before):
        frappe.throw(_("The source or CRM status changed. Reload the order and confirm the latest information."),
                     frappe.TimestampMismatchError)
    current_action = view_state(before, last)[1]
    if action != current_action:
        frappe.throw(_("This reconciliation action is no longer available for the order."))

    savepoint = "c360_reconcile_order"
    frappe.db.savepoint(savepoint)
    try:
        if action in CHANGES:
            field, value = CHANGES[action]
            if action == "payment" and not order.payment_method:
                order.payment_method = PAYMENT_METHODS[before["source"]["payment_method"]]
            order.set(field, value)
            order.save()
        after = snapshot(order)
        audit = {"expected_state": expected_state, "action": action, "reason": reason.strip(), "before": before, "after": after}
        version = frappe.get_doc({
            "doctype": "Version", "ref_doctype": ORDER, "docname": order.name,
            "data": frappe.as_json({"changed": [], AUDIT_KEY: audit}),
        }).insert(ignore_permissions=True)
        return reconciliation_result(order, after, {**audit, "at": version.creation, "by": version.owner})
    except frappe.QueryDeadlockError:
        raise
    except Exception:
        frappe.db.rollback(save_point=savepoint)
        raise
