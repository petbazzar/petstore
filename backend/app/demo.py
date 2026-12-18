import hashlib
import hmac
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from app import config

TEST_NUMBERS = {"+910000000001", "+910000000002", "+910000000003"}
TEST_OTP = "482619"


def enabled() -> bool:
    return config.PRODUCTION_DEMO_ENABLED and len(config.PRODUCTION_DEMO_TEAM_CODE) >= 32


def team_code_valid(value: str) -> bool:
    return enabled() and hmac.compare_digest(value.encode(), config.PRODUCTION_DEMO_TEAM_CODE.encode())


def session_version() -> str:
    return hmac.new(config.JWT_SECRET.encode(), config.PRODUCTION_DEMO_TEAM_CODE.encode(), hashlib.sha256).hexdigest()


def account_email(phone: str, role: str) -> str:
    return f"production-demo.{phone[1:]}.{role}@mobile.invalid"


def is_demo_user(user: dict) -> bool:
    return user.get("phone") in TEST_NUMBERS and user.get("role") in ("customer", "shop_owner") and user.get("email") == account_email(user["phone"], user["role"])


def authorize_team(cur, conn, source_ip: str, team_code: str):
    cur.execute("CREATE TABLE IF NOT EXISTS auth_demo_attempts (source_ip TEXT PRIMARY KEY, window_start TIMESTAMPTZ NOT NULL, attempts INT NOT NULL)")
    now = datetime.now(timezone.utc)
    cur.execute(
        "INSERT INTO auth_demo_attempts (source_ip, window_start, attempts) VALUES (%s, %s, 1) ON CONFLICT (source_ip) DO UPDATE SET window_start = CASE WHEN auth_demo_attempts.window_start < %s THEN EXCLUDED.window_start ELSE auth_demo_attempts.window_start END, attempts = CASE WHEN auth_demo_attempts.window_start < %s THEN 1 ELSE LEAST(auth_demo_attempts.attempts + 1, 11) END RETURNING attempts",
        (source_ip, now, now - timedelta(minutes=15), now - timedelta(minutes=15)),
    )
    attempts = cur.fetchone()["attempts"]
    conn.commit()
    if attempts > 10:
        raise HTTPException(429, "Too many team demo attempts. Try again in 15 minutes")
    if not team_code_valid(team_code):
        raise HTTPException(403, "A valid team access code is required for production demo login")


def ensure_shop(cur, user: dict):
    if user["role"] != "shop_owner":
        return
    cur.execute("SELECT id FROM shops WHERE owner_user_id = %s", (user["id"],))
    if cur.fetchone():
        return
    cur.execute(
        "INSERT INTO shops (owner_user_id, name, slug, address, locality, pincode, latitude, longitude, phone, status) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'suspended')",
        (user["id"], "Team Demo Shop (read-only)", f"team-demo-{user['id']}", "Demo address — not a real business", "Anna Nagar, Madurai", "625020", 9.9252, 78.1490, user["phone"]),
    )
