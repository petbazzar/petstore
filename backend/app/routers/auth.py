import hashlib
import re
import secrets
from typing import Literal
from fastapi import APIRouter, HTTPException, Depends, Request, status
from pydantic import BaseModel, EmailStr, Field
from app.config import OTP_CHANNEL, OTP_TEST_ENABLED, OTP_TEST_UNIVERSAL_CODE
from app.otp import request_otp, consume_otp, TEST_EMAILS, TEST_NUMBERS, TEST_OTP
from app.db import get_db
from app.auth import hash_password, verify_password, create_access_token, get_current_user
from app.services.tables import ensure_location_tables, preferred_shop_id

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    phone: str = ""
    role: str = "customer"


@router.post("/login")
def login(body: LoginRequest):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE email = %s", (body.email.strip().lower(),))
            user = cur.fetchone()
            if not user or user["role"] != "admin" or not verify_password(body.password, user["password_hash"]):
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

            token = create_access_token(user)
            safe_user = {k: v for k, v in user.items() if k != "password_hash"}
            return {"access_token": token, "token_type": "bearer", "user": safe_user}


@router.post("/register")
def register(body: RegisterRequest):
    raise HTTPException(410, "Use mobile OTP to register")


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    with get_db() as conn:
        ensure_location_tables(conn)
        with conn.cursor() as cur:
            user = {**user, "preferred_shop_id": preferred_shop_id(cur, user["id"])}
    return {"user": with_shop_status(user)}


class PreferredShopRequest(BaseModel):
    shop_id: int | None = None


@router.put("/me/preferred-shop")
def set_preferred_shop(body: PreferredShopRequest, user: dict = Depends(get_current_user)):
    """P4 "My shop" — pin a neighborhood shop as the customer's default so it
    wins offer ranking whenever it can fulfill."""
    with get_db() as conn:
        ensure_location_tables(conn)
        with conn.cursor() as cur:
            if body.shop_id is None:
                cur.execute("DELETE FROM user_preferences WHERE user_id = %s", (user["id"],))
                conn.commit()
                return {"preferred_shop_id": None}
            cur.execute("SELECT id FROM shops WHERE id = %s AND status = 'approved'", (body.shop_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Shop not found")
            cur.execute(
                """
                INSERT INTO user_preferences (user_id, preferred_shop_id, updated_at)
                VALUES (%s, %s, NOW())
                ON CONFLICT (user_id) DO UPDATE SET preferred_shop_id = EXCLUDED.preferred_shop_id, updated_at = NOW()
                """,
                (user["id"], body.shop_id),
            )
            conn.commit()
    return {"preferred_shop_id": body.shop_id}


class OtpRequest(BaseModel):
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=254)
    role: Literal["customer", "shop_owner"]


class OtpVerifyRequest(BaseModel):
    challenge_id: str = Field(min_length=20, max_length=100)
    otp: str = Field(pattern=r"^[0-9]{6}$")
    role: Literal["customer", "shop_owner"]
    full_name: str = Field(default="", max_length=150)


def with_shop_status(user: dict) -> dict:
    if user["role"] == "shop_owner":
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM shops WHERE owner_user_id = %s", (user["id"],))
                user = {**user, "needs_shop_onboarding": cur.fetchone() is None}
    return user


def _client_ip(request: Request) -> str:
    # Render fronts onrender.com with Cloudflare, so prefer CF-Connecting-IP —
    # it always carries the real client IP. Falling back to the rightmost
    # X-Forwarded-For entry would return the Cloudflare edge IP that Render's
    # proxy observed, collapsing every user's per-IP OTP cap into one bucket.
    # With no proxies at all, the socket peer is the client.
    cf_ip = request.headers.get("cf-connecting-ip", "").strip()
    if cf_ip:
        return cf_ip
    forwarded = request.headers.get("x-forwarded-for", "")
    for part in reversed(forwarded.split(",")):
        ip = part.strip()
        if ip:
            return ip
    return request.client.host if request.client else "unknown"


@router.post("/otp/request")
def send_otp(body: OtpRequest, request: Request):
    return request_otp(body.phone, body.role, _client_ip(request), body.email)


def _name_from_email(email: str) -> str:
    local = (email or "").split("@")[0]
    return " ".join(p.capitalize() for p in re.split(r"[._\-+]+", local) if p)


@router.post("/otp/verify")
def verify_otp(body: OtpVerifyRequest):
    challenge = consume_otp(body.challenge_id, body.otp, body.role)
    phone = challenge["phone"]
    full_name = (
        body.full_name.strip()
        or (challenge["channel"] == "email" and _name_from_email(challenge["destination"]))
        or ("Customer" if body.role == "customer" else "Shop Owner")
    )
    password_hash = hash_password(secrets.token_urlsafe(32))
    if challenge["channel"] == "email":
        email = challenge["destination"]
        identity = f"{hashlib.sha256(email.encode()).hexdigest()[:32]}.{body.role}@email.invalid"
    else:
        identity = f"{phone[1:]}.{body.role}@mobile.invalid"
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (identity,))
            if challenge["channel"] == "email":
                cur.execute("SELECT * FROM users WHERE lower(verified_email) = %s AND role = %s ORDER BY id LIMIT 1", (email, body.role))
                user = cur.fetchone()
                if user and not user["phone_verified"] and user["phone"] != phone:
                    cur.execute("UPDATE users SET phone = %s WHERE id = %s RETURNING *", (phone, user["id"]))
                    user = cur.fetchone()
                if not user:
                    cur.execute(
                        "INSERT INTO users (email, password_hash, full_name, phone, role, verified_email, phone_verified) VALUES (%s, %s, %s, %s, %s, %s, FALSE) ON CONFLICT DO NOTHING RETURNING *",
                        (identity, password_hash, full_name, phone, body.role, email),
                    )
                    user = cur.fetchone()
            else:
                cur.execute("SELECT * FROM users WHERE phone = %s AND role = %s AND phone_verified AND email NOT LIKE 'production-demo.%%' ORDER BY id LIMIT 1", (phone, body.role))
                user = cur.fetchone()
                if not user:
                    cur.execute(
                        "INSERT INTO users (email, password_hash, full_name, phone, role, phone_verified) VALUES (%s, %s, %s, %s, %s, TRUE) ON CONFLICT (email) DO UPDATE SET phone = EXCLUDED.phone WHERE users.phone = EXCLUDED.phone AND users.role = EXCLUDED.role RETURNING *",
                        (identity, password_hash, full_name, phone, body.role),
                    )
                    user = cur.fetchone()
            if not user:
                raise HTTPException(409, "Account identity conflict. Contact support")
            conn.commit()
    safe_user = with_shop_status({k: v for k, v in user.items() if k != "password_hash"})
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": safe_user}


@router.get("/otp/config")
def otp_config():
    return {"channel": OTP_CHANNEL}


@router.get("/otp/test-accounts")
def otp_test_accounts():
    if OTP_TEST_ENABLED:
        accounts = [{"phone": phone, "email": email} for phone, email in zip(sorted(TEST_NUMBERS), sorted(TEST_EMAILS))]
        return {"enabled": True, "otp": TEST_OTP, "universal_otp": OTP_TEST_UNIVERSAL_CODE or None, "accounts": accounts}
    return {"enabled": False, "accounts": []}
