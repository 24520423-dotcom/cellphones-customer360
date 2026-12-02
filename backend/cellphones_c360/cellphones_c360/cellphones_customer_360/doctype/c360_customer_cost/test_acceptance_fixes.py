"""Regression tests for defects independently reproduced during A4.5 acceptance."""

from datetime import date
from unittest.mock import patch
from uuid import uuid4

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import now_datetime

from cellphones_c360.api import customer_cost as api
from cellphones_c360.api import merge, social_inbox
from cellphones_c360.cost_clv import ACTIVITY, COST, SETTINGS
from cellphones_c360.cost_permissions import DEPARTMENT_CATEGORIES
from cellphones_c360.loyalty.policy import SETTINGS as LOYALTY_SETTINGS, TRANSACTION
from cellphones_c360.social.messenger import digest, store_inbound
from cellphones_c360.cost_demo import _order
from cellphones_c360.cellphones_customer_360.doctype.c360_customer_cost.test_c360_customer_cost import (
    add_cost, make_activity, make_customer, make_direct,
)


class TestA45AcceptanceFixes(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.addCleanup(frappe.set_user, "Administrator")
        self.customer = make_customer()
        self.activity = make_activity("Acceptance " + uuid4().hex)

    def merge_fixture(self):
        key = uuid4().hex
        source = self.customer
        target = make_customer()
        account = frappe.get_doc({
            "doctype": "Social Account", "account_name": "A45 synthetic Inbox " + key,
            "page_id": str(int(key, 16)), "is_simulation": 1, "is_active": 1,
        }).insert().name
        store_inbound(account, key, key, now_datetime(), {"text": "A45 synthetic message"})
        conversation = digest(account, key)
        social_inbox.link_customer(conversation, source, verified=True)
        cost = add_cost(source, self.activity.name, 2, reference_doctype="Social Conversation",
                        reference_name=conversation)
        return source, target, conversation, cost

    def merge_profiles(self, source, target):
        return merge.merge_customers(
            source, target, str(frappe.db.get_value("C360 Customer", source, "modified")),
            str(frappe.db.get_value("C360 Customer", target, "modified")), {}, "A45 linked data test", True,
        )

    def test_merge_moves_cost_and_conversation_without_recreating_records(self):
        source, target, conversation, cost = self.merge_fixture()
        result = self.merge_profiles(source, target)
        self.assertEqual(result["moved"]["Social Conversation"], 1)
        self.assertEqual(result["moved"][COST], 1)
        self.assertEqual(frappe.db.get_value("Social Conversation", conversation, "customer"), target)
        self.assertEqual(frappe.db.count("Social Message", {"conversation": conversation}), 1)
        self.assertEqual(frappe.db.get_value(COST, cost.name, ["customer", "total_cost"]), (target, 60000))
        self.assertEqual(frappe.db.get_value("C360 Customer", source, "merged_into"), target)

    def test_merge_failure_after_cost_save_rolls_back_all_links(self):
        source, target, conversation, cost = self.merge_fixture()
        move = merge._move

        def fail_after_cost_move(doc, customer):
            move(doc, customer)
            if doc.doctype == COST:
                frappe.throw("Synthetic failure after moving the cost")

        with patch.object(merge, "_move", fail_after_cost_move), self.assertRaises(frappe.ValidationError):
            self.merge_profiles(source, target)
        self.assertEqual(frappe.db.get_value("Social Conversation", conversation, "customer"), source)
        self.assertEqual(frappe.db.get_value(COST, cost.name, "customer"), source)
        self.assertFalse(frappe.db.get_value("C360 Customer", source, "merged_into"))

    def test_merge_preserves_existing_loyalty_guard_with_cost_and_conversation(self):
        source, target, conversation, cost = self.merge_fixture()
        settings = frappe.get_single(LOYALTY_SETTINGS)
        settings.enable_loyalty = 1
        settings.save()
        _order(source, uuid4().hex, 1, 1, 15000000, "Completed", "A45 synthetic order", now_datetime().date())
        history = frappe.db.get_value(TRANSACTION, {"customer": source}, ["name", "points"])
        self.assertTrue(history and history[1] > 0)
        with self.assertRaisesRegex(frappe.ValidationError, "Loyalty transactions"):
            self.merge_profiles(source, target)
        self.assertEqual(frappe.db.get_value(TRANSACTION, history[0], "customer"), source)
        self.assertEqual(frappe.db.get_value("C360 Customer", source, "loyalty_points"), history[1])
        self.assertEqual(frappe.db.get_value("Social Conversation", conversation, "customer"), source)
        self.assertEqual(frappe.db.get_value(COST, cost.name, "customer"), source)
        self.assertFalse(frappe.db.get_value("C360 Customer", source, "merged_into"))

    def user(self, role, customer=None):
        email = f"a45-acceptance-{uuid4().hex}@example.test"
        frappe.get_doc({"doctype": "User", "email": email, "first_name": "Acceptance Test",
                        "send_welcome_email": 0, "roles": [{"role": role}]}).insert()
        if customer:
            frappe.get_doc({"doctype": "User Permission", "user": email, "allow": "C360 Customer",
                            "for_value": customer, "apply_to_all_doctypes": 1}).insert()
        return email

    def test_abc_respects_manager_customer_permissions(self):
        other = make_customer()
        add_cost(self.customer, self.activity.name, 1)
        add_cost(other, self.activity.name, 2)
        manager = self.user("Sales Manager", self.customer)
        frappe.set_user(manager)
        summary = api.get_abc_summary("2031-01-01", "2031-06-30")
        self.assertEqual(summary["total_cost"], 30000)
        self.assertEqual(summary["by_customer"], [{"customer": self.customer, "total_cost": 30000}])
        with self.assertRaises(frappe.DoesNotExistError):
            api.get_abc_summary("2031-01-01", "2031-06-30", other)

    def test_abc_empty_permitted_cost_set_does_not_return_global_costs(self):
        other = make_customer()
        add_cost(other, self.activity.name, 2)
        manager = self.user("Sales Manager", self.customer)
        frappe.set_user(manager)
        summary = api.get_abc_summary("2031-01-01", "2031-06-30")
        self.assertEqual(summary["total_cost"], 0)
        self.assertEqual(summary["by_customer"], [])

    def test_future_cac_is_excluded_but_old_cac_is_retained(self):
        cac = make_direct("CAC " + uuid4().hex, "COST-01 Acquisition")
        cac.update({"effective_from": date(2029, 1, 1), "effective_to": date(2032, 12, 31)}).save()
        add_cost(self.customer, cac.name, unit_cost=300000, posting=date(2029, 3, 1))
        add_cost(self.customer, cac.name, unit_cost=123456, posting=date(2031, 7, 1))
        self.assertEqual(api.calculate_clv(self.customer, "2031-06-30")["acquisition_cost"], 300000)
        self.assertEqual(api.calculate_clv(self.customer, "2031-07-01")["acquisition_cost"], 423456)

    def test_used_activity_category_and_identity_are_frozen(self):
        add_cost(self.customer, self.activity.name)
        for field, value in (("cost_category", "COST-01 Acquisition"),
                             ("activity_name", "Reclassified activity"), ("driver_unit", "Other unit")):
            with self.subTest(field=field), self.assertRaises(frappe.ValidationError):
                frappe.get_doc(ACTIVITY, self.activity.name).update({field: value}).save()

    def test_resaving_cost_cannot_change_historical_category(self):
        row = add_cost(self.customer, self.activity.name)
        row.cost_category = "COST-01 Acquisition"
        row.save()
        self.assertEqual(row.reload().cost_category, "COST-02 Consulting")

    def test_source_document_must_belong_to_charged_customer(self):
        other = make_customer()
        ticket = frappe.get_doc({"doctype": "Customer Support Ticket", "customer": other,
                                "ticket_type": "Other", "subject": "Acceptance source",
                                "description": "Synthetic acceptance data"}).insert()
        with self.assertRaises(frappe.ValidationError):
            add_cost(self.customer, self.activity.name, reference_doctype=ticket.doctype,
                     reference_name=ticket.name)
        row = add_cost(other, self.activity.name, reference_doctype=ticket.doctype, reference_name=ticket.name)
        self.assertEqual(row.customer, other)

    def test_source_document_must_be_readable(self):
        other = make_customer()
        user = self.user("C360 Operations", self.customer)
        frappe.set_user(user)
        with self.assertRaises(frappe.PermissionError):
            add_cost(self.customer, self.activity.name, reference_doctype="C360 Customer", reference_name=other)

    def test_pool_limit_and_edit_exclude_current_row(self):
        activity = make_activity("Capacity " + uuid4().hex, 300000, 10)
        row = add_cost(self.customer, activity.name, 10)
        row.reload().save()
        self.assertEqual(row.total_cost, 300000)
        with self.assertRaises(frappe.ValidationError):
            add_cost(self.customer, activity.name, 1)
        row.quantity = 9
        row.save()
        add_cost(self.customer, activity.name, 1)
        row.quantity = 10
        with self.assertRaises(frappe.ValidationError):
            row.save()

    def test_department_cannot_record_other_departments_categories(self):
        customer = frappe.get_doc("C360 Customer", self.customer)
        customer.marketing_consent = 1
        customer.save()
        for role, allowed in DEPARTMENT_CATEGORIES.items():
            frappe.set_user("Administrator")
            user = self.user(role, self.customer)
            permitted = sorted(allowed)[0]
            category = "COST-03 Support" if permitted != "COST-03 Support" else "COST-01 Acquisition"
            activity = make_activity(role + uuid4().hex, cost_category=category)
            own = make_activity(role + uuid4().hex, cost_category=permitted)
            frappe.set_user(user)
            with self.subTest(role=role), self.assertRaises(frappe.PermissionError):
                api.create_customer_cost(self.customer, activity.name, 1, "2031-03-01")
            created = api.create_customer_cost(self.customer, own.name, 1, "2031-03-01")
            self.assertEqual(created["cost_category"], permitted)
            self.assertTrue(all(row.cost_category in allowed for row in api.get_cost_activities()))

    def test_nonfinite_amounts_are_refused(self):
        for quantity in (float("inf"), float("nan")):
            with self.subTest(quantity=str(quantity)), self.assertRaises(frappe.ValidationError):
                add_cost(self.customer, self.activity.name, quantity)

    def test_currency_is_explicit_vnd(self):
        row = add_cost(self.customer, self.activity.name)
        self.assertEqual((row.currency, self.activity.currency), ("VND", "VND"))
        for doctype in (ACTIVITY, COST, SETTINGS):
            meta = frappe.get_meta(doctype)
            self.assertEqual(meta.get_field("currency").default, "VND")
            self.assertTrue(all(f.options == "currency" for f in meta.fields if f.fieldtype == "Currency"))

    def test_fractional_vnd_activity_rate_is_not_rounded_to_zero(self):
        activity = make_activity("Fractional Rate " + uuid4().hex, pool=100, driver=1000)
        self.assertEqual(activity.unit_cost, 0.1)
        row = add_cost(self.customer, activity.name, 1000)
        self.assertEqual((row.unit_cost, row.total_cost), (0.1, 100))

    def test_cost_history_pages_in_database_and_keeps_full_totals(self):
        for quantity in (1, 2, 3):
            add_cost(self.customer, self.activity.name, quantity)
        first = api.get_customer_costs(self.customer, "2031-01-01", "2031-06-30", page_size=2)
        second = api.get_customer_costs(self.customer, "2031-01-01", "2031-06-30", page=2, page_size=2)
        empty = api.get_customer_costs(self.customer, "2031-01-01", "2031-06-30", page=3, page_size=2)
        self.assertEqual((len(first["items"]), len(second["items"]), empty["items"]), (2, 1, []))
        self.assertFalse({r["name"] for r in first["items"]} & {r["name"] for r in second["items"]})
        self.assertEqual((first["total"], second["total_cost"], empty["total_cost"]), (3, 180000, 180000))

    def test_demo_twenty_customers_monthly_periods_and_replay(self):
        from cellphones_c360.cost_demo import _periods, seed
        self.assertEqual(_periods(date(2026, 12, 2))["p1"], (date(2026, 10, 1), date(2026, 10, 31)))
        before = seed(commit=False)
        after = seed(commit=False)
        self.assertEqual(before["customers"], 20)
        self.assertEqual(before, after)
