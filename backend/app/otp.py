import hashlib
import hmac
import http.client
import json
import re
import secrets
import smtplib
import ssl
from contextlib import closing
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from fastapi import HTTPException
from app.config import (
    JWT_SECRET, OTP_CHANNEL, OTP_TEST_ENABLED, OTP_TEST_UNIVERSAL_CODE, RESEND_API_KEY, SMTP_FROM, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT,
    SMTP_USERNAME, TWO_FACTOR_API_KEY, TWO_FACTOR_TEMPLATE_NAME,
)
from app.db import get_db

TEST_NUMBERS = {"+910000000001", "+910000000002", "+910000000003"}
TEST_EMAILS = {"test1@uyimo.test", "test2@uyimo.test", "test3@uyimo.test"}
TEST_DESTINATIONS = TEST_NUMBERS | TEST_EMAILS
TEST_OTP = "482619"
EMAIL_PATTERN = re.compile(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+")

_schema_ready = False


def normalize_phone(value: str) -> str:
    phone = re.sub(r"[\s()-]", "", value)
    if phone.startswith("+91"):
        phone = phone[3:]
    elif len(phone) == 12 and phone.startswith("91"):
        phone = phone[2:]
    normalized = "+91" + phone
    if OTP_TEST_ENABLED and normalized in TEST_NUMBERS:
        return normalized
    if not re.fullmatch(r"[6-9][0-9]{9}", phone):
        raise HTTPException(422, "Enter a valid 10-digit Indian mobile number")
    return normalized


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email) or (email in TEST_EMAILS and not OTP_TEST_ENABLED):
        raise HTTPException(422, "Enter a valid email address")
    return email


def otp_digest(challenge: str, code: str) -> str:
    return hmac.new(JWT_SECRET.encode(), f"{challenge}:{code}".encode(), hashlib.sha256).hexdigest()


