"""Zero-dependency HTTP server exposing the Ask-the-Cluster Web Console API."""
import argparse
import json
import mimetypes
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent
STATIC_DIR = WEB_DIR / "static"
sys.path.insert(0, str(WEB_DIR))

import job_runner as jr  # noqa: E402
import qa_engine as qa  # noqa: E402


class ClusterWebHandler(BaseHTTPRequestHandler):
    """Serve static assets and dispatch live MPI/Ray/Option cluster API calls."""

    server_version = "SCx61ClusterConsole/1.0"

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        sys.stdout.write(f"[WEB] {self.address_string()} - {format % args}\n")
        sys.stdout.flush()

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0 or length > 262_144:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _serve_static(self, rel_path: str) -> None:
        clean = "index.html" if rel_path in {"", "/"} else rel_path.lstrip("/")
        target = (STATIC_DIR / clean).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "File not found"})
            return
        mime, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/api/cluster/status":
            probe = "probe=0" not in self.path
            try:
                self._send_json(HTTPStatus.OK, jr.get_cluster_status(probe=probe))
            except Exception as exc:  # noqa: BLE001
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
            return
        self._serve_static(path)

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        try:
            body = self._read_json_body()
            if path == "/api/ask":
                res = qa.handle_ask(body.get("question", ""), lang=body.get("lang", "en"))
                self._send_json(HTTPStatus.OK, res)
            elif path == "/api/run/pi":
                res = jr.run_pi(
                    mode=body.get("mode", "mpi"),
                    points=body.get("points", 20_000_000),
                    workers=body.get("workers", 6),
                    seed=body.get("seed", 42),
                    block_size=body.get("block_size", 500_000),
                )
                self._send_json(HTTPStatus.OK, res)
            elif path == "/api/run/option":
                res = jr.run_option(
                    S0=body.get("S0", 100.0),
                    K=body.get("K", 105.0),
                    r=body.get("r", 0.05),
                    sigma=body.get("sigma", 0.20),
                    T=body.get("T", 1.0),
                    paths=body.get("paths", 20_000_000),
                    options=body.get("options", 1),
                    workers=body.get("workers", 6),
                    seed=body.get("seed", 42),
                )
                self._send_json(HTTPStatus.OK, res)
            elif path == "/api/run/bug-lab":
                res = jr.run_bug_lab(
                    points=body.get("points", 10_000_000),
                    workers=body.get("workers", 6),
                    seed=body.get("seed", 42),
                )
                self._send_json(HTTPStatus.OK, res)
            elif path == "/api/run/test":
                res = jr.run_correctness_test(workers=body.get("workers", 6))
                self._send_json(HTTPStatus.OK, res)
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint {path}"})
        except Exception as exc:  # noqa: BLE001
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})


def main() -> None:
    parser = argparse.ArgumentParser(description="SCx61 Ask-the-Cluster Web Console")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=18080)
    args = parser.parse_args()

    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((args.host, args.port), ClusterWebHandler)
    print(f"SCx61 Web Console listening on http://{args.host}:{args.port} (host: http://localhost:{args.port})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down web console.", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
