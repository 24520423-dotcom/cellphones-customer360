import base64
import hmac
import json
from secrets import randbelow, token_hex
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from werkzeug.wrappers import Request

from cellphones_c360.api import intake, woocommerce as woo
from cellphones_c360.api.customer360 import get_customer_360
from cellphones_c360.api.order_reconciliation import (
    AUDIT_KEY, confirm_order_reconciliation, get_order_reconciliation, latest_audits,
)
from cellphones_c360.api.orders import list_orders
from cellphones_c360.cellphones_customer_360.doctype.customer_order.customer_order import CustomerOrder
from cellphones_c360.loyalty.policy import DEFAULTS, SETTINGS, TRANSACTION
from cellphones_c360.permissions import OPERATIONS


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

    def order(self, **changes):
        return frappe.get_doc(woo.ORDER, self.deliver(**changes)["order"])

    def reconcile(self, order, action, state=None):
        state = state or get_order_reconciliation(order.name)["expected_state"]
        return confirm_order_reconciliation(order.name, action, state, "Verified synthetic evidence")

    def audits(self, order):
        return frappe.db.count("Version", {
            "ref_doctype": woo.ORDER, "docname": order.name, "data": ("like", f'%"{AUDIT_KEY}":%'),
        })

    def test_cod_payment_needs_real_evidence_and_a_confirmed_crm_order(self):
        order = self.order(date_paid="2026-12-05T14:00:01")
        state = get_order_reconciliation(order.name)
        self.assertEqual((order.order_status, order.payment_status), ("Draft", "Unpaid"))
        self.assertEqual(state["status"], "No Action Required")
        self.assertEqual(state["source"]["payment_status"], "Unpaid")
        self.assertIsNone(state["action"])
        self.deliver(topic="order.updated", c360_payment_confirmed=True)
        blocked = get_order_reconciliation(order.name)
        self.assertEqual(blocked["status"], "Needs Reconciliation")
        self.assertIsNone(blocked["action"])
        with self.assertRaises(frappe.ValidationError):
            self.reconcile(order, "payment")
        order.reload().update({"order_status": "Confirmed"}).save()
        current = get_order_reconciliation(order.name)
        self.assertEqual(current["action"], "payment")
        resolved = self.reconcile(order, "payment", current["expected_state"])
        self.assertEqual(resolved["status"], "Reconciled")
        self.assertEqual(resolved["crm"]["fulfillment_status"], "Awaiting Fulfillment")
        self.assertEqual(order.reload().order_status, "Confirmed")
        self.assertEqual(order.payment_status, "Paid")
        self.assertFalse(frappe.db.exists(TRANSACTION, {"reference_order": order.name}))
        self.assertEqual(self.reconcile(order, "payment", current["expected_state"])["status"], "Reconciled")
        self.assertEqual(self.audits(order), 1)
        audit = latest_audits([order.name])[order.name]
        self.assertEqual(audit["before"]["crm"]["payment_status"], "Unpaid")
        self.assertEqual(audit["after"]["crm"]["payment_status"], "Paid")
        self.assertEqual(audit["by"], frappe.session.user)
        self.assertEqual(audit["reason"], "Verified synthetic evidence")

    def test_direct_requires_explicit_payment_and_completed_source_leaves_delivery_open(self):
        order = self.order(payment_method="bacs", status="completed", date_paid="2026-12-05T14:00:00")
        self.assertEqual((order.payment_method, order.payment_status, order.order_status), ("Direct", "Unpaid", "Draft"))
        self.assertEqual(get_order_reconciliation(order.name)["status"], "No Action Required")
        order.update({"order_status": "Confirmed"}).save()
        self.deliver(topic="order.updated", payment_method="bacs", status="completed", c360_payment_confirmed=True)
        result = self.reconcile(order, "payment")
        self.assertEqual(result["crm"]["payment_status"], "Paid")
        self.assertEqual(result["crm"]["fulfillment_status"], "Awaiting Fulfillment")
        self.assertEqual(result["crm"]["order_status"], "Confirmed")

    def test_paid_source_with_unknown_method_requires_manual_review(self):
        order = self.order(payment_method="unknown-gateway", c360_payment_confirmed=True)
        self.assertFalse(order.payment_method)
        review = get_order_reconciliation(order.name)
        self.assertEqual((review["status"], review["action"]), ("Conflict", "review"))
        self.assertIsNone(self.reconcile(order, "review")["action"])
        self.assertEqual(get_order_reconciliation(order.name)["status"], "Conflict")
        self.assertEqual(order.reload().payment_status, "Unpaid")

    def test_installment_pending_and_pickup_still_use_crm_workflow(self):
        order = frappe.get_doc({
            "doctype": woo.ORDER, "customer": self.customer(), "sales_channel": "Store",
            "items": [{"product_name": "Synthetic pickup", "quantity": 1, "unit_price": 9000000}],
            "payment_method": "Installment", "fulfillment_method": "Pickup",
        }).insert()
        order.update({"order_status": "Confirmed", "payment_status": "Pending"}).save()
        self.assertEqual(order.fulfillment_status, "Awaiting Fulfillment")
        customer = order.customer
        self.assertEqual(get_customer_360(customer)["summary"]["confirmed_spend"], 0)
        order.update({"order_status": "Processing", "payment_status": "Paid", "fulfillment_status": "Ready for Pickup"}).save()
        self.assertEqual(get_customer_360(customer)["summary"]["confirmed_spend"], 0)
        order.update({"order_status": "Completed", "fulfillment_status": "Picked Up"}).save()
        self.assertEqual(get_customer_360(customer)["summary"]["confirmed_spend"], 9_000_000)

    def test_unpaid_cancellation_can_be_confirmed_but_paid_cancellation_is_blocked(self):
        order = self.order(status="cancelled")
        self.assertEqual(self.reconcile(order, "cancellation")["crm"]["order_status"], "Cancelled")
        self.deliver(topic="order.updated", status="cancelled", c360_payment_confirmed=True)
        changed = get_order_reconciliation(order.name)
        self.assertEqual(changed["status"], "Conflict")
        self.assertEqual(changed["last_review"]["action"], "cancellation")
        with self.assertRaises(frappe.ValidationError):
            self.reconcile(order, "cancellation")

    def test_direct_save_does_not_bypass_woo_paid_cancellation_guard(self):
        order = self.order(status="cancelled", c360_payment_confirmed=True)
        self.assertEqual(get_order_reconciliation(order.name)["action"], "review")
        with self.assertRaises(frappe.ValidationError):
            order.update({"order_status": "Cancelled"}).save()
        self.assertEqual(order.reload().order_status, "Draft")

    def test_refund_waits_for_crm_and_reverses_earn_once(self):
        settings = frappe.get_single(SETTINGS)
        settings.update(DEFAULTS).save()
        order = self.order(c360_payment_confirmed=True)
        order.update({"order_status": "Confirmed"}).save()
        paid_snapshot = get_order_reconciliation(order.name)
        self.reconcile(order, "payment")
        order.reload().update({"order_status": "Processing", "fulfillment_status": "In Transit"}).save()
        order.update({"order_status": "Completed", "fulfillment_status": "Delivered"}).save()
        earned = frappe.db.get_value(TRANSACTION, {"reference_order": order.name, "transaction_type": "Earn"}, "points")
        self.assertEqual(earned, 799)
        self.deliver(topic="order.updated", status="refunded", date_modified_gmt="2026-12-05T07:00:08")
        self.assertEqual(order.reload().payment_status, "Paid")
        self.assertEqual(frappe.db.count(TRANSACTION, {"reference_order": order.name}), 1)
        pending_refund = get_order_reconciliation(order.name)
        self.assertEqual(pending_refund["action"], "refund")
        self.assertEqual(pending_refund["last_review"]["action"], "payment")
        with self.assertRaises(frappe.TimestampMismatchError):
            self.reconcile(order, "payment", paid_snapshot["expected_state"])
        for _ in range(2):
            self.assertEqual(self.reconcile(order, "refund", pending_refund["expected_state"])["status"], "Reconciled")
        self.assertEqual(frappe.db.get_value(TRANSACTION, {
            "reference_order": order.name, "transaction_type": "Reverse Earn",
        }, "points"), -799)
        self.assertEqual(frappe.db.count(TRANSACTION, {"reference_order": order.name}), 2)
        self.assertEqual(self.audits(order), 2)
        self.assertEqual(get_customer_360(order.customer)["summary"],
                         {"recorded_order_value": 7_990_000, "confirmed_spend": 0})

    def test_refund_without_crm_payment_only_allows_audited_review(self):
        order = self.order(status="refunded")
        state = get_order_reconciliation(order.name)
        self.assertEqual((state["status"], state["action"]), ("Conflict", "review"))
        with self.assertRaises(frappe.ValidationError):
            self.reconcile(order, "refund")
        self.reconcile(order, "review")
        self.assertEqual(order.reload().payment_status, "Unpaid")
        self.assertEqual(frappe.db.count(TRANSACTION, {"reference_order": order.name}), 0)
        self.assertEqual(self.audits(order), 1)

    def test_crm_refund_ahead_of_source_can_be_reviewed_and_reopens_for_a_new_event(self):
        order = self.order(c360_payment_confirmed=True)
        order.update({"order_status": "Confirmed"}).save()
        self.reconcile(order, "payment")
        order.reload().update({"payment_status": "Refunded"}).save()
        self.assertEqual(get_order_reconciliation(order.name)["action"], "review")
        self.assertEqual([row["name"] for row in list_orders(search=order.name, reconciliation="attention")["items"]], [order.name])
        acknowledged = self.reconcile(order, "review")
        self.assertEqual(acknowledged["status"], "Reconciled")
        self.assertEqual(list_orders(search=order.name, reconciliation="attention")["items"], [])
        self.deliver(topic="order.updated", status="custom-status", date_modified_gmt="2026-12-05T07:00:10")
        current = get_order_reconciliation(order.name)
        self.assertEqual(current["source"]["status"], "custom-status")
        self.assertEqual(current["status"], "Needs Reconciliation")

    def test_same_second_can_capture_payment_without_regressing_source_status(self):
        order = self.order(status="completed")
        self.deliver(topic="order.updated", status="processing", c360_payment_confirmed=True)
        self.assertEqual((order.reload().woocommerce_status, order.woocommerce_payment_status), ("completed", "Paid"))
        self.deliver(topic="order.updated", status="pending", date_modified_gmt="2026-12-05T07:00:00")
        self.assertEqual((order.reload().woocommerce_status, order.woocommerce_payment_status), ("completed", "Paid"))

    def test_reconciliation_obeys_operations_scope_and_integration_permissions(self):
        order = self.order(status="cancelled")
        operator = self.user(OPERATIONS)
        state = get_order_reconciliation(order.name)
        frappe.set_user(operator)
        with self.assertRaises((frappe.PermissionError, frappe.DoesNotExistError)):
            self.reconcile(order, "cancellation", state["expected_state"])
        frappe.set_user("Administrator")
        order.update({"fulfillment_owner": operator}).save()
        frappe.set_user(self.service)
        self.assertIsNone(get_order_reconciliation(order.name)["action"])
        with self.assertRaises(frappe.PermissionError):
            self.reconcile(order, "cancellation")
        frappe.set_user(operator)
        self.assertEqual(get_order_reconciliation(order.name)["action"], "cancellation")
        self.assertEqual(self.reconcile(order, "cancellation")["status"], "Reconciled")
        with self.assertRaises(frappe.PermissionError):
            self.reconcile(order, "refund")
        frappe.set_user("Administrator")

    def test_action_rolls_back_if_audit_cannot_be_saved(self):
        order = self.order(status="cancelled")
        with patch.object(frappe, "as_json", side_effect=RuntimeError("Audit write interrupted")):
            with self.assertRaises(RuntimeError):
                self.reconcile(order, "cancellation")
        self.assertEqual(order.reload().order_status, "Draft")
        self.assertEqual(self.audits(order), 0)
        self.assertEqual(self.reconcile(order, "cancellation")["status"], "Reconciled")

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