def ensure_otp_schema():
    global _schema_ready
    if _schema_ready:
        return
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SET LOCAL lock_timeout = '2500'")
            cur.execute("""
                CREATE TABLE IF NOT EXISTS auth_otp_challenges (
                    id TEXT PRIMARY KEY, phone TEXT NOT NULL, role TEXT NOT NULL,
                    code_hash TEXT NOT NULL, expires_at TIMESTAMPTZ NOT NULL,
                    attempts INT NOT NULL DEFAULT 0, consumed BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), source_ip TEXT NOT NULL,
                    channel TEXT NOT NULL DEFAULT 'sms', destination TEXT
                )
            """)
            cur.execute("ALTER TABLE auth_otp_challenges ADD COLUMN IF NOT EXISTS channel TEXT NOT NULL DEFAULT 'sms'")
            cur.execute("ALTER TABLE auth_otp_challenges ADD COLUMN IF NOT EXISTS destination TEXT")
            cur.execute("CREATE INDEX IF NOT EXISTS auth_otp_phone_created ON auth_otp_challenges (phone, created_at)")
            cur.execute("CREATE INDEX IF NOT EXISTS auth_otp_ip_created ON auth_otp_challenges (source_ip, created_at)")
            cur.execute("CREATE INDEX IF NOT EXISTS auth_otp_destination_created ON auth_otp_challenges (destination, created_at)")
            cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS verified_email VARCHAR(255)")
            cur.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM information_schema.columns
                        WHERE table_schema = current_schema() AND table_name = 'users' AND column_name = 'phone_verified'
                    ) THEN
                        ALTER TABLE users ADD COLUMN phone_verified BOOLEAN NOT NULL DEFAULT FALSE;
                        UPDATE users SET phone_verified = TRUE WHERE COALESCE(phone, '') <> '';
                    END IF;
                END $$
            """)
            cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_verified_email_role ON users (lower(verified_email), role) WHERE verified_email IS NOT NULL")
        conn.commit()
    _schema_ready = True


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


def _send_resend_email(email: str, subject: str, text: str, html: str, api_key: str):
    body = json.dumps({"from": SMTP_FROM, "to": [email], "subject": subject, "text": text, "html": html}).encode()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "Uyimo-OTP/1.0",
    }
    try:
        with closing(http.client.HTTPSConnection("api.resend.com", timeout=15)) as connection:
            connection.request("POST", "/emails", body=body, headers=headers)
            with connection.getresponse() as response:
                if 200 <= response.status < 300:
                    return
    except (OSError, http.client.HTTPException, ValueError):
        pass
    raise HTTPException(502, "Unable to send OTP email. Please try again later")


def send_email(email: str, code: str):
    use_resend = bool(RESEND_API_KEY) or SMTP_HOST.strip().lower().rstrip(".") == "smtp.resend.com"
    resend_api_key = (RESEND_API_KEY or SMTP_PASSWORD) if use_resend else ""
    if not SMTP_FROM or not (resend_api_key if use_resend else SMTP_HOST):
        raise HTTPException(503, "Email login is not configured")

    subject = f"{code} is your Uyimo login code"
    text = f"Your Uyimo login code is {code}. It is valid for 5 minutes.\n\nIf you did not request this code, you can ignore this email."
    html = (
        f'<p>Your Uyimo login code is</p><p style="font-size:28px;font-weight:700;letter-spacing:6px">{code}</p>'
        "<p>It is valid for 5 minutes. If you did not request this code, you can ignore this email.</p>"
    )
    if use_resend:
        return _send_resend_email(email, subject, text, html, resend_api_key)

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = SMTP_FROM
    message["To"] = email
    message.set_content(text)
    message.add_alternative(html, subtype="html")
    context = ssl.create_default_context()
    try:
        if SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15, context=context)
        else:
            server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15)
        with server:
            if SMTP_PORT != 465:
                server.starttls(context=context)
            if SMTP_USERNAME:
                server.login(SMTP_USERNAME, SMTP_PASSWORD)
            server.send_message(message)
    except (smtplib.SMTPException, OSError):
        raise HTTPException(502, "Unable to send OTP email. Please try again later") from None


def request_otp(phone: str | None, role: str, source_ip: str, email: str | None = None) -> dict:
    normalized_phone = normalize_phone(phone) if phone else None
    if OTP_CHANNEL == "email":
        if not email:
            raise HTTPException(422, "Enter your email address")
        destination = normalize_email(email)
    else:
        if not normalized_phone:
            raise HTTPException(422, "Enter your mobile number")
        destination = normalized_phone
    universal = bool(OTP_TEST_UNIVERSAL_CODE)
    if destination in TEST_DESTINATIONS:
        code = TEST_OTP
    elif universal:
        code = OTP_TEST_UNIVERSAL_CODE
    else:
        code = f"{secrets.randbelow(1000000):06d}"
    challenge = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    ensure_otp_schema()
    with get_db() as conn:
        with conn.cursor() as cur:
            challenge_phone = normalized_phone or ""
            if OTP_CHANNEL == "email" and not normalized_phone:
                cur.execute(
                    "SELECT phone FROM users WHERE lower(verified_email) = %s AND role = %s ORDER BY id LIMIT 1",
                    (destination, role),
                )
                existing = cur.fetchone()
                if not existing:
                    raise HTTPException(422, {"code": "mobile_required", "message": "New here? Add your mobile number so shops and riders can reach you."})
                challenge_phone = existing["phone"] or ""
            for key in sorted([f"otp-destination:{destination}", f"otp-ip:{source_ip}"]):
                cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (key,))
            cur.execute("SELECT COUNT(*) AS count FROM auth_otp_challenges WHERE source_ip = %s AND created_at > %s", (source_ip, now - timedelta(hours=1)))
            if cur.fetchone()["count"] >= 20:
                raise HTTPException(429, "Too many OTP requests. Try again in an hour")
            cur.execute("SELECT created_at FROM auth_otp_challenges WHERE destination = %s AND created_at > %s ORDER BY created_at DESC", (destination, now - timedelta(hours=1)))
            recent = cur.fetchall()
            if recent and (now - recent[0]["created_at"]).total_seconds() < 60:
                raise HTTPException(429, "Please wait 60 seconds before requesting another OTP")
            if len(recent) >= 5:
                raise HTTPException(429, f"Too many OTP requests for this {'email' if OTP_CHANNEL == 'email' else 'number'}. Try again in an hour")
            cur.execute("UPDATE auth_otp_challenges SET consumed = TRUE WHERE destination = %s AND role = %s", (destination, role))
            cur.execute(
                "INSERT INTO auth_otp_challenges (id, phone, role, code_hash, expires_at, source_ip, channel, destination) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (challenge, challenge_phone, role, otp_digest(challenge, code), now + timedelta(minutes=5), source_ip, OTP_CHANNEL, destination),
            )
            conn.commit()
    if destination not in TEST_DESTINATIONS and not universal:
        try:
            (send_email if OTP_CHANNEL == "email" else send_sms)(destination, code)
        except HTTPException:
            with get_db() as conn:
                conn.execute("UPDATE auth_otp_challenges SET consumed = TRUE WHERE id = %s", (challenge,))
                conn.commit()
            raise
    return {"challenge_id": challenge, "expires_in": 300, "resend_after": 60, "channel": OTP_CHANNEL, "destination": destination}


def consume_otp(challenge: str, code: str, role: str) -> dict:
    ensure_otp_schema()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM auth_otp_challenges WHERE id = %s FOR UPDATE", (challenge,))
            row = cur.fetchone()
            destination = row and (row["destination"] or row["phone"])
            if not row or row["role"] != role or row["consumed"] or row["attempts"] >= 5 or row["expires_at"] <= datetime.now(timezone.utc) or (not OTP_TEST_ENABLED and {row["phone"], destination} & TEST_DESTINATIONS):
                raise HTTPException(400, "OTP expired or unavailable. Request a new OTP")
            valid = hmac.compare_digest(row["code_hash"], otp_digest(challenge, code)) or (
                bool(OTP_TEST_UNIVERSAL_CODE) and hmac.compare_digest(code.strip(), OTP_TEST_UNIVERSAL_CODE)
            )
            cur.execute("UPDATE auth_otp_challenges SET attempts = attempts + 1, consumed = %s WHERE id = %s", (valid or row["attempts"] >= 4, challenge))
            conn.commit()
            if not valid:
                raise HTTPException(400, "Invalid OTP")
            return {"channel": row["channel"], "destination": destination, "phone": row["phone"]}
