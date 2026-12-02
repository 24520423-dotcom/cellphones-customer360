import base64
import hmac
import json
import secrets
import time
from unittest.mock import patch
from uuid import uuid4

import frappe
from frappe.tests.utils import FrappeTestCase
from werkzeug.wrappers import Request

from cellphones_c360.api import chat, social_inbox
from cellphones_c360.patches.install_website_chat import execute
from cellphones_c360.permissions import SERVICE
from cellphones_c360.social import website


class TestWebsiteChat(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, frappe.session.user)
        frappe.set_user("Administrator")
        execute()
        service = self._user(chat.ROLE)
        self.secret = secrets.token_hex(32)
        config = patch.dict(frappe.conf, {"c360_chat_integration_user": service, "c360_chat_secret": self.secret})
        config.start()
        self.addCleanup(config.stop)
        self.email = f"cv11-{uuid4().hex}@example.test"
        self.phone = f"0200{secrets.randbelow(10**7):07}"
        self.name = "Synthetic Website QA"
        self.token = secrets.token_hex(32)
        self.conversation = website.conversation_name(self.token)

    def _user(self, role):
        return frappe.get_doc({
            "doctype": "User", "email": f"cv11-{uuid4().hex}@example.test",
            "first_name": "Synthetic Inbox user", "user_type": "System User",
            "send_welcome_email": 0, "roles": [{"role": role}],
        }).insert().name

    def _send(self, action, *, token=None, tamper=False, **values):
        payload = {"action": action, "token": token or self.token, **values}
        timestamp = str(int(time.time()))
        content = json.dumps(payload).encode()
        signature = base64.b64encode(hmac.digest(
            self.secret.encode(), timestamp.encode() + b"." + content, "sha256",
        )).decode()
        request = Request.from_values(method="POST", data=content + (b" " if tamper else b""), headers={
            "Content-Type": "application/json", "X-C360-Timestamp": timestamp, "X-C360-Signature": signature,
        })
        actor = frappe.session.user
        frappe.set_user("Guest")
        try:
            with patch.object(frappe.local, "request", request, create=True):
                return chat.bridge()
        finally:
            frappe.set_user(actor)

    def _open(self, **overrides):
        return self._send("open", **{
            "customer_name": self.name, "phone_number": self.phone, "email": self.email,
            "content": "Synthetic first message", "request_id": str(uuid4()), **overrides,
        })

    def _customer(self):
        return frappe.get_doc({
            "doctype": "C360 Customer", "customer_name": self.name,
            "email": self.email, "phone_number": self.phone,
        }).insert().name

    def test_website_reply_and_reload_are_idempotent(self):
        opened = self._open(email="")
        self.assertEqual(opened["status"], "New")
        self.assertEqual(opened["messages"], self._open(email="")["messages"])
        self.assertEqual(frappe.db.count("C360 Customer", {"phone_number": self.phone}), 1)
        request = str(uuid4())
        social_inbox.send_message(self.conversation, "Synthetic employee reply", request)
        social_inbox.send_message(self.conversation, "Synthetic employee reply", request)
        self.assertEqual(self._send("poll")["status"], "Open")
        messages = self._send("poll")["messages"]
        self.assertEqual([m["sender"] for m in messages], ["Customer", "Agent"])
        self.assertEqual(messages[1]["content"], "Synthetic employee reply")
        self.assertTrue(messages[1]["sent_at"])
        self.assertNotIn("sent_by", messages[1])
        social_inbox.update_status(self.conversation, "Resolved")
        follow_up = {"content": "Synthetic follow-up", "request_id": str(uuid4())}
        result = self._send("send", **follow_up)
        self.assertEqual(result["status"], "Open")
        self.assertEqual(result, self._send("send", **follow_up))

    def test_intake_reuses_customer_and_reviewer_can_link(self):
        customer = self._customer()
        self._open()
        self.assertEqual(frappe.db.get_value("Social Conversation", self.conversation, "customer"), customer)
        self.assertEqual(len(social_inbox.get_customer_interactions(customer)["items"]), 1)
        other = secrets.token_hex(32)
        self._open(token=other, customer_name="Synthetic name mismatch")
        pending = website.conversation_name(other)
        detail = social_inbox.get_messages(pending)["conversation"]
        self.assertEqual(detail["identity_status"], "Needs Review")
        self.assertFalse(detail["customer"])
        self.assertFalse(detail["can_create_lead"])
        social_inbox.link_customer(pending, customer, True, "Synthetic identity verified in Inbox")
        result = social_inbox.get_messages(pending)["conversation"]
        self.assertEqual(result["identity_status"], "Linked")
        self.assertEqual(result["customer"]["name"], customer)
        self.assertFalse(result["lead"])
        self.assertEqual(frappe.db.count("C360 Customer", {"phone_number": self.phone}), 1)
        self.assertTrue(result["can_create_lead"])
        lead = social_inbox.create_lead(pending, self.name)
        self.assertEqual(frappe.db.get_value("CRM Lead", lead["name"], "source"), "Website")
        self.assertEqual(social_inbox.get_messages(pending)["conversation"]["lead"], lead["name"])
        self.assertEqual(social_inbox.create_lead(pending, self.name), lead)

    def test_inbox_role_and_channel_filters(self):
        self._open()
        employee = self._user(SERVICE)
        other = self._user(SERVICE)
        frappe.set_user(employee)
        self.assertIn(self.conversation, [row["name"] for row in social_inbox.get_conversations(
            channel=website.CHANNEL, search=self.email,
        )["items"]])
        self.assertNotIn(self.conversation, [row["name"] for row in social_inbox.get_conversations(
            channel="Facebook Messenger", search=self.email,
        )["items"]])
        social_inbox.assign_conversation(self.conversation, employee)
        frappe.set_user(other)
        with self.assertRaises(frappe.DoesNotExistError):
            social_inbox.get_messages(self.conversation)

    def test_visitor_cannot_read_another_sessions_messages(self):
        opened = self._open()
        other = secrets.token_hex(32)
        self.assertEqual(self._send("poll", token=other)["messages"], [])
        with self.assertRaises(frappe.PermissionError):
            self._send("poll", token=other, before=opened["messages"][0]["id"])
        with self.assertRaises(frappe.PermissionError):
            self._send("poll", tamper=True)
