"""Device token registration for push notifications.

POST upserts the FCM token — anonymous registrations keep user_id NULL and are
bound to the account when the app re-POSTs the token after sign-in. DELETE is
called on logout so signed-out devices stop receiving account notifications.
"""

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import get_optional_user
from app.db import get_db
from app.services import fcm

router = APIRouter(prefix="/api/device-tokens", tags=["devices"])


class DeviceTokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=500)
    platform: str = Field(default="android", pattern="^(android|ios|web)$")


@router.post("")
def register_device_token(body: DeviceTokenIn, user: Optional[dict] = Depends(get_optional_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            fcm.register_token(cur, body.token, body.platform, user["id"] if user else None)
        conn.commit()
    return {"ok": True}


class DeviceTokenRemove(BaseModel):
    token: str = Field(min_length=10, max_length=500)


@router.delete("")
def remove_device_token(body: DeviceTokenRemove, user: Optional[dict] = Depends(get_optional_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            fcm.remove_token(cur, body.token)
        conn.commit()
    return {"ok": True}
