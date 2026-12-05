from datetime import date, timedelta

import frappe
from frappe import _
from frappe.utils import cint, now_datetime

from cellphones_c360.permissions import CUSTOMER, ORDER

from .access import readable_customer_fields, require
from .policy import CUSTOMER_FIELDS, REWARD, REWARD_FIELDS, TRANSACTION, VOUCHER, points_breakdown
from .redeem import VOUCHER_FIELDS, voucher_payload

PAGE_SIZE = 20
_USER_SCOPE = "entry.customer IN ({})"
_ACTIVE = "customer_status = 'Active' AND COALESCE(merged_into, '') = ''"
_LEDGER_FIELDS = (
    "name", "customer", "transaction_type", "reference_order", "reference_voucher", "points",
    "balance_before", "balance_after", "eligible_amount", "transaction_date", "performed_by", "original_earn",
    "description",
)
_LEDGER_TOTALS = """
    COALESCE(SUM(CASE WHEN transaction_type = 'Earn' THEN points ELSE 0 END), 0) earned_points,
    COALESCE(-SUM(CASE WHEN transaction_type = 'Redeem' THEN points ELSE 0 END), 0) redeemed_points,
    COALESCE(-SUM(CASE WHEN transaction_type = 'Reverse Earn' THEN points ELSE 0 END), 0) reversed_points,
    COALESCE(SUM(points), 0) net_points,
    COALESCE(SUM(CASE WHEN transaction_type IN ('Earn', 'Reverse Earn') THEN eligible_amount ELSE 0 END), 0)
        eligible_spending
"""


def customer_scope():
    # Frappe supplies the SQL for record sharing, user permissions and the
    # department-specific Customer 360 condition. User values stay bound.
    return frappe.get_list(CUSTOMER, fields=["name"], order_by="name", page_length=0, run=False)


def search_text(value):
    return f"%{value.strip()[:140]}%" if isinstance(value, str) and value.strip() else None


def page_number(page):
    return min(100000, max(1, cint(page)))


def page_result(rows, page):
    return {"items": rows[:PAGE_SIZE], "page": page, "has_more": len(rows) > PAGE_SIZE}


def select_page(doctype, fields, where, params, order, page):
    page = page_number(page)
    fields = ", ".join("entry.`" + field + "`" for field in fields)
    query = f"SELECT {fields} FROM `tab{doctype}` entry WHERE {' AND '.join(where)} ORDER BY {order} LIMIT %s OFFSET %s"
    return page_result(frappe.db.sql(query, (*params, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE), as_dict=True), page)


def members(search, tier, sort, page):
    fields = readable_customer_fields()
    filters = {"merged_into": ("is", "not set"), "customer_status": "Active"}
    if tier:
        filters["membership_tier"] = tier
    text = search_text(search)
    ors = {field: ("like", text) for field in ("name", "customer_name", "phone_number", "email") if field in fields and text}
    page = page_number(page)
    rows = frappe.get_list(
        CUSTOMER, filters=filters, or_filters=ors, fields=[
            field for field in ("name", "customer_name", "phone_number", "email", *CUSTOMER_FIELDS) if field in fields
        ],
        order_by=sort, start=(page - 1) * PAGE_SIZE, page_length=PAGE_SIZE + 1,
    )
    for row in rows:
        row.membership_tier = row.membership_tier or "Member"
        row.update(points_breakdown(row.get("loyalty_points")))
    return page_result(rows, page)


def date_range(from_date, to_date):
    try:
        start = date.fromisoformat(from_date) if from_date else None
        end = date.fromisoformat(to_date) if to_date else None
        if start and end and start > end:
            raise ValueError
        return start, end + timedelta(days=1) if end else None
    except (ValueError, TypeError, OverflowError):
        frappe.throw(_("Use a valid start and end date."))


def add_dates(where, params, field, start, end):
    if start:
        where.append(f"{field} >= %s")
        params.append(start)
    if end:
        where.append(f"{field} < %s")
        params.append(end)


