"""SQLite persistence for Finora SaaS users, hashed session tokens, monthly quota, and run history."""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent / "data"
DB_PATH = DATA_DIR / "finora.db"
_DB_LOCK = threading.Lock()
_FAILED_LOGINS: dict[str, list[float]] = {}

MAX_LOGIN_FAILURES = 5
LOGIN_WINDOW_SEC = 300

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


class RateLimitError(Exception):
    """Raised when too many failed login attempts occur within the lockout window."""


def _current_month() -> str:
    return time.strftime("%Y-%m")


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


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def init_db() -> None:
    """Create tables, migrate legacy columns safely, and ensure demo user exists."""
    demo_email = os.environ.get("FINORA_DEMO_EMAIL", "demo@finora.ai")
    demo_pass = os.environ.get("FINORA_DEMO_PASS") or secrets.token_urlsafe(18)
    cur_month = _current_month()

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
                    quota_month TEXT NOT NULL DEFAULT '',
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
            cols = {r["name"] for r in c.execute("PRAGMA table_info(users)").fetchall()}
            if "quota_month" not in cols:
                c.execute("ALTER TABLE users ADD COLUMN quota_month TEXT NOT NULL DEFAULT ''")
            c.execute("UPDATE users SET quota_month = ? WHERE quota_month = ''", (cur_month,))

            row = c.execute("SELECT id FROM users WHERE email = ?", (demo_email,)).fetchone()
            if not row:
                c.execute(
                    "INSERT INTO users (name, email, password_hash, plan, paths_used, quota_month, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    ("Demo Quant Desk", demo_email, _hash_password(demo_pass), "pro", 0, cur_month, int(time.time())),
                )
            c.commit()
        finally:
            c.close()


def _sync_monthly_quota(c: sqlite3.Connection, row: sqlite3.Row) -> sqlite3.Row:
    """Reset monthly path usage cleanly when the calendar month rolls over."""
    cur_month = _current_month()
    if row["quota_month"] != cur_month:
        c.execute("UPDATE users SET paths_used = 0, quota_month = ? WHERE id = ?", (cur_month, row["id"]))
        c.commit()
        return c.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
    return row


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
        "quota_month": row["quota_month"] or _current_month(),
    }


def _create_session(c: sqlite3.Connection, user_id: int) -> str:
    now = int(time.time())
    c.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
    raw_token = secrets.token_urlsafe(32)
    expires = now + 7 * 86400
    c.execute(
        "INSERT INTO sessions (token, user_id, expires_at) VALUES (?, ?, ?)",
        (_hash_token(raw_token), user_id, expires),
    )
    return raw_token


def register_user(name: str, email: str, password: str) -> tuple[dict[str, Any], str]:
    """Create a standard Starter account (8+ char password enforced)."""
    clean_name = (name or "").strip()[:80] or "Finora Trader"
    clean_email = (email or "").strip().lower()
    if "@" not in clean_email or len(clean_email) < 5:
        raise ValueError("Please enter a valid email address.")
    if len(password or "") < 8:
        raise ValueError("Password must be at least 8 characters.")

    cur_month = _current_month()
    with _DB_LOCK:
        c = _conn()
        try:
            exists = c.execute("SELECT id FROM users WHERE email = ?", (clean_email,)).fetchone()
            if exists:
                raise ValueError("An account with this email already exists.")
            cur = c.execute(
                "INSERT INTO users (name, email, password_hash, plan, paths_used, quota_month, created_at) "
                "VALUES (?, ?, ?, 'starter', 0, ?, ?)",
                (clean_name, clean_email, _hash_password(password), cur_month, int(time.time())),
            )
            uid = cur.lastrowid
            token = _create_session(c, uid)
            c.commit()
            row = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            return _public_user(row), token
        finally:
            c.close()


def _check_rate_limit(key: str) -> None:
    now = time.time()
    attempts = [ts for ts in _FAILED_LOGINS.get(key, []) if now - ts < LOGIN_WINDOW_SEC]
    _FAILED_LOGINS[key] = attempts
    if len(attempts) >= MAX_LOGIN_FAILURES:
        raise RateLimitError("Too many failed login attempts. Please wait a few minutes and try again.")


