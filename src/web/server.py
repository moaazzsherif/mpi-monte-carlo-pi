"""Zero-dependency HTTP server for Finora Distributed FinTech SaaS Platform."""
import argparse
import json
import mimetypes
import sys
import traceback
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent
STATIC_DIR = WEB_DIR / "static"
sys.path.insert(0, str(WEB_DIR))

import auth_store as auth  # noqa: E402
import job_runner as jr  # noqa: E402
import qa_engine as qa  # noqa: E402


class PayloadTooLargeError(Exception):
    """Raised when HTTP request body exceeds maximum allowed size."""


class FinoraWebHandler(BaseHTTPRequestHandler):
    """Serve Finora UI, auth/plan management, and cluster-backed risk & pricing APIs."""

    server_version = "FinoraSaaS/1.0"

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        sys.stdout.write(f"[FINORA] {self.address_string()} - {format % args}\n")
        sys.stdout.flush()

    def _get_session_token(self) -> str | None:
        raw_cookie = self.headers.get("Cookie", "")
        if raw_cookie:
            c = SimpleCookie()
            c.load(raw_cookie)
            if "finora_session" in c:
                return c["finora_session"].value
        auth_hdr = self.headers.get("Authorization", "")
        if auth_hdr.startswith("Bearer "):
            return auth_hdr[7:].strip()
        return None

    def _session_cookie(self, value: str, max_age: int | None = None) -> str:
        proto = (self.headers.get("X-Forwarded-Proto") or "").lower()
        secure_attr = "; Secure" if proto == "https" else ""
        age_attr = f"; Max-Age={max_age}" if max_age is not None else ""
        return f"finora_session={value}; Path=/; HttpOnly; SameSite=Lax{secure_attr}{age_attr}"

    def _current_user(self) -> dict | None:
        return auth.get_user_by_token(self._get_session_token())

    def _send_json(self, status: int, payload: dict, cookie_header: str | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cookie_header:
            self.send_header("Set-Cookie", cookie_header)
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0") or "0")
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if length < 0:
            raise ValueError("Invalid Content-Length header.")
        if length > 262_144:
            raise PayloadTooLargeError("Payload exceeds 256 KB limit.")
        if length == 0:
            return {}
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid JSON request body.") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def _serve_static(self, rel_path: str, head_only: bool = False) -> None:
        clean = "index.html" if rel_path in {"", "/"} else rel_path.lstrip("/")
        static_root = STATIC_DIR.resolve()
        target = (STATIC_DIR / clean).resolve()
        if not target.is_relative_to(static_root) or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "File not found"})
            return
        mime, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not head_only:
            self.wfile.write(data)

    def _record_user_run(self, user: dict, res: dict) -> dict:
        """Persist compute run metrics to SQLite and return refreshed user quota info."""
        kind = res.get("kind", "")
        if kind == "risk":
            r = res["result"]
            auth.record_run(
                user["id"], "risk",
                f"S0={r['S0']} K={r['K']} σ={r['sigma']*100:.0f}% -> MC={r['mc_price']:.4f} (P={r['target_prob_pct']:.1f}%)",
                r["processes"], r["paths"], r["elapsed_sec"],
                {"mc_price": r["mc_price"], "bs_price": r["bs_price"], "in_95_ci": r["in_95_ci"]},
            )
        elif kind == "cutoff":
            auth.record_run(
                user["id"], "cutoff",
                f"Cut-Off {res['options']} opts: 1R={res['single']['elapsed_sec']:.3f}s vs {res['workers']}R={res['cluster']['elapsed_sec']:.3f}s ({res['speedup']}x)",
                res["workers"], res["total_paths_simulated"], res["cluster"]["elapsed_sec"],
                {"speedup": res["speedup"], "beat_sla": res["cluster"]["beat_sla"]},
            )
        elif kind == "option":
            r = res["result"]
            auth.record_run(
                user["id"], "option",
                f"Option x{r['options']} ({r['paths_per_option']:,} paths) -> MC={r['mc_price']:.4f}",
                r["processes"], r["options"] * r["paths_per_option"], r["elapsed_sec"],
                {"mc_price": r["mc_price"], "bs_price": r["bs_price"]},
            )
        elif kind == "pi_single":
            r = res["result"]
            auth.record_run(
                user["id"], f"pi_{res['mode']}",
                f"Pi ({res['mode'].upper()}) {r['total_points']:,} pts -> {r['estimated_pi']:.6f}",
                res["workers"], r["total_points"], r["elapsed_sec"],
                {"estimated_pi": r["estimated_pi"]},
            )
        elif kind == "pi_compare":
            m = res["results"]["mpi"]
            auth.record_run(
                user["id"], "pi_compare",
                f"Serial vs MPI vs Ray ({res['points']:,} pts) -> {m['speedup']}x",
                res["workers"], res["points"] * 3, m["elapsed_sec"],
                {"exact_match": res["exact_match"]},
            )
        elif kind == "bug_lab":
            auth.record_run(
                user["id"], "bug_lab",
                f"Bug Lab ({res['requested_points']:,} pts): buggy diff={res['buggy']['inside_diff']} -> fixed diff=0",
                res["workers"], res["requested_points"] * 3, res["fixed"]["data"]["elapsed_sec"],
                {"exact_match": res["fixed"]["exact_oracle_match"]},
            )
        elif kind == "test":
            auth.record_run(
                user["id"], "test",
                f"Correctness Suite ({res['workers']}W): {'PASS' if res['passed'] else 'FAIL'}",
                res["workers"], 0, res["wall_sec"],
                {"passed": res["passed"]},
            )
        refreshed = auth.get_user_by_token(self._get_session_token())
        if refreshed:
            res["user"] = refreshed
        return res

    def do_HEAD(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path in {"/login", "/register", "/auth"}:
            self._serve_static("/", head_only=True)
            return
        if path.startswith("/api/"):
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            return
        self._serve_static(path, head_only=True)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        try:
            if path in {"/login", "/register", "/auth"}:
                self._serve_static("/")
                return
            if path == "/api/cluster/status":
                user = self._current_user()
                wants_probe = ("probe=0" not in self.path) and (user is not None)
                self._send_json(HTTPStatus.OK, jr.get_cluster_status(probe=wants_probe))
                return
            if path == "/api/plans":
                self._send_json(HTTPStatus.OK, {"plans": list(auth.PLANS.values())})
                return
            if path == "/api/auth/me":
                user = self._current_user()
                self._send_json(HTTPStatus.OK, {"authenticated": user is not None, "user": user, "plans": list(auth.PLANS.values())})
                return
            if path == "/api/runs":
                user = self._current_user()
                if not user:
                    self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Sign in required"})
                    return
                self._send_json(HTTPStatus.OK, {"runs": auth.list_runs(user["id"])})
                return
            self._serve_static(path)
        except Exception as exc:  # noqa: BLE001
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        try:
            body = self._read_json_body()

            # Auth endpoints
            if path == "/api/auth/register":
                user, token = auth.register_user(
                    body.get("name", ""), body.get("email", ""), body.get("password", "")
                )
                self._send_json(
                    HTTPStatus.OK, {"user": user},
                    cookie_header=self._session_cookie(token),
                )
                return
            if path == "/api/auth/login":
                client_ip = self.client_address[0] if self.client_address else "local"
                user, token = auth.login_user(body.get("email", ""), body.get("password", ""), client_ip=client_ip)
                self._send_json(
                    HTTPStatus.OK, {"user": user},
                    cookie_header=self._session_cookie(token),
                )
                return
            if path == "/api/auth/demo":
                user, token = auth.login_demo()
                self._send_json(
                    HTTPStatus.OK, {"user": user},
                    cookie_header=self._session_cookie(token),
                )
                return
            if path == "/api/auth/logout":
                auth.logout_token(self._get_session_token() or "")
                self._send_json(
                    HTTPStatus.OK, {"ok": True},
                    cookie_header=self._session_cookie("", max_age=0),
                )
                return

            user = self._current_user()
            if not user:
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Please sign in first to run Finora simulations."})
                return

            if path == "/api/auth/plan":
                updated = auth.set_user_plan(user["id"], body.get("plan", "pro"))
                self._send_json(HTTPStatus.OK, {"user": updated})
                return

            if path == "/api/ask":
                res = qa.handle_ask(
                    body.get("question", ""),
                    lang=body.get("lang", "en"),
                    user=user,
                    action=body.get("action"),
                )
                self._send_json(HTTPStatus.OK, self._record_user_run(user, res))
                return

            if path == "/api/run/risk":
                workers = int(body.get("workers", user["plan_info"]["max_workers"]))
                paths = int(body.get("paths", min(20_000_000, user["plan_info"]["max_paths"])))
                denied = auth.check_plan_limits(user, workers, paths)
                if denied:
                    self._send_json(HTTPStatus.OK, denied)
                    return
                res = jr.run_risk_advisor(
                    S0=body.get("S0", 100.0), K=body.get("K", 105.0),
                    r=body.get("r", 0.05), sigma=body.get("sigma", 0.20),
                    T=body.get("T", 1.0), target=body.get("target"),
                    paths=paths, workers=workers, seed=body.get("seed", 42),
                )
                self._send_json(HTTPStatus.OK, self._record_user_run(user, res))
                return

            if path == "/api/run/cutoff":
                workers = int(body.get("workers", user["plan_info"]["max_workers"]))
                options = int(body.get("options", min(25, user["plan_info"]["max_options"])))
                paths_per_opt = int(body.get("paths_per_option", 1_000_000))
                total_c = options * paths_per_opt * (2 if workers > 1 else 1)
                denied = auth.check_plan_limits(user, workers, paths_per_opt, options=options, total_consumed=total_c)
                if denied:
                    self._send_json(HTTPStatus.OK, denied)
                    return
                res = jr.run_cutoff_sim(
                    options=options, paths_per_option=paths_per_opt,
                    cluster_workers=workers, sla_sec=body.get("sla_sec", 0.65),
                    S0=body.get("S0", 100.0), K=body.get("K", 105.0),
                    r=body.get("r", 0.05), sigma=body.get("sigma", 0.20), T=body.get("T", 1.0),
                )
                self._send_json(HTTPStatus.OK, self._record_user_run(user, res))
                return

            if path == "/api/run/pi":
                workers = int(body.get("workers", user["plan_info"]["max_workers"]))
                points = int(body.get("points", min(20_000_000, user["plan_info"]["max_paths"])))
                mode = body.get("mode", "mpi")
                total_c = points * 3 if mode == "compare" else points
                denied = auth.check_plan_limits(
                    user, workers, points,
                    engine=("ray" if mode in {"ray", "compare"} else "mpi"),
                    total_consumed=total_c,
                )
                if denied:
                    self._send_json(HTTPStatus.OK, denied)
                    return
                res = jr.run_pi(
                    mode=mode, points=points, workers=workers,
                    seed=body.get("seed", 42), block_size=body.get("block_size", 500_000),
                )
                self._send_json(HTTPStatus.OK, self._record_user_run(user, res))
                return

            if path == "/api/run/option":
                workers = int(body.get("workers", user["plan_info"]["max_workers"]))
                paths = int(body.get("paths", min(20_000_000, user["plan_info"]["max_paths"])))
                options = int(body.get("options", 1))
                denied = auth.check_plan_limits(user, workers, paths, options=options)
                if denied:
                    self._send_json(HTTPStatus.OK, denied)
                    return
                res = jr.run_option(
                    S0=body.get("S0", 100.0), K=body.get("K", 105.0),
                    r=body.get("r", 0.05), sigma=body.get("sigma", 0.20),
                    T=body.get("T", 1.0), paths=paths, options=options,
                    workers=workers, seed=body.get("seed", 42),
                )
                self._send_json(HTTPStatus.OK, self._record_user_run(user, res))
                return

            if path == "/api/run/bug-lab":
                workers = int(body.get("workers", 6))
                points = int(body.get("points", 10_000_000))
                # Bug Lab compares duplicate-seed ranks, so it truly needs >= 2 ranks;
                # check that real requirement instead of letting the runner clamp up past the plan.
                denied = auth.check_plan_limits(user, max(workers, 2), points, total_consumed=points * 3)
                if denied:
                    self._send_json(HTTPStatus.OK, denied)
                    return
                res = jr.run_bug_lab(
                    points=points,
                    workers=workers,
                    seed=body.get("seed", 42),
                )
                self._send_json(HTTPStatus.OK, self._record_user_run(user, res))
                return

            if path == "/api/run/test":
                # Verification suite, not a Ray workload: scale it to the plan instead of gating it to Enterprise.
                workers = int(body.get("workers", user["plan_info"]["max_workers"]))
                points = min(10_000_000, user["plan_info"]["max_paths"])
                denied = auth.check_plan_limits(user, workers, points, total_consumed=0)
                if denied:
                    self._send_json(HTTPStatus.OK, denied)
                    return
                res = jr.run_correctness_test(workers=workers, points=points)
                self._send_json(HTTPStatus.OK, self._record_user_run(user, res))
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint {path}"})
        except auth.RateLimitError as exc:
            self._send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": str(exc)})
        except PayloadTooLargeError as exc:
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": str(exc)})
        except (ValueError, TypeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except Exception:  # noqa: BLE001
            traceback.print_exc(file=sys.stderr)
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Internal server error."})


class FinoraHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def main() -> None:
    parser = argparse.ArgumentParser(description="Finora Distributed FinTech SaaS Console")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=18080)
    args = parser.parse_args()

    auth.init_db()
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    server = FinoraHTTPServer((args.host, args.port), FinoraWebHandler)
    print(f"Finora SaaS Platform listening on http://{args.host}:{args.port} (host: http://localhost:{args.port})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Finora server.", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
