"""Loopback-only ingress for the CellphoneS Messenger callback."""

import argparse
import http.client
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

WEBHOOK_PATH = "/api/method/cellphones_c360.api.messenger_webhook.facebook_webhook"
VERIFY_PARAMS = ("hub.mode", "hub.verify_token", "hub.challenge")
MAX_BODY = 1024 * 1024
SIGNATURE = re.compile(r"sha256=[0-9a-f]{64}")


class WebhookProxy(ThreadingHTTPServer):
    request_queue_size = 32
    slots = threading.BoundedSemaphore(32)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        super().process_request(request, address)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()

    def handle_error(self, request, address):
        pass


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(8)
        super().setup()

    def log_message(self, *_args):
        pass

    def deliver(self, status, body):
        self.send_response_only(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        self.forward()

    def do_POST(self):
        self.forward()

    def do_HEAD(self):
        self.deliver(405, b"Method not allowed")

    do_OPTIONS = do_PUT = do_PATCH = do_DELETE = do_TRACE = do_CONNECT = do_HEAD

    def forward(self):
        raw_target = self.requestline.split()[1]
        if raw_target.partition("?")[0] != WEBHOOK_PATH:
            self.deliver(404, b"Not found")
            return
        try:
            target = urlsplit(raw_target)
        except ValueError:
            self.deliver(400, b"Invalid request")
            return
        if target.scheme or target.netloc or target.path != WEBHOOK_PATH or target.fragment:
            self.deliver(404, b"Not found")
            return

        headers = {"Host": self.server.frappe_site, "Accept": "text/plain"}
        body = None
        if self.command == "GET":
            try:
                params = parse_qs(target.query, strict_parsing=True, max_num_fields=len(VERIFY_PARAMS))
            except ValueError:
                self.deliver(400, b"Invalid verification request")
                return
            if set(params) != set(VERIFY_PARAMS) or any(len(values) != 1 for values in params.values()):
                self.deliver(400, b"Invalid verification request")
                return
            values = {key.removeprefix("hub."): params[key][0] for key in VERIFY_PARAMS}
            if any(not re.fullmatch(r"[!-~]{1,256}", value) for value in values.values()):
                self.deliver(400, b"Invalid verification request")
                return
            # Keep the Verify Token out of the origin's URL access log.
            headers.update({f"X-C360-Hub-{key.replace('_', '-')}": value for key, value in values.items()})
        else:
            lengths = self.headers.get_all("Content-Length", [])
            signatures = self.headers.get_all("X-Hub-Signature-256", [])
            if target.query or self.headers.get_all("Transfer-Encoding") or len(lengths) != 1:
                self.deliver(400, b"Invalid request")
                return
            if len(signatures) != 1 or not SIGNATURE.fullmatch(signatures[0]):
                self.deliver(403, b"Forbidden")
                return
            if not re.fullmatch(r"[0-9]{1,10}", lengths[0]) or not 0 < int(lengths[0]) <= MAX_BODY:
                self.deliver(413, b"Invalid body size")
                return
            body = self.rfile.read(int(lengths[0]))
            if len(body) != int(lengths[0]):
                self.deliver(400, b"Incomplete body")
                return
            # Bypass Frappe's generic JSON parsing until the webhook verifies the raw signature.
            headers.update({"Content-Type": "application/octet-stream", "X-Hub-Signature-256": signatures[0]})

        conn = http.client.HTTPConnection("127.0.0.1", self.server.frappe_port, timeout=8)
        try:
            conn.request(self.command, WEBHOOK_PATH, body, headers)
            response = conn.getresponse()
            status = response.status
            result = response.read(1024) if status == 200 else b"Webhook request rejected"
        except (OSError, http.client.HTTPException):
            status, result = 502, b"Webhook temporarily unavailable"
        finally:
            conn.close()
        self.deliver(status, result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--frappe-port", type=int, default=8000)
    parser.add_argument("--site", default="crm.localhost")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", args.site):
        parser.error("invalid Frappe site name")
    with WebhookProxy(("127.0.0.1", args.port), Handler) as server:
        server.frappe_site = args.site
        server.frappe_port = args.frappe_port
        server.serve_forever()


if __name__ == "__main__":
    main()
