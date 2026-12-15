"""SQLite persistence for Finora SaaS users, session tokens, subscription plans, and run history."""
import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent / "data"
DB_PATH = DATA_DIR / "finora.db"
_DB_LOCK = threading.Lock()

PLANS: dict[str, dict[str, Any]] = {
    "starter": {
        "id": "starter",
        "name": "Starter",
        "name_ar": "المجانية (Starter)",
        "price_usd": 0,
        "max_workers": 1,
        "max_paths": 5_000_000,
        "max_options": 5,
        "monthly_paths_quota": 200_000_000,
        "ray_enabled": False,
        "export_enabled": False,
        "badge": "1 Node · 1 Rank",
    },
    "pro": {
        "id": "pro",
        "name": "Pro Trader",
        "name_ar": "الاحترافية (Pro Trader)",
        "price_usd": 49,
        "max_workers": 6,
        "max_paths": 20_000_000,
        "max_options": 25,
        "monthly_paths_quota": 300_000_000,
        "ray_enabled": False,
        "export_enabled": True,
        "badge": "6 Nodes · 6 Ranks",
    },
    "enterprise": {
        "id": "enterprise",
        "name": "Enterprise Desk",
        "name_ar": "المؤسسات (Enterprise Desk)",
        "price_usd": 299,
        "max_workers": 12,
        "max_paths": 100_000_000,
        "max_options": 100,
        "monthly_paths_quota": 2_000_000_000,
        "ray_enabled": True,
        "export_enabled": True,
        "badge": "6 Nodes · 12 Slots + Ray",
    },
}


def _conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def _hash_password(password: str, salt: str | None = None) -> str:
    s = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), s.encode("utf-8"), 120_000)
    return f"{s}${dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    expected = _hash_password(password, salt).split("$", 1)[1]
    return hmac.compare_digest(digest, expected)


