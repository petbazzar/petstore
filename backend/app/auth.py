from datetime import datetime, timedelta, timezone
from typing import Optional
import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.config import JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRE_HOURS
from app.db import get_db
from app import config, demo

security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(user: dict) -> str:
    payload = {
        "sub": str(user["id"]),
        "email": user["email"],
        "role": user["role"],
        "full_name": user["full_name"],
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRE_HOURS),
    }
    if demo.is_demo_user(user):
        if not demo.enabled():
            raise HTTPException(401, "Production demo access is disabled")
        payload["demo_version"] = demo.session_version()
        payload["exp"] = datetime.now(timezone.utc) + timedelta(hours=1)
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _fetch_user(user_id: int) -> Optional[dict]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, email, full_name, phone, role, default_locality, default_pincode, default_lat, default_lng FROM users WHERE id = %s",
                (user_id,),
            )
            return cur.fetchone()


def validate_session(user: Optional[dict], payload: dict) -> Optional[dict]:
    if not user:
        return None
    if demo.is_demo_user(user):
        if not demo.enabled() or payload.get("demo_version") != demo.session_version():
            raise HTTPException(401, "Demo session expired or disabled. Sign in again")
        return {**user, "is_demo": True}
    if user.get("phone") in demo.TEST_NUMBERS and not config.OTP_TEST_ENABLED:
        raise HTTPException(401, "Development test accounts cannot access production")
    return user


def enforce_demo_read_only(request: Request, credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)):
    if request.method in ("GET", "HEAD", "OPTIONS") or request.url.path in ("/api/auth/otp/request", "/api/auth/otp/verify") or not credentials:
        return
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM], options={"verify_exp": False})
    except jwt.InvalidTokenError:
        return
    if payload.get("demo_version") or str(payload.get("email", "")).startswith("production-demo."):
        raise HTTPException(403, "Production demo is read-only. Orders, bookings, enquiries, uploads and other changes are disabled")


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Optional[dict]:
    if not credentials:
        return None
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return validate_session(_fetch_user(int(payload["sub"])), payload)
    except Exception:
        return None


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> dict:
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user = validate_session(_fetch_user(int(payload["sub"])), payload)
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


def require_role(*roles: str):
    def _checker(user: dict = Depends(get_current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(roles)}",
            )
        return user

    return _checker
