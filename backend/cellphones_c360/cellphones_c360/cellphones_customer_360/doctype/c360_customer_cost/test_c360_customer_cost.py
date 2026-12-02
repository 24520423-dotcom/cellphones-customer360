"""A4.5 test cases TC01-TC15. Figures are simulated; expected values are computed by hand in each test."""

from datetime import date
from itertools import count

import frappe
from frappe.tests.utils import FrappeTestCase

from cellphones_c360.api import customer_cost as api
from cellphones_c360.cost_clv import ACTIVITY, COST, SETTINGS, compute_clv
from cellphones_c360.cost_demo import _order

AS_OF = date(2031, 6, 30)
START, END = date(2031, 1, 1), date(2031, 6, 30)
_serial = count(1)


def make_activity(name, pool=3000000, driver=100, start=START, end=END, **extra):
    values = {"doctype": ACTIVITY, "activity_name": name, "cost_category": "COST-02 Consulting",
              "cost_type": "Allocated (ABC)", "cost_pool": pool, "total_driver_quantity": driver,
              "effective_from": start, "effective_to": end, "is_active": 1}
    values.update(extra)
    return frappe.get_doc(values).insert()


def make_direct(name, category):
    return frappe.get_doc({"doctype": ACTIVITY, "activity_name": name, "cost_category": category,
                           "cost_type": "Direct", "effective_from": START, "effective_to": END,
                           "is_active": 1}).insert()


def make_customer():
    number = next(_serial)
    return frappe.get_doc({"doctype": "C360 Customer", "customer_name": f"A45 Test {number}",
                           "phone_number": f"09112{number:05d}", "source_channel": "Store"}).insert().name


def add_cost(customer, activity, quantity=1, posting=date(2031, 3, 1), **extra):
    return frappe.get_doc({"doctype": COST, "customer": customer, "activity": activity, "quantity": quantity,
                           "posting_date": posting, **extra}).insert()