def init_db() -> None:
    """Create tables and ensure demo account exists."""
    with _DB_LOCK:
        c = _conn()
        try:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    plan TEXT NOT NULL DEFAULT 'starter',
                    paths_used INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    kind TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    workers INTEGER NOT NULL,
                    paths_consumed INTEGER NOT NULL,
                    elapsed_sec REAL NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );
                """
            )
            row = c.execute("SELECT id FROM users WHERE email = ?", ("demo@finora.ai",)).fetchone()
            if not row:
                c.execute(
                    "INSERT INTO users (name, email, password_hash, plan, paths_used, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    ("Demo Quant Desk", "demo@finora.ai", _hash_password("finora2026"), "pro", 0, int(time.time())),
                )
            c.commit()
        finally:
            c.close()


def _public_user(row: sqlite3.Row) -> dict[str, Any]:
    plan_id = row["plan"] if row["plan"] in PLANS else "starter"
    plan = PLANS[plan_id]
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "plan": plan_id,
        "plan_info": plan,
        "paths_used": int(row["paths_used"]),
        "paths_quota": int(plan["monthly_paths_quota"]),
    }


def _create_session(c: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = int(time.time()) + 7 * 86400
    c.execute("INSERT INTO sessions (token, user_id, expires_at) VALUES (?, ?, ?)", (token, user_id, expires))
    return token


def register_user(name: str, email: str, password: str, plan: str = "starter") -> tuple[dict[str, Any], str]:
    clean_name = (name or "").strip()[:80] or "Finora Trader"
    clean_email = (email or "").strip().lower()
    if "@" not in clean_email or len(clean_email) < 5:
        raise ValueError("Please enter a valid email address.")
    if len(password or "") < 4:
        raise ValueError("Password must be at least 4 characters.")
    plan_id = plan if plan in PLANS else "starter"

    with _DB_LOCK:
        c = _conn()
        try:
            exists = c.execute("SELECT id FROM users WHERE email = ?", (clean_email,)).fetchone()
            if exists:
                raise ValueError("An account with this email already exists.")
            cur = c.execute(
                "INSERT INTO users (name, email, password_hash, plan, paths_used, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (clean_name, clean_email, _hash_password(password), plan_id, 0, int(time.time())),
            )
            uid = cur.lastrowid
            token = _create_session(c, uid)
            c.commit()
            row = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            return _public_user(row), token
        finally:
            c.close()


def login_user(email: str, password: str) -> tuple[dict[str, Any], str]:
    clean_email = (email or "").strip().lower()
    with _DB_LOCK:
        c = _conn()
        try:
            row = c.execute("SELECT * FROM users WHERE email = ?", (clean_email,)).fetchone()
            if not row or not _verify_password(password or "", row["password_hash"]):
                raise ValueError("Invalid email or password.")
            token = _create_session(c, row["id"])
            c.commit()
            return _public_user(row), token
        finally:
            c.close()


def login_demo() -> tuple[dict[str, Any], str]:
    with _DB_LOCK:
        c = _conn()
        try:
            row = c.execute("SELECT * FROM users WHERE email = ?", ("demo@finora.ai",)).fetchone()
            if not row:
                raise RuntimeError("Demo user not initialized.")
            token = _create_session(c, row["id"])
            c.commit()
            return _public_user(row), token
        finally:
            c.close()


def logout_token(token: str) -> None:
    if not token:
        return
    with _DB_LOCK:
        c = _conn()
        try:
            c.execute("DELETE FROM sessions WHERE token = ?", (token,))
            c.commit()
        finally:
            c.close()


def get_user_by_token(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    now = int(time.time())
    with _DB_LOCK:
        c = _conn()
        try:
            row = c.execute(
                """
                SELECT u.* FROM users u
                JOIN sessions s ON s.user_id = u.id
                WHERE s.token = ? AND s.expires_at > ?
                """,
                (token, now),
            ).fetchone()
            return _public_user(row) if row else None
        finally:
            c.close()


def set_user_plan(user_id: int, plan_id: str) -> dict[str, Any]:
    if plan_id not in PLANS:
        raise ValueError(f"Unknown plan: {plan_id}")
    with _DB_LOCK:
        c = _conn()
        try:
            c.execute("UPDATE users SET plan = ? WHERE id = ?", (plan_id, user_id))
            c.commit()
            row = c.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return _public_user(row)
        finally:
            c.close()


def check_plan_limits(
    user: dict[str, Any],
    workers: int,
    paths: int,
    options: int = 1,
    engine: str = "mpi",
) -> dict[str, Any] | None:
    """Return an upgrade-prompt dict if requested workload exceeds active plan limits."""
    plan = PLANS.get(user["plan"], PLANS["starter"])
    reasons: list[str] = []
    if workers > plan["max_workers"]:
        reasons.append(f"Requested {workers} MPI ranks, but {plan['name']} caps at {plan['max_workers']} rank(s).")
    if paths > plan["max_paths"]:
        reasons.append(f"Requested {paths:,} paths, but {plan['name']} caps at {plan['max_paths']:,} paths/run.")
    if options > plan["max_options"]:
        reasons.append(f"Requested {options} options, but {plan['name']} caps at {plan['max_options']} options.")
    if engine == "ray" and not plan["ray_enabled"]:
        reasons.append(f"Ray multi-worker engine requires Enterprise Desk plan.")
    if user["paths_used"] + (paths * options) > plan["monthly_paths_quota"]:
        reasons.append(f"Monthly path quota reached for {plan['name']}.")

    if not reasons:
        return None
    suggested = "pro" if workers <= 6 and paths <= 20_000_000 and options <= 25 and engine != "ray" else "enterprise"
    return {
        "kind": "upgrade_required",
        "current_plan": plan["id"],
        "suggested_plan": suggested,
        "reasons": reasons,
        "message": " ".join(reasons),
    }


def record_run(
    user_id: int,
    kind: str,
    summary: str,
    workers: int,
    paths_consumed: int,
    elapsed_sec: float,
    payload: dict[str, Any],
) -> None:
    with _DB_LOCK:
        c = _conn()
        try:
            c.execute(
                """
                INSERT INTO runs (user_id, kind, summary, workers, paths_consumed, elapsed_sec, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, kind, summary, int(workers), int(paths_consumed), float(elapsed_sec), json.dumps(payload), int(time.time())),
            )
            c.execute("UPDATE users SET paths_used = paths_used + ? WHERE id = ?", (int(paths_consumed), user_id))
            c.commit()
        finally:
            c.close()


def list_runs(user_id: int, limit: int = 30) -> list[dict[str, Any]]:
    with _DB_LOCK:
        c = _conn()
        try:
            rows = c.execute(
                """
                SELECT id, kind, summary, workers, paths_consumed, elapsed_sec, created_at
                FROM runs WHERE user_id = ? ORDER BY id DESC LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            c.close()
