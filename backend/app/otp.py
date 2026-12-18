import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from fastapi import HTTPException
from app.config import JWT_SECRET, OTP_TEST_ENABLED, TWO_FACTOR_API_KEY, TWO_FACTOR_TEMPLATE_NAME
from app.db import get_db
from app import demo
from app.demo import TEST_NUMBERS, TEST_OTP


def normalize_phone(value: str) -> str:
    phone = re.sub(r"[\s()-]", "", value)
    if phone.startswith("+91"):
        phone = phone[3:]
    elif len(phone) == 12 and phone.startswith("91"):
        phone = phone[2:]
    normalized = "+91" + phone
    if (OTP_TEST_ENABLED or demo.enabled()) and normalized in TEST_NUMBERS:
        return normalized
    if not re.fullmatch(r"[6-9][0-9]{9}", phone):
        raise HTTPException(422, "Enter a valid 10-digit Indian mobile number")
    return normalized


def otp_digest(challenge: str, code: str) -> str:
    return hmac.new(JWT_SECRET.encode(), f"{challenge}:{code}".encode(), hashlib.sha256).hexdigest()


def ensure_otp_tables(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS auth_otp_challenges (
            id TEXT PRIMARY KEY, phone TEXT NOT NULL, role TEXT NOT NULL,
            code_hash TEXT NOT NULL, expires_at TIMESTAMPTZ NOT NULL,
            attempts INT NOT NULL DEFAULT 0, consumed BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), source_ip TEXT NOT NULL
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS auth_otp_phone_created ON auth_otp_challenges (phone, created_at)")
    cur.execute("CREATE INDEX IF NOT EXISTS auth_otp_ip_created ON auth_otp_challenges (source_ip, created_at)")


def send_sms(phone: str, code: str):
    if not TWO_FACTOR_API_KEY:
        raise HTTPException(503, "SMS login is not configured")
    parts = [TWO_FACTOR_API_KEY, "SMS", phone[1:], code]
    if TWO_FACTOR_TEMPLATE_NAME:
        parts.append(TWO_FACTOR_TEMPLATE_NAME)
    url = "https://2factor.in/API/V1/" + "/".join(quote(part, safe="") for part in parts)
    try:
        with urlopen(Request(url, data=b"", method="POST"), timeout=15) as response:
            result = json.load(response)
        if result.get("Status") != "Success":
            raise HTTPException(502, "SMS provider rejected the request; check the approved OTP template and account credits")
    except (URLError, TimeoutError, ValueError, OSError):
        raise HTTPException(502, "Unable to send OTP. Please try again later") from None


def request_otp(phone: str, role: str, source_ip: str, team_access_code: str = "") -> dict:
    phone = normalize_phone(phone)
    production_demo = phone in TEST_NUMBERS and not OTP_TEST_ENABLED
    if production_demo:
        with get_db() as conn:
            with conn.cursor() as cur:
                demo.authorize_team(cur, conn, source_ip, team_access_code)
    challenge = secrets.token_urlsafe(32)
    code = TEST_OTP if phone in TEST_NUMBERS else f"{secrets.randbelow(1000000):06d}"
    stored_code = f"{code}:{demo.session_version()}" if production_demo else code
    now = datetime.now(timezone.utc)
    with get_db() as conn:
        with conn.cursor() as cur:
            ensure_otp_tables(cur)
            for key in sorted([f"otp-phone:{phone}", f"otp-ip:{source_ip}"]):
                cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (key,))
            cur.execute("SELECT COUNT(*) AS count FROM auth_otp_challenges WHERE source_ip = %s AND created_at > %s", (source_ip, now - timedelta(hours=1)))
            if cur.fetchone()["count"] >= 20:
                raise HTTPException(429, "Too many OTP requests. Try again in an hour")
            cur.execute("SELECT created_at FROM auth_otp_challenges WHERE phone = %s AND created_at > %s ORDER BY created_at DESC", (phone, now - timedelta(hours=1)))
            recent = cur.fetchall()
            if recent and (now - recent[0]["created_at"]).total_seconds() < 60:
                raise HTTPException(429, "Please wait 60 seconds before requesting another OTP")
            if len(recent) >= 5:
                raise HTTPException(429, "Too many OTP requests for this number. Try again in an hour")
            cur.execute("UPDATE auth_otp_challenges SET consumed = TRUE WHERE phone = %s AND role = %s", (phone, role))
            cur.execute("INSERT INTO auth_otp_challenges (id, phone, role, code_hash, expires_at, source_ip) VALUES (%s, %s, %s, %s, %s, %s)", (challenge, phone, role, otp_digest(challenge, stored_code), now + timedelta(minutes=5), source_ip))
            conn.commit()
    if phone not in TEST_NUMBERS:
        try:
            send_sms(phone, code)
        except HTTPException:
            with get_db() as conn:
                conn.execute("UPDATE auth_otp_challenges SET consumed = TRUE WHERE id = %s", (challenge,))
                conn.commit()
            raise
    return {"challenge_id": challenge, "expires_in": 300, "resend_after": 60}


def consume_otp(challenge: str, code: str, role: str, team_access_code: str = "") -> str:
    with get_db() as conn:
        with conn.cursor() as cur:
            ensure_otp_tables(cur)
            cur.execute("SELECT * FROM auth_otp_challenges WHERE id = %s FOR UPDATE", (challenge,))
            row = cur.fetchone()
            if not row or row["role"] != role or row["consumed"] or row["attempts"] >= 5 or row["expires_at"] <= datetime.now(timezone.utc) or (row["phone"] in TEST_NUMBERS and not (OTP_TEST_ENABLED or demo.enabled())):
                raise HTTPException(400, "OTP expired or unavailable. Request a new OTP")
            production_demo = row["phone"] in TEST_NUMBERS and not OTP_TEST_ENABLED
            submitted_code = f"{code}:{demo.session_version()}" if production_demo else code
            valid = hmac.compare_digest(row["code_hash"], otp_digest(challenge, submitted_code))
            if production_demo:
                valid = demo.team_code_valid(team_access_code) and valid
            cur.execute("UPDATE auth_otp_challenges SET attempts = attempts + 1, consumed = %s WHERE id = %s", (valid or row["attempts"] >= 4, challenge))
            conn.commit()
            if not valid:
                raise HTTPException(400, "Invalid OTP")
            return row["phone"]
