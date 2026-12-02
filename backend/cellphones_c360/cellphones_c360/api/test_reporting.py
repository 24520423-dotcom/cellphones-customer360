from uuid import uuid4

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, nowdate

from cellphones_c360.api import customer_cost, operations, reporting
from cellphones_c360.cellphones_customer_360.doctype.c360_customer_cost.test_c360_customer_cost import add_cost, make_activity, make_customer
from cellphones_c360.cost_demo import _order


class TestReporting(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, frappe.session.user)
        frappe.set_user("Administrator")

    def test_dashboard_period_does_not_change_current_workload(self):
        customer = make_customer()
        order = frappe.get_doc({"doctype": "Customer Order", "customer": customer, "sales_channel": "Store",
                                "items": [{"product_name": "Reporting test", "quantity": 1, "unit_price": 30000}]}).insert()
        today = operations.get_overview(from_date=nowdate(), to_date=nowdate())["metrics"]
        past = operations.get_overview(from_date="1900-01-01", to_date="1900-01-02")["metrics"]
        self.assertGreater(today["new_orders"], 0)
        self.assertEqual(past["new_orders"], 0)
        self.assertEqual(today["unconfirmed_orders"], past["unconfirmed_orders"])
        self.assertEqual(operations.get_worklist("new_orders", from_date="1900-01-01", to_date="1900-01-02")["items"], [])
        self.assertEqual(frappe.db.get_value("Customer Order", order.name, "order_status"), "Draft")

    def test_cost_cutoff_and_access_match_customer_profile(self):
        date = getdate(nowdate())
        customer = make_customer()
        activity = make_activity(uuid4().hex, start=add_days(date, -60), end=date)
        add_cost(customer, activity.name, posting=add_days(date, -25))
        _order(customer, uuid4().hex, 1, 0, 25000000, "Completed", "Reporting test", date)
        profile = customer_cost.calculate_clv(customer, nowdate())
        manager = frappe.get_doc({"doctype": "User", "email": f"reporting-{uuid4().hex}@example.test",
                                  "first_name": "Reporting QA", "user_type": "System User", "send_welcome_email": 0,
                                  "roles": [{"role": "Sales Manager"}]}).insert()
        frappe.get_doc({"doctype": "User Permission", "user": manager.name, "allow": "C360 Customer",
                        "for_value": customer, "apply_to_all_doctypes": 1}).insert()
        frappe.set_user(manager.name)
        brief = reporting.get_report("value", from_date=nowdate(), to_date=nowdate())["data"]
        long = reporting.get_report("value", period="all")["data"]
        self.assertEqual(brief["averageClv"], profile["clv"])
        self.assertEqual(brief["averageClv"], long["averageClv"])
        self.assertEqual(brief["valuedCustomers"], 1)
        self.assertEqual(brief["abcCost"], 0)
        self.assertEqual(long["abcCost"], 30000)

    def test_denied_tabs_and_filters(self):
        with self.assertRaises(frappe.ValidationError):
            reporting.get_report("customers", from_date="2026-12-02", to_date="2026-12-01")
        frappe.set_user("Guest")
        self.assertFalse(reporting.get_tabs()["value"])
        with self.assertRaises(frappe.PermissionError):
            reporting.get_report("value")
        with self.assertRaises(frappe.PermissionError):
            operations.get_worklist("awaiting_reply")
