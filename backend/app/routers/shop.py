import asyncio
import re
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query, UploadFile, File
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from app.db import get_db
from app.cache import cache
from app.auth import require_role, create_access_token
from app.config import AUTO_APPROVE_SHOP_REQUESTS, PET_TYPE_FOCUS
from app.services.pet_focus import focus_pet_type, focus_pet_types, service_pet_types
from app.services import delivery_config as dc
from app.services import events
from app.services import fcm
from app.services.custom_requests import create_master_product_for_request
from app.services.orders import ORDER_ITEMS_JOIN
from app.services.variant_images import ensure_variant_image_schema
from app.services.shop_storefront import (
    BRAND_COLORS, ensure_shop_storefront_schema, normalize_hex_color,
    normalize_subdomain, storefront_payload, validate_subdomain,
)
from app.services.service_pricing import (
    PRICING_MODES, as_jsonb, effective_from_price, ensure_service_pricing_schema,
    normalize_price_bands,
)
from app.services.tables import ensure_location_tables
from app.storage import SHOPS_BUCKET, upload_to_supabase_storage
from app.routers.pet_discovery import ensure_pet_notification_schema

router = APIRouter(prefix="/api/shop", tags=["shop"])

# Hide products still flagged for admin approval (_low_confidence has "product").
APPROVED_FILTER = "(mp.specifications_json -> '_low_confidence' ? 'product') IS NOT TRUE"


def _get_owner_shop(cur, user: dict) -> dict:
    if user["role"] == "admin":
        cur.execute("SELECT * FROM shops ORDER BY id ASC LIMIT 1")
    else:
        cur.execute("SELECT * FROM shops WHERE owner_user_id = %s ORDER BY id ASC LIMIT 1", (user["id"],))
    shop = cur.fetchone()
    if not shop:
        raise HTTPException(status_code=404, detail="No shop linked to this account")
    return shop


def _badge_metrics(cur, sid: int) -> dict:
    cur.execute("SELECT COUNT(*) AS cnt FROM shop_listings WHERE shop_id = %s AND is_active = TRUE", (sid,))
    active_listings = cur.fetchone()["cnt"]

    cur.execute("SELECT COUNT(*) AS cnt FROM shop_listings WHERE shop_id = %s AND stock_qty <= low_stock_threshold", (sid,))
    low_stock_count = cur.fetchone()["cnt"]

    cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(total_inr), 0) AS revenue FROM orders WHERE shop_id = %s AND status != 'cancelled'", (sid,))
    order_stats = cur.fetchone()

    cur.execute("SELECT COUNT(*) AS cnt FROM orders WHERE shop_id = %s AND status IN ('placed', 'confirmed', 'packed')", (sid,))
    pending_orders = cur.fetchone()["cnt"]

    cur.execute("SELECT COUNT(*) AS cnt FROM custom_product_requests WHERE shop_id = %s AND status = 'pending'", (sid,))
    pending_custom = cur.fetchone()["cnt"]

    # Pet-discovery attention badges: unseen enquiries (status-driven,
    # cleared by PATCH /api/shop/enquiries/{id}) plus admin decisions
    # on breed requests / listing reviews since the shop last opened
    # the matching section.
    ensure_pet_notification_schema(cur)
    cur.execute(
        "SELECT pet_listing_seen_at, breed_request_seen_at FROM shops WHERE id = %s",
        (sid,),
    )
    seen = cur.fetchone()
    cur.execute(
        "SELECT COUNT(*) AS cnt FROM pet_enquiries WHERE shop_id = %s AND status = 'new'",
        (sid,),
    )
    new_pet_enquiries = cur.fetchone()["cnt"]
    cur.execute(
        """SELECT COUNT(*) AS cnt FROM breed_requests
           WHERE shop_id = %s AND status <> 'pending'
             AND updated_at > COALESCE(%s, '1970-01-01'::timestamptz)""",
        (sid, seen["breed_request_seen_at"]),
    )
    breed_request_updates = cur.fetchone()["cnt"]
    cur.execute(
        """SELECT COUNT(*) AS cnt FROM pet_listings
           WHERE shop_id = %s AND reviewed_at IS NOT NULL
             AND reviewed_at > COALESCE(%s, '1970-01-01'::timestamptz)""",
        (sid, seen["pet_listing_seen_at"]),
    )
    pet_review_updates = cur.fetchone()["cnt"]

    # user_preferences is ensured by callers (ensure_location_tables).
    cur.execute("SELECT COUNT(*) AS cnt FROM user_preferences WHERE preferred_shop_id = %s", (sid,))
    preferred_by = cur.fetchone()["cnt"]

    return {
        "active_listings": active_listings,
        "low_stock_count": low_stock_count,
        "total_orders": order_stats["cnt"],
        "total_revenue_inr": float(order_stats["revenue"]),
        "pending_orders": pending_orders,
        "pending_custom_requests": pending_custom,
        "new_pet_enquiries": new_pet_enquiries,
        "breed_request_updates": breed_request_updates,
        "pet_review_updates": pet_review_updates,
        "preferred_by_customers": preferred_by,
    }


