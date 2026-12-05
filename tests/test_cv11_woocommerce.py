import base64
import copy
import hmac
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, patch


class ValidationError(Exception):
    pass


class PermissionError(Exception):
    pass


def throw(message, exc=ValidationError):
    raise exc(message)


frappe = ModuleType("frappe")
frappe._ = str
frappe.throw = throw
frappe.PermissionError = PermissionError
frappe.whitelist = lambda **options: lambda func: func

intake = ModuleType("cellphones_c360.api.intake")
intake._process_records = Mock()
intake.CUSTOMER = "C360 Customer"
intake.DOCTYPE = "C360 Source Record"
access = ModuleType("cellphones_c360.api.access")
access.get_scoped_document = Mock()
customer = ModuleType(
    "cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer"
)
customer.lock_customer_identity_writes = Mock()
customer.normalize_email = str.lower
customer.normalize_phone = lambda value: value

path = Path(__file__).resolve().parents[1] / "backend/cellphones_c360/cellphones_c360/api/woocommerce.py"
spec = importlib.util.spec_from_file_location("woocommerce_cv11", path)
woo = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {module.__name__: module for module in (frappe, intake, customer, access)}):
    spec.loader.exec_module(woo)


class WooCommerceTest(TestCase):
    def setUp(self):
        self.payload = {
            "id": 314, "date_created": "2026-11-28T16:30:00", "currency": "VND",
            "payment_method": "cod", "date_paid": "2026-11-28T16:30:01", "status": "processing",
            "date_created_gmt": "2026-11-28T09:30:00", "date_modified_gmt": "2026-11-28T09:30:01",
            "total": "150000", "billing": {
                "first_name": "Nguyen", "last_name": "An", "email": "AN@example.test", "phone": "0901234567",
            },
            "line_items": [{"product_id": 19, "name": "Adapter", "quantity": 2, "total": "120000"}],
            "shipping_lines": [{"method_id": "flat_rate"}],
        }
        self.secret = "test-secret"
        frappe.conf = {
            "c360_woocommerce_webhook_secret": self.secret,
            "c360_woocommerce_integration_user": "integration@example.test",
        }
        frappe.db = Mock()
        frappe.session = SimpleNamespace(user="Guest", sid="guest-session", data={})
        frappe.local = SimpleNamespace(form_dict={})
        frappe.set_user = Mock(side_effect=lambda user: setattr(frappe.session, "user", user))
        frappe.has_permission = Mock()
        frappe.get_doc = Mock()
        frappe.get_doc.return_value = SimpleNamespace(
            name="ORD-00001", flags=SimpleNamespace(), insert=Mock(), check_permission=Mock(),
            woocommerce_status="processing", woocommerce_payment_status="Unpaid",
            woocommerce_payment_method="cod", woocommerce_created_at="2026-11-28 09:30:00",
            woocommerce_modified_at="2026-11-28 09:30:01",
        )
        doc = frappe.get_doc.return_value
        doc.get = lambda field: getattr(doc, field)
        intake._process_records.reset_mock()
        customer.lock_customer_identity_writes.reset_mock()

    def request(self, payload, topic="order.created", tamper=False):
        raw = json.dumps(payload).encode()
        signature = base64.b64encode(hmac.digest(self.secret.encode(), raw, "sha256")).decode()
        frappe.request = SimpleNamespace(
            headers={"X-WC-Webhook-Topic": topic, "X-WC-Webhook-Signature": signature},
            get_data=lambda: raw + (b" " if tamper else b""),
            content_length=len(raw),
            mimetype="application/json",
        )

    def test_signed_cod_maps_and_creates_order(self):
        self.request(self.payload)
        frappe.db.get_value.return_value = 1
        with patch.object(woo, "save_order", return_value={"status": "created", "order": "ORD-00001"}) as save:
            self.assertEqual(woo.order_created(), {"status": "created", "order": "ORD-00001"})
        source, order = save.call_args.args
        self.assertEqual(source["source_record_id"], "woocommerce:314")
        self.assertEqual(source["email"], "an@example.test")
        self.assertEqual(order["woocommerce_reference"], source["source_record_id"])
        self.assertEqual(order["woocommerce_grand_total"], "150000")
        self.assertEqual(order["order_status"], "Draft")
        self.assertEqual(order["payment_method"], "COD")
        self.assertEqual(order["payment_status"], "Unpaid")
        self.assertEqual(order["woocommerce_status"], "processing")
        self.assertEqual(order["woocommerce_payment_status"], "Unpaid")
        self.assertEqual(order["woocommerce_created_at"], "2026-11-28 09:30:00")
        self.assertNotIn("paid_at", order)
        self.assertEqual(order["fulfillment_method"], "Delivery")
        self.assertEqual(order["items"], [
            {"product_code": "19", "product_name": "Adapter", "quantity": 2, "unit_price": 60000, "amount": "120000"},
        ])
        self.assertEqual([call.args[0] for call in frappe.set_user.call_args_list], [
            "integration@example.test", "Guest",
        ])

    def test_replay_skips_intake_and_insert(self):
        self.request(self.payload)
        frappe.db.get_value.side_effect = [1, "ORD-00001"]
        self.assertEqual(woo.order_created(), {"status": "replay", "order": "ORD-00001"})
        intake._process_records.assert_not_called()
        frappe.get_doc.return_value.insert.assert_not_called()
        frappe.db.set_value.assert_not_called()

    def test_update_uses_explicit_payment_and_preserves_crm_workflow(self):
        self.request({
            **self.payload,
            "status": "completed",
            "date_modified_gmt": "2026-11-28T09:37:00",
            "c360_payment_confirmed": True,
        }, topic="order.updated")
        frappe.db.get_value.side_effect = [1, "ORD-00001"]
        self.assertEqual(woo.order_created(), {"status": "updated", "order": "ORD-00001"})
        changed = frappe.db.set_value.call_args.args[2]
        self.assertEqual(changed["woocommerce_status"], "completed")
        self.assertEqual(changed["woocommerce_payment_status"], "Paid")
        self.assertNotIn("order_status", changed)
        self.assertNotIn("payment_status", changed)
        intake._process_records.assert_not_called()
        frappe.get_doc.return_value.insert.assert_not_called()

    def test_out_of_order_events_do_not_revert_payment_or_status(self):
        frappe.get_doc.return_value.woocommerce_status = "completed"
        frappe.get_doc.return_value.woocommerce_payment_status = "Paid"
        self.request(self.payload, topic="order.updated")
        frappe.db.get_value.side_effect = [1, "ORD-00001"]
        self.assertEqual(woo.order_created(), {"status": "stale", "order": "ORD-00001"})
        frappe.db.set_value.assert_not_called()

    def test_updated_order_without_create_event_can_be_imported(self):
        self.request(self.payload, topic="order.updated")
        frappe.db.get_value.return_value = 1
        with patch.object(woo, "save_order", return_value={"status": "created", "order": "ORD-00001"}) as save:
            self.assertEqual(woo.order_created()["status"], "created")
        save.assert_called_once()

    def test_review_keeps_normalized_order_and_skips_customer_order(self):
        self.request(self.payload)
        frappe.db.get_value.side_effect = [1, None]
        frappe.get_doc.return_value = SimpleNamespace(name="SRC-1", processing_status="Needs Review")
        intake._process_records.return_value = {"items": [{"source_document": "SRC-1"}]}
        with patch.object(woo, "store_pending") as store, patch.object(woo, "process_pending") as process:
            self.assertEqual(woo.order_created(), {"status": "needs_review", "source_document": "SRC-1"})
        self.assertEqual(store.call_args.args[1]["loyalty_woocommerce_net"], "120000")
        process.assert_not_called()

    def test_signature_covers_exact_body(self):
        self.request(self.payload, tamper=True)
        with self.assertRaises(PermissionError):
            woo.order_created()
        frappe.db.get_value.assert_not_called()
        frappe.set_user.assert_not_called()

    def test_ping_requires_signature_and_skips_database(self):
        self.request({"ping": True}, topic="c360.ping")
        self.assertEqual(woo.order_created(), {"status": "ok"})
        self.request({"ping": True}, topic="c360.ping", tamper=True)
        with self.assertRaises(PermissionError):
            woo.order_created()
        frappe.db.get_value.assert_not_called()

    def test_rejects_invalid_data_and_topic_before_database(self):
        for field, value in (("currency", "USD"), ("id", True), ("billing", {}),
                             ("date_created", "yesterday"), ("total", "NaN"), ("line_items", [])):
            with self.subTest(field=field):
                self.request({**self.payload, field: value})
                with self.assertRaises(ValidationError):
                    woo.order_created()
        invalid_quantity = copy.deepcopy(self.payload)
        invalid_quantity["line_items"][0]["quantity"] = 0
        self.request(invalid_quantity)
        with self.assertRaises(ValidationError):
            woo.order_created()
        self.request(self.payload, topic="order.deleted")
        with self.assertRaises(ValidationError):
            woo.order_created()
        frappe.db.get_value.assert_not_called()


if __name__ == "__main__":
    main()
