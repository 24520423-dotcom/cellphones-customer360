import base64
import hmac
import json
from secrets import randbelow, token_hex
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from werkzeug.wrappers import Request

from cellphones_c360.api import intake, woocommerce as woo
from cellphones_c360.cellphones_customer_360.doctype.customer_order.customer_order import CustomerOrder


class TestWooCommerceWorkflow(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, frappe.session.user)
        frappe.set_user("Administrator")
        self.service = self.user("C360 WooCommerce Integration")
        self.reviewer = self.user("C360 Merge Approver", "Sales User")
        self.secret = token_hex(32)
        config = patch.dict(frappe.conf, {
            "c360_woocommerce_integration_user": self.service,
            "c360_woocommerce_webhook_secret": self.secret,
        })
        config.start()
        self.addCleanup(config.stop)
        self.id = 10**15 + randbelow(10**15)
        self.reference = f"woocommerce:{self.id}"
        self.payload = {
            "id": self.id,
            "currency": "VND",
            "date_created": "2026-12-05T14:00:00",
            "date_created_gmt": "2026-12-05T07:00:00",
            "date_modified_gmt": "2026-12-05T07:00:01",
            "status": "processing",
            "payment_method": "cod",
            "total": "7990030",
            "billing": {
                "first_name": "Synthetic Woo customer",
                "phone": f"0200{randbelow(10**7):07}",
                "email": f"{self.id}@example.test",
                "address_1": "Do not persist this",
            },
            "line_items": [{"name": "Test phone", "sku": "TEST-SKU", "quantity": 3, "total": "7990000"}],
            "shipping_lines": [{"method_id": "flat_rate"}],
        }

    def user(self, *roles):
        return frappe.get_doc({
            "doctype": "User",
            "email": f"woo-{token_hex(8)}@example.test",
            "first_name": "Synthetic Woo staff",
            "user_type": "System User",
            "send_welcome_email": 0,
            "roles": [{"role": role} for role in roles],
        }).insert().name

    def customer(self):
        billing = self.payload["billing"]
        customer = frappe.get_doc({
            "doctype": intake.CUSTOMER,
            "customer_name": billing["first_name"],
            "phone_number": billing["phone"],
            "email": billing["email"],
        }).insert().name
        frappe.share.add(intake.CUSTOMER, customer, self.reviewer, read=1, write=1)
        return customer

    def deliver(self, *, topic="order.created", correct_signature=True, **changes):
        raw = json.dumps({**self.payload, **changes}).encode()
        signature = base64.b64encode(hmac.digest(self.secret.encode(), raw, "sha256")).decode()
        request = Request.from_values(method="POST", data=raw, headers={
            "Content-Type": "application/json",
            "X-WC-Webhook-Signature": signature if correct_signature else "invalid",
            "X-WC-Webhook-Topic": topic,
        })
        user = frappe.session.user
        frappe.set_user("Guest")
        try:
            with patch.object(frappe.local, "request", request, create=True):
                return woo.order_created()
        finally:
            frappe.set_user(user)

    def review(self, **billing):
        result = self.deliver(billing={**self.payload["billing"], **billing})
        self.assertEqual(result["status"], "needs_review", result)
        self.assertEqual(frappe.db.count(woo.ORDER, {"woocommerce_reference": self.reference}), 0)
        pending = frappe.get_doc(woo.PENDING, self.reference)
        self.assertEqual(pending.sync_status, "Awaiting Identity")
        self.assertNotIn("Do not persist this", pending.order_data)
        self.assertNotIn(self.payload["billing"]["phone"], pending.order_data)
        return result["source_document"]

    def resolve(self, source, customer):
        frappe.set_user(self.reviewer)
        try:
            result = intake.resolve_record(source, customer, "Identity checked for integration test")
            self.assertEqual(frappe.session.user, self.reviewer)
            return result
        finally:
            frappe.set_user("Administrator")

    def test_new_customer_and_duplicate_delivery(self):
        result = self.deliver()
        self.assertEqual(result["status"], "created", result)
        order = frappe.get_doc(woo.ORDER, result["order"])
        self.assertEqual(order.owner, self.service)
        self.assertEqual(order.total_amount, 7_990_000)
        self.assertEqual(order.items[0].amount, 7_990_000)
        order.save()
        self.assertEqual(order.total_amount, 7_990_000)
        self.assertEqual(self.deliver(), {"status": "replay", "order": order.name})
        self.assertEqual(frappe.db.count(woo.ORDER, {"woocommerce_reference": self.reference}), 1)
        self.assertEqual(frappe.db.count(intake.CUSTOMER, {"email": self.payload["billing"]["email"]}), 1)

    def test_exact_match_links_existing_customer(self):
        customer = self.customer()
        order = frappe.get_doc(woo.ORDER, self.deliver()["order"])
        self.assertEqual(order.customer, customer)
        self.assertEqual(frappe.db.count(intake.CUSTOMER, {"email": self.payload["billing"]["email"]}), 1)

    def test_phone_conflict_resolves_and_imports_the_latest_order(self):
        customer = self.customer()
        billing = {**self.payload["billing"], "email": "different@example.test"}
        source = self.review(email=billing["email"])
        self.deliver(
            topic="order.updated", billing=billing, status="completed", c360_payment_confirmed=True,
            date_modified_gmt="2026-12-05T07:00:03", payment_method="bacs", total="246910",
            line_items=[{"sku": "ACTUAL", "name": "Latest", "quantity": 2, "total": "246900"}],
        )
        self.deliver(topic="order.updated", billing=billing)
        self.deliver(
            topic="order.updated", billing=billing, date_modified_gmt="2026-12-05T07:00:03",
            status="completed", c360_payment_confirmed=False,
        )
        result = self.resolve(source, customer)
        self.assertEqual(result["status"], "Linked")
        self.assertEqual(result["order_sync_status"], "Synced", result)
        order = frappe.get_doc(woo.ORDER, woo.order_name(self.reference))
        self.assertEqual(order.customer, customer)
        self.assertEqual(order.items[0].product_code, "ACTUAL")
        self.assertEqual(order.total_amount, 246_900)
        self.assertEqual(order.woocommerce_grand_total, 246_910)
        self.assertEqual(order.woocommerce_payment_status, "Paid")
        self.assertEqual(order.payment_status, "Unpaid")
        self.assertEqual(self.deliver()["status"], "stale")
        self.assertEqual(frappe.db.get_value(woo.ORDER, order.name, "woocommerce_payment_status"), "Paid")

    def test_email_conflict_does_not_create_an_order_until_resolve(self):
        customer = self.customer()
        source = self.review(phone=f"0200{randbelow(10**7):07}")
        with self.assertRaises(frappe.PermissionError):
            woo.retry_pending_order(source)
        self.assertEqual(self.resolve(source, customer)["order_sync_status"], "Synced")

    def test_partial_insert_rollback_retains_data_and_retry_is_idempotent(self):
        customer = self.customer()
        source = self.review(email="different@example.test")
        original = CustomerOrder.insert
        inserted = []

        def fail_after_insert(doc, *args, **kwargs):
            original(doc, *args, **kwargs)
            inserted.append(doc.name)
            frappe.throw("Simulated failure after insert")

        with patch.object(CustomerOrder, "insert", fail_after_insert):
            failed = self.resolve(source, customer)
        self.assertEqual(failed["status"], "Linked")
        self.assertEqual(failed["order_sync_status"], "Failed")
        self.assertFalse(woo.order_name(self.reference))
        self.assertEqual(len(inserted), 1)
        self.assertFalse(frappe.db.exists("Customer Order Item", {"parent": inserted[0]}))
        pending = frappe.get_doc(woo.PENDING, self.reference)
        self.assertEqual((pending.last_error, pending.attempts), ("validation", 1))
        self.assertEqual(json.loads(pending.order_data)["items"][0]["amount"], "7990000")

        frappe.set_user(self.reviewer)
        self.assertTrue(woo.pending_order_status(source)["can_retry"])
        self.assertEqual(woo.retry_pending_order(source)["order_sync_status"], "Synced")
        self.assertEqual(woo.retry_pending_order(source)["order_sync_status"], "Synced")
        self.assertFalse(woo.pending_order_status(source)["can_retry"])
        self.assertEqual(frappe.db.count(woo.ORDER, {"woocommerce_reference": self.reference}), 1)
        self.assertEqual(frappe.db.get_value(woo.PENDING, self.reference, "attempts"), 2)

    def test_permissions_signature_and_payload_immutability(self):
        customer = self.customer()
        with self.assertRaises(frappe.PermissionError):
            self.deliver(correct_signature=False)
        forged, _ = woo.map_order(self.payload)
        self.assertEqual(intake.process_records([forged])["items"][0]["status"], "Invalid")
        source = self.review(email="different@example.test")
        pending = frappe.get_doc(woo.PENDING, self.reference)
        pending.order_data = "{}"
        with self.assertRaises(frappe.PermissionError):
            pending.save()

        staff = self.user("Sales User")
        frappe.set_user(staff)
        self.assertFalse(frappe.has_permission(woo.PENDING, "read"))
        with self.assertRaises((frappe.PermissionError, frappe.DoesNotExistError)):
            woo.retry_pending_order(source)
        with self.assertRaises((frappe.PermissionError, frappe.DoesNotExistError)):
            intake.resolve_record(source, customer, "Unauthorised attempt")
        self.assertFalse(woo.order_name(self.reference))
