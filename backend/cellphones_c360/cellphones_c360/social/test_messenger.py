import json
from datetime import timedelta
from hashlib import sha256
from hmac import compare_digest
from secrets import token_hex
from unittest.mock import patch
from uuid import uuid4

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import now_datetime
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request

from cellphones_c360.api import merge, messenger_webhook, social_inbox
from cellphones_c360.permissions import MARKETING, OPERATIONS, SERVICE
from cellphones_c360.social.messenger import CHANNEL, GraphError, digest, graph, signature, store_inbound


class TestMessenger(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, frappe.session.user)
        frappe.set_user("Administrator")
        self.key = uuid4().hex
        page = str(uuid4().int)
        self.psid = str(uuid4().int)
        self.secret = uuid4().hex
        self.verify = uuid4().hex
        self.account = frappe.get_doc({
            "doctype": "Social Account", "page_id": page,
            "account_name": "[SIMULATION] Messenger test page",
            "is_active": 1, "app_secret": self.secret, "verify_token": self.verify,
            "access_token": uuid4().hex,
        }).insert()
        self.conversation = digest(self.account.name, self.psid)

    def webhook(self, method, **kwargs):
        request = Request(EnvironBuilder(method=method, **kwargs).get_environ())
        old_request = getattr(frappe.local, "request", None)
        frappe.local.request = request
        try:
            return messenger_webhook.facebook_webhook()
        finally:
            frappe.local.request = old_request

    def incoming(self, key="one", *, when=None, text="[SIMULATION] Hello"):
        store_inbound(self.account.name, self.psid, self.key + key, when or now_datetime(), {"text": text})

    def employee(self, role):
        return frappe.get_doc({
            "doctype": "User", "email": f"c360-social-{uuid4().hex}@example.test",
            "first_name": "Simulated employee", "user_type": "System User", "send_welcome_email": 0,
            "roles": [{"role": role}],
        }).insert().name

    def test_page_access_token_round_trips_without_clipping(self):
        field = frappe.get_meta("Social Account").get_field("access_token")
        self.assertEqual((field.fieldtype, field.length), ("Password", 512))

        for length in (214, 512):
            with self.subTest(length=length):
                token = token_hex(length // 2)
                self.account.access_token = token
                self.account.save()
                stored = frappe.get_doc("Social Account", self.account.name)
                self.assertTrue(compare_digest(stored.get_password("access_token"), token))
                self.assertEqual(stored.access_token, "*" * length)
                self.assertTrue(compare_digest(stored.get_password("app_secret"), self.secret))
                self.assertTrue(compare_digest(stored.get_password("verify_token"), self.verify))
                auth = frappe.db.sql(
                    """
                    SELECT encrypted, SHA2(password, 256) = %s
                    FROM `__Auth`
                    WHERE doctype = 'Social Account' AND name = %s AND fieldname = 'access_token'
                    """,
                    (sha256(token.encode()).hexdigest(), stored.name),
                )
                self.assertEqual(auth, ((1, 0),))

    def test_webhook_verifies_and_deduplicates(self):
        args = {"hub.mode": "subscribe", "hub.verify_token": self.verify, "hub.challenge": "001234"}
        response = self.webhook("GET", query_string=args)
        self.assertEqual((response.status_code, response.mimetype, response.get_data()), (200, "text/plain", b"001234"))
        internal = {"X-C360-Hub-" + key[4:].replace("_", "-"): value for key, value in args.items()}
        self.assertEqual(self.webhook("GET", headers=internal).get_data(), b"001234")
        args["hub.verify_token"] = "incorrect"
        self.assertEqual(self.webhook("GET", query_string=args).status_code, 403)

        from time import time

        page = self.account.name
        event = {
            "timestamp": int(time() * 1000),
            "sender": {"id": self.psid}, "recipient": {"id": page},
            "message": {"mid": self.key, "text": "[SIMULATION] Xin chào"},
        }
        body = json.dumps({
            "object": "page",
            "entry": [
                {"id": page, "messaging": [event, event]},
                {"id": str(uuid4().int), "messaging": [event]},
                {"id": page, "messaging": [{**event, "message": {**event["message"], "is_echo": True}}]},
            ],
        }).encode()
        callback = {"data": body, "content_type": "application/octet-stream"}
        response = self.webhook("POST", headers={"X-Hub-Signature-256": signature("incorrect", body)}, **callback)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(frappe.db.exists("Social Conversation", self.conversation))

        for _ in range(2):
            response = self.webhook("POST", headers={"X-Hub-Signature-256": signature(self.secret, body)}, **callback)
            self.assertEqual(response.status_code, 200)
        messages = social_inbox.get_messages(self.conversation)
        self.assertEqual([row["content"] for row in messages["items"]], ["[SIMULATION] Xin chào"])
        self.assertEqual(messages["conversation"]["unread_count"], 1)
        self.assertIsNone(messages["conversation"]["customer"])
        self.assertNotIn("app_secret", messages["conversation"])

    def test_status_read_count_and_visibility(self):
        agent = self.employee(SERVICE)
        coworker = self.employee(SERVICE)
        marketing = self.employee(MARKETING)
        self.incoming()
        frappe.set_user(agent)
        self.assertIn(self.conversation, {row["name"] for row in social_inbox.get_conversations()["items"]})
        social_inbox.assign_conversation(self.conversation, agent)
        social_inbox.update_status(self.conversation, "Resolved")
        through = social_inbox.get_messages(self.conversation)["conversation"]["received_count"]
        frappe.set_user("Administrator")
        self.incoming("two")
        frappe.set_user(agent)
        self.assertEqual(social_inbox.mark_as_read(self.conversation, through)["unread_count"], 1)
        self.assertEqual(social_inbox.get_messages(self.conversation)["conversation"]["status"], "Open")
        self.assertFalse(frappe.has_permission("Social Message", "read"))
        self.assertFalse(frappe.has_permission("Social Conversation", "write"))
        frappe.set_user(coworker)
        self.assertNotIn(self.conversation, {row["name"] for row in social_inbox.get_conversations()["items"]})
        with self.assertRaises(frappe.DoesNotExistError):
            social_inbox.get_messages(self.conversation)
        for user in (marketing, "Guest"):
            frappe.set_user(user)
            with self.assertRaises(frappe.PermissionError):
                social_inbox.get_conversations()

    def test_crm_records_use_verified_customer(self):
        self.incoming()
        customer = frappe.get_doc({"doctype": "C360 Customer", "customer_name": "[SIMULATION] Profile"}).insert()
        with self.assertRaises(frappe.ValidationError):
            social_inbox.link_customer(self.conversation, customer.name)
        social_inbox.link_customer(self.conversation, customer.name, verified=True)
        lead = social_inbox.create_lead(self.conversation, "Simulated", "Buyer")["name"]
        self.assertEqual(social_inbox.create_lead(self.conversation, "Simulated")["name"], lead)
        self.assertEqual(frappe.db.get_value("CRM Lead", lead, "source"), CHANNEL)
        ticket = social_inbox.create_support_ticket(
            self.conversation, "[SIMULATION] Support ticket", "Synthetic request", "Technical Support",
        )["name"]
        self.assertEqual(frappe.db.get_value("Customer Support Ticket", ticket, "customer"), customer.name)
        self.assertIn(self.conversation, {
            row["name"] for row in social_inbox.get_customer_interactions(customer.name)["items"]
        })
        self.assertIn(self.conversation, {
            row["name"] for row in social_inbox.get_conversations(search="SIMULATION] Profile")["items"]
        })

    def test_customer_identity_and_inbox_permissions_are_both_required(self):
        agent = self.employee(SERVICE)
        coworker = self.employee(SERVICE)
        operations = self.employee(OPERATIONS)
        customer = frappe.get_doc({
            "doctype": "C360 Customer", "customer_name": "[SIMULATION] Restricted profile",
            "email": f"messenger-customer-{self.key}@example.test",
        }).insert()
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc({
                "doctype": "C360 Customer", "customer_name": "[SIMULATION] Duplicate profile",
                "email": customer.email.upper(),
            }).insert()
        self.assertEqual(frappe.db.count("C360 Customer", {"email": customer.email}), 1)

        self.incoming()
        social_inbox.link_customer(self.conversation, customer.name, verified=True)
        with self.assertRaises(frappe.ValidationError):
            social_inbox.assign_conversation(self.conversation, operations)
        social_inbox.assign_conversation(self.conversation, agent)

        frappe.set_user(agent)
        detail = social_inbox.get_messages(self.conversation)["conversation"]
        self.assertIsNone(detail["customer"])
        self.assertFalse(detail["can_create_ticket"])
        self.assertFalse(frappe.has_permission("Social Account", "read"))
        with self.assertRaises(frappe.PermissionError):
            social_inbox.assign_conversation(self.conversation, coworker)
        with self.assertRaises(frappe.DoesNotExistError):
            social_inbox.get_customer_interactions(customer.name)
        with self.assertRaises(frappe.ValidationError):
            social_inbox.create_support_ticket(self.conversation, "Synthetic request", "Synthetic details")

        frappe.set_user("Administrator")
        frappe.get_doc({"doctype": "User Permission", "user": agent, "allow": "C360 Customer",
                        "for_value": customer.name, "apply_to_all_doctypes": 1}).insert()
        frappe.set_user(agent)
        detail = social_inbox.get_messages(self.conversation)["conversation"]
        self.assertEqual(detail["customer"]["name"], customer.name)
        self.assertTrue(detail["can_create_ticket"])
        ticket = social_inbox.create_support_ticket(self.conversation, "Synthetic request", "Synthetic details")["name"]
        self.assertEqual(frappe.db.get_value("Customer Support Ticket", ticket, "owner"), agent)
        history = social_inbox.get_customer_interactions(customer.name)["items"]
        self.assertEqual([row["name"] for row in history], [self.conversation])

        frappe.set_user(coworker)
        with self.assertRaises(frappe.DoesNotExistError):
            social_inbox.update_status(self.conversation, "Resolved")

    def test_message_and_conversation_identity_are_scoped_by_page(self):
        other_page = frappe.get_doc({
            "doctype": "Social Account", "account_name": "[SIMULATION] Other Page",
            "page_id": str(uuid4().int), "is_simulation": 1, "is_active": 1,
        }).insert()
        for page in (self.account.name, other_page.name):
            for _ in range(2):
                store_inbound(page, self.psid, self.key, now_datetime(), {"text": "[SIMULATION] Exact replay"})
            conversation = digest(page, self.psid)
            messages = social_inbox.get_messages(conversation)
            self.assertEqual(len(messages["items"]), 1)
            self.assertEqual(messages["conversation"]["unread_count"], 1)
            self.assertIsNone(messages["conversation"]["customer"])

    def test_verified_merge_moves_social_history(self):
        self.incoming()
        source, target = [
            frappe.get_doc({"doctype": "C360 Customer", "customer_name": label}).insert()
            for label in ("[SIMULATION] Duplicate", "[SIMULATION] Primary")
        ]
        social_inbox.link_customer(self.conversation, source.name, verified=True)
        result = merge.merge_customers(
            source=source.name, target=target.name, source_modified=str(source.modified),
            target_modified=str(target.modified), selected={}, reason="Synthetic identity check", verified=True,
        )
        self.assertEqual(result["moved"]["Social Conversation"], 1)
        self.assertFalse(social_inbox.get_customer_interactions(source.name)["items"])
        self.assertEqual(social_inbox.get_customer_interactions(target.name)["items"][0]["name"], self.conversation)

    def test_reply_window_and_idempotent_send(self):
        self.incoming(when=now_datetime() - timedelta(hours=25))
        with patch.object(social_inbox, "graph") as remote:
            with self.assertRaises(frappe.ValidationError):
                social_inbox.send_message(self.conversation, "[SIMULATION] Reply", str(uuid4()))
            remote.assert_not_called()

        self.incoming("current")
        request_id = str(uuid4())
        with patch.object(frappe.db, "commit"), patch.object(social_inbox, "graph") as remote:
            remote.return_value = {"message_id": self.key + "-remote"}
            first = social_inbox.send_message(self.conversation, "[SIMULATION] Reply", request_id)
            replay = social_inbox.send_message(self.conversation, "[SIMULATION] Reply", request_id)
            self.assertEqual(first, replay)
            self.assertEqual(first["delivery_status"], "Sent")
            self.assertEqual(remote.call_count, 1)
            self.assertEqual(remote.call_args.kwargs["body"]["messaging_type"], "RESPONSE")

            remote.side_effect = GraphError()
            self.assertEqual(social_inbox.send_message(
                self.conversation, "[SIMULATION] Rejected", str(uuid4()),
            )["delivery_status"], "Failed")
            remote.side_effect = GraphError(uncertain=True)
            self.assertEqual(social_inbox.send_message(
                self.conversation, "[SIMULATION] Timeout", str(uuid4()),
            )["delivery_status"], "Unknown")

    def test_meta_auth_failure_is_reported_with_safe_details(self):
        self.incoming()
        with patch.object(frappe.db, "commit"), patch("requests.request") as remote:
            remote.return_value.status_code = 401
            remote.return_value.json.return_value = {
                "error": {
                    "code": 190, "error_subcode": 467,
                    "message": "The access token could not be decrypted: sensitive example value",
                    "fbtrace_id": "AexampleTrace_12345",
                },
            }
            failure = social_inbox.send_message(
                self.conversation, "[SIMULATION] Reply", str(uuid4()),
            )
            self.assertEqual(failure["delivery_status"], "Failed")
            details = failure["failure"]
            self.assertEqual(details["reason"], "token_decryption")
            self.assertEqual((details["http_status"], details["code"], details["subcode"]), (401, 190, 467))
            self.assertEqual(details["fbtrace_id"], "AexampleTrace_12345")
            self.assertNotIn("sensitive example value", str(details))
            info = social_inbox.check_connection(self.account.name)
            self.assertEqual(info["failure"], details)
            self.assertEqual(info["status"], "Error")

            staff = self.employee(SERVICE)
            frappe.set_user(staff)
            profile = social_inbox.refresh_profile(self.conversation)
            self.assertIsNone(profile["display_name"])
            self.assertEqual(profile["failure"]["reason"], "token_decryption")
            self.assertNotIn("code", profile["failure"])
            self.assertNotIn("fbtrace_id", profile["failure"])

    def test_connections_check_the_configured_pages_messenger_profile(self):
        with patch("requests.request") as remote:
            remote.return_value.status_code = 200
            remote.return_value.json.return_value = {"data": []}
            result = social_inbox.check_connection(self.account.name)
            self.assertEqual(result, {"status": "Connected"})
            self.assertEqual(remote.call_args.args, (
                "GET", f"https://graph.facebook.com/{self.account.graph_version}/{self.account.page_id}/messenger_profile",
            ))
            self.assertEqual(remote.call_args.kwargs["params"]["fields"], "get_started")
            self.assertIn("appsecret_proof", remote.call_args.kwargs["params"])
            remote.return_value.json.return_value = {"id": self.account.page_id}
            invalid = social_inbox.check_connection(self.account.name)
            self.assertEqual(invalid["status"], "Error")
            self.assertEqual(invalid["failure"]["reason"], "unexpected_messenger_profile")

    def test_graph_preserves_ambiguous_status_without_raw_response(self):
        with patch("requests.request") as remote:
            remote.return_value.status_code = 502
            remote.return_value.json.side_effect = ValueError("sensitive example value")
            with self.assertRaises(GraphError) as raised:
                graph(self.account, "POST", f"{self.account.name}/messages", body={})
        self.assertTrue(raised.exception.uncertain)
        self.assertEqual(raised.exception.http_status, 502)
        self.assertNotIn("sensitive example value", str(raised.exception.public_details()))

    def test_profile_uses_messenger_name_fields(self):
        self.incoming()
        with patch("requests.request") as remote:
            remote.return_value.status_code = 200
            remote.return_value.json.return_value = {"first_name": " Simulated ", "last_name": "Tester"}
            result = social_inbox.refresh_profile(self.conversation)
        self.assertEqual(remote.call_args.kwargs["params"]["fields"], "first_name,last_name")
        self.assertEqual(result, {"display_name": "Simulated Tester"})
        self.assertEqual(frappe.db.get_value("Social Conversation", self.conversation, "display_name"), "Simulated Tester")