@router.get("/dashboard")
def shop_dashboard(user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        ensure_location_tables(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            sid = shop["id"]
            metrics = _badge_metrics(cur, sid)
            cur.execute("SELECT * FROM shop_delivery_slabs WHERE shop_id = %s ORDER BY min_km ASC", (sid,))
            slabs = cur.fetchall()
            return {"shop": shop, "metrics": metrics, "delivery_slabs": slabs}


@router.get("/metrics")
def shop_metrics(user: dict = Depends(require_role("shop_owner", "admin"))):
    """Lightweight badge counts — the SSE stream tells clients when to call this."""
    with get_db() as conn:
        ensure_location_tables(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            return _badge_metrics(cur, shop["id"])


@router.get("/events")
async def shop_events_stream(user: dict = Depends(require_role("shop_owner", "admin"))):
    """Server-Sent Events stream. Emits `event: metrics` whenever a change
    affects this shop's dashboard badges; clients should re-fetch
    GET /api/shop/metrics on each event. `: hb` comments keep proxies alive."""

    def _resolve_shop_id() -> int:
        with get_db() as conn:
            with conn.cursor() as cur:
                return _get_owner_shop(cur, user)["id"]

    sid = await asyncio.to_thread(_resolve_shop_id)
    topic = events.shop_topic(sid)

    async def stream():
        q = events.subscribe(topic)
        try:
            yield ": connected\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(q.get(), timeout=25)
                    yield f"event: {event}\ndata: {{}}\n\n"
                except asyncio.TimeoutError:
                    yield ": hb\n\n"
        finally:
            events.unsubscribe(topic, q)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/catalog-filters")
def catalog_filters(user: dict = Depends(require_role("shop_owner", "admin"))):
    """Filter options for the master catalog picker: pet types, categories, brands."""
    with get_db() as conn:
        with conn.cursor() as cur:
            _get_owner_shop(cur, user)
            focused = focus_pet_types(cur)
            ids = [t["id"] for t in focused]
            cur.execute(
                f"SELECT * FROM pet_types {'WHERE id = ANY(%s)' if focused else ''} ORDER BY display_order",
                [ids] if focused else [],
            )
            pet_types = cur.fetchall()
            cur.execute(
                f"SELECT * FROM categories {'WHERE pet_type_id = ANY(%s) OR pet_type_id IS NULL' if focused else ''} ORDER BY display_order",
                [ids] if focused else [],
            )
            categories = cur.fetchall()
            cur.execute("SELECT * FROM brands ORDER BY name")
            brands = cur.fetchall()
            return {
                "pet_types": pet_types,
                "service_pet_types": service_pet_types(cur) or [],
                "categories": categories,
                "brands": brands,
            }


@router.get("/master-catalog")
def search_master_catalog(
    q: Optional[str] = None,
    pet_type_id: Optional[int] = None,
    category_id: Optional[int] = None,
    brand_id: Optional[int] = None,
    listed: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: dict = Depends(require_role("shop_owner", "admin")),
):
    with get_db() as conn:
        ensure_variant_image_schema(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            allowed_ids = set()
            if PET_TYPE_FOCUS:
                allowed_ids = {t["id"] for t in focus_pet_types(cur)}
                if allowed_ids:
                    if pet_type_id not in allowed_ids:
                        pet_type_id = next(iter(allowed_ids)) if len(allowed_ids) == 1 else None
            where = ["mp.is_active = TRUE", "pv.is_active = TRUE", APPROVED_FILTER]
            params: list = []
            if q:
                where.append("(mp.name ILIKE %s OR b.name ILIKE %s OR pv.sku ILIKE %s)")
                like = f"%{q}%"
                params.extend([like, like, like])
            if pet_type_id:
                where.append("mp.pet_type_id = %s")
                params.append(pet_type_id)
            elif allowed_ids:
                where.append("mp.pet_type_id = ANY(%s)")
                params.append(sorted(allowed_ids))
            if category_id:
                where.append("mp.category_id = %s")
                params.append(category_id)
            if brand_id:
                where.append("mp.brand_id = %s")
                params.append(brand_id)
            where_sql = " AND ".join(where)

            listed_sql = ""
            if listed == "listed":
                listed_sql = " AND sl.id IS NOT NULL"
            elif listed == "not_listed":
                listed_sql = " AND sl.id IS NULL"
            elif listed == "paused":
                listed_sql = " AND sl.id IS NOT NULL AND sl.is_active = FALSE"

            cur.execute(
                f"""
                SELECT COUNT(*) AS cnt
                FROM product_variants pv
                JOIN master_products mp ON mp.id = pv.master_product_id
                JOIN brands b ON b.id = mp.brand_id
                LEFT JOIN shop_listings sl ON sl.variant_id = pv.id AND sl.shop_id = %s
                WHERE {where_sql}{listed_sql}
                """,
                [shop["id"], *params],
            )
            total = cur.fetchone()["cnt"]

            cur.execute(
                f"""
                SELECT pv.id AS variant_id, pv.sku, pv.label AS variant_label, pv.mrp_inr,
                       mp.id AS product_id, mp.name AS product_name, COALESCE(pv.image_url, mp.image_url) AS image_url,
                       b.name AS brand_name, pt.name AS pet_type_name, c.name AS category_name,
                       sl.id AS existing_listing_id, sl.price_inr AS shop_price_inr, sl.stock_qty,
                       sl.low_stock_threshold, sl.is_active
                FROM product_variants pv
                JOIN master_products mp ON mp.id = pv.master_product_id
                JOIN brands b ON b.id = mp.brand_id
                JOIN pet_types pt ON pt.id = mp.pet_type_id
                JOIN categories c ON c.id = mp.category_id
                LEFT JOIN shop_listings sl ON sl.variant_id = pv.id AND sl.shop_id = %s
                WHERE {where_sql}{listed_sql}
                ORDER BY mp.name ASC, pv.weight_grams ASC
                LIMIT %s OFFSET %s
                """,
                [shop["id"], *params, page_size, (page - 1) * page_size],
            )
            return {"variants": cur.fetchall(), "total": total, "page": page, "page_size": page_size}


@router.get("/master-products/{product_id}")
def shop_master_product_detail(
    product_id: int,
    user: dict = Depends(require_role("shop_owner", "admin")),
):
    """One master product with all its variants + this shop's listing state —
    powers the product detail modal so owners can compare pack options and
    list them individually."""
    with get_db() as conn:
        ensure_variant_image_schema(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute(
                f"""
                SELECT mp.id, mp.name, mp.slug, mp.description, mp.image_url, mp.tags,
                       mp.specifications_json,
                       b.name AS brand_name, pt.name AS pet_type_name,
                       c.name AS category_name, sc.name AS subcategory_name
                FROM master_products mp
                LEFT JOIN brands b ON b.id = mp.brand_id
                LEFT JOIN pet_types pt ON pt.id = mp.pet_type_id
                LEFT JOIN categories c ON c.id = mp.category_id
                LEFT JOIN subcategories sc ON sc.id = mp.subcategory_id
                WHERE mp.id = %s AND mp.is_active = TRUE AND {APPROVED_FILTER}
                """,
                (product_id,),
            )
            product = cur.fetchone()
            if not product:
                raise HTTPException(status_code=404, detail="Product not found")
            cur.execute(
                """
                SELECT pv.id AS variant_id, pv.sku, pv.label AS variant_label, pv.mrp_inr,
                       pv.weight_grams, COALESCE(pv.image_url, mp.image_url) AS image_url,
                       sl.id AS existing_listing_id, sl.price_inr AS shop_price_inr,
                       sl.stock_qty, sl.low_stock_threshold, sl.is_active
                FROM product_variants pv
                JOIN master_products mp ON mp.id = pv.master_product_id
                LEFT JOIN shop_listings sl ON sl.variant_id = pv.id AND sl.shop_id = %s
                WHERE pv.master_product_id = %s AND pv.is_active = TRUE
                ORDER BY pv.weight_grams ASC
                """,
                (shop["id"], product_id),
            )
            variants = cur.fetchall()
            cur.execute(
                """
                SELECT image_url, alt_text, is_primary, sort_order
                FROM product_images WHERE master_product_id = %s
                ORDER BY is_primary DESC, sort_order, id
                """,
                (product_id,),
            )
            return {"product": product, "variants": variants, "images": cur.fetchall()}


@router.get("/listings")
def get_shop_listings(
    q: Optional[str] = None,
    pet_type_id: Optional[int] = None,
    category_id: Optional[int] = None,
    brand_id: Optional[int] = None,
    stock: Optional[str] = None,
    status: Optional[str] = None,
    sort: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    user: dict = Depends(require_role("shop_owner", "admin")),
):
    with get_db() as conn:
        ensure_variant_image_schema(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            where = ["sl.shop_id = %s"]
            params: list = [shop["id"]]
            if q:
                where.append("(mp.name ILIKE %s OR b.name ILIKE %s OR pv.sku ILIKE %s OR pv.label ILIKE %s)")
                like = f"%{q}%"
                params.extend([like, like, like, like])
            if pet_type_id:
                where.append("mp.pet_type_id = %s")
                params.append(pet_type_id)
            if category_id:
                where.append("mp.category_id = %s")
                params.append(category_id)
            if brand_id:
                where.append("mp.brand_id = %s")
                params.append(brand_id)
            if stock == "in":
                where.append("sl.stock_qty > sl.low_stock_threshold")
            elif stock == "low":
                where.append("sl.stock_qty > 0 AND sl.stock_qty <= sl.low_stock_threshold")
            elif stock == "out":
                where.append("sl.stock_qty <= 0")
            if status == "active":
                where.append("sl.is_active = TRUE")
            elif status == "paused":
                where.append("sl.is_active = FALSE")
            where_sql = " AND ".join(where)

            order_sql = {
                "name": "mp.name ASC, pv.weight_grams ASC",
                "qty": "sl.stock_qty ASC, mp.name ASC",
                "price": "sl.price_inr ASC, mp.name ASC",
                "updated": "sl.updated_at DESC",
            }.get(sort or "", "(sl.stock_qty <= sl.low_stock_threshold) DESC, sl.updated_at DESC")

            cur.execute(
                f"""
                SELECT COUNT(*) AS cnt
                FROM shop_listings sl
                JOIN product_variants pv ON pv.id = sl.variant_id
                JOIN master_products mp ON mp.id = pv.master_product_id
                JOIN brands b ON b.id = mp.brand_id
                WHERE {where_sql}
                """,
                params,
            )
            total = cur.fetchone()["cnt"]
            cur.execute(
                f"""
                SELECT sl.*, pv.sku, pv.label AS variant_label, pv.mrp_inr,
                       mp.id AS product_id,
                       mp.name AS product_name, mp.slug AS product_slug, COALESCE(pv.image_url, mp.image_url) AS image_url,
                       b.name AS brand_name, pt.name AS pet_type_name, c.name AS category_name
                FROM shop_listings sl
                JOIN product_variants pv ON pv.id = sl.variant_id
                JOIN master_products mp ON mp.id = pv.master_product_id
                JOIN brands b ON b.id = mp.brand_id
                JOIN pet_types pt ON pt.id = mp.pet_type_id
                LEFT JOIN categories c ON c.id = mp.category_id
                WHERE {where_sql}
                ORDER BY {order_sql}
                LIMIT %s OFFSET %s
                """,
                [*params, page_size, (page - 1) * page_size],
            )
            return {"listings": cur.fetchall(), "total": total, "page": page, "page_size": page_size}


class CreateListingRequest(BaseModel):
    variant_id: int
    price_inr: float
    stock_qty: int = 10
    low_stock_threshold: int = 5
    is_active: bool = True


@router.post("/listings")
def create_or_update_listing(body: CreateListingRequest, user: dict = Depends(require_role("shop_owner", "admin"))):
    if body.price_inr <= 0:
        raise HTTPException(status_code=400, detail="Shop selling price must be greater than 0")
    if body.stock_qty < 0:
        raise HTTPException(status_code=400, detail="Stock quantity cannot be negative")
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute(
                "SELECT id, stock_qty FROM shop_listings WHERE shop_id = %s AND variant_id = %s",
                (shop["id"], body.variant_id),
            )
            prev = cur.fetchone()
            prev_qty = prev["stock_qty"] if prev else 0

            cur.execute(
                """
                INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty, low_stock_threshold, is_active)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (shop_id, variant_id) DO UPDATE
                SET price_inr = EXCLUDED.price_inr, stock_qty = EXCLUDED.stock_qty,
                    low_stock_threshold = EXCLUDED.low_stock_threshold, is_active = EXCLUDED.is_active, updated_at = NOW()
                RETURNING *
                """,
                (shop["id"], body.variant_id, body.price_inr, body.stock_qty, body.low_stock_threshold, body.is_active),
            )
            listing = cur.fetchone()
            delta = body.stock_qty - prev_qty
            if not prev or delta != 0:
                cur.execute(
                    """
                    INSERT INTO stock_movements (shop_listing_id, shop_id, change_qty, previous_qty, new_qty, reason, note, created_by)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        listing["id"],
                        shop["id"],
                        delta,
                        prev_qty,
                        body.stock_qty,
                        "listing_updated" if prev else "listing_added",
                        "Updated price/stock via shop portal" if prev else "Added from master catalog",
                        user["id"],
                    ),
                )
            events.notify(cur, events.shop_topic(shop["id"]))
            conn.commit()
            return {"listing": listing}


class UpdateListingRequest(BaseModel):
    price_inr: Optional[float] = None
    stock_qty: Optional[int] = None
    low_stock_threshold: Optional[int] = None
    is_active: Optional[bool] = None


@router.patch("/listings/{listing_id}")
def update_listing(listing_id: int, body: UpdateListingRequest, user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute("SELECT * FROM shop_listings WHERE id = %s AND shop_id = %s FOR UPDATE", (listing_id, shop["id"]))
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Listing not found")
            price = body.price_inr if body.price_inr is not None else float(existing["price_inr"])
            if price <= 0:
                raise HTTPException(status_code=400, detail="Shop selling price must be greater than 0")
            new_stock = body.stock_qty if body.stock_qty is not None else existing["stock_qty"]
            if new_stock < 0:
                raise HTTPException(status_code=400, detail="Stock quantity cannot be negative")
            thresh = body.low_stock_threshold if body.low_stock_threshold is not None else existing["low_stock_threshold"]
            active = body.is_active if body.is_active is not None else existing["is_active"]
            cur.execute(
                "UPDATE shop_listings SET price_inr = %s, stock_qty = %s, low_stock_threshold = %s, is_active = %s, updated_at = NOW() WHERE id = %s RETURNING *",
                (price, new_stock, thresh, active, listing_id),
            )
            updated = cur.fetchone()
            if new_stock != existing["stock_qty"]:
                cur.execute(
                    """
                    INSERT INTO stock_movements (shop_listing_id, shop_id, change_qty, previous_qty, new_qty, reason, note, created_by)
                    VALUES (%s, %s, %s, %s, %s, 'manual_edit', 'Edited via Update Listing modal', %s)
                    """,
                    (listing_id, shop["id"], new_stock - existing["stock_qty"], existing["stock_qty"], new_stock, user["id"]),
                )
            events.notify(cur, events.shop_topic(shop["id"]))
            conn.commit()
            return {"listing": updated}


class AdjustStockRequest(BaseModel):
    change_qty: int
    reason: str = "manual_adjustment"
    note: str = ""


@router.post("/listings/{listing_id}/adjust-stock")
def adjust_stock(listing_id: int, body: AdjustStockRequest, user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute("SELECT * FROM shop_listings WHERE id = %s AND shop_id = %s FOR UPDATE", (listing_id, shop["id"]))
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Listing not found")
            prev_qty = existing["stock_qty"]
            new_qty = max(0, prev_qty + body.change_qty)
            cur.execute("UPDATE shop_listings SET stock_qty = %s, updated_at = NOW() WHERE id = %s RETURNING *", (new_qty, listing_id))
            updated = cur.fetchone()
            cur.execute(
                """
                INSERT INTO stock_movements (shop_listing_id, shop_id, change_qty, previous_qty, new_qty, reason, note, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (listing_id, shop["id"], new_qty - prev_qty, prev_qty, new_qty, body.reason, body.note, user["id"]),
            )
            events.notify(cur, events.shop_topic(shop["id"]))
            conn.commit()
            return {"listing": updated}


@router.get("/stock-movements")
def list_stock_movements(
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    user: dict = Depends(require_role("shop_owner", "admin")),
):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute("SELECT COUNT(*) AS cnt FROM stock_movements WHERE shop_id = %s", (shop["id"],))
            total = cur.fetchone()["cnt"]
            cur.execute(
                """
                SELECT sm.*, mp.name AS product_name, pv.label AS variant_label, pv.sku
                FROM stock_movements sm
                JOIN shop_listings sl ON sl.id = sm.shop_listing_id
                JOIN product_variants pv ON pv.id = sl.variant_id
                JOIN master_products mp ON mp.id = pv.master_product_id
                WHERE sm.shop_id = %s
                ORDER BY sm.created_at DESC
                LIMIT %s OFFSET %s
                """,
                (shop["id"], page_size, (page - 1) * page_size),
            )
            return {"movements": cur.fetchall(), "total": total, "page": page, "page_size": page_size}


@router.get("/orders")
def shop_orders(
    status: Optional[str] = None,
    q: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: dict = Depends(require_role("shop_owner", "admin")),
):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)

            cur.execute(
                "SELECT status, COUNT(*) AS cnt FROM orders WHERE shop_id = %s GROUP BY status",
                (shop["id"],),
            )
            counts = {r["status"]: r["cnt"] for r in cur.fetchall()}

            where = ["o.shop_id = %s"]
            params: list = [shop["id"]]
            if status and status != "all":
                where.append("o.status = %s")
                params.append(status)
            if q:
                where.append(
                    "(o.order_number ILIKE %s OR u.full_name ILIKE %s OR o.customer_phone ILIKE %s OR o.delivery_locality ILIKE %s)"
                )
                like = f"%{q}%"
                params.extend([like, like, like, like])
            where_sql = " AND ".join(where)

            cur.execute(
                f"""
                SELECT COUNT(*) AS cnt
                FROM orders o JOIN users u ON u.id = o.customer_id
                WHERE {where_sql}
                """,
                params,
            )
            total = cur.fetchone()["cnt"]

            cur.execute(
                f"""
                SELECT o.*, u.full_name AS customer_name, u.email AS customer_email, order_lines.items
                FROM orders o
                JOIN users u ON u.id = o.customer_id
                {ORDER_ITEMS_JOIN}
                WHERE {where_sql}
                ORDER BY o.created_at DESC
                LIMIT %s OFFSET %s
                """,
                [*params, page_size, (page - 1) * page_size],
            )
            orders = cur.fetchall()
            return {"orders": orders, "total": total, "counts": counts, "page": page, "page_size": page_size}


PRE_DISPATCH_ORDER_STATUSES = ("placed", "confirmed", "packed")
ORDER_STATUS_TRANSITIONS = {
    "placed": ("confirmed", "cancelled"),
    "confirmed": ("packed", "cancelled"),
    "packed": ("out_for_delivery", "cancelled"),
    "out_for_delivery": ("delivered", "cancelled"),
    "delivered": (),
    "cancelled": (),
}

# Customer-facing push copy per order status (sent after the update commits).
ORDER_STATUS_PUSH = {
    "confirmed": ("Order confirmed", "The shop accepted your order and is preparing it."),
    "packed": ("Order packed", "Your order is packed and waiting for pickup."),
    "out_for_delivery": ("Out for delivery", "Your order is on the way — arriving soon."),
    "delivered": ("Order delivered", "Your order was delivered. Enjoy!"),
    "cancelled": ("Order cancelled", "The shop cancelled your order. Any charge will be refunded."),
}


def _lock_shop_order(cur, shop_id: int, order_id: int) -> dict:
    cur.execute("SELECT * FROM orders WHERE id = %s AND shop_id = %s FOR UPDATE", (order_id, shop_id))
    order = cur.fetchone()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


def _check_order_version(order: dict, expected_version: int) -> None:
    if order["item_cancellation_version"] != expected_version:
        raise HTTPException(status_code=409, detail="This order has changed. Review the latest quantities and COD amount.")


class OrderStatusUpdate(BaseModel):
    status: str
    expected_item_cancellation_version: Optional[int] = Field(default=None, ge=0, strict=True)


@router.patch("/orders/{order_id}/status")
def update_order_status(order_id: int, body: OrderStatusUpdate, user: dict = Depends(require_role("shop_owner", "admin"))):
    if body.status not in ORDER_STATUS_TRANSITIONS:
        raise HTTPException(status_code=400, detail="Invalid order status")
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            order = _lock_shop_order(cur, shop["id"], order_id)
            if body.expected_item_cancellation_version is not None:
                _check_order_version(order, body.expected_item_cancellation_version)
            if body.status == order["status"]:
                return {"order": order}
            if body.status not in ORDER_STATUS_TRANSITIONS[order["status"]]:
                raise HTTPException(status_code=409, detail="Order cannot move to that status")
            cur.execute(
                "UPDATE orders SET status = %s, updated_at = NOW() WHERE id = %s RETURNING *",
                (body.status, order_id),
            )
            order = cur.fetchone()
            events.notify(cur, events.shop_topic(shop["id"]))
            events.notify(cur, events.user_topic(order["customer_id"]))
            conn.commit()
            title, msg = ORDER_STATUS_PUSH.get(body.status, ("Order update", "Your order status changed."))
            fcm.notify_user(
                order["customer_id"],
                f"{title} · {order['order_number']}",
                msg,
                {"deep_link": "/m/orders", "order_id": str(order_id)},
            )
            return {"order": order}


class OrderItemCancellation(BaseModel):
    quantity: int = Field(gt=0, strict=True)
    expected_item_cancellation_version: int = Field(ge=0, strict=True)


@router.post("/orders/{order_id}/items/{item_id}/cancel-unavailable")
def cancel_unavailable_order_item(
    order_id: int, item_id: int, body: OrderItemCancellation,
    user: dict = Depends(require_role("shop_owner", "admin")),
):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            order = _lock_shop_order(cur, shop["id"], order_id)
            if order["status"] not in PRE_DISPATCH_ORDER_STATUSES or order["payment_method"] != "COD":
                raise HTTPException(status_code=409, detail="Unavailable items can only be cancelled on COD orders before dispatch")
            _check_order_version(order, body.expected_item_cancellation_version)

            cur.execute(
                """
                SELECT oi.id, oi.shop_listing_id, oi.unit_price_inr,
                       oi.quantity - COALESCE(SUM(c.quantity), 0) AS remaining_quantity
                FROM order_items oi
                LEFT JOIN order_item_cancellations c ON c.order_item_id = oi.id
                WHERE oi.order_id = %s
                GROUP BY oi.id
                """,
                (order_id,),
            )
            items = cur.fetchall()
            item = next((row for row in items if row["id"] == item_id), None)
            if not item:
                raise HTTPException(status_code=404, detail="Order item not found")
            if body.quantity > item["remaining_quantity"]:
                raise HTTPException(status_code=409, detail="Cancellation exceeds the remaining quantity")

            all_cancelled = sum(row["remaining_quantity"] for row in items) == body.quantity
            waived_delivery = order["delivery_charge_inr"] if all_cancelled else 0
            cur.execute(
                """
                INSERT INTO order_item_cancellations
                    (order_item_id, quantity, reason, delivery_charge_waived_inr, created_by)
                VALUES (%s, %s, 'unavailable_stock', %s, %s)
                """,
                (item_id, body.quantity, waived_delivery, user["id"]),
            )

            cur.execute(
                "SELECT stock_qty FROM shop_listings WHERE id = %s AND shop_id = %s FOR UPDATE",
                (item["shop_listing_id"], shop["id"]),
            )
            listing = cur.fetchone()
            if listing:
                cur.execute(
                    "UPDATE shop_listings SET stock_qty = 0, updated_at = NOW() WHERE id = %s",
                    (item["shop_listing_id"],),
                )
                cur.execute(
                    """
                    INSERT INTO stock_movements
                        (shop_listing_id, shop_id, change_qty, previous_qty, new_qty, reason, note, created_by)
                    VALUES (%s, %s, %s, %s, 0, 'order_item_unavailable', %s, %s)
                    """,
                    (
                        item["shop_listing_id"], shop["id"], -listing["stock_qty"], listing["stock_qty"],
                        f"Order {order['order_number']}: {body.quantity} unavailable reserved unit(s) not returned to stock",
                        user["id"],
                    ),
                )

            subtotal = 0 if all_cancelled else order["subtotal_inr"] - item["unit_price_inr"] * body.quantity
            delivery_charge = order["delivery_charge_inr"] - waived_delivery
            cur.execute(
                """
                UPDATE orders SET subtotal_inr = %s, delivery_charge_inr = %s, total_inr = %s, status = %s,
                                  item_cancellation_version = item_cancellation_version + 1, updated_at = NOW()
                WHERE id = %s RETURNING *
                """,
                (subtotal, delivery_charge, subtotal + delivery_charge, "cancelled" if all_cancelled else order["status"], order_id),
            )
            updated_order = cur.fetchone()
            events.notify(cur, events.shop_topic(shop["id"]))
            events.notify(cur, events.user_topic(order["customer_id"]))
            conn.commit()
            fcm.notify_user(
                order["customer_id"],
                f"Item unavailable · {order['order_number']}",
                (
                    f"{body.quantity} item(s) were unavailable and removed from your order."
                    + (" The order was cancelled." if all_cancelled else " Your total was updated.")
                ),
                {"deep_link": "/m/orders", "order_id": str(order_id)},
            )
    if listing:
        for prefix in ("storefront:product:", "storefront:products:", "storefront:home:"):
            cache.invalidate_prefix(prefix)
    return {"order": updated_order}


@router.get("/custom-requests")
def list_shop_custom_requests(user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute(
                """
                SELECT cpr.*, pt.name AS pet_type_name, c.name AS category_name
                FROM custom_product_requests cpr
                LEFT JOIN pet_types pt ON pt.id = cpr.pet_type_id
                LEFT JOIN categories c ON c.id = cpr.category_id
                WHERE cpr.shop_id = %s
                ORDER BY cpr.created_at DESC
                """,
                (shop["id"],),
            )
            requests_list = cur.fetchall()
            focused = focus_pet_types(cur)
            ids = [t["id"] for t in focused]
            cur.execute(
                f"SELECT * FROM pet_types {'WHERE id = ANY(%s)' if focused else ''} ORDER BY display_order",
                [ids] if focused else [],
            )
            pet_types = cur.fetchall()
            cur.execute(
                f"SELECT * FROM categories {'WHERE pet_type_id = ANY(%s) OR pet_type_id IS NULL' if focused else ''} ORDER BY display_order",
                [ids] if focused else [],
            )
            categories = cur.fetchall()
            return {"requests": requests_list, "pet_types": pet_types, "categories": categories}


class CustomProductSubmit(BaseModel):
    product_name: str
    brand_name: str
    pet_type_id: int
    category_id: int
    variant_label: str
    proposed_price_inr: float
    mrp_inr: float
    initial_stock: int = 10
    description: str = ""
    image_url: str = "/images/prod-dog-dry-food.jpg"


@router.post("/custom-requests")
def submit_custom_product(body: CustomProductSubmit, user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            if PET_TYPE_FOCUS:
                allowed = focus_pet_types(cur)
                if allowed and body.pet_type_id not in {t["id"] for t in allowed}:
                    names = " or ".join(t["name"] for t in allowed)
                    raise HTTPException(status_code=422, detail={"code": "pet_type_not_allowed", "message": f"Only {names} products are supported right now"})
            cur.execute(
                """
                INSERT INTO custom_product_requests
                    (shop_id, submitted_by, product_name, brand_name, pet_type_id, category_id, variant_label,
                     proposed_price_inr, mrp_inr, initial_stock, description, image_url, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')
                RETURNING *
                """,
                (
                    shop["id"], user["id"], body.product_name, body.brand_name, body.pet_type_id,
                    body.category_id, body.variant_label, body.proposed_price_inr, body.mrp_inr,
                    body.initial_stock, body.description, body.image_url,
                ),
            )
            req = cur.fetchone()
            if AUTO_APPROVE_SHOP_REQUESTS:
                req = create_master_product_for_request(
                    cur, req,
                    admin_notes="Auto-approved (pilot mode)",
                    actor_user_id=user["id"], actor_role="shop_owner",
                )["request"]
                events.notify(cur, events.shop_topic(shop["id"]))
                events.notify(cur, events.ADMIN_TOPIC)
                conn.commit()
                cache.invalidate_prefix("storefront:")
                return {"request": req, "message": "Approved and published to your inventory"}
            events.notify(cur, events.shop_topic(shop["id"]))
            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
            return {"request": req, "message": "Submitted for Platform Admin approval"}


class DeliverySlabIn(BaseModel):
    min_km: float
    max_km: float
    charge_inr: float
    estimated_time_label: str


class DeliverySettingsUpdate(BaseModel):
    max_delivery_km: float
    free_delivery_above_inr: float
    slabs: list[DeliverySlabIn]


@router.put("/delivery-slabs")
def update_delivery_slabs(body: DeliverySettingsUpdate, user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute(
                "UPDATE shops SET max_delivery_km = %s, free_delivery_above_inr = %s WHERE id = %s",
                (body.max_delivery_km, body.free_delivery_above_inr, shop["id"]),
            )
            cur.execute("DELETE FROM shop_delivery_slabs WHERE shop_id = %s", (shop["id"],))
            for s in body.slabs:
                cur.execute(
                    "INSERT INTO shop_delivery_slabs (shop_id, min_km, max_km, charge_inr, estimated_time_label) VALUES (%s, %s, %s, %s, %s)",
                    (shop["id"], s.min_km, s.max_km, s.charge_inr, s.estimated_time_label),
                )
            conn.commit()
            return {"message": "Distance-based delivery charges updated"}


# ---------------------------------------------------------------------------
# Delivery coverage configuration (enable/disable, mode, pincodes, min order)
# ---------------------------------------------------------------------------
class DeliveryConfigUpdate(BaseModel):
    delivery_enabled: Optional[bool] = None
    delivery_mode: Optional[str] = None  # radius | pincode | both
    min_order_inr: Optional[float] = None
    default_eta_label: Optional[str] = None
    serviceable_pincodes: Optional[list[str]] = None
    excluded_pincodes: Optional[list[str]] = None


@router.get("/delivery-config")
def get_delivery_config(user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            return dc.get_delivery_config(cur, shop["id"])


@router.put("/delivery-config")
def put_delivery_config(body: DeliveryConfigUpdate, user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            try:
                dc.update_delivery_config(
                    cur, shop["id"],
                    delivery_enabled=body.delivery_enabled,
                    delivery_mode=body.delivery_mode,
                    min_order_inr=body.min_order_inr,
                    default_eta_label=body.default_eta_label,
                    updated_by_user_id=user["id"],
                )
                if body.serviceable_pincodes is not None or body.excluded_pincodes is not None:
                    cfg = dc.get_delivery_config(cur, shop["id"])
                    dc.set_pincodes(
                        cur, shop["id"],
                        body.serviceable_pincodes if body.serviceable_pincodes is not None else cfg["serviceable_pincodes"],
                        body.excluded_pincodes if body.excluded_pincodes is not None else cfg["excluded_pincodes"],
                    )
            except ValueError as e:
                raise HTTPException(status_code=400, detail=str(e))
            conn.commit()
            cache.invalidate_prefix("discover:")
            cache.invalidate_prefix("storefront:")
            return dc.get_delivery_config(cur, shop["id"])


# =============================================================================
# SHOP ONBOARDING & REGISTERED SERVICE CAPABILITIES / VARIANTS / PICKUP-DROP
# =============================================================================
SERVICE_TYPES = ("grooming", "hostel", "vet", "training", "mating")


class ServicePackageIn(BaseModel):
    service_type: str  # grooming | hostel | vet | training | mating
    variant_name: str
    pet_types: list[str] = ["Dogs", "Cats"]
    description: str = ""
    price_inr: float = 0
    price_on_request: bool = False
    pricing_mode: str = "flat"  # flat | weight_band | hourly
    price_bands: list[dict] = []
    duration_label: str = ""
    is_active: bool = True


class ServicePackageUpdate(BaseModel):
    service_type: Optional[str] = None
    variant_name: Optional[str] = None
    pet_types: Optional[list[str]] = None
    description: Optional[str] = None
    price_inr: Optional[float] = None
    price_on_request: Optional[bool] = None
    pricing_mode: Optional[str] = None
    price_bands: Optional[list[dict]] = None
    duration_label: Optional[str] = None
    is_active: Optional[bool] = None


def normalize_bands_or_400(raw) -> list[dict]:
    try:
        return normalize_price_bands(raw)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


def package_insert_values(body: ServicePackageIn) -> tuple[str, list[dict], float]:
    """Effective (pricing_mode, bands, stored price_inr) for a create payload.

    price_inr always stores the "from" display price: for weight_band packages
    it is the cheapest band, so storefront sorting/display works unchanged.
    """
    if body.pricing_mode not in PRICING_MODES:
        raise HTTPException(status_code=400, detail="Invalid pricing_mode")
    if body.price_inr < 0:
        raise HTTPException(status_code=400, detail="Price cannot be negative")
    if body.pricing_mode == "weight_band":
        bands = normalize_bands_or_400(body.price_bands)
        if not bands:
            raise HTTPException(status_code=400, detail="Add at least one weight band with a price")
        return "weight_band", bands, effective_from_price("weight_band", 0, bands) or 0
    return body.pricing_mode, normalize_bands_or_400(body.price_bands), max(0, body.price_inr)


def validate_service_package_update(body: ServicePackageUpdate, existing: dict) -> None:
    """Field-level + effective-state validation for PATCH /service-packages/{id}.

    Pure function (raises HTTPException) so it can be unit-tested without a DB.
    """
    if body.service_type is not None and body.service_type not in SERVICE_TYPES:
        raise HTTPException(status_code=400, detail="Invalid service_type")
    if body.pricing_mode is not None and body.pricing_mode not in PRICING_MODES:
        raise HTTPException(status_code=400, detail="Invalid pricing_mode")
    if body.price_inr is not None and body.price_inr < 0:
        raise HTTPException(status_code=400, detail="Price cannot be negative")
    if body.variant_name is not None and not body.variant_name.strip():
        raise HTTPException(status_code=400, detail="Variant name cannot be empty")
    if body.pet_types is not None and not body.pet_types:
        raise HTTPException(status_code=400, detail="Select at least one pet type")
    effective_mode = body.pricing_mode if body.pricing_mode is not None else existing.get("pricing_mode", "flat")
    effective_bands = normalize_bands_or_400(body.price_bands) if body.price_bands is not None else normalize_bands_or_400(existing.get("price_bands") or [])
    if effective_mode == "weight_band" and not effective_bands:
        raise HTTPException(status_code=400, detail="Add at least one weight band with a price")
    effective_on_request = body.price_on_request if body.price_on_request is not None else bool(existing["price_on_request"])
    if effective_mode == "weight_band":
        return  # price validity comes from the bands
    effective_price = float(body.price_inr) if body.price_inr is not None else float(existing["price_inr"])
    if not effective_on_request and effective_price <= 0:
        raise HTTPException(status_code=400, detail="Set a price or enable Price on request")


class ShopServiceSettingsUpdate(BaseModel):
    offers_products: bool = True
    offers_grooming: bool = False
    offers_hostel: bool = False
    offers_vet: bool = False
    offers_training: bool = False
    offers_mating: bool = False
    vet_specialization: str = ""
    grooming_pickup_drop: bool = False
    hostel_pickup_drop: bool = False
    pickup_drop_per_km_inr: float = 0


class ShopOnboardRequest(BaseModel):
    full_name: str
    shop_name: str
    locality: str
    address: str
    pincode: str = "625020"
    latitude: float = 9.9252
    longitude: float = 78.1490
    offers_products: bool = True
    offers_grooming: bool = False
    offers_hostel: bool = False
    offers_vet: bool = False
    offers_training: bool = False
    offers_mating: bool = False
    vet_specialization: str = ""
    grooming_pickup_drop: bool = False
    hostel_pickup_drop: bool = False
    pickup_drop_per_km_inr: float = 0
    initial_packages: list[ServicePackageIn] = []


@router.post("/onboard")
def onboard_shop(body: ShopOnboardRequest, user: dict = Depends(require_role("shop_owner"))):
    """Self-service Shop Owner registration capturing Products, Grooming, Hostel, Vet Specialist, and Pickup/Drop pricing."""
    if not any([body.offers_products, body.offers_grooming, body.offers_hostel, body.offers_vet, body.offers_training, body.offers_mating]):
        raise HTTPException(status_code=400, detail="Select at least one business capability (Products, Grooming, Hostel, Vet, Training, or Mating)")
    if body.pickup_drop_per_km_inr < 0:
        raise HTTPException(status_code=400, detail="Pickup & drop per-km rate cannot be negative")

    base_slug = re.sub(r"[^a-z0-9]+", "-", body.shop_name.lower()).strip("-") or "madurai-pet-shop"

    with get_db() as conn:
        ensure_service_pricing_schema(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE id = %s FOR UPDATE", (user["id"],))
            cur.execute("SELECT id FROM shops WHERE owner_user_id = %s", (user["id"],))
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="This account already has a shop")
            cur.execute(
                "UPDATE users SET full_name = %s, default_locality = %s, default_pincode = %s, default_lat = %s, default_lng = %s WHERE id = %s RETURNING id, email, full_name, phone, role",
                (body.full_name.strip(), body.locality.strip(), body.pincode.strip(), body.latitude, body.longitude, user["id"]),
            )
            user_row = cur.fetchone()

            slug = base_slug
            cur.execute("SELECT id FROM shops WHERE slug = %s", (slug,))
            if cur.fetchone():
                slug = f"{base_slug}-{user_row['id']}"

            cur.execute(
                """
                INSERT INTO shops (
                    owner_user_id, name, slug, locality, address, pincode, phone,
                    latitude, longitude, max_delivery_km, free_delivery_above_inr,
                    status,
                    offers_products, offers_grooming, offers_hostel, offers_vet, offers_training, offers_mating,
                    vet_specialization, grooming_pickup_drop, hostel_pickup_drop, pickup_drop_per_km_inr
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 10, 999, 'approved', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    user_row["id"], body.shop_name.strip(), slug, body.locality.strip(),
                    body.address.strip(), body.pincode.strip(), user_row["phone"],
                    body.latitude, body.longitude,
                    body.offers_products, body.offers_grooming, body.offers_hostel, body.offers_vet, body.offers_training, body.offers_mating,
                    body.vet_specialization.strip(),
                    body.grooming_pickup_drop if body.offers_grooming else False,
                    body.hostel_pickup_drop if body.offers_hostel else False,
                    body.pickup_drop_per_km_inr,
                ),
            )
            shop_row = cur.fetchone()

            # Default Madurai distance slabs for products
            cur.executemany(
                "INSERT INTO shop_delivery_slabs (shop_id, min_km, max_km, charge_inr, estimated_time_label) VALUES (%s, %s, %s, %s, %s)",
                [
                    (shop_row["id"], 0, 3, 25, "1–2 hrs"),
                    (shop_row["id"], 3, 6, 45, "2–4 hrs"),
                    (shop_row["id"], 6, 10, 75, "Same Day"),
                ],
            )

            for pkg in body.initial_packages:
                if pkg.service_type in SERVICE_TYPES and pkg.variant_name.strip():
                    pricing_mode, bands, stored_price = package_insert_values(pkg)
                    cur.execute(
                        """
                        INSERT INTO shop_service_packages (shop_id, service_type, variant_name, pet_types, description, price_inr, price_on_request, pricing_mode, price_bands, duration_label, is_active)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                        """,
                        (
                            shop_row["id"], pkg.service_type, pkg.variant_name.strip(),
                            pkg.pet_types or ["Dogs", "Cats"], pkg.description.strip(),
                            stored_price, pkg.price_on_request, pricing_mode, as_jsonb(bands),
                            pkg.duration_label.strip(),
                        ),
                    )

            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
            cache.invalidate_prefix("storefront:")
            token = create_access_token(user_row)
            return {"access_token": token, "user": user_row, "shop": shop_row, "message": "Shop onboarded successfully"}


@router.get("/service-settings")
def get_service_settings(user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute(
                "SELECT * FROM shop_service_packages WHERE shop_id = %s ORDER BY service_type, price_inr ASC, id ASC",
                (shop["id"],),
            )
            packages = cur.fetchall()
            return {
                "settings": {
                    "offers_products": bool(shop.get("offers_products", True)),
                    "offers_grooming": bool(shop.get("offers_grooming", False)),
                    "offers_hostel": bool(shop.get("offers_hostel", False)),
                    "offers_vet": bool(shop.get("offers_vet", False)),
                    "offers_training": bool(shop.get("offers_training", False)),
                    "offers_mating": bool(shop.get("offers_mating", False)),
                    "vet_specialization": shop.get("vet_specialization") or "",
                    "grooming_pickup_drop": bool(shop.get("grooming_pickup_drop", False)),
                    "hostel_pickup_drop": bool(shop.get("hostel_pickup_drop", False)),
                    "pickup_drop_per_km_inr": float(shop.get("pickup_drop_per_km_inr") or 0),
                },
                "packages": packages,
            }


@router.patch("/service-settings")
def update_service_settings(body: ShopServiceSettingsUpdate, user: dict = Depends(require_role("shop_owner", "admin"))):
    if body.pickup_drop_per_km_inr < 0:
        raise HTTPException(status_code=400, detail="Pickup & drop per-km price cannot be negative")
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute(
                """
                UPDATE shops
                SET offers_products = %s,
                    offers_grooming = %s,
                    offers_hostel = %s,
                    offers_vet = %s,
                    offers_training = %s,
                    offers_mating = %s,
                    vet_specialization = %s,
                    grooming_pickup_drop = %s,
                    hostel_pickup_drop = %s,
                    pickup_drop_per_km_inr = %s
                WHERE id = %s
                RETURNING *
                """,
                (
                    body.offers_products,
                    body.offers_grooming,
                    body.offers_hostel,
                    body.offers_vet,
                    body.offers_training,
                    body.offers_mating,
                    body.vet_specialization.strip(),
                    body.grooming_pickup_drop if body.offers_grooming else False,
                    body.hostel_pickup_drop if body.offers_hostel else False,
                    body.pickup_drop_per_km_inr,
                    shop["id"],
                ),
            )
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"message": "Shop service capabilities & pickup/drop settings saved"}


@router.post("/service-packages")
def create_service_package(body: ServicePackageIn, user: dict = Depends(require_role("shop_owner", "admin"))):
    if body.service_type not in SERVICE_TYPES:
        raise HTTPException(status_code=400, detail="Invalid service_type")
    if body.price_inr < 0:
        raise HTTPException(status_code=400, detail="Price cannot be negative")
    pricing_mode, bands, stored_price = package_insert_values(body)
    with get_db() as conn:
        ensure_service_pricing_schema(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            pkg_pet_types = body.pet_types or ["Dogs", "Cats"]
            if PET_TYPE_FOCUS:
                allowed = service_pet_types(cur) or []
                if allowed:
                    labels = {t["name"] for t in allowed}
                    pkg_pet_types = [p for p in pkg_pet_types if p in labels] or [allowed[0]["name"]]
            cur.execute(
                """
                INSERT INTO shop_service_packages (shop_id, service_type, variant_name, pet_types, description, price_inr, price_on_request, pricing_mode, price_bands, duration_label, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    shop["id"], body.service_type, body.variant_name.strip(),
                    pkg_pet_types, body.description.strip(),
                    stored_price, body.price_on_request, pricing_mode, as_jsonb(bands),
                    body.duration_label.strip(), body.is_active,
                ),
            )
            pkg = cur.fetchone()
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"package": pkg, "message": "Service variant added"}


@router.patch("/service-packages/{pkg_id}")
def update_service_package(pkg_id: int, body: ServicePackageUpdate, user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        ensure_service_pricing_schema(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute("SELECT * FROM shop_service_packages WHERE id = %s AND shop_id = %s", (pkg_id, shop["id"]))
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Service variant not found")
            validate_service_package_update(body, existing)

            pkg_pet_types = body.pet_types if body.pet_types is not None else existing["pet_types"]
            if PET_TYPE_FOCUS:
                allowed = service_pet_types(cur) or []
                if allowed:
                    labels = {t["name"] for t in allowed}
                    pkg_pet_types = [p for p in pkg_pet_types if p in labels] or [allowed[0]["name"]]

            new_mode = body.pricing_mode if body.pricing_mode is not None else existing.get("pricing_mode", "flat")
            new_bands = normalize_bands_or_400(body.price_bands) if body.price_bands is not None else normalize_bands_or_400(existing.get("price_bands") or [])
            if new_mode == "weight_band":
                new_price = effective_from_price("weight_band", 0, new_bands) or 0
            else:
                new_price = body.price_inr if body.price_inr is not None else existing["price_inr"]

            cur.execute(
                """
                UPDATE shop_service_packages
                SET service_type = %s,
                    variant_name = %s,
                    pet_types = %s,
                    description = %s,
                    price_inr = %s,
                    price_on_request = %s,
                    pricing_mode = %s,
                    price_bands = %s,
                    duration_label = %s,
                    is_active = %s,
                    updated_at = NOW()
                WHERE id = %s
                RETURNING *
                """,
                (
                    body.service_type if body.service_type is not None else existing["service_type"],
                    body.variant_name.strip() if body.variant_name is not None else existing["variant_name"],
                    pkg_pet_types,
                    body.description.strip() if body.description is not None else existing["description"],
                    new_price,
                    body.price_on_request if body.price_on_request is not None else existing["price_on_request"],
                    new_mode,
                    as_jsonb(new_bands),
                    body.duration_label.strip() if body.duration_label is not None else existing["duration_label"],
                    body.is_active if body.is_active is not None else existing["is_active"],
                    pkg_id,
                ),
            )
            updated = cur.fetchone()
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"package": updated, "message": "Service variant updated"}


@router.delete("/service-packages/{pkg_id}")
def delete_service_package(pkg_id: int, user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        ensure_service_pricing_schema(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute("SELECT id FROM shop_service_packages WHERE id = %s AND shop_id = %s", (pkg_id, shop["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Service variant not found")
            cur.execute(
                """
                SELECT (SELECT COUNT(*) FROM service_bookings WHERE package_id = %s)
                     + (SELECT COUNT(*) FROM service_booking_items WHERE package_id = %s) AS n
                """,
                (pkg_id, pkg_id),
            )
            bookings = int(cur.fetchone()["n"])
            if bookings:
                raise HTTPException(
                    status_code=409,
                    detail=f"This variant has {bookings} booking(s). Pause it instead to preserve booking history.",
                )
            cur.execute("DELETE FROM shop_service_packages WHERE id = %s", (pkg_id,))
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"message": "Service variant removed"}


# ---------------------------------------------------------------------------
# Shop branding storefront — <subdomain>.<STOREFRONT_BASE_DOMAIN> shop sites.
# Shops pick an address + branding; admins approve; the customer frontend
# resolves hosts via GET /api/storefront/resolve-site.
# ---------------------------------------------------------------------------

def _require_storefront_shop(cur, user: dict) -> dict:
    shop = _get_owner_shop(cur, user)
    if shop.get("status") != "approved":
        raise HTTPException(status_code=403, detail="Only approved shops can have a shop site")
    return shop


def _subdomain_taken(cur, name: str, exclude_shop_id: Optional[int] = None) -> bool:
    cur.execute(
        "SELECT 1 FROM shops WHERE subdomain = %s AND subdomain_status IN ('pending','approved')"
        + (" AND id <> %s" if exclude_shop_id else ""),
        (name, exclude_shop_id) if exclude_shop_id else (name,),
    )
    return cur.fetchone() is not None


@router.get("/storefront")
def get_my_storefront(user: dict = Depends(require_role("shop_owner", "admin"))):
    ensure_shop_storefront_schema()
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            return {
                "shop_name": shop["name"],
                "shop_status": shop.get("status"),
                "storefront": storefront_payload(shop),
                "brand_colors": BRAND_COLORS,
            }


@router.get("/storefront/availability")
def storefront_availability(
    name: str = Query("", min_length=0, max_length=40),
    user: dict = Depends(require_role("shop_owner", "admin")),
):
    ensure_shop_storefront_schema()
    sub = normalize_subdomain(name)
    err = validate_subdomain(sub)
    if err:
        return {"name": sub, "available": False, "reason": err}
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            taken = _subdomain_taken(cur, sub, exclude_shop_id=shop["id"])
    return {
        "name": sub,
        "available": not taken,
        "reason": "This name is already taken — try another" if taken else None,
    }


class StorefrontUpdate(BaseModel):
    subdomain: Optional[str] = None
    brand_color: Optional[str] = None
    brand_primary: Optional[str] = None
    brand_secondary: Optional[str] = None
    brand_tagline: Optional[str] = None
    brand_hero_headline: Optional[str] = None
    brand_hero_text: Optional[str] = None
    brand_hero_cta: Optional[str] = None
    action: Optional[str] = None  # "cancel" withdraws a pending request


@router.patch("/storefront")
def update_my_storefront(body: StorefrontUpdate, user: dict = Depends(require_role("shop_owner", "admin"))):
    ensure_shop_storefront_schema()
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _require_storefront_shop(cur, user)

            if body.action == "cancel":
                if shop.get("subdomain_status") != "pending":
                    raise HTTPException(status_code=409, detail="Nothing pending to cancel")
                cur.execute(
                    "UPDATE shops SET subdomain = NULL, subdomain_status = NULL, "
                    "subdomain_requested_at = NULL, subdomain_admin_notes = NULL WHERE id = %s",
                    (shop["id"],),
                )
                conn.commit()
                return {"message": "Shop site request cancelled"}

            # Branding fields apply immediately — no re-review needed.
            if body.brand_color is not None and body.brand_color not in BRAND_COLORS:
                raise HTTPException(status_code=400, detail="Unknown brand color")
            if body.brand_color is not None:
                cur.execute("UPDATE shops SET brand_color = %s WHERE id = %s", (body.brand_color, shop["id"]))
            for field in ("brand_primary", "brand_secondary"):
                raw = getattr(body, field)
                if raw is None:
                    continue
                try:
                    hex_color = normalize_hex_color(raw)
                except ValueError as e:
                    raise HTTPException(status_code=400, detail=str(e))
                cur.execute(f"UPDATE shops SET {field} = %s WHERE id = %s", (hex_color, shop["id"]))
            if body.brand_tagline is not None:
                cur.execute(
                    "UPDATE shops SET brand_tagline = %s WHERE id = %s",
                    (body.brand_tagline.strip()[:120], shop["id"]),
                )
            # Home hero card overrides — blank clears back to the defaults.
            for field, limit in (("brand_hero_headline", 140), ("brand_hero_text", 240), ("brand_hero_cta", 40)):
                raw = getattr(body, field)
                if raw is None:
                    continue
                cur.execute(
                    f"UPDATE shops SET {field} = %s WHERE id = %s",
                    (raw.strip()[:limit] or None, shop["id"]),
                )

            # Subdomain claims route through the admin queue.
            if body.subdomain is not None:
                sub = normalize_subdomain(body.subdomain)
                err = validate_subdomain(sub)
                if err:
                    raise HTTPException(status_code=400, detail=err)
                if sub != (shop.get("subdomain") or ""):
                    if _subdomain_taken(cur, sub, exclude_shop_id=shop["id"]):
                        raise HTTPException(status_code=409, detail="This name is already taken — try another")
                    cur.execute(
                        """
                        UPDATE shops
                        SET subdomain = %s, subdomain_status = 'pending',
                            subdomain_requested_at = NOW(), subdomain_reviewed_at = NULL,
                            subdomain_admin_notes = NULL
                        WHERE id = %s
                        """,
                        (sub, shop["id"]),
                    )
                    events.notify(cur, events.ADMIN_TOPIC)

            conn.commit()
            cur.execute("SELECT * FROM shops WHERE id = %s", (shop["id"],))
            updated = cur.fetchone()
    cache.invalidate_prefix("storefront:")
    # An approved shop changing address releases its old Vercel domain —
    # the new one is registered when the pending request is approved.
    if (
        shop.get("subdomain_status") == "approved"
        and shop.get("subdomain")
        and updated.get("subdomain") != shop.get("subdomain")
    ):
        from app.services.shop_storefront import STOREFRONT_BASE_DOMAIN
        from app.services import vercel_domains
        vercel_domains.remove_project_domain(f"{shop['subdomain']}.{STOREFRONT_BASE_DOMAIN}")
    return {"storefront": storefront_payload(updated), "message": "Shop site saved"}


@router.post("/storefront/logo")
async def upload_storefront_logo(
    file: UploadFile = File(...),
    kind: str = Query("logo", pattern="^(logo|hero)$"),
    user: dict = Depends(require_role("shop_owner", "admin")),
):
    ensure_shop_storefront_schema()
    ct = file.content_type or ""
    if not ct.startswith("image/"):
        raise HTTPException(status_code=400, detail="Image must be an image file")
    file_bytes = await file.read()
    if not file_bytes or len(file_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image must be under 5 MB")
    column = "brand_logo_url" if kind == "logo" else "brand_hero_image_url"

    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _require_storefront_shop(cur, user)
            uploaded = upload_to_supabase_storage(
                file_bytes=file_bytes,
                filename=file.filename or f"{kind}-{shop['id']}",
                content_type=ct,
                folder=f"branding/shop-{shop['id']}",
                bucket=SHOPS_BUCKET,
            )
            cur.execute(f"UPDATE shops SET {column} = %s WHERE id = %s", (uploaded["url"], shop["id"]))
            conn.commit()
    cache.invalidate_prefix("storefront:")
    return {column: uploaded["url"], "message": f"{'Logo' if kind == 'logo' else 'Banner'} uploaded"}


# =============================================================================
# SHOP COUPONS (P5) — promotion codes applied to this shop's checkout group
# =============================================================================
from datetime import datetime as _dt
from app.services.coupons import ensure_coupon_schema, normalize_code


class CouponIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    kind: str = Field(pattern="^(percent|flat)$")
    percent: Optional[float] = Field(default=None, ge=0, le=100)
    value_inr: Optional[float] = Field(default=None, ge=0)
    max_discount_inr: Optional[float] = Field(default=None, ge=0)
    min_order_inr: float = Field(default=0, ge=0)
    valid_from: Optional[_dt] = None
    valid_until: Optional[_dt] = None
    active: bool = True


def _coupon_fields(body: CouponIn) -> dict:
    code = normalize_code(body.code)
    if len(code) < 3:
        raise HTTPException(status_code=400, detail="Coupon code must be at least 3 letters/numbers")
    if body.kind == "percent" and not body.percent:
        raise HTTPException(status_code=400, detail="Percent coupons need a percent value")
    if body.kind == "flat" and not body.value_inr:
        raise HTTPException(status_code=400, detail="Flat coupons need an amount")
    if body.valid_from and body.valid_until and body.valid_until <= body.valid_from:
        raise HTTPException(status_code=400, detail="valid_until must be after valid_from")
    return {
        "code": code,
        "kind": body.kind,
        "percent": body.percent if body.kind == "percent" else None,
        "value_inr": body.value_inr if body.kind == "flat" else None,
        "max_discount_inr": body.max_discount_inr,
        "min_order_inr": body.min_order_inr,
        "valid_from": body.valid_from,
        "valid_until": body.valid_until,
        "active": body.active,
    }


@router.get("/coupons")
def list_coupons(user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        ensure_coupon_schema(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute("SELECT * FROM shop_coupons WHERE shop_id = %s ORDER BY created_at DESC", (shop["id"],))
            return {"coupons": cur.fetchall()}


@router.post("/coupons")
def create_coupon(body: CouponIn, user: dict = Depends(require_role("shop_owner", "admin"))):
    f = _coupon_fields(body)
    with get_db() as conn:
        ensure_coupon_schema(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            try:
                cur.execute(
                    """
                    INSERT INTO shop_coupons
                        (shop_id, code, kind, percent, value_inr, max_discount_inr, min_order_inr,
                         valid_from, valid_until, active)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *
                    """,
                    (shop["id"], f["code"], f["kind"], f["percent"], f["value_inr"],
                     f["max_discount_inr"], f["min_order_inr"], f["valid_from"], f["valid_until"], f["active"]),
                )
                row = cur.fetchone()
            except Exception as e:
                conn.rollback()
                if "unique" in str(e).lower():
                    raise HTTPException(status_code=409, detail="You already have a coupon with this code")
                raise
            conn.commit()
            return {"coupon": row, "message": f"Coupon {f['code']} created"}


@router.patch("/coupons/{coupon_id}")
def update_coupon(coupon_id: int, body: CouponIn, user: dict = Depends(require_role("shop_owner", "admin"))):
    f = _coupon_fields(body)
    with get_db() as conn:
        ensure_coupon_schema(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute(
                """
                UPDATE shop_coupons SET code=%s, kind=%s, percent=%s, value_inr=%s,
                    max_discount_inr=%s, min_order_inr=%s, valid_from=%s, valid_until=%s, active=%s
                WHERE id = %s AND shop_id = %s
                RETURNING *
                """,
                (f["code"], f["kind"], f["percent"], f["value_inr"], f["max_discount_inr"],
                 f["min_order_inr"], f["valid_from"], f["valid_until"], f["active"], coupon_id, shop["id"]),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Coupon not found")
            conn.commit()
            return {"coupon": row, "message": "Coupon updated"}


@router.delete("/coupons/{coupon_id}")
def delete_coupon(coupon_id: int, user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        ensure_coupon_schema(conn)
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user)
            cur.execute("DELETE FROM shop_coupons WHERE id = %s AND shop_id = %s RETURNING id", (coupon_id, shop["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Coupon not found")
            conn.commit()
            return {"message": "Coupon deleted"}