class TestCustomerCostABC(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        settings = frappe.get_doc(SETTINGS)
        settings.update({"gross_margin_percent": 10, "retention_years": 3, "observation_months": 12,
                         "high_value_threshold": 5000000, "medium_value_threshold": 2000000})
        settings.save()
        cls.consult = make_activity("TEST Tư vấn", 3000000, 100)
        cls.ticket = make_activity("TEST Hỗ trợ", 2500000, 50, cost_category="COST-03 Support")
        cls.call = make_activity("TEST Gọi điện", 1500000, 100, cost_category="COST-04 After-sales Care")
        cls.email = make_activity("TEST Email", 500000, 1000, cost_category="COST-05 Email Marketing")
        cls.cac = make_direct("TEST CAC", "COST-01 Acquisition")
        cls.voucher = make_direct("TEST Voucher", "COST-06 Loyalty")

    def setUp(self):
        frappe.set_user("Administrator")

    # TC01 / TC02
    def test_tc01_tc02_activity_rate(self):
        self.assertEqual([self.consult.unit_cost, self.ticket.unit_cost, self.call.unit_cost, self.email.unit_cost],
                         [30000, 50000, 15000, 500])

    # TC03
    def test_tc03_zero_driver_is_refused(self):
        with self.assertRaises(frappe.ValidationError):
            make_activity("TEST Zero", 1000000, 0)
        with self.assertRaises(frappe.ValidationError):
            make_activity("TEST Negative", -1, 10)

    # TC04
    def test_tc04_total_cost(self):
        row = add_cost(make_customer(), self.consult.name, 3)
        self.assertEqual((row.unit_cost, row.total_cost), (30000, 90000))

    # TC05: the KH001 example from the assignment = 255,000
    def test_tc05_multiple_activities(self):
        customer = make_customer()
        for activity, quantity in ((self.consult, 3), (self.ticket, 2), (self.call, 4), (self.email, 10)):
            add_cost(customer, activity.name, quantity)
        summary = api.get_abc_summary("2031-01-01", "2031-06-30", customer)
        self.assertEqual(summary["total_cost"], 90000 + 100000 + 60000 + 5000)
        self.assertEqual(summary["total_cost"], 255000)
        self.assertEqual(len(summary["by_activity"]), 4)

    # TC06
    def test_tc06_rate_change_keeps_history(self):
        customer = make_customer()
        old = add_cost(customer, self.consult.name, 2)
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc(ACTIVITY, self.consult.name).update({"cost_pool": 4000000}).save()
        later = make_activity("TEST Tư vấn", 4000000, 100, start=date(2031, 7, 1), end=date(2031, 12, 31))
        self.assertEqual(later.unit_cost, 40000)
        new = add_cost(customer, later.name, 1, posting=date(2031, 7, 5))
        self.assertEqual(new.total_cost, 40000)
        self.assertEqual(frappe.db.get_value(COST, old.name, "unit_cost"), 30000)
        old.reload().save()
        self.assertEqual(old.total_cost, 60000)

    # TC07
    def test_tc07_invalid_costs_are_refused(self):
        customer = make_customer()
        with self.assertRaises(frappe.ValidationError):
            add_cost(customer, self.consult.name, 0)
        with self.assertRaises(frappe.ValidationError):
            add_cost(customer, self.consult.name, 1, posting=date(2032, 1, 1))
        with self.assertRaises(frappe.ValidationError):
            add_cost(customer, self.voucher.name, 1, unit_cost=-5)
        with self.assertRaises(frappe.ValidationError):
            add_cost(customer, self.voucher.name, 2, unit_cost=1000)
        with self.assertRaises(frappe.ValidationError):
            add_cost(customer, self.consult.name, 1, reference_doctype="C360 Customer")

    # TC08
    def test_tc08_duplicate_source_document(self):
        customer = make_customer()
        add_cost(customer, self.ticket.name, 1, reference_doctype="C360 Customer", reference_name=customer)
        with self.assertRaises(frappe.ValidationError):
            add_cost(customer, self.ticket.name, 1, reference_doctype="C360 Customer", reference_name=customer)
        add_cost(customer, self.call.name, 1, reference_doctype="C360 Customer", reference_name=customer)

    def _orders(self, customer, amounts, extra=()):
        for index, amount in enumerate(amounts, 1):
            _order(customer, f"T{customer}", index, 30 * index, amount, "Completed", "Test phone", AS_OF)
        for index, amount in enumerate(extra, 50):
            _order(customer, f"T{customer}", index, 10, amount, "Cancelled", "Cancelled phone", AS_OF)

    # TC09: Nguyen Thi Mai = 3,300,000
    def test_tc09_clv_matches_manual_calculation(self):
        customer = make_customer()
        self._orders(customer, [8000000, 8000000])
        for activity, quantity in ((self.consult, 3), (self.ticket, 2), (self.call, 4), (self.email, 10)):
            add_cost(customer, activity.name, quantity)
        add_cost(customer, self.voucher.name, 1, unit_cost=145000)
        add_cost(customer, self.cac.name, 1, unit_cost=300000, posting=date(2031, 1, 5))
        result = api.calculate_clv(customer, "2031-06-30")
        self.assertEqual(compute_clv(8000000, 2, 0.1, 400000, 3, 300000), 3300000)
        self.assertEqual((result["total_orders"], result["average_order_value"], result["purchase_frequency"]),
                         (2, 8000000, 2))
        self.assertEqual((result["annual_service_cost"], result["acquisition_cost"]), (400000, 300000))
        self.assertEqual(result["clv"], 3300000)
        self.assertEqual(result["customer_segment"], "Medium Value")

    # TC10
    def test_tc10_no_orders_is_insufficient(self):
        customer = make_customer()
        add_cost(customer, self.cac.name, 1, unit_cost=300000)
        result = api.calculate_clv(customer, "2031-06-30")
        self.assertIsNone(result["clv"])
        self.assertEqual(result["customer_segment"], "Insufficient Data")

    # TC11
    def test_tc11_negative_clv(self):
        customer = make_customer()
        self._orders(customer, [1500000])
        add_cost(customer, self.consult.name, 10)  # 300,000 service cost
        add_cost(customer, self.cac.name, 1, unit_cost=250000)
        result = api.calculate_clv(customer, "2031-06-30")
        self.assertEqual(result["clv"], (150000 - 300000) * 3 - 250000)
        self.assertEqual(result["customer_segment"], "Negative Value")

    # TC12
    def test_tc12_cancelled_orders_are_ignored(self):
        customer = make_customer()
        self._orders(customer, [8000000], extra=[12000000])
        result = api.calculate_clv(customer, "2031-06-30")
        self.assertEqual((result["total_orders"], result["total_revenue"]), (1, 8000000))

    # TC13
    def test_tc13_changed_inputs_update_result(self):
        customer = make_customer()
        self._orders(customer, [8000000, 8000000])
        before = api.calculate_clv(customer, "2031-06-30")["clv"]
        self.assertEqual(before, (1600000) * 3)
        settings = frappe.get_doc(SETTINGS)
        settings.gross_margin_percent = 20
        settings.save()
        self.assertEqual(api.calculate_clv(customer, "2031-06-30")["clv"], 3200000 * 3)
        add_cost(customer, self.consult.name, 10)
        self.assertEqual(api.calculate_clv(customer, "2031-06-30")["clv"], (3200000 - 300000) * 3)

    # TC14
    def test_tc14_user_without_permission(self):
        customer = make_customer()
        email = "a45.tester@a45.example.test"
        if not frappe.db.exists("User", email):
            frappe.get_doc({"doctype": "User", "email": email, "first_name": "A45 Tester", "send_welcome_email": 0,
                            "roles": [{"role": "C360 Customer Service"}]}).insert()
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user(email)
        with self.assertRaises(frappe.PermissionError):
            api.calculate_clv(customer)
        with self.assertRaises(frappe.PermissionError):
            api.get_abc_summary()
        with self.assertRaises(frappe.PermissionError):
            api.get_customer_value_report()
        self.assertFalse(api.get_access()["can_view_value"])

    # TC15
    def test_tc15_summary_for_customer_360(self):
        customer = make_customer()
        self._orders(customer, [8000000, 8000000])
        add_cost(customer, self.consult.name, 3)
        summary = api.get_customer_value_summary(customer, None, "2031-06-30")
        self.assertEqual(summary["clv"]["clv"], api.calculate_clv(customer, "2031-06-30")["clv"])
        self.assertEqual(summary["total_abc_cost"], 90000)
        self.assertEqual(summary["recent_costs"][0]["activity_name"], "TEST Tư vấn")
        report = api.get_customer_value_report("2031-06-30")
        self.assertIn(customer, [row["customer"] for row in report["items"]])


class TestCustomerCostReview(FrappeTestCase):
    """Independent review cases: orders not counted, time unit, merge and per-user visibility."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        settings = frappe.get_doc(SETTINGS)
        settings.update({"gross_margin_percent": 10, "retention_years": 3, "observation_months": 12,
                         "high_value_threshold": 5000000, "medium_value_threshold": 2000000})
        settings.save()
        cls.consult = make_activity("REVIEW Tư vấn", 3000000, 100)
        cls.cac = make_direct("REVIEW CAC", "COST-01 Acquisition")

    def setUp(self):
        frappe.set_user("Administrator")

    def _completed_order(self, customer, index, amount, days_ago=30):
        _order(customer, f"R{customer}", index, days_ago, amount, "Completed", "Review phone", AS_OF)
        name = frappe.db.get_value("Customer Order Item", {"product_code": f"AR{customer}-{index}".replace("AR", "A45-R")},
                                   "parent")
        return frappe.get_doc("Customer Order", name)

    def test_unpaid_and_refunded_orders_are_not_counted(self):
        customer = make_customer()
        self._completed_order(customer, 1, 8000000)
        refunded = self._completed_order(customer, 2, 5000000, 40)
        refunded.payment_status = "Refunded"
        refunded.save()
        unpaid = frappe.get_doc({"doctype": "Customer Order", "customer": customer, "order_date": date(2031, 6, 1),
                                 "sales_channel": "Store", "items": [{"product_name": "Unpaid", "quantity": 1,
                                                                      "unit_price": 3000000}]}).insert()
        unpaid.update({"order_status": "Confirmed", "payment_method": "COD", "fulfillment_method": "Pickup",
                       "payment_status": "Unpaid"})
        unpaid.save()
        result = api.calculate_clv(customer, "2031-06-30")
        self.assertEqual((result["total_orders"], result["total_revenue"]), (1, 8000000))

    def test_observation_window_scales_to_one_year(self):
        customer = make_customer()
        self._completed_order(customer, 1, 8000000, 20)
        add_cost(customer, self.consult.name, 10, posting=date(2031, 5, 1))  # 300,000 in the window
        settings = frappe.get_doc(SETTINGS)
        settings.observation_months = 6
        settings.save()
        result = api.calculate_clv(customer, "2031-06-30")
        # 6-month window: one order and 300,000 cost are doubled to a yearly figure.
        self.assertEqual((result["purchase_frequency"], result["annual_service_cost"]), (2, 600000))
        self.assertEqual(result["clv"], (8000000 * 2 * 0.1 - 600000) * 3)

    def test_cac_is_not_double_counted_and_orders_outside_window_ignored(self):
        customer = make_customer()
        self._completed_order(customer, 1, 8000000, 20)
        _order(customer, f"R{customer}", 9, 500, 9000000, "Completed", "Old phone", AS_OF)
        add_cost(customer, self.cac.name, 1, unit_cost=300000)
        result = api.calculate_clv(customer, "2031-06-30")
        self.assertEqual((result["acquisition_cost"], result["annual_service_cost"]), (300000, 0))
        self.assertEqual((result["total_orders"], result["lifetime_revenue"]), (1, 17000000))

    def test_costs_follow_customer_merge(self):
        from cellphones_c360.api import merge
        source, target = make_customer(), make_customer()
        add_cost(source, self.consult.name, 2)
        add_cost(source, self.cac.name, 1, unit_cost=200000, posting=date(2031, 2, 1))
        sources = [frappe.get_doc("C360 Customer", name) for name in (source, target)]
        result = merge.merge_customers(
            source=source, target=target, source_modified=str(sources[0].modified),
            target_modified=str(sources[1].modified), selected={}, reason="A45 review merge", verified=True)
        self.assertEqual(result["costs_moved"], 2)
        self.assertEqual(frappe.db.count(COST, {"customer": source}), 0)
        self.assertEqual(frappe.db.count(COST, {"customer": target}), 2)
        self.assertEqual(api.get_customer_value_summary(target, None, "2031-06-30")["clv"]["acquisition_cost"], 200000)
        with self.assertRaises(frappe.ValidationError):
            api.create_customer_cost(source, self.consult.name, 1, "2031-03-01")

    def test_department_user_only_sees_own_costs(self):
        customer = make_customer()
        users = []
        for role, tag in (("C360 Customer Service", "svc"), ("C360 Operations", "ops")):
            email = f"a45.{tag}@a45.example.test"
            if not frappe.db.exists("User", email):
                frappe.get_doc({"doctype": "User", "email": email, "first_name": f"A45 {tag}",
                                "send_welcome_email": 0, "roles": [{"role": role}]}).insert()
            if not frappe.db.exists("User Permission", {"user": email, "allow": "C360 Customer", "for_value": customer}):
                frappe.get_doc({"doctype": "User Permission", "user": email, "allow": "C360 Customer",
                                "for_value": customer}).insert()
            users.append(email)
        self.addCleanup(frappe.set_user, "Administrator")
        service_activity = make_activity("REVIEW Service Activity", 3000000, 100,
                                         cost_category="COST-03 Support")
        frappe.set_user(users[0])
        created = api.create_customer_cost(customer, service_activity.name, 2, "2031-03-01")
        self.assertEqual(created["total_cost"], 60000)
        self.assertEqual(api.get_customer_costs(customer, "2031-01-01", "2031-06-30")["total"], 1)
        frappe.set_user(users[1])
        self.assertEqual(api.get_customer_costs(customer, "2031-01-01", "2031-06-30")["total"], 0)
        with self.assertRaises(frappe.PermissionError):
            frappe.get_doc(COST, created["name"]).check_permission("read")
        frappe.set_user("Administrator")
        self.assertEqual(api.get_customer_costs(customer, "2031-01-01", "2031-06-30")["total"], 1)