def login_user(email: str, password: str, client_ip: str = "local") -> tuple[dict[str, Any], str]:
    clean_email = (email or "").strip().lower()
    rl_key = f"{client_ip}:{clean_email}"
    _check_rate_limit(rl_key)

    with _DB_LOCK:
        c = _conn()
        try:
            row = c.execute("SELECT * FROM users WHERE email = ?", (clean_email,)).fetchone()
            if not row or not _verify_password(password or "", row["password_hash"]):
                _FAILED_LOGINS.setdefault(rl_key, []).append(time.time())
                raise ValueError("Invalid email or password.")
            _FAILED_LOGINS.pop(rl_key, None)
            row = _sync_monthly_quota(c, row)
            token = _create_session(c, row["id"])
            c.commit()
            return _public_user(row), token
        finally:
            c.close()


def login_demo() -> tuple[dict[str, Any], str]:
    demo_email = os.environ.get("FINORA_DEMO_EMAIL", "demo@finora.ai")
    with _DB_LOCK:
        c = _conn()
        try:
            row = c.execute("SELECT * FROM users WHERE email = ?", (demo_email,)).fetchone()
            if not row:
                raise RuntimeError("Demo user not initialized.")
            row = _sync_monthly_quota(c, row)
            token = _create_session(c, row["id"])
            c.commit()
            return _public_user(row), token
        finally:
            c.close()


def logout_token(raw_token: str) -> None:
    if not raw_token:
        return
    hashed = _hash_token(raw_token)
    with _DB_LOCK:
        c = _conn()
        try:
            c.execute("DELETE FROM sessions WHERE token = ? OR token = ?", (hashed, raw_token))
            c.commit()
        finally:
            c.close()


def get_user_by_token(raw_token: str | None) -> dict[str, Any] | None:
    if not raw_token:
        return None
    now = int(time.time())
    hashed = _hash_token(raw_token)
    with _DB_LOCK:
        c = _conn()
        try:
            c.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
            row = c.execute(
                """
                SELECT u.* FROM users u
                JOIN sessions s ON s.user_id = u.id
                WHERE (s.token = ? OR s.token = ?) AND s.expires_at > ?
                """,
                (hashed, raw_token, now),
            ).fetchone()
            if not row:
                c.commit()
                return None
            row = _sync_monthly_quota(c, row)
            return _public_user(row)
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
            row = _sync_monthly_quota(c, row)
            return _public_user(row)
        finally:
            c.close()


def check_plan_limits(
    user: dict[str, Any],
    workers: int,
    paths: int,
    options: int = 1,
    engine: str = "mpi",
    total_consumed: int | None = None,
) -> dict[str, Any] | None:
    """Enforce per-run caps & monthly quota; never suggest upgrading if already on top plan."""
    plan = PLANS.get(user["plan"], PLANS["starter"])
    needed = int(total_consumed) if total_consumed is not None else int(paths * options)
    reasons: list[str] = []
    if workers > plan["max_workers"]:
        reasons.append(f"Requested {workers} MPI ranks, but {plan['name']} caps at {plan['max_workers']} rank(s).")
    if paths > plan["max_paths"]:
        reasons.append(f"Requested {paths:,} paths, but {plan['name']} caps at {plan['max_paths']:,} paths/run.")
    if options > plan["max_options"]:
        reasons.append(f"Requested {options} options, but {plan['name']} caps at {plan['max_options']} options.")
    if engine == "ray" and not plan["ray_enabled"]:
        reasons.append("Ray multi-worker engine requires Enterprise Desk plan.")
    if user["paths_used"] + needed > plan["monthly_paths_quota"]:
        reasons.append(f"Monthly path quota reached for {plan['name']}.")

    if not reasons:
        return None

    tier_order = ["starter", "pro", "enterprise"]
    cur_idx = tier_order.index(plan["id"])
    suggested = None
    if cur_idx < len(tier_order) - 1:
        needed_tier = "pro" if workers <= 6 and paths <= 20_000_000 and options <= 25 and engine != "ray" else "enterprise"
        if tier_order.index(needed_tier) > cur_idx:
            suggested = needed_tier
        else:
            suggested = tier_order[cur_idx + 1]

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
    cur_month = _current_month()
    with _DB_LOCK:
        c = _conn()
        try:
            row = c.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if row:
                _sync_monthly_quota(c, row)
            c.execute(
                """
                INSERT INTO runs (user_id, kind, summary, workers, paths_consumed, elapsed_sec, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, kind, summary, int(workers), int(paths_consumed), float(elapsed_sec), json.dumps(payload), int(time.time())),
            )
            c.execute(
                "UPDATE users SET paths_used = paths_used + ?, quota_month = ? WHERE id = ?",
                (int(paths_consumed), cur_month, user_id),
            )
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
