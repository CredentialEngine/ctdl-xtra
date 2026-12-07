"""A stand-in for K2's host-sessions API: starts "sessions" that never do anything, and logs every call (the e2e checks
that Cancel killed the right one). python fake_k2.py <port> <log file>"""
import json
import sys
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT, LOG = int(sys.argv[1]), sys.argv[2]
SESSIONS: dict[str, dict] = {}


class H(BaseHTTPRequestHandler):
    def _send(self, code, doc):
        body = json.dumps(doc).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _log(self, what, **kw):
        with open(LOG, "a") as f:
            f.write(json.dumps({"call": what, **kw}) + "\n")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        parts = self.path.split("/host-sessions")[1].strip("/").split("/")
        if parts == [""]:
            sid = str(uuid.uuid4())
            SESSIONS[sid] = {"live": True, "run": body.get("clientRequestId")}
            self._log("spawn", session=sid, run=body.get("clientRequestId"), prompt_chars=len(body.get("prompt", "")))
            return self._send(200, {"sessionId": sid})
        if len(parts) == 2 and parts[1] == "kill":
            s = SESSIONS.get(parts[0])
            self._log("kill", session=parts[0], run=(s or {}).get("run"))
            if not s or not s["live"]:
                return self._send(404, {"killed": False})
            s["live"] = False
            return self._send(200, {"killed": True})
        self._send(404, {"error": "no such route"})

    def do_GET(self):
        sid = self.path.split("/host-sessions/")[1].split("?")[0]
        s = SESSIONS.get(sid)
        if not s or not s["live"]:
            return self._send(404, {})
        self._send(200, {"sessionId": sid, "live": True, "phase": "working", "latest_seq": 0})

    def log_message(self, *a):
        pass


ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
