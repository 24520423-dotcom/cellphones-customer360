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

from cellphones_c360.api.crm_links import create_linked_lead
from cellphones_c360.api.intake import process_records

SOURCE = "C360 Source Record"
CUSTOMER = "C360 Customer"
LEAD = "CRM Lead"
ROLE = "C360 Website Form Integration"
MAX_BODY_BYTES = 16_384
MAX_AGE_SECONDS = 300
SOURCE_PATTERN = re.compile(r"wp:[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}\Z", re.I)


def _deny():
    frappe.throw(_("Invalid consultation webhook authentication."), frappe.PermissionError)


def _signed_json():
    secret = frappe.conf.get("c360_consultation_webhook_secret")
    username = frappe.conf.get("c360_consultation_integration_user")
    if not isinstance(secret, str) or len(secret) < 32 or not username:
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
    if not hmac.compare_digest(signature, expected):
        _deny()

    if not frappe.db.get_value("User", username, "enabled") or ROLE not in frappe.get_roles(username):
        _deny()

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

        existing_lead = frappe.db.get_value(
            LEAD, {"custom_consultation_source": source_name}, "name"
        )
        if existing_lead:
            return {"status": "replay", "source_document": source_name, "lead": existing_lead}

        if status == "Needs Review":
            return {"status": "needs_review", "source_document": source_name}

        customer_name_id = processed.get("customer")
        if not customer_name_id or status not in ("Created", "Linked"):
            frappe.throw(_("Customer Intake did not produce a linked customer."))

        # The integration role must be able to create CRM Leads and write the
        # C360 Customer crm_links field (permission level 1).
        lead_result = create_linked_lead(customer_name_id, {
            "first_name": customer_name,
            "lead_name": customer_name,
            "lead_owner": username,  # CRM checks per-record visibility via lead_owner.
            "mobile_no": phone,
            "email": email,
            "status": "New",
            "custom_interested_product": product,
            "custom_consultation_note": note,
            "custom_marketing_consent": int(consent),
            "custom_consultation_source": source_name,
        })

        lead_name = lead_result.get("name")
        if not lead_name or frappe.db.get_value(LEAD, lead_name, "custom_consultation_source") != source_name:
            frappe.throw(_("Consultation Lead could not be linked to its source."))

        if consent and frappe.get_meta(CUSTOMER).has_field("marketing_consent"):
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
