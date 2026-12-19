"""Location & discovery endpoints: shop discovery, serviceability checks,
saved customer addresses, and recent locations (guests supported via client_key)."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.auth import get_current_user, get_optional_user
from app.cache import cache
from app.config import MADURAI_LOCALITIES
from app.db import get_db
from app.services import addresses as address_svc
from app.services import discovery as discovery_svc
from app.services.serviceability import serviceability_by_id
from app.services.tables import ensure_location_tables

router = APIRouter(prefix="/api", tags=["locations"])


# ---------------------------------------------------------------------------
# Locality search (manual location selection)
# ---------------------------------------------------------------------------
@router.get("/storefront/localities/search")
def search_localities(q: str = Query("", max_length=80)):
    """Search known Madurai localities by name or pincode."""
    ql = q.strip().lower()
    if not ql:
        return {"localities": MADURAI_LOCALITIES}
    matches = [
        l for l in MADURAI_LOCALITIES
        if ql in l["name"].lower() or ql in l["pincode"]
    ]
    return {"localities": matches}


# ---------------------------------------------------------------------------
# Shop discovery — all active shops, deliverable ones first
# ---------------------------------------------------------------------------
@router.get("/storefront/shops/discover")
def discover(
    lat: float = Query(...),
    lng: float = Query(...),
    pincode: str = Query(""),
    service_type: Optional[str] = Query(None),
):
    cache_key = f"discover:{round(lat, 3)}:{round(lng, 3)}:{pincode}:{service_type}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    with get_db() as conn:
        with conn.cursor() as cur:
            shops = discovery_svc.discover_shops(cur, lat, lng, pincode, service_type)
    payload = {"shops": shops}
    cache.set(cache_key, payload, ttl=60)
    return payload


# ---------------------------------------------------------------------------
# Single-shop serviceability check (used by product/shop pages + cart)
# ---------------------------------------------------------------------------
@router.get("/storefront/serviceability")
def check(
    shop_id: int = Query(...),
    lat: float = Query(...),
    lng: float = Query(...),
    pincode: str = Query(""),
    subtotal: float = Query(0.0),
):
    with get_db() as conn:
        with conn.cursor() as cur:
            ensure_location_tables(conn)
            return serviceability_by_id(cur, shop_id, lat, lng, pincode, subtotal)


# ---------------------------------------------------------------------------
# Saved customer addresses
# ---------------------------------------------------------------------------
class AddressIn(BaseModel):
    label: str = "Home"
    address_line: str = ""
    locality: str = ""
    city: str = "Madurai"
    pincode: str = ""
    lat: float
    lng: float
    is_default: bool = False


class AddressUpdate(BaseModel):
    label: Optional[str] = None
    address_line: Optional[str] = None
    locality: Optional[str] = None
    city: Optional[str] = None
    pincode: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    is_default: Optional[bool] = None


@router.get("/addresses")
def my_addresses(user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            return {"addresses": address_svc.list_addresses(cur, user["id"])}


@router.post("/addresses")
def add_address(body: AddressIn, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            row = address_svc.create_address(cur, user["id"], body.model_dump())
            conn.commit()
            return {"address": row}


@router.patch("/addresses/{address_id}")
def edit_address(address_id: int, body: AddressUpdate, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            row = address_svc.update_address(
                cur, user["id"], address_id, {k: v for k, v in body.model_dump().items() if v is not None}
            )
            if not row:
                raise HTTPException(status_code=404, detail="Address not found")
            conn.commit()
            return {"address": row}


@router.delete("/addresses/{address_id}")
def remove_address(address_id: int, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            if not address_svc.delete_address(cur, user["id"], address_id):
                raise HTTPException(status_code=404, detail="Address not found")
            conn.commit()
            return {"deleted": True}


# ---------------------------------------------------------------------------
# Recent locations (logged-in users by user_id; guests by client_key)
# ---------------------------------------------------------------------------
class RecentLocationIn(BaseModel):
    name: str
    pincode: str = ""
    lat: float
    lng: float
    is_gps: bool = False
    client_key: Optional[str] = None


@router.get("/locations/recent")
def recent_locations(
    client_key: Optional[str] = Query(None),
    user: Optional[dict] = Depends(get_optional_user),
):
    with get_db() as conn:
        with conn.cursor() as cur:
            recents = address_svc.list_recent_locations(
                cur, user["id"] if user else None, None if user else client_key
            )
    return {"recent": recents}


@router.post("/locations/recent")
def push_recent_location(body: RecentLocationIn, user: Optional[dict] = Depends(get_optional_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            address_svc.record_recent_location(
                cur,
                user["id"] if user else None,
                None if user else body.client_key,
                body.name.strip()[:160],
                body.pincode.strip(),
                body.lat,
                body.lng,
                body.is_gps,
            )
            conn.commit()
    return {"ok": True}
