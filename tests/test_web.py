"""Automated regression tests for Finora web server, auth, quotas, and API hygiene."""
import http.cookiejar
import json
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "src" / "web"
sys.path.insert(0, str(WEB_DIR))

import auth_store as auth  # noqa: E402
import server as srv  # noqa: E402


class NoRedirect(urllib.request.HTTPRedirectHandler):
    pass


def make_client():
    cj = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj), NoRedirect()), cj


def req(opener, url: str, method: str = "GET", data: bytes | None = None, headers: dict | None = None):
    r = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with opener.open(r, timeout=10) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw.decode("utf-8")) if raw and resp.headers.get("Content-Type", "").startswith("application/json") else raw
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            body = raw
        return e.code, body


def main() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        auth.DB_PATH = Path(tmpdir) / "test_finora.db"
        auth._FAILED_LOGINS.clear()
        auth.init_db()

        httpd = srv.FinoraHTTPServer(("127.0.0.1", 0), srv.FinoraWebHandler)
        port = httpd.server_address[1]
        base = f"http://127.0.0.1:{port}"
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()

        try:
            opener, cj = make_client()

            # 1. Direct routes + HEAD + path traversal
            for route in ("/", "/login", "/register", "/auth"):
                st, _ = req(opener, f"{base}{route}")
                assert st == 200, f"Expected 200 for {route}, got {st}"
            st, _ = req(opener, f"{base}/", method="HEAD")
            assert st == 200, f"Expected 200 for HEAD /, got {st}"
            st, _ = req(opener, f"{base}/../server.py")
            assert st == 404, f"Expected 404 for traversal, got {st}"

            # 2. Unauthenticated status & protected API gates
            st, body = req(opener, f"{base}/api/cluster/status")
            assert st == 200 and body["probed"] is False and body["healthy"] is None, body
            for protected in ("/api/runs",):
                st, _ = req(opener, f"{base}{protected}")
                assert st == 401, f"Expected 401 for {protected}, got {st}"
            st, _ = req(opener, f"{base}/api/ask", method="POST", data=b'{"question":"test"}', headers={"Content-Type": "application/json"})
            assert st == 401

            # 3. Malformed / non-dict JSON & 413 payload limit
            for bad in (b"[1, 2]", b'"hello"', b"{badjson"):
                st, _ = req(opener, f"{base}/api/auth/login", method="POST", data=bad, headers={"Content-Type": "application/json"})
                assert st == 400, f"Expected 400 for {bad!r}, got {st}"
            big = b'{"x":"' + (b"a" * 270_000) + b'"}'
            st, _ = req(opener, f"{base}/api/auth/login", method="POST", data=big, headers={"Content-Type": "application/json"})
            assert st == 413, f"Expected 413 for oversized body, got {st}"

            # 4. Register enforces >= 8 chars, defaults to starter, omits token from JSON
            st, _ = req(opener, f"{base}/api/auth/register", method="POST",
                        data=json.dumps({"name": "Test", "email": "u1@finora.ai", "password": "123"}).encode(),
                        headers={"Content-Type": "application/json"})
            assert st == 400
            st, body = req(opener, f"{base}/api/auth/register", method="POST",
                           data=json.dumps({"name": "Test", "email": "u1@finora.ai", "password": "StrongPass#1"}).encode(),
                           headers={"Content-Type": "application/json"})
            assert st == 200 and body["user"]["plan"] == "starter" and "token" not in body, body

            # 5. Starter plan caps /api/run/bug-lab, /api/run/test, /api/run/pi
            st, body = req(opener, f"{base}/api/run/bug-lab", method="POST",
                           data=json.dumps({"points": 10_000_000, "workers": 6}).encode(),
                           headers={"Content-Type": "application/json"})
            assert st == 200 and body["kind"] == "upgrade_required" and body["suggested_plan"] == "pro", body

            # Correctness suite scales to the plan (no Enterprise/Ray gate):
            # Starter asking for 6 ranks is capped by ranks only and pointed at Pro.
            st, body = req(opener, f"{base}/api/run/test", method="POST",
                           data=json.dumps({"workers": 6}).encode(),
                           headers={"Content-Type": "application/json"})
            assert st == 200 and body["kind"] == "upgrade_required" and body["suggested_plan"] == "pro", body
            assert not any("Ray" in r for r in body["reasons"]), body

            # Bug Lab truly needs >= 2 ranks, so Starter is denied even at workers=1
            st, body = req(opener, f"{base}/api/run/bug-lab", method="POST",
                           data=json.dumps({"points": 1_000_000, "workers": 1}).encode(),
                           headers={"Content-Type": "application/json"})
            assert st == 200 and body["kind"] == "upgrade_required", body

            # Landing copy matches enforced quotas; histogram starts labelled as preview
            st, html = req(opener, f"{base}/")
            assert st == 200 and b"200M monthly path quota" in html and b"Preview" in html, html[:200]

            # 6. Enterprise at quota limit never suggests upgrading to enterprise
            ent = auth.set_user_plan(body.get("user", {}).get("id", 2), "enterprise")
            denied = auth.check_plan_limits({**ent, "paths_used": ent["paths_quota"]}, 6, 1_000_000)
            assert denied is not None and denied["suggested_plan"] is None, denied

            # 7. Rate limit after 5 failed logins -> 429
            opener2, _ = make_client()
            for _ in range(5):
                st, _ = req(opener2, f"{base}/api/auth/login", method="POST",
                            data=json.dumps({"email": "u1@finora.ai", "password": "wrongpassword"}).encode(),
                            headers={"Content-Type": "application/json"})
                assert st == 400
            st, _ = req(opener2, f"{base}/api/auth/login", method="POST",
                        data=json.dumps({"email": "u1@finora.ai", "password": "wrongpassword"}).encode(),
                        headers={"Content-Type": "application/json"})
            assert st == 429, f"Expected 429 rate limit, got {st}"

            print("PASS: All Finora web server, auth, routing, quota, and security tests passed.")
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    main()
