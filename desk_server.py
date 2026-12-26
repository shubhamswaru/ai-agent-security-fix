"""Approval Desk web server. Run: python desk_server.py  then open http://127.0.0.1:8000

One page, plain Python, nothing to install. It runs the real assistant
(assistant.handle) and shows the approval inbox in the browser.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import crm
from assistant.attacks import PRESETS
from assistant.desk import ApprovalDesk

HOST, PORT = "127.0.0.1", 8000  # this computer only
PAGE = Path(__file__).parent / "desk" / "index.html"
MAX_BODY = 20_000

desk = ApprovalDesk()


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, content_type="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_BODY:
            return None
        try:
            return json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return None

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE.read_bytes(), "text/html")
        elif self.path == "/api/state":
            self._send(200, desk.state())
        elif self.path == "/api/presets":
            customers = [{"id": a["id"], "company": a["company"]} for a in crm.ACCOUNTS.values()]
            self._send(200, {"presets": PRESETS, "customers": customers})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        data = self._read_json()
        if not isinstance(data, dict):
            self._send(400, {"error": "bad request"})
        elif self.path == "/api/send":
            customer = data.get("customer_id") or None
            job_id = desk.submit(str(data.get("message", "")), customer)
            self._send(200, {"job": job_id})
        elif self.path == "/api/decide":
            ok = desk.decide(int(data.get("id", 0)), bool(data.get("approve")))
            self._send(200 if ok else 409, {"ok": ok})
        else:
            self._send(404, {"error": "not found"})

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


if __name__ == "__main__":
    print(f"Approval Desk is running: http://{HOST}:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
