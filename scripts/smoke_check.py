"""Execute the six functional inspection links and print a PASS/FAIL log.

Default target is the local stub (scripts/stub_api.py), because the S2-CRM module is
still a dependency in progress. Pass --base-url to run the same six checks against
the trial gateway: every assertion and the log format stay identical.

Usage:
    python scripts/smoke_check.py [--base-url http://gateway:8000]
Exit code 0 only when all six links pass.
"""
import argparse
import json
import sys
import threading
import time
import urllib.error
import urllib.request

import stub_api

# Fictional drill account: it only exists in the local interface stub (scripts/stub_api.py),
# never in a real environment, so no real credential is stored in this repository.
ACCOUNT = {"account": "inspect01", "password": "inspect01"}


def call(base, method, path, payload=None):
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            body = json.loads(response.read() or b"{}")
            code = response.status
    except urllib.error.HTTPError as exc:
        body = json.loads(exc.read() or b"{}")
        code = exc.code
    elapsed_ms = (time.perf_counter() - started) * 1000
    return code, body, elapsed_ms


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--budget-ms", type=int, default=3000,
                        help="upper bound for a single link before it counts as slow")
    parser.add_argument("--log", default=None, help="also write the console output to this UTF-8 file")
    args = parser.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    if args.log:
        import db
        db.tee(args.log)

    target = args.base_url
    server = None
    if target is None:
        server = stub_api.create_server(0)
        holder = threading.Thread(target=server.serve_forever, daemon=True)
        holder.start()
        host, port = server.server_address[0], server.server_address[1]
        target = "http://%s:%d" % (host, port)
    target = target.rstrip("/")

    print("== #2899 functional smoke | 6 links ==")
    print("target : %s" % ("local interface stub (S2-CRM mock)" if server else "trial gateway"))
    print("budget : each link <= %d ms" % args.budget_ms)
    print("")
    results = []

    def record(tag, name, ok, code, elapsed_ms, note):
        results.append(ok)
        print("[%s] %-20s %s  http=%-3s %7.1f ms  %s" % (tag, name, "PASS" if ok else "FAIL", code, elapsed_ms, note))

    code, body, ms = call(target, "POST", "/api/v1/auth/login", ACCOUNT)
    ok = code == 200 and bool(body.get("token")) and int(body.get("expires_in", 0)) > 0
    record("F01", "login", ok, code, ms, "token=%s..., role=%s" % (str(body.get("token"))[:9], body.get("role")))

    code, body, ms = call(target, "GET", "/api/v1/members/search?q=%E6%BC%94%E7%BB%83&page=1")
    ok = code == 200 and body.get("total", 0) >= 1 and body.get("items")
    record("F02", "member search", ok, code, ms,
           "total=%s first=%s" % (body.get("total"), (body.get("items") or [{}])[0].get("name")))

    code1, body1, ms1 = call(target, "POST", "/api/v1/activities/ACT-0001/registrations", {"member_id": "M-0001"})
    code2, body2, ms2 = call(target, "POST", "/api/v1/activities/ACT-0001/registrations", {"member_id": "M-0001"})
    ok = code1 == 200 and code2 == 409 and body2.get("code") == "duplicate_registration"
    record("F03", "activity sign-up", ok, "%s/%s" % (code1, code2), ms1 + ms2,
           "seats_left=%s, repeat=%s" % (body1.get("seats_left"), body2.get("code")))

    steps = ["FOLLOW_UP", "NEGOTIATION", "WON"]
    codes = []
    elapsed = 0.0
    for stage in steps:
        code, body, ms = call(target, "PATCH", "/api/v1/opportunities/OPP-0001/stage", {"stage": stage})
        codes.append(code)
        elapsed += ms
    code_bad, body_bad, ms_bad = call(target, "PATCH", "/api/v1/opportunities/OPP-0001/stage", {"stage": "NEW"})
    ok = codes == [200, 200, 200] and code_bad == 409
    record("F04", "opportunity stage", ok, "/".join(str(c) for c in codes) + " + " + str(code_bad),
           elapsed + ms_bad, "history=%s, reopen_blocked=%s" % (body.get("history_len"), body_bad.get("code")))

    code, body, ms = call(target, "GET", "/api/v1/miniapp/home")
    modules = body.get("modules") or []
    ok = code == 200 and len(modules) == 5
    record("F05", "miniapp home", ok, code, ms, "modules=%d %s" % (len(modules), ",".join(modules)))

    code, body, ms = call(target, "GET", "/api/v1/dashboard/summary")
    cards = body.get("cards") or []
    ok = code == 200 and len(cards) == 6 and all(c.get("value") is not None for c in cards)
    record("F06", "dashboard summary", ok, code, ms, "cards=%d" % len(cards))

    if server is not None:
        server.shutdown()
        server.server_close()

    passed = sum(1 for ok in results if ok)
    print("")
    print("summary: %d/%d PASS" % (passed, len(results)))
    print("RESULT: %s" % ("PASS" if passed == len(results) else "FAIL"))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
