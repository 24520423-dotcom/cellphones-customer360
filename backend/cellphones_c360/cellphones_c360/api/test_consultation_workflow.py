import base64
import hmac
import json
import secrets
import time
from hashlib import sha256
from unittest.mock import patch
from uuid import uuid4

import frappe
from frappe.tests.utils import FrappeTestCase
from werkzeug.wrappers import Request

from cellphones_c360.api.consultation import (
    ROLE,
    get_consultation_customer,
    retry_linked,
    submit,
)
from cellphones_c360.api.intake import process_records, resolve_record


class TestConsultationWorkflow(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, frappe.session.user)
        frappe.set_user("Administrator")
        self.service = self._user(ROLE)
        self.secret = secrets.token_hex(32)
        self.config = patch.dict(frappe.conf, {
            "c360_consultation_integration_user": self.service,
            "c360_consultation_webhook_secret": self.secret,
        })
        self.config.start()
        self.addCleanup(self.config.stop)
        self.email = f"cv11-{uuid4().hex}@example.test"
        self.phone = f"0200{secrets.randbelow(10**7):07}"

    def _user(self, *roles):
        return frappe.get_doc({
            "doctype": "User",
            "email": f"cv11-{uuid4().hex}@example.test",
            "first_name": "Synthetic CV11 staff",
            "user_type": "System User",
            "send_welcome_email": 0,
            "roles": [{"role": role} for role in roles],
        }).insert().name

    def _submit(self, payload=None):
        data = {
            "source_record_id": f"wp:{uuid4()}",
            "customer_name": "Synthetic CV11 customer",
            "email": self.email,
            "phone_number": self.phone,
            "interested_product": "CV11 phone",
            "consultation_note": "Synthetic consultation note",
            "marketing_consent": True,
            **(payload or {}),
        }
        timestamp = str(int(time.time()))
        body = json.dumps(data).encode()
        signature = base64.b64encode(hmac.digest(
            self.secret.encode(), timestamp.encode() + b"." + body, sha256,
        )).decode()
        request = Request.from_values(method="POST", data=body, headers={
            "Content-Type": "application/json",
            "X-C360-Timestamp": timestamp,
            "X-C360-Signature": signature,
        })
        previous = frappe.session.user
        frappe.set_user("Guest")
        try:
            with patch.object(frappe.local, "request", request, create=True):
                return submit()
        finally:
            frappe.set_user(previous)

    def _customer(self):
        return frappe.get_doc({
            "doctype": "C360 Customer",
            "customer_name": "Synthetic CV11 customer",
            "email": self.email,
            "phone_number": self.phone,
        }).insert()

    def test_signed_website_creates_and_replays_one_unassigned_lead(self):
        source_reference = f"wp:{uuid4()}"
        first = self._submit({"source_record_id": source_reference})
        lead = frappe.get_doc("CRM Lead", first["lead"])
        self.assertEqual(first["status"], "created")
        self.assertEqual(lead.source, "Website")
        self.assertFalse(lead.lead_owner)
        self.assertEqual(lead.custom_consultation_source, first["source_document"])
        self.assertEqual(lead.custom_interested_product, "CV11 phone")
        self.assertEqual(lead.custom_consultation_note, "Synthetic consultation note")
        self.assertEqual(lead.custom_marketing_consent, 1)
        self.assertEqual(get_consultation_customer(lead.name), {"name": first["customer"]})
        replay = self._submit({"source_record_id": source_reference, "interested_product": "Changed replay"})
        self.assertEqual(replay["status"], "replay")
        self.assertEqual(replay["lead"], lead.name)
        self.assertEqual(frappe.db.get_value("CRM Lead", lead.name, "custom_interested_product"), "CV11 phone")

    def test_exact_identity_reuses_customer(self):
        customer = self._customer()
        result = self._submit()
        self.assertEqual(result["status"], "created")
        self.assertEqual(result["customer"], customer.name)
        self.assertEqual(frappe.db.count("C360 Customer", {"email": self.email}), 1)

    def test_identity_review_creates_lead_and_preserves_stored_consent(self):
        customer = self._customer()
        result = self._submit({"customer_name": "Synthetic name discrepancy"})
        self.assertEqual(result["status"], "needs_review")
        source = result["source_document"]
        self.assertFalse(frappe.db.exists("CRM Lead", {"custom_consultation_source": source}))
        reviewer = self._user("C360 Merge Approver", "Sales User")
        frappe.share.add("C360 Customer", customer.name, reviewer, read=1, write=1)
        frappe.set_user(reviewer)
        resolved = resolve_record(source, customer.name, "Synthetic identity verified")
        self.assertEqual(resolved["status"], "Linked")
        self.assertEqual(resolved["consultation_lead_status"], "created")
        self.assertIsNone(resolved["consultation_lead"])
        frappe.set_user("Administrator")
        lead = frappe.get_doc("CRM Lead", {"custom_consultation_source": source})
        self.assertEqual(lead.custom_marketing_consent, 1)
        self.assertEqual(lead.custom_interested_product, "CV11 phone")
        self.assertEqual(get_consultation_customer(lead.name), {"name": customer.name})
        self.assertEqual(retry_linked(source)["consultation_lead"], lead.name)
        self.assertEqual(frappe.db.count("CRM Lead", {"custom_consultation_source": source}), 1)

    def test_retry_linked_is_scoped_and_idempotent(self):
        customer = self._customer()
        source = process_records([{
            "source_channel": "Website",
            "source_record_id": f"wp:{uuid4()}",
            "customer_name": customer.customer_name,
            "phone_number": self.phone,
            "email": self.email,
        }])["items"][0]
        self.assertEqual(source["status"], "Linked")
        name = source["source_document"]
        frappe.db.set_value("C360 Source Record", name, "custom_interested_product", "Recovered CV11 phone")
        sales = self._user("Sales User")
        frappe.set_user(sales)
        with self.assertRaises(frappe.PermissionError):
            retry_linked(name)
        frappe.set_user("Administrator")
        first = retry_linked(name)
        self.assertEqual(first["consultation_lead_status"], "created")
        self.assertEqual(retry_linked(name)["consultation_lead_status"], "existing")
        self.assertEqual(frappe.db.get_value(
            "CRM Lead", first["consultation_lead"], "custom_interested_product",
        ), "Recovered CV11 phone")

    def test_native_sales_assignment_and_source_protection(self):
        consultation = self._submit()
        lead_name = consultation["lead"]
        employee = self._user("Sales User")
        manager = self._user("Sales Manager")
        frappe.set_user(employee)
        self.assertFalse(frappe.get_doc("CRM Lead", lead_name).has_permission("read"))
        self.assertIsNone(get_consultation_customer(lead_name))
        frappe.set_user(manager)
        lead = frappe.get_doc("CRM Lead", lead_name)
        self.assertTrue(lead.has_permission("write"))
        lead.lead_owner = employee
        lead.save()
        frappe.set_user(employee)
        lead = frappe.get_doc("CRM Lead", lead_name)
        self.assertTrue(lead.has_permission("write"))
        self.assertIsNone(get_consultation_customer(lead_name))
        frappe.set_user("Administrator")
        frappe.share.add("C360 Customer", consultation["customer"], employee, read=1)
        frappe.set_user(employee)
        self.assertTrue(get_consultation_customer(lead_name))
        lead.custom_consultation_source = f"SRC-{uuid4().hex}"
        with self.assertRaises(frappe.PermissionError):
            lead.save()