def transactions(customer, transaction_type, search, start, end, page, include_vouchers):
    where = [_USER_SCOPE.format(customer_scope())]
    params = []
    if customer:
        where.append("entry.customer = %s")
        params.append(customer)
    if transaction_type:
        where.append("entry.transaction_type = %s")
        params.append(transaction_type)
    text = search_text(search)
    if text:
        where.append("(entry.name LIKE %s OR entry.customer LIKE %s)")
        params.extend((text, text))
    add_dates(where, params, "entry.transaction_date", start, end)
    result = select_page(TRANSACTION, _LEDGER_FIELDS, where, params, "entry.transaction_date DESC, entry.name DESC", page)
    order_names = [row.reference_order for row in result["items"] if row.reference_order]
    allowed_orders = set()
    if order_names and frappe.has_permission(ORDER, "read"):
        allowed_orders.update(frappe.get_list(ORDER, filters={"name": ("in", order_names)}, pluck="name", page_length=0))
    for row in result["items"]:
        if row.reference_order not in allowed_orders:
            row.reference_order = None
        if not include_vouchers:
            row.reference_voucher = None
    return result


def reversed_points(customer):
    return frappe.db.sql(
        """SELECT COALESCE(-SUM(points), 0) FROM `tabLoyalty Transaction`
            WHERE customer = %s AND transaction_type = 'Reverse Earn'""",
        (customer,),
    )[0][0]


def rewards(search, active, page):
    where, params = ["1 = 1"], []
    text = search_text(search)
    if text:
        where.append("entry.reward_name LIKE %s")
        params.append(text)
    if active in ("0", "1"):
        where.append("entry.is_active = %s")
        params.append(int(active))
    return select_page(REWARD, ("name", *REWARD_FIELDS), where, params, "entry.reward_name, entry.name", page)


def vouchers(customer, status, search, page):
    require("canRedeem")
    where = [_USER_SCOPE.format(customer_scope())]
    params = []
    if customer:
        where.append("entry.customer = %s")
        params.append(customer)
    if status:
        where.append("entry.expires_at > %s" if status == "Active" else "entry.expires_at <= %s")
        params.append(now_datetime())
    text = search_text(search)
    if text:
        where.append("(entry.voucher_code LIKE %s OR entry.customer LIKE %s OR entry.reward_name LIKE %s)")
        params.extend((text, text, text))
    result = select_page(VOUCHER, VOUCHER_FIELDS, where, params, "entry.issued_at DESC, entry.name DESC", page)
    result["items"] = [voucher_payload(row) for row in result["items"]]
    return result


def overview():
    customers = customer_scope()
    balances = frappe.db.sql(
        f"""SELECT COALESCE(SUM(customer_status = 'Active'), 0) total_members,
                   COALESCE(SUM(GREATEST(COALESCE(loyalty_points, 0), 0)), 0) available_points,
                   COALESCE(SUM(GREATEST(-COALESCE(loyalty_points, 0), 0)), 0) points_debt
            FROM `tabC360 Customer` WHERE name IN ({customers}) AND COALESCE(merged_into, '') = ''""",
        as_dict=True,
    )[0]
    balances.update(frappe.db.sql(
        f"""SELECT {_LEDGER_TOTALS} FROM `tabLoyalty Transaction` WHERE customer IN ({customers})""",
        as_dict=True,
    )[0])
    balances.active_vouchers = frappe.db.sql(
        f"""SELECT COUNT(*) FROM `tabLoyalty Voucher`
            WHERE customer IN (SELECT name FROM `tabC360 Customer` WHERE name IN ({customers}) AND {_ACTIVE})
            AND expires_at > %s""", (now_datetime(),),
    )[0][0]
    return balances


