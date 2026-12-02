"""CV11: signed WordPress consultation submissions -> Customer Intake -> CRM Lead.

This module is intended for the isolated Frappe v15 staging site. A dedicated
integration user (not the WooCommerce order user) must be configured. External
POSTs are accepted only with a valid timestamped HMAC signature.
"""

from __future__ import annotations

import base64
import hmac
import json
import re
import time
from hashlib import sha256

import frappe
from frappe import _

from cellphones_c360.api.access import get_scoped_document
from cellphones_c360.api.crm_links import _create_linked_lead, visible_doc
from cellphones_c360.api.intake import process_records
from cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer import (
    customer_crm_links,
    lock_customer_identity_writes,
)

SOURCE = "C360 Source Record"
CUSTOMER = "C360 Customer"
LEAD = "CRM Lead"
ROLE = "C360 Website Form Integration"
MAX_BODY_BYTES = 16_384
MAX_AGE_SECONDS = 300
SOURCE_PATTERN = re.compile(r"wp:[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}\Z", re.I)


def _deny():
    frappe.throw(_("Invalid consultation webhook authentication."), frappe.PermissionError)


def _integration_user():
    user = frappe.conf.get("c360_consultation_integration_user")
    if not user or not frappe.db.get_value("User", user, "enabled") or ROLE not in frappe.get_roles(user):
        _deny()
    return user


def _signed_json():
    secret = frappe.conf.get("c360_consultation_webhook_secret")
    if not isinstance(secret, str) or len(secret) < 32:
        _deny()

    request = frappe.request
    if request.method != "POST":
        _deny()
    raw = request.get_data(cache=True) or b""
    if not raw or len(raw) > MAX_BODY_BYTES:
        frappe.throw(_("Consultation request body is missing or too large."))

    timestamp = (request.headers.get("X-C360-Timestamp") or "").strip()
    signature = (request.headers.get("X-C360-Signature") or "").strip()
    if not timestamp.isascii() or not timestamp.isdecimal() or len(timestamp) > 12:
        _deny()
    if abs(int(time.time()) - int(timestamp)) > MAX_AGE_SECONDS:
        _deny()

    expected = base64.b64encode(
        hmac.new(secret.encode("utf-8"), timestamp.encode("ascii") + b"." + raw, sha256).digest()
    ).decode("ascii")
    if not signature.isascii() or not hmac.compare_digest(signature, expected):
        _deny()

    username = _integration_user()

    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        frappe.throw(_("Invalid consultation JSON."))
    if not isinstance(data, dict):
        frappe.throw(_("Consultation JSON must be an object."))
    return username, data


def _text(data, key, maxlen, required=False):
    value = data.get(key, "")
    if not isinstance(value, str):
        frappe.throw(_("Invalid consultation field: {0}").format(key))
    value = value.strip()
    if len(value) > maxlen or (required and not value):
        frappe.throw(_("Invalid consultation field: {0}").format(key))
    return value


def _require_fields():
    for doctype in (SOURCE, LEAD):
        for field in ("custom_interested_product", "custom_consultation_note", "custom_marketing_consent"):
            if not frappe.get_meta(doctype).has_field(field):
                frappe.throw(_("Missing CV11 Custom Field {0} in {1}.").format(field, doctype))
    if not frappe.get_meta(LEAD).has_field("custom_consultation_source"):
        frappe.throw(_("Missing CV11 unique Lead field custom_consultation_source."))


def is_wordpress_consultation(record):
    return (
        record.source_channel == "Website"
        and bool(SOURCE_PATTERN.fullmatch(record.source_record_id or ""))
        and bool(record.get("custom_interested_product"))
    )


def validate_consultation_reference(doc, method=None):
    reference = doc.get("custom_consultation_source") or None
    previous = doc.get_doc_before_save()
    old_reference = (previous.get("custom_consultation_source") or None) if previous else None
    if reference != old_reference and not (doc.is_new() and doc.flags.c360_consultation_import):
        frappe.throw(_("The consultation source is managed by Customer Intake."), frappe.PermissionError)


def _ensure_lead(record):
    """Use the stored consultation and the identity already accepted by Customer Intake."""
    if not is_wordpress_consultation(record) or record.processing_status not in ("Created", "Linked") or not record.customer:
        frappe.throw(_("A linked WordPress consultation is required."))

    customer = get_scoped_document(CUSTOMER, record.customer, for_update=True)
    if customer.get("merged_into"):
        frappe.throw(_("Choose the current customer profile. This profile was merged."))
    existing = frappe.db.get_value(LEAD, {"custom_consultation_source": record.name}, "name", for_update=True)
    if existing:
        if (LEAD, existing) not in customer_crm_links(customer):
            frappe.throw(_("The existing consultation Lead is linked to a different customer."))
        return existing, False

    result = _create_linked_lead(customer.name, {
        "first_name": record.customer_name,
        "lead_name": record.customer_name,
        "mobile_no": record.phone_number,
        "email": record.email,
        "source": "Website",
        "status": "New",
        "custom_interested_product": record.custom_interested_product,
        "custom_consultation_note": record.custom_consultation_note,
        "custom_marketing_consent": record.custom_marketing_consent,
    }, consultation_source=record.name)
    return result["name"], True


