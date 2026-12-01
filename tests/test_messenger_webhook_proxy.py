import http.client
import importlib.util
import io
import json
import logging
import unittest
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode

MODULE_PATH = Path(__file__).resolve().parents[1] / "deployment/cellphones-c360/messenger_webhook_proxy.py"
SPEC = importlib.util.spec_from_file_location("messenger_webhook_proxy", MODULE_PATH)
proxy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(proxy)


class Origin(proxy.BaseHTTPRequestHandler):
    requests = []

    def log_message(self, *_args):
        pass

    def deliver(self, body=b""):
        self.requests.append((self.command, self.path, dict(self.headers), body))
        self.send_response_only(200)
        self.end_headers()
        self.wfile.write(b"0012" if self.command == "GET" else b"EVENT_RECEIVED")

    def do_GET(self):
        self.deliver()

    def do_POST(self):
        self.deliver(self.rfile.read(int(self.headers["Content-Length"])))


class TestMessengerProxy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.origin = proxy.WebhookProxy(("127.0.0.1", 0), Origin)
        cls.server = proxy.WebhookProxy(("127.0.0.1", 0), proxy.Handler)
        cls.server.frappe_site = "messenger-ci.localhost"
        cls.server.frappe_port = cls.origin.server_port
        for server in (cls.origin, cls.server):
            Thread(target=server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for server in (cls.server, cls.origin):
            server.shutdown()
            server.server_close()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, response.read(), response.getheader("Content-Type")
        finally:
            conn.close()

    def test_restricts_route_and_methods(self):
        start = len(Origin.requests)
        for path in ("/crm", "/login", "/api/resource/User", proxy.WEBHOOK_PATH + "/"):
            self.assertEqual(self.request("GET", path)[0], 404)
        self.assertEqual(self.request("PUT", proxy.WEBHOOK_PATH)[0], 405)
        self.assertEqual(self.request("POST", proxy.WEBHOOK_PATH, b"{}")[0], 403)
        self.assertEqual(len(Origin.requests), start)

    def test_strips_query_and_untrusted_headers(self):
        query = urlencode({"hub.mode": "subscribe", "hub.verify_token": "synthetic", "hub.challenge": "0012"})
        path = proxy.WEBHOOK_PATH + "?" + query
        status, body, content_type = self.request("GET", path, headers={"Cookie": "sid=synth", "Authorization": "synthetic"})
        self.assertEqual((status, body, content_type), (200, b"0012", "text/plain; charset=utf-8"))
        _, request_path, headers, _ = Origin.requests[-1]
        self.assertEqual(request_path, proxy.WEBHOOK_PATH)
        self.assertEqual(headers["X-C360-Hub-verify-token"], "synthetic")
        self.assertNotIn("Cookie", headers)
        self.assertNotIn("Authorization", headers)
        self.assertEqual(self.request("GET", path + "&extra=opaque&cmd=frappe.auth.get_logged_user&")[0], 200)
        _, request_path, headers, _ = Origin.requests[-1]
        self.assertEqual(request_path, proxy.WEBHOOK_PATH)
        self.assertNotIn("cmd", headers)
        self.assertEqual(self.request("GET", path + "&hub.verify_token=duplicate")[0], 400)
        self.assertEqual(self.request("GET", path.replace("0012", "%0D%0A"))[0], 400)

    def test_forwarding_preserves_exact_bytes(self):
        payload = '  {"message":"[SIMULATION] chào"}\n'.encode()
        status, body, _ = self.request(
            "POST", proxy.WEBHOOK_PATH, payload,
            {"X-Hub-Signature-256": "sha256=" + "1" * 64, "Content-Type": "application/json"},
        )
        self.assertEqual((status, body), (200, b"EVENT_RECEIVED"))
        _, _, headers, forwarded = Origin.requests[-1]
        self.assertEqual(forwarded, payload)
        self.assertEqual(headers["Content-Type"], "application/octet-stream")
        self.assertEqual(headers["Host"], "messenger-ci.localhost")

    def test_diagnostics_exclude_request_and_response_data(self):
        output = io.StringIO()
        logger = logging.Logger("messenger_test")
        logger.addHandler(logging.StreamHandler(output))
        self.server.diagnostic_logger = logger
        self.addCleanup(setattr, self.server, "diagnostic_logger", None)
        query = urlencode({
            "hub.mode": "subscribe", "hub.verify_token": "synthetic-secret-not-for-logs", "hub.challenge": "0012",
        })
        status, _, _ = self.request("GET", proxy.WEBHOOK_PATH + "?" + query, headers={
            "User-Agent": "facebookexternalhit synthetic-user-agent-data",
            "Cf-Ray": "0123456789abcdef-SIN",
        })
        self.assertEqual(status, 200)
        entries = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual([row["event"] for row in entries], ["received", "verification_parameters", "responded"])
        self.assertEqual(len({row["id"] for row in entries}), 1)
        self.assertEqual(entries[0]["client"], "meta_like")
        self.assertEqual(entries[-1]["upstream_status"], 200)
        self.assertTrue(entries[-1]["challenge_matches"])
        for secret in (query, "synthetic-secret-not-for-logs", "synthetic-user-agent-data", '"0012"'):
            self.assertNotIn(secret, output.getvalue())
