import io
import unittest
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

import frappe
from frappe.utils import add_days, now_datetime

from cellphones_c360.api import customer360, loyalty, woocommerce
from cellphones_c360.api.merge import merge_customers
from cellphones_c360.permissions import CUSTOMER, ORDER, SERVICE

from . import earn, queries
from .policy import DEFAULTS, REQUEST, REWARD, SETTINGS, TRANSACTION, VOUCHER, calculate_membership_tier


class TestLoyalty(unittest.TestCase):
    def setUp(self):
        self.original_user = frappe.session.user
        frappe.set_user("Administrator")
        frappe.db.savepoint("test_c360_loyalty")
        self.addCleanup(self.rollback_test)
        self.settings = frappe.get_single(SETTINGS)
        self.settings.update(DEFAULTS)
        self.settings.save()
        self.customer = self.new_customer()
        self.reward = self.new_reward()

    def rollback_test(self):
        frappe.db.rollback(save_point="test_c360_loyalty")
        frappe.set_user(self.original_user)
        frappe.clear_messages()

    def new_customer(self, **kwargs):
        return frappe.get_doc({
            "doctype": CUSTOMER, "customer_name": f"Loyalty test {uuid4().hex}", **kwargs,
        }).insert()

    def new_reward(self, **kwargs):
        defaults = {
            "reward_name": f"Reward {uuid4().hex}", "required_points": 1000, "discount_value": 200000,
            "validity_days": 30, "minimum_tier": "Member", "is_active": 1,
        }
        return frappe.get_doc({"doctype": REWARD, **defaults, **kwargs}).insert()

    def new_order(self, amount=15000000, customer=None, **kwargs):
        return frappe.get_doc({
            "doctype": ORDER, "customer": customer or self.customer.name,
            "order_date": now_datetime().date(), "sales_channel": "Store", "order_status": "Draft",
            "payment_status": "Unpaid", "payment_method": "Direct", "fulfillment_method": "Pickup",
            "items": [{"product_name": "Loyalty test item", "quantity": 1, "unit_price": amount}],
            **kwargs,
        }).insert()

    def progress_order(self, order, complete=True, paid=True):
        order.order_status = "Confirmed"
        order.save()
        order.order_status = "Processing"
        order.save()
        if complete:
            order.order_status = "Completed"
            order.fulfillment_status = "Picked Up" if order.fulfillment_method == "Pickup" else "Delivered"
        if paid:
            order.payment_status = "Paid"
        order.save()
        return order

    def get_snapshot(self, member=None):
        doc = frappe.get_doc(CUSTOMER, member or self.customer.name)
        return doc.loyalty_points, doc.loyalty_total_spending, doc.membership_tier

    def refund(self, order):
        order.payment_status = "Refunded"
        order.save()
        return loyalty.get_order_loyalty_status(order.name)

    def verify(self, customer=None):
        return loyalty.verify_loyalty_customer(customer or self.customer.name, True)["request_id"]

    def terms(self, request_id, reward):
        for page in range(1, 100):
            result = loyalty.get_eligible_rewards(request_id, page)
            match = next((item for item in result["items"] if item.name == reward), None)
            if match:
                return match.fingerprint
            if not result["has_more"]:
                break
        return ""

    def confirm(self, request_id, reward=None, confirmed=True):
        reward = reward or self.reward.name
        return loyalty.confirm_redemption(
            self.customer.name, reward, request_id, confirmed, self.terms(request_id, reward),
        )

    def issue(self, request_id, reward=None):
        return loyalty.redeem_reward(self.customer.name, reward or self.reward.name, request_id)

    def assert_no_earn(self, order):
        self.assertEqual(loyalty.get_order_loyalty_status(order.name)["status"], "Not Eligible")
        self.assertFalse(frappe.db.exists(TRANSACTION, {"reference_order": order.name}))

    def test_full_earn_redeem_replay_and_insufficient_balance(self):
        order = self.new_order()
        self.assert_no_earn(order)
        self.progress_order(order, paid=False)
        self.assert_no_earn(order)
        order.payment_status = "Paid"
        order.save()
        self.assertEqual(self.get_snapshot(), (1500, 15000000, "Gold"))
        before = loyalty.process_order_loyalty(order.name)
        self.assertEqual(before["status"], "Already Processed")
        self.assertEqual(before["points_earned"], 1500)
        request_id = self.verify()
        self.assertEqual(self.confirm(request_id)["status"], "Confirmed")
        redeemed = self.issue(request_id)
        self.assertEqual(redeemed["status"], "Processed")
        voucher = redeemed["voucher"]
        self.assertEqual((voucher["points_used"], voucher["discount_value"], voucher["balance_after"]), (1000, 200000, 500))
        self.assertEqual(voucher["expires_at"] - voucher["issued_at"], add_days(voucher["issued_at"], 30) - voucher["issued_at"])
        self.assertEqual(self.issue(request_id)["voucher"]["voucher_code"], voucher["voucher_code"])
        self.assertEqual(loyalty.get_redemption_status(request_id)["voucher"]["voucher_code"], voucher["voucher_code"])
        self.assertEqual(self.get_snapshot(), (500, 15000000, "Gold"))
        member = loyalty.get_customer_loyalty(self.customer.name)
        self.assertEqual((member["loyalty_points_earned"], member["loyalty_points_redeemed"]), (1500, 1000))
        self.assertEqual(sorted(row.points for row in member["transactions"]), [-1000, 1500])
        self.assertEqual(self.confirm(self.verify())["status"], "Rejected")

    def test_pending_payment_and_uncompleted(self):
        order = self.progress_order(self.new_order(), complete=False)
        self.assert_no_earn(order)
        self.assertEqual(self.get_snapshot(), (0, 0, "Member"))

    def test_cancelled(self):
        order = self.new_order()
        order.order_status = "Cancelled"
        order.save()
        self.assert_no_earn(order)

    def test_refund_before_completion_does_not_change_loyalty(self):
        order = self.progress_order(self.new_order(), complete=False)
        self.assertEqual(self.refund(order)["status"], "Not Eligible")
        self.assert_no_earn(order)
        self.assertEqual(self.get_snapshot(), (0, 0, "Member"))

    def test_refund_reverses_exact_original_once_and_updates_tier(self):
        self.progress_order(self.new_order(amount=12_000_000))
        order = self.progress_order(self.new_order(amount=9_000_000))
        original = earn.previous_earn(order)
        self.assertEqual(self.get_snapshot(), (2100, 21_000_000, "Gold"))
        self.settings.spending_per_point = 30_000
        self.settings.save()
        status = self.refund(order)
        self.assertEqual(status["status"], "Reversed")
        self.assertEqual((status["points_earned"], status["points_reversed"]), (900, 900))
        self.assertEqual(self.get_snapshot(), (1200, 12_000_000, "Silver"))
        reversal = frappe.get_doc(TRANSACTION, status["reversal_id"])
        self.assertEqual(reversal.idempotency_key, "REVERSE:" + original.idempotency_key)
        self.assertEqual((reversal.original_earn, reversal.points, reversal.eligible_amount), (original.name, -900, -9_000_000))
        self.assertEqual(reversal.performed_by, frappe.session.user)
        self.assertEqual(earn.previous_earn(order), original)
        self.assertEqual(self.refund(order)["reversal_id"], reversal.name)
        for _ in range(2):
            self.assertEqual(loyalty.process_order_loyalty(order.name)["reversal_id"], reversal.name)
        self.assertEqual(frappe.db.count(TRANSACTION, {"reference_order": order.name}), 2)
        profile = customer360.get_customer_360(self.customer.name)
        self.assertEqual(profile["summary"], {"recorded_order_value": 21_000_000, "confirmed_spend": 12_000_000})

    def test_redeemed_points_become_debt_and_later_earn_pays_it_off(self):
        order = self.progress_order(self.new_order(amount=20_000_000))
        reward = self.new_reward(required_points=500)
        request = self.verify()
        self.assertEqual(self.confirm(request, reward.name)["status"], "Confirmed")
        voucher = self.issue(request, reward.name)["voucher"]
        waiting = self.verify()
        self.assertEqual(self.confirm(waiting, reward.name)["status"], "Confirmed")
        self.assertEqual(self.get_snapshot(), (1500, 20_000_000, "Gold"))

        self.refund(order)
        self.assertEqual(self.get_snapshot(), (-500, 0, "Member"))
        state = loyalty.get_customer_loyalty(self.customer.name)
        self.assertEqual((state["available_points"], state["points_debt"], state["loyalty_points_reversed"]), (0, 500, 2000))
        self.assertEqual(loyalty.get_loyalty_voucher_detail(voucher["name"])["status"], voucher["status"])
        self.assertEqual(self.issue(waiting, reward.name)["status"], "Rejected")
        self.assertEqual(self.confirm(self.verify(), reward.name)["status"], "Rejected")

        self.progress_order(self.new_order(amount=3_000_000))
        self.assertEqual(self.get_snapshot(), (-200, 3_000_000, "Member"))
        self.progress_order(self.new_order(amount=4_000_000))
        self.assertEqual(self.get_snapshot(), (200, 7_000_000, "Silver"))

    def test_full_debt_refund_still_reverses_disabled_and_inactive_loyalty(self):
        order = self.progress_order(self.new_order(amount=10_000_000))
        request = self.verify()
        self.assertEqual(self.confirm(request)["status"], "Confirmed")
        self.assertEqual(self.issue(request)["status"], "Processed")
        self.settings.enable_loyalty = 0
        self.settings.save()
        self.customer.reload()
        self.customer.customer_status = "Inactive"
        self.customer.save()
        status = self.refund(order)
        self.assertEqual(status["points_reversed"], 1000)
        self.assertEqual(self.get_snapshot(), (-1000, 0, "Member"))

    def test_zero_point_earn_reverses_eligible_spending(self):
        order = self.progress_order(self.new_order(amount=5_000))
        self.assertEqual(self.get_snapshot(), (0, 5_000, "Member"))
        self.assertEqual(self.refund(order)["points_reversed"], 0)
        self.assertEqual(self.get_snapshot(), (0, 0, "Member"))

    def test_refund_rolls_back_payment_and_ledger_after_partial_failure(self):
        order = self.progress_order(self.new_order(amount=20_000_000))
        set_value = frappe.db.set_value

        def fail_after_update(doctype, *args, **kwargs):
            result = set_value(doctype, *args, **kwargs)
            if doctype == CUSTOMER:
                raise RuntimeError("Simulated failure after writing both reversal and customer")
            return result

        with patch.object(frappe.db, "set_value", fail_after_update):
            with self.assertRaisesRegex(frappe.ValidationError, "could not be reversed"):
                self.refund(order)
        self.assertEqual(frappe.db.get_value(ORDER, order.name, "payment_status"), "Paid")
        self.assertEqual(frappe.db.count(TRANSACTION, {"reference_order": order.name}), 1)
        self.assertEqual(self.get_snapshot(), (2000, 20_000_000, "Gold"))
        self.assertEqual(self.refund(order.reload())["status"], "Reversed")

    def test_legacy_refund_requires_authorized_retry_and_reversal_is_immutable(self):
        order = self.progress_order(self.new_order())
        frappe.db.set_value(ORDER, order.name, "payment_status", "Refunded")
        self.assertEqual(loyalty.get_order_loyalty_status(order.name)["status"], "Reversal Pending")
        frappe.set_user("Guest")
        try:
            with self.assertRaises(frappe.PermissionError):
                loyalty.process_order_loyalty(order.name)
        finally:
            frappe.set_user("Administrator")
        result = loyalty.process_order_loyalty(order.name)
        self.assertEqual(result["status"], "Reversed")
        reversal = frappe.get_doc(TRANSACTION, result["reversal_id"])
        reversal.points = 0
        with self.assertRaises(frappe.PermissionError):
            reversal.save()
        with self.assertRaises(frappe.PermissionError):
            frappe.delete_doc(TRANSACTION, reversal.name)
        member = loyalty.get_loyalty_members(search=self.customer.name)["items"][0]
        self.assertEqual((member.available_points, member.points_debt), (0, 0))

    def test_loyalty_period_records_reversal_on_refund_date(self):
        earned_at = add_days(now_datetime(), -2)
        refunded_at = add_days(now_datetime(), -1)
        frappe.db.set_value(CUSTOMER, self.customer.name, "creation", add_days(earned_at, -1))
        with patch.object(earn, "now_datetime", return_value=earned_at):
            order = self.progress_order(self.new_order(amount=20_000_000))
        with patch.object(earn, "now_datetime", return_value=refunded_at):
            self.refund(order)
        with patch.object(queries, "customer_scope", return_value=f"SELECT {frappe.db.escape(self.customer.name)}"):
            day = earned_at.date().isoformat()
            before = loyalty.get_analytics(day, day)
            day = refunded_at.date().isoformat()
            after = loyalty.get_analytics(day, day)
            self.assertEqual(loyalty.get_loyalty_overview()["reversed_points"], 2000)
        self.assertEqual((before["snapshot"].net_points, before["snapshot"].tiers["Gold"]), (2000, 1))
        self.assertEqual((before["period"].reversed_points, before["period"].earned_points), (0, 2000))
        self.assertEqual((after["snapshot"].net_points, after["snapshot"].eligible_spending), (0, 0))
        self.assertEqual(after["snapshot"].tiers["Member"], 1)
        self.assertEqual((after["period"].reversed_points, after["period"].net_points), (2000, -2000))
        self.assertEqual(after["period"].eligible_spending, -20_000_000)
        ledger = loyalty.get_loyalty_transactions(customer=self.customer.name, transaction_type="Reverse Earn", from_date=day)["items"]
        self.assertEqual((ledger[0].reference_order, ledger[0].description), (order.name, "Full refund recorded in CRM"))

    def test_woocommerce_source_refund_does_not_change_crm_or_earn(self):
        token = uuid4().int % 10**15 + 1
        payload = {
            "id": token, "currency": "VND", "date_created": "2026-11-26T09:00:00",
            "billing": {"first_name": "Woo refund QA", "email": f"refund-{token}@example.test"},
            "line_items": [{"quantity": 1, "name": "Test product", "total": "20000000"}],
            "shipping_lines": [{"method_id": "flat_rate"}], "payment_method": "cod", "total": "20030000",
            "status": "processing", "date_modified_gmt": "2026-11-26T09:00:00",
        }
        order_id = self.import_woocommerce_order(*woocommerce.map_order(payload))["order"]
        updated = {**payload, "status": "refunded", "date_modified_gmt": "2026-11-26T10:00:00"}
        self.assertEqual(self.import_woocommerce_order(*woocommerce.map_order(updated))["status"], "updated")
        order = frappe.get_doc(ORDER, order_id)
        self.assertEqual((order.order_status, order.payment_status, order.woocommerce_payment_status),
                         ("Draft", "Unpaid", "Refunded"))
        self.progress_order(order)
        self.assert_no_earn(order)
        self.assertEqual(self.refund(order)["status"], "Not Eligible")

    def test_no_valid_customer(self):
        order = self.new_order()
        order.customer = None
        eligible, reason = earn.eligibility(order, None, self.settings)
        self.assertIsNone(eligible)
        self.assertIn("profile", reason)

    def test_inactive_or_merged_customer(self):
        inactive = self.new_customer(customer_status="Inactive")
        self.assert_no_earn(self.progress_order(self.new_order(customer=inactive.name)))
        original, survivor = self.new_customer(), self.new_customer()
        merge_customers(original.name, survivor.name, str(original.modified), str(survivor.modified), {}, "same identity", True)
        archived = frappe.get_doc(CUSTOMER, original.name)
        self.assertFalse(earn.is_active_customer(archived))

    def test_zero_points_discount_and_multiple_orders(self):
        first = self.progress_order(self.new_order(amount=10000, loyalty_merchandise_discount=1))
        self.assertEqual(loyalty.get_order_loyalty_status(first.name)["points_earned"], 0)
        self.assertEqual(self.get_snapshot(), (0, 9999, "Member"))
        order = self.progress_order(self.new_order(amount=14990001))
        self.assertEqual(self.get_snapshot(), (1499, 15000000, "Gold"))
        self.assertEqual(loyalty.process_order_loyalty(order.name)["status"], "Already Processed")
        self.assertEqual(self.get_snapshot(), (1499, 15000000, "Gold"))

    def import_woocommerce_order(self, intake, fields):
        if not hasattr(self, "woocommerce_user"):
            self.woocommerce_user = frappe.get_doc({
                "doctype": "User",
                "email": f"woo-loyalty-{uuid4().hex}@example.test",
                "first_name": "Synthetic WooCommerce integration",
                "user_type": "System User",
                "send_welcome_email": 0,
                "roles": [{"role": "C360 WooCommerce Integration"}],
            }).insert().name
        with patch.dict(frappe.conf, {"c360_woocommerce_integration_user": self.woocommerce_user}):
            with woocommerce.as_integration_user():
                return woocommerce.save_order(intake, fields)

    def test_woocommerce_discount_shipping_and_replayed_import(self):
        token = str(uuid4().int % 10**15 + 1)
        payload = {
            "id": int(token), "currency": "VND", "date_created": "2026-11-26T09:00:00",
            "billing": {"first_name": "Loyalty Woo", "last_name": token, "email": f"{token}@example.test"},
            "line_items": [{"quantity": 3, "name": "Test product", "product_id": 201,
                            "subtotal": "15500000", "total": "15000000"}],
            "shipping_lines": [{"method_id": "flat_rate", "total": "30000"}],
            "payment_method": "cod", "total": "15030000",
        }
        intake, fields = woocommerce.map_order(payload)
        created = self.import_woocommerce_order(intake, fields)
        self.assertEqual(created["status"], "created")
        order = frappe.get_doc(ORDER, created["order"])
        self.assert_no_earn(order)
        self.progress_order(order)
        self.assertEqual(self.get_snapshot(order.customer), (1500, 15000000, "Gold"))
        self.assertEqual(self.import_woocommerce_order(intake, fields), {"status": "replay", "order": order.name})
        self.assertEqual(loyalty.process_order_loyalty(order.name)["eligible_amount"], Decimal("15000000"))

    def test_signed_legacy_woocommerce_replay_supplies_missing_amount_without_awarding_points(self):
        token = uuid4().int % 10**15 + 1
        intake, fields = woocommerce.map_order({
            "id": token, "currency": "VND", "date_created": "2026-11-26T09:00:00",
            "billing": {"first_name": "Legacy Woo", "email": f"{token}@example.test"},
            "line_items": [{"quantity": 2, "name": "Legacy test item", "product_id": 203, "total": "12345678"}],
            "shipping_lines": [{"method_id": "flat_rate", "total": "30000"}],
            "payment_method": "cod", "total": "12375678",
        })
        name = self.import_woocommerce_order(intake, fields)["order"]
        frappe.db.set_value(ORDER, name, "loyalty_woocommerce_net", None)
        order = self.progress_order(frappe.get_doc(ORDER, name))
        self.assert_no_earn(order)
        self.assertEqual(self.import_woocommerce_order(intake, fields)["status"], "replay")
        self.assertFalse(frappe.db.exists(TRANSACTION, {"reference_order": order.name}))
        self.assertEqual(loyalty.process_order_loyalty(order.name)["points_earned"], 1234)

    def test_discount_cannot_change_after_confirmation(self):
        order = self.progress_order(self.new_order(), complete=False, paid=False)
        order.loyalty_merchandise_discount = 1
        with self.assertRaises(frappe.ValidationError):
            order.save()

    def test_earn_ledger_failure_keeps_the_order_and_allows_retry(self):
        order = self.new_order()
        with patch.object(earn, "insert_record", side_effect=RuntimeError("test ledger failure")):
            self.progress_order(order)
        self.assertEqual(self.get_snapshot(), (0, 0, "Member"))
        self.assertEqual(loyalty.get_order_loyalty_status(order.name)["status"], "Error")
        self.assertEqual(loyalty.process_order_loyalty(order.name)["status"], "Processed")

    def test_earn_customer_update_failure_rolls_back_ledger_and_tier(self):
        order = self.new_order()
        original = frappe.db.set_value

        def fail_customer(doctype, *args, **kwargs):
            if doctype == CUSTOMER:
                raise RuntimeError("test customer update failure")
            return original(doctype, *args, **kwargs)

        with patch.object(frappe.db, "set_value", side_effect=fail_customer):
            self.progress_order(order)
        self.assertEqual(self.get_snapshot(), (0, 0, "Member"))
        self.assertFalse(frappe.db.exists(TRANSACTION, {"reference_order": order.name}))
        self.assertEqual(loyalty.get_order_loyalty_status(order.name)["status"], "Error")

    def test_tier_thresholds(self):
        cases = {
            0: "Member", 4999999: "Member", 5000000: "Silver", 14999999: "Silver",
            15000000: "Gold", 29999999: "Gold", 30000000: "Platinum",
        }
        for spending, expected in cases.items():
            with self.subTest(spending=spending):
                self.assertEqual(calculate_membership_tier(Decimal(spending), self.settings), expected)

    def test_platinum_progress(self):
        self.progress_order(self.new_order(amount=30000000))
        result = loyalty.get_membership_progress(self.customer.name)
        self.assertIsNone(result["next_tier"])
        self.assertEqual(result["progress"], 100)

    def test_redemption_needs_audited_verification_and_confirmation(self):
        with self.assertRaises(frappe.ValidationError):
            loyalty.verify_loyalty_customer(self.customer.name, False)
        with self.assertRaises(frappe.DoesNotExistError):
            self.issue("a" * 48)
        request = self.verify()
        self.assertEqual(self.confirm(request, confirmed=False)["status"], "Rejected")
        self.assertEqual(self.issue(request)["status"], "Rejected")
        self.assertEqual(loyalty.get_redemption_status(request)["status"], "Verified")

    def test_invalid_inactive_expired_and_tier_limited_rewards(self):
        self.progress_order(self.new_order())
        for config in ({"is_active": 0}, {"valid_until": add_days(now_datetime(), -1).date()}, {"minimum_tier": "Platinum"}):
            with self.subTest(config=config):
                reward = self.new_reward(**config)
                self.assertEqual(self.confirm(self.verify(), reward.name)["status"], "Rejected")
        self.assertEqual(loyalty.confirm_redemption(self.customer.name, "unknown", self.verify(), True)["status"], "Rejected")

    def test_per_customer_limit_and_conflicting_request(self):
        self.progress_order(self.new_order(amount=40000000))
        reward = self.new_reward(redemption_limit_per_customer=1)
        request = self.verify()
        self.assertEqual(self.confirm(request, reward.name)["status"], "Confirmed")
        self.assertEqual(self.issue(request, reward.name)["status"], "Processed")
        self.assertEqual(self.confirm(self.verify(), reward.name)["status"], "Rejected")
        self.assertEqual(self.issue(request, self.reward.name)["status"], "Rejected")
        other = self.new_customer()
        self.assertEqual(loyalty.redeem_reward(other.name, reward.name, request)["status"], "Rejected")
        self.assertEqual(self.get_snapshot(), (3000, 40000000, "Platinum"))

    def test_locked_terms_and_snapshot_survive_reward_edit(self):
        self.progress_order(self.new_order(amount=40000000))
        request = self.verify()
        old_terms = self.terms(request, self.reward.name)
        self.reward.discount_value = 250000
        self.reward.save()
        self.assertEqual(loyalty.confirm_redemption(self.customer.name, self.reward.name, request, True, old_terms)["status"], "Rejected")
        self.assertEqual(self.confirm(request)["status"], "Confirmed")
        issued = self.issue(request)["voucher"]
        self.reward.discount_value = 300000
        self.reward.reward_name = "Updated Reward"
        self.reward.save()
        self.assertEqual(self.issue(request)["voucher"]["discount_value"], 250000)
        self.assertEqual(self.issue(request)["voucher"]["reward_name"], issued["reward_name"])

    def test_expires_voucher_and_verification_without_running_a_scheduler(self):
        self.progress_order(self.new_order())
        expired = self.verify()
        frappe.db.set_value(REQUEST, expired, "verification_expires_at", add_days(now_datetime(), -1))
        self.assertEqual(loyalty.get_redemption_status(expired)["status"], "Expired")
        request = self.verify()
        self.assertEqual(self.confirm(request)["status"], "Confirmed")
        voucher = self.issue(request)["voucher"]
        frappe.db.set_value(VOUCHER, voucher["name"], "expires_at", add_days(now_datetime(), -1))
        self.assertEqual(loyalty.get_loyalty_voucher_detail(voucher["name"])["status"], "Expired")
        self.assertEqual(self.get_snapshot(), (500, 15000000, "Gold"))

    def test_voucher_or_redemption_ledger_failure_rolls_back(self):
        self.progress_order(self.new_order())
        request = self.verify()
        self.confirm(request)
        from . import redeem
        original = redeem.insert_record
        for failing in (VOUCHER, TRANSACTION):
            def fail(doctype, **values):
                if doctype == failing:
                    raise RuntimeError("test redeem failure")
                return original(doctype, **values)
            with self.subTest(failing=failing), patch.object(redeem, "insert_record", side_effect=fail):
                with self.assertRaises(RuntimeError):
                    self.issue(request)
                self.assertFalse(frappe.db.exists(VOUCHER, {"redemption_request_id": request}))
                self.assertEqual(self.get_snapshot(), (1500, 15000000, "Gold"))

    def test_blocks_customer_edits_and_direct_voucher_or_ledger_insert(self):
        self.customer.loyalty_points = 99999
        with self.assertRaises(frappe.PermissionError):
            self.customer.save()
        for doctype in (VOUCHER, TRANSACTION, REQUEST):
            with self.subTest(doctype=doctype), self.assertRaises(frappe.PermissionError):
                frappe.get_doc({"doctype": doctype}).insert()

    def test_ledger_immutable_and_merge_rejected(self):
        self.progress_order(self.new_order())
        name = frappe.db.get_value(TRANSACTION, {"customer": self.customer.name})
        transaction = frappe.get_doc(TRANSACTION, name)
        transaction.description = "Changed"
        with self.assertRaises(frappe.PermissionError):
            transaction.save()
        with self.assertRaises(frappe.PermissionError):
            transaction.delete()
        other = self.new_customer()
        with self.assertRaises(frappe.ValidationError):
            merge_customers(other.name, self.customer.name, str(other.modified), str(self.customer.reload().modified), {}, "test identity", True)

    def test_real_employee_roles_and_customer_scope(self):
        self.progress_order(self.new_order())
        request = self.verify()
        self.confirm(request)
        voucher = self.issue(request)["voucher"]["name"]
        for role in ("Sales User", SERVICE):
            user = frappe.get_doc({
                "doctype": "User", "email": f"{uuid4().hex}@example.test", "first_name": "Loyalty Test",
                "send_welcome_email": 0, "roles": [{"role": role}], "user_type": "System User",
            }).insert()
            if role == "Sales User":
                frappe.db.set_value(CUSTOMER, self.customer.name, "owner", user.name)
            else:
                frappe.get_doc({
                    "doctype": "User Permission", "user": user.name, "allow": CUSTOMER,
                    "for_value": self.customer.name,
                }).insert()
            frappe.set_user(user.name)
            try:
                self.assertTrue(loyalty.get_access()["canRead"])
                self.assertFalse(loyalty.get_access()["canManage"])
                self.assertEqual(loyalty.get_customer_loyalty(self.customer.name)["loyalty_points"], 500)
                with self.assertRaises(frappe.PermissionError):
                    loyalty.get_loyalty_settings()
                with self.assertRaises(frappe.PermissionError):
                    loyalty.create_loyalty_reward({})
                if role == "Sales User":
                    self.assertTrue(frappe.has_permission("CRM Lead", "read"))
                    with self.assertRaises(frappe.PermissionError):
                        loyalty.get_loyalty_voucher_detail(voucher)
                    with self.assertRaises(frappe.PermissionError):
                        self.verify()
                else:
                    self.assertEqual(loyalty.get_loyalty_voucher_detail(voucher)["customer"], self.customer.name)
                    with self.assertRaises(frappe.DoesNotExistError):
                        loyalty.get_redemption_status(request)
            finally:
                frappe.set_user("Administrator")

    def test_analytics_and_management_reads(self):
        self.progress_order(self.new_order())
        request = self.verify()
        self.confirm(request)
        voucher = self.issue(request)["voucher"]
        self.assertTrue(loyalty.get_loyalty_members(search=self.customer.name)["items"])
        self.assertTrue(loyalty.get_loyalty_transactions(customer=self.customer.name)["items"])
        self.assertTrue(loyalty.get_loyalty_vouchers(search=voucher["voucher_code"])["items"])
        self.assertGreaterEqual(loyalty.get_loyalty_overview()["total_members"], 1)
        analytics = loyalty.get_analytics()
        self.assertGreaterEqual(analytics["snapshot"]["tiers"]["Gold"], 1)
        self.assertGreaterEqual(analytics["period"]["redemption_count"], 1)

    def test_disabled_policy(self):
        self.settings.enable_loyalty = 0
        self.settings.save()
        order = self.progress_order(self.new_order())
        self.assert_no_earn(order)
        self.assertEqual(self.confirm(self.verify())["status"], "Rejected")

    def test_settings_and_reward_management_api(self):
        order = self.progress_order(self.new_order())
        settings = loyalty.get_loyalty_settings()
        updated = loyalty.update_loyalty_settings({"spending_per_point": 20000}, settings["modified"])
        self.assertEqual(updated["spending_per_point"], 20000)
        self.assertEqual(loyalty.get_order_loyalty_status(order.name)["points_earned"], 1500)
        self.progress_order(self.new_order(amount=10000))
        self.assertEqual(self.get_snapshot(), (1500, 15010000, "Gold"))
        with self.assertRaises(frappe.ValidationError):
            loyalty.update_loyalty_settings({"gold_threshold": 1}, updated["modified"])

        created = loyalty.create_loyalty_reward({
            "reward_name": "Management API reward", "required_points": 500,
            "discount_value": 50000, "validity_days": 10, "minimum_tier": "Member",
        })
        doc = loyalty.get_loyalty_reward(created["name"])
        loyalty.update_loyalty_reward(doc["name"], {"is_active": 0}, doc["modified"])
        result = loyalty.get_loyalty_rewards(search="Management API reward", active="0")
        self.assertEqual([row.name for row in result["items"]], [doc["name"]])


def run_rollback_tests():
    """Run tests against the installed site without keeping test documents."""
    output = io.StringIO()
    try:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestLoyalty)
        result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
    finally:
        frappe.db.rollback()
    print(output.getvalue())
    summary = {"ran": result.testsRun, "failures": len(result.failures), "errors": len(result.errors), "skipped": len(result.skipped)}
    if not result.wasSuccessful():
        raise RuntimeError(f"Loyalty tests failed: {summary}")
    return summary
