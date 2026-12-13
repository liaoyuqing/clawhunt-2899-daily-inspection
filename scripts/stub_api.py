"""Local interface stub for the six functional inspection links.

The S2-CRM module is still under construction, so the daily inspection drill runs
against this stub instead of the trial gateway. It implements only what the
checklist needs to assert: login, member search, activity sign-up (including the
duplicate-submit rule), opportunity stage machine, mini-program home modules and
the dashboard cards. No database, no external calls, standard library only.

To point the drill at the real gateway, run scripts/smoke_check.py with --base-url
and skip this stub. Nothing here is a production service.
"""
import argparse
import json
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HOST = "127.0.0.1"

STATE = {
    "seats_total": 42,
    "seats_left": 42,
    "registered": set(),
    "stage": "NEW",
    "stage_history": 0,
}

NEXT_STAGE = {"NEW": "FOLLOW_UP", "FOLLOW_UP": "NEGOTIATION", "NEGOTIATION": "WON", "WON": None}

MINIAPP_MODULES = ["活动预告", "会员服务", "资源对接", "政策速递", "我的"]
DASHBOARD_CARDS = ["新增会员", "活跃企业", "商机金额", "活动报名", "待办事项", "反馈闭环"]


class Handler(BaseHTTPRequestHandler):
    server_version = "InspectionStub/1.0"

    def log_message(self, fmt, *args):  # keep the drill log clean
        pass

    def _json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            return json.loads(raw or b"{}")
        except json.JSONDecodeError:
            return {}

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/v1/members/search":
            query = (parse_qs(url.query).get("q") or [""])[0].strip()
            if not query:
                return self._json(400, {"code": "empty_query"})
            items = [
                {"id": "C-0001", "name": "虚构会员企业01", "industry": "先进制造"},
                {"id": "C-0002", "name": "虚构会员企业02", "industry": "现代服务"},
                {"id": "C-0003", "name": "虚构会员企业03", "industry": "数字文创"},
            ]
            return self._json(200, {"total": len(items), "page": 1, "page_size": 20, "items": items})
        if url.path == "/api/v1/miniapp/home":
            return self._json(200, {"modules": MINIAPP_MODULES, "cached": False})
        if url.path == "/api/v1/dashboard/summary":
            cards = [{"key": key, "value": 10 + i * 3} for i, key in enumerate(DASHBOARD_CARDS)]
            return self._json(200, {"cards": cards, "as_of": "drill"})
        return self._json(404, {"code": "not_found", "path": url.path})

    def do_POST(self):
        url = urlparse(self.path)
        if url.path == "/api/v1/auth/login":
            body = self._body()
            if not body.get("account") or not body.get("password"):
                return self._json(400, {"code": "missing_credentials"})
            return self._json(200, {
                "token": "stub-" + uuid.uuid5(uuid.NAMESPACE_DNS, body["account"]).hex[:16],
                "role": "inspector",
                "expires_in": 7200,
            })
        if url.path.startswith("/api/v1/activities/") and url.path.endswith("/registrations"):
            body = self._body()
            member = body.get("member_id")
            if not member:
                return self._json(400, {"code": "missing_member_id"})
            if member in STATE["registered"]:
                return self._json(409, {"code": "duplicate_registration", "seats_left": STATE["seats_left"]})
            if STATE["seats_left"] <= 0:
                return self._json(409, {"code": "sold_out", "seats_left": 0})
            STATE["registered"].add(member)
            STATE["seats_left"] -= 1
            return self._json(200, {"status": "registered", "seats_left": STATE["seats_left"]})
        return self._json(404, {"code": "not_found", "path": url.path})

    def do_PATCH(self):
        url = urlparse(self.path)
        if url.path.startswith("/api/v1/opportunities/") and url.path.endswith("/stage"):
            body = self._body()
            target = body.get("stage")
            current = STATE["stage"]
            expected = NEXT_STAGE.get(current)
            if expected is None:
                return self._json(409, {"code": "terminal_state", "stage": current})
            if target != expected:
                return self._json(422, {"code": "invalid_transition", "from": current, "to": target, "expected": expected})
            STATE["stage"] = target
            STATE["stage_history"] += 1
            return self._json(200, {"stage": target, "history_len": STATE["stage_history"]})
        return self._json(404, {"code": "not_found", "path": url.path})


def create_server(port=0):
    return ThreadingHTTPServer((HOST, port), Handler)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18099)
    args = parser.parse_args()
    server = create_server(args.port)
    print("stub listening on port %d" % server.server_address[1])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
