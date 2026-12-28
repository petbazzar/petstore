import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.auth import get_optional_user, require_role
from app.db import get_db
from app.services import analytics

router = APIRouter(tags=["analytics"])

MAX_META_BYTES = 4000


class TrackEventBody(BaseModel):
    event_type: str = "page_view"
    path: str = Field(default="/", max_length=300)
    visitor_key: Optional[str] = Field(default=None, max_length=80)
    meta: dict = Field(default_factory=dict)


@router.post("/api/analytics/event")
def track_event(body: TrackEventBody, user: Optional[dict] = Depends(get_optional_user)):
    """Public, fire-and-forget event sink used by the customer portal tracker.

    Unauthenticated by design (page views predate login); the Bearer token is
    optional and only links the row to a user. Abuse surface is limited to
    whitelisted event types, capped path/meta sizes, and no stored IP/UA."""
    if body.event_type not in analytics.ALLOWED_EVENT_TYPES:
        raise HTTPException(422, "Unsupported event_type")
    if len(json.dumps(body.meta)) > MAX_META_BYTES:
        raise HTTPException(422, "meta too large")
    path = body.path if body.path.startswith("/") else "/"
    with get_db() as conn:
        with conn.cursor() as cur:
            analytics.record_event(
                cur,
                event_type=body.event_type,
                path=path,
                visitor_key=None if user else (body.visitor_key or None),
                user_id=user["id"] if user else None,
                meta=body.meta,
            )
        conn.commit()
    return {"ok": True}


@router.get("/api/admin/analytics")
def admin_analytics(days: int = Query(30, ge=1, le=365), user: dict = Depends(require_role("admin"))):
    """Aggregated site analytics for the admin portal's Site Analytics tab."""
    with get_db() as conn:
        with conn.cursor() as cur:
            return analytics.summary(cur, days)
