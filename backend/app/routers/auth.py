import secrets
from typing import Literal
from fastapi import APIRouter, HTTPException, Depends, Request, status
from pydantic import BaseModel, EmailStr, Field
from app.config import OTP_TEST_ENABLED
from app import demo
from app.otp import request_otp, consume_otp, TEST_NUMBERS, TEST_OTP
from app.db import get_db
from app.auth import hash_password, verify_password, create_access_token, get_current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: EmailStr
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
            cur.execute("SELECT * FROM users WHERE email = %s", (body.email.lower(),))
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
    return {"user": with_shop_status(user)}


class OtpRequest(BaseModel):
    phone: str = Field(min_length=10, max_length=30)
    role: Literal["customer", "shop_owner"]
    team_access_code: str = Field(default="", max_length=256, repr=False, exclude=True)


class OtpVerifyRequest(BaseModel):
    challenge_id: str = Field(min_length=20, max_length=100)
    otp: str = Field(pattern=r"^[0-9]{6}$")
    role: Literal["customer", "shop_owner"]
    full_name: str = Field(default="", max_length=150)
    team_access_code: str = Field(default="", max_length=256, repr=False, exclude=True)


def with_shop_status(user: dict) -> dict:
    user = {**user, "is_demo": demo.is_demo_user(user)}
    if user["role"] == "shop_owner":
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM shops WHERE owner_user_id = %s", (user["id"],))
                user = {**user, "needs_shop_onboarding": cur.fetchone() is None}
    return user


@router.post("/otp/request")
def send_otp(body: OtpRequest, request: Request):
    return request_otp(body.phone, body.role, request.client.host if request.client else "unknown", body.team_access_code)


@router.post("/otp/verify")
def verify_otp(body: OtpVerifyRequest):
    phone = consume_otp(body.challenge_id, body.otp, body.role, body.team_access_code)
    production_demo = phone in TEST_NUMBERS and not OTP_TEST_ENABLED
    identity = demo.account_email(phone, body.role) if production_demo else f"{phone[1:]}.{body.role}@mobile.invalid"
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (identity,))
            if production_demo:
                cur.execute("SELECT * FROM users WHERE email = %s AND phone = %s AND role = %s", (identity, phone, body.role))
            else:
                cur.execute("SELECT * FROM users WHERE phone = %s AND role = %s AND email NOT LIKE 'production-demo.%%' ORDER BY id LIMIT 1", (phone, body.role))
            user = cur.fetchone()
            if not user:
                cur.execute(
                    "INSERT INTO users (email, password_hash, full_name, phone, role) VALUES (%s, %s, %s, %s, %s) ON CONFLICT (email) DO UPDATE SET phone = EXCLUDED.phone WHERE users.phone = EXCLUDED.phone AND users.role = EXCLUDED.role RETURNING *",
                    (identity, hash_password(secrets.token_urlsafe(32)), body.full_name.strip() or ("Customer" if body.role == "customer" else "Shop Owner"), phone, body.role),
                )
                user = cur.fetchone()
            if not user:
                raise HTTPException(409, "Account identity conflict. Contact support")
            if production_demo:
                demo.ensure_shop(cur, user)
            conn.commit()
    safe_user = with_shop_status({k: v for k, v in user.items() if k != "password_hash"})
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": safe_user}


@router.get("/otp/test-accounts")
def otp_test_accounts():
    if OTP_TEST_ENABLED:
        return {"enabled": True, "otp": TEST_OTP, "accounts": sorted(TEST_NUMBERS), "requires_team_code": False}
    if demo.enabled():
        return {"enabled": True, "accounts": sorted(TEST_NUMBERS), "requires_team_code": True}
    return {"enabled": False, "accounts": [], "requires_team_code": False}


@router.get("/demo-accounts")
def demo_accounts():
    return {
        "password": "password123",
        "accounts": [
            {"role": "customer", "label": "Customer (Santhosh)", "email": "customer@pawbazaar.in"},
            {"role": "shop_owner", "label": "Shop Owner (Meenakshi Pet Mart)", "email": "shop@pawbazaar.in"},
            {"role": "shop_owner", "label": "Shop Owner (Koodal Paws)", "email": "koodal@pawbazaar.in"},
            {"role": "admin", "label": "Platform Admin", "email": "admin@pawbazaar.in"},
        ],
    }