def complete_reviewed_consultation(record):
    """Resolve and retry callers must already have write access to the source and customer."""
    previous = frappe.session.user
    frappe.set_user(_integration_user())
    try:
        lead, created = _ensure_lead(record)
    finally:
        frappe.set_user(previous)
    return {
        "consultation_lead_status": "created" if created else "existing",
        "consultation_lead": lead if visible_doc(LEAD, lead) else None,
    }


@frappe.whitelist(methods=["POST"])
def retry_linked(source_document: str):
    frappe.has_permission(SOURCE, "write", throw=True)
    lock_customer_identity_writes()
    record = get_scoped_document(SOURCE, source_document, for_update=True)
    record.check_permission("write")
    if record.processing_status != "Linked" or not is_wordpress_consultation(record) or not record.customer:
        frappe.throw(_("A linked WordPress consultation is required."))
    customer = get_scoped_document(CUSTOMER, record.customer, for_update=True)
    customer.check_permission("write")
    return complete_reviewed_consultation(record)


@frappe.whitelist(methods=["GET", "POST"])
def get_consultation_customer(lead: str):
    doc = visible_doc(LEAD, lead)
    if not doc or not doc.get("custom_consultation_source"):
        return None
    # Lead access and customer access are separate. The source itself stays scoped
    # to intake users; return only the linked customer if the viewer can open it.
    if not frappe.db.exists(SOURCE, doc.custom_consultation_source):
        return None
    record = frappe.get_doc(SOURCE, doc.custom_consultation_source)
    if not is_wordpress_consultation(record) or record.processing_status not in ("Created", "Linked") or not record.customer:
        return None
    if not frappe.has_permission(CUSTOMER, "read") or not frappe.db.exists(CUSTOMER, record.customer):
        return None
    customer = frappe.get_doc(CUSTOMER, record.customer)
    if not customer.has_permission("read") or customer.get("merged_into") or (
        LEAD, doc.name
    ) not in customer_crm_links(customer):
        return None
    return {"name": customer.name}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def submit(**_ignored):
    """Receive a signed form submission. Does not accept client-selected Frappe users."""
    username, data = _signed_json()
    source_reference = _text(data, "source_record_id", 80, required=True)
    if not SOURCE_PATTERN.fullmatch(source_reference):
        frappe.throw(_("Invalid consultation source reference."))

    customer_name = " ".join(_text(data, "customer_name", 140, required=True).split())
    phone = _text(data, "phone_number", 32, required=True)
    email = _text(data, "email", 140)
    product = _text(data, "interested_product", 140, required=True)
    note = _text(data, "consultation_note", 2000)
    consent = data.get("marketing_consent", False)
    if not isinstance(consent, bool):
        frappe.throw(_("Marketing consent must be a boolean."))

    _require_fields()
    previous_user = frappe.session.user
    frappe.set_user(username)
    try:
        processed = process_records([{
            "source_channel": "Website",
            "source_record_id": source_reference,
            "customer_name": customer_name,
            "phone_number": phone,
            "email": email,
            "customer_type": "Individual",
            "purchase_interest": 1,
        }])["items"][0]
        status = processed.get("status")
        source_name = processed.get("source_document")
        if status == "Invalid" or not source_name:
            frappe.throw(_("Invalid consultation contact details."))

        if not processed.get("replay"):
            # Source Record validation deliberately permits writes only by the
            # intake workflow; set fixed, server-validated fields after intake.
            frappe.db.set_value(SOURCE, source_name, {
                "custom_interested_product": product,
                "custom_consultation_note": note,
                "custom_marketing_consent": int(consent),
            }, update_modified=False)

        if status == "Needs Review":
            return {"status": "needs_review", "source_document": source_name}

        customer_name_id = processed.get("customer")
        if not customer_name_id or status not in ("Created", "Linked"):
            frappe.throw(_("Customer Intake did not produce a linked customer."))

        record = frappe.get_doc(SOURCE, source_name, for_update=True)
        lead_name, created = _ensure_lead(record)
        if not created:
            return {"status": "replay", "source_document": source_name, "lead": lead_name}

        if not processed.get("replay") and record.custom_marketing_consent and frappe.get_meta(CUSTOMER).has_field(
            "marketing_consent"
        ):
            customer = frappe.get_doc(CUSTOMER, customer_name_id)
            if not customer.marketing_consent:
                customer.marketing_consent = 1
                customer.save()

        return {
            "status": "created",
            "source_document": source_name,
            "customer": customer_name_id,
            "lead": lead_name,
        }
    finally:
        frappe.set_user(previous_user)