def analytics(start, end):
    customers = (f"SELECT name, customer_status, creation FROM `tabC360 Customer` "
                 f"WHERE name IN ({customer_scope()}) AND COALESCE(merged_into, '') = ''")
    active_customers = f"SELECT name FROM ({customers}) scoped WHERE customer_status = 'Active'"
    scoped_names = f"SELECT name FROM ({customers}) scoped"
    now = now_datetime()
    as_of = min(now, frappe.utils.get_datetime(end)) if end else now
    customers_at_cutoff = f"{customers} AND creation < %s"
    snapshot = frappe.db.sql(
        f"""SELECT COALESCE(SUM(customer_set.customer_status = 'Active'), 0) total_members,
                   COALESCE(SUM(totals.earned_points), 0) earned_points,
                   COALESCE(SUM(totals.redeemed_points), 0) redeemed_points,
                   COALESCE(SUM(totals.reversed_points), 0) reversed_points,
                   COALESCE(SUM(totals.net_points), 0) net_points,
                   COALESCE(SUM(totals.eligible_spending), 0) eligible_spending,
                   COALESCE(SUM(GREATEST(totals.net_points, 0)), 0) available_points,
                   COALESCE(SUM(GREATEST(-totals.net_points, 0)), 0) points_debt,
                   SUM(customer_set.customer_status = 'Active' AND latest.membership_tier_after = 'Silver') silver,
                   SUM(customer_set.customer_status = 'Active' AND latest.membership_tier_after = 'Gold') gold,
                   SUM(customer_set.customer_status = 'Active' AND latest.membership_tier_after = 'Platinum') platinum
            FROM ({customers_at_cutoff}) customer_set
            LEFT JOIN (
                SELECT customer, {_LEDGER_TOTALS}
                FROM `tabLoyalty Transaction` WHERE transaction_date < %s GROUP BY customer
            ) totals ON totals.customer = customer_set.name
            LEFT JOIN (
                SELECT customer, membership_tier_after,
                       ROW_NUMBER() OVER (PARTITION BY customer ORDER BY transaction_date DESC, creation DESC, name DESC) rn
                FROM `tabLoyalty Transaction`
                WHERE transaction_type IN ('Earn', 'Reverse Earn') AND transaction_date < %s
            ) latest ON latest.customer = customer_set.name AND latest.rn = 1""",
        (as_of, as_of, as_of), as_dict=True,
    )[0]
    snapshot.tiers = {tier: snapshot.pop(tier.lower()) or 0 for tier in ("Silver", "Gold", "Platinum")}
    snapshot.tiers["Member"] = snapshot.total_members - sum(snapshot.tiers.values())
    voucher_counts = frappe.db.sql(
        f"""SELECT COALESCE(SUM(expires_at >= %s), 0) active_vouchers,
                   COALESCE(SUM(expires_at < %s), 0) expired_vouchers
            FROM `tabLoyalty Voucher` WHERE customer IN ({active_customers}) AND issued_at < %s""",
        (as_of, as_of, as_of), as_dict=True,
    )[0]
    snapshot.update(voucher_counts)

    where, params = [f"entry.customer IN ({scoped_names})"], []
    add_dates(where, params, "entry.transaction_date", start, end)
    period = frappe.db.sql(
        f"""SELECT {_LEDGER_TOTALS},
                   COALESCE(SUM(transaction_type = 'Redeem'), 0) redemption_count,
                   COUNT(DISTINCT entry.customer) active_members
            FROM `tabLoyalty Transaction` entry WHERE {' AND '.join(where)}""",
        params, as_dict=True,
    )[0]
    where, params = [f"entry.customer IN ({active_customers})"], []
    add_dates(where, params, "entry.issued_at", start, end)
    period.top_rewards = frappe.db.sql(
        f"""SELECT reward, MAX(reward_name) reward_name, COUNT(*) redemptions
            FROM `tabLoyalty Voucher` entry WHERE {' AND '.join(where)}
            GROUP BY reward ORDER BY redemptions DESC, reward LIMIT 10""",
        params, as_dict=True,
    )
    return {"as_of": as_of, "snapshot": snapshot, "period": period}
