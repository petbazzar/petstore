from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, EmailStr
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
            if not user or not verify_password(body.password, user["password_hash"]):
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

            token = create_access_token(user)
            safe_user = {k: v for k, v in user.items() if k != "password_hash"}
            return {"access_token": token, "token_type": "bearer", "user": safe_user}


@router.post("/register")
def register(body: RegisterRequest):
    role = body.role if body.role in ("customer", "shop_owner") else "customer"
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE email = %s", (body.email.lower(),))
            if cur.fetchone():
                raise HTTPException(status_code=400, detail="Email already registered")
            cur.execute(
                """
                INSERT INTO users (email, password_hash, full_name, phone, role)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, email, full_name, phone, role, default_locality, default_pincode, default_lat, default_lng
                """,
                (body.email.lower(), hash_password(body.password), body.full_name, body.phone, role),
            )
            user = cur.fetchone()
            conn.commit()
            token = create_access_token(user)
            return {"access_token": token, "token_type": "bearer", "user": user}


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"user": user}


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
