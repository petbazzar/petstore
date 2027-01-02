import asyncio
import json
import re
from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from app.db import get_db
from app.auth import require_role
from app.cache import cache
from app.config import PET_TYPE_FOCUS
from app.services.pet_focus import focus_slugs
from app.services import delivery_config as dc
from app.services import events
from app.services.custom_requests import create_master_product_for_request
from app.services.product_facets import derive_facets, ensure_product_facet_schema
from app.services.product_search import refresh_product_embedding
from app.services.variant_images import ensure_variant_image_schema
from app.services.variant_names import variant_display_name
from app.storage import PRODUCTS_BUCKET, delete_from_supabase_storage, upload_to_supabase_storage

router = APIRouter(prefix="/api/admin", tags=["admin"])

_AUDIT_SCHEMA_SQL = (
    "ALTER TABLE master_products ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ",
    "ALTER TABLE product_variants ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ",
    "UPDATE master_products SET updated_at = created_at WHERE updated_at IS NULL",
    """UPDATE product_variants pv SET updated_at = mp.created_at
       FROM master_products mp WHERE mp.id = pv.master_product_id AND pv.updated_at IS NULL""",
    "ALTER TABLE master_products ALTER COLUMN updated_at SET DEFAULT NOW()",
    "ALTER TABLE product_variants ALTER COLUMN updated_at SET DEFAULT NOW()",
    """CREATE OR REPLACE FUNCTION touch_updated_at() RETURNS trigger AS $$
       BEGIN NEW.updated_at := NOW(); RETURN NEW; END; $$ LANGUAGE plpgsql""",
    """DROP TRIGGER IF EXISTS trg_master_products_updated_at ON master_products""",
    """CREATE TRIGGER trg_master_products_updated_at BEFORE UPDATE ON master_products
       FOR EACH ROW EXECUTE FUNCTION touch_updated_at()""",
    """DROP TRIGGER IF EXISTS trg_product_variants_updated_at ON product_variants""",
    """CREATE TRIGGER trg_product_variants_updated_at BEFORE UPDATE ON product_variants
       FOR EACH ROW EXECUTE FUNCTION touch_updated_at()""",
)
_audit_schema_ready = False


def ensure_catalog_audit_schema() -> None:
    """Create updated_at columns + triggers lazily (same pattern as
    ensure_product_facet_schema) so recently-updated/sort=recent work even when
    database/migrations/006_product_updated_at.sql was not applied manually."""
    global _audit_schema_ready
    if _audit_schema_ready:
        return
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SET LOCAL lock_timeout = '2500'")
            for stmt in _AUDIT_SCHEMA_SQL:
                cur.execute(stmt)
        conn.commit()
    _audit_schema_ready = True


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _similarity_score(a: str, b: str) -> float:
    ta = set(re.findall(r"[a-z0-9]+", a.lower()))
    tb = set(re.findall(r"[a-z0-9]+", b.lower()))
    if not ta or not tb:
        return 0.0
    return round(len(ta & tb) / len(ta | tb), 2)


def _audit(cur, user: dict, action: str, entity_type: str, entity_id: int, details: dict) -> None:
    cur.execute(
        "INSERT INTO audit_logs (actor_user_id, actor_role, action, entity_type, entity_id, details_json) VALUES (%s, 'admin', %s, %s, %s, %s)",
        (user["id"], action, entity_type, entity_id, json.dumps(details, default=str)),
    )


def _refresh_product_facets(cur, product: dict) -> None:
    """Re-derive this product's facet rows after name/tags/specs/category/active
    changes; mirrors rebuild_product_facets() for a single product."""
    cur.execute("DELETE FROM product_facets WHERE master_product_id = %s", (product["id"],))
    if not product["is_active"]:
        return
    cur.execute("SELECT slug FROM categories WHERE id = %s", (product["category_id"],))
    row = cur.fetchone()
    specs = product["specifications_json"] if isinstance(product["specifications_json"], dict) else {}
    derived = derive_facets(product["name"], product["tags"], specs, row["slug"] if row else "")
    for ftype, values in derived.items():
        for value in sorted(values):
            cur.execute(
                "INSERT INTO product_facets (master_product_id, facet_type, facet_value) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (product["id"], ftype, value),
            )


def _admin_metrics(cur) -> dict:
    cur.execute("SELECT COUNT(*) AS cnt FROM master_products WHERE is_active = TRUE")
    products_cnt = cur.fetchone()["cnt"]
    cur.execute("SELECT COUNT(*) AS cnt FROM product_variants WHERE is_active = TRUE")
    variants_cnt = cur.fetchone()["cnt"]
    cur.execute("SELECT COUNT(*) AS cnt FROM shops WHERE status = 'approved'")
    shops_cnt = cur.fetchone()["cnt"]
    cur.execute("SELECT COUNT(*) AS cnt FROM custom_product_requests WHERE status = 'pending'")
    pending_cpr = cur.fetchone()["cnt"]
    try:
        cur.execute("SELECT COUNT(*) AS cnt FROM shops WHERE subdomain_status = 'pending'")
        pending_storefront = cur.fetchone()["cnt"]
    except Exception:
        pending_storefront = 0  # column may not exist until migration/ensure runs
    cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(total_inr), 0) AS gmv FROM orders WHERE status != 'cancelled'")
    order_stats = cur.fetchone()
    cur.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'customer'")
    customers_cnt = cur.fetchone()["cnt"]
    return {
        "master_products": products_cnt,
        "product_variants": variants_cnt,
        "approved_shops": shops_cnt,
        "pending_approvals": pending_cpr + pending_storefront,
        "pending_storefront_requests": pending_storefront,
        "total_orders": order_stats["cnt"],
        "platform_gmv_inr": float(order_stats["gmv"]),
        "total_customers": customers_cnt,
    }


@router.get("/dashboard")
def admin_dashboard(user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            metrics = _admin_metrics(cur)
            cur.execute(
                """
                SELECT al.*, u.full_name AS actor_name
                FROM audit_logs al
                LEFT JOIN users u ON u.id = al.actor_user_id
                ORDER BY al.created_at DESC
                LIMIT 15
                """
            )
            audit_logs = cur.fetchall()
            return {"metrics": metrics, "audit_logs": audit_logs}


@router.get("/metrics")
def admin_metrics(user: dict = Depends(require_role("admin"))):
    """Lightweight platform metrics — the SSE stream tells clients when to call this."""
    with get_db() as conn:
        with conn.cursor() as cur:
            return _admin_metrics(cur)


@router.get("/events")
async def admin_events_stream(user: dict = Depends(require_role("admin"))):
    """Server-Sent Events stream. Emits `event: metrics` whenever a change
    affects platform metrics/badges; clients should re-fetch
    GET /api/admin/metrics on each event. `: hb` comments keep proxies alive."""

    async def stream():
        q = events.subscribe(events.ADMIN_TOPIC)
        try:
            yield ": connected\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(q.get(), timeout=25)
                    yield f"event: {event}\ndata: {{}}\n\n"
                except asyncio.TimeoutError:
                    yield ": hb\n\n"
        finally:
            events.unsubscribe(events.ADMIN_TOPIC, q)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/taxonomy")
def admin_taxonomy(user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            # Dogs + cats only: same PET_TYPE_FOCUS scoping as the customer and
            # shop surfaces, so non-focus species stay unreachable in admin too.
            slugs = focus_slugs()
            cur.execute(
                f"SELECT * FROM pet_types {'WHERE slug = ANY(%s)' if PET_TYPE_FOCUS else ''} ORDER BY display_order",
                [slugs] if PET_TYPE_FOCUS else [],
            )
            pet_types = cur.fetchall()
            cur.execute(
                f"""
                SELECT c.*, pt.name AS pet_type_name
                FROM categories c
                LEFT JOIN pet_types pt ON pt.id = c.pet_type_id
                {'WHERE pt.slug = ANY(%s) OR c.pet_type_id IS NULL' if PET_TYPE_FOCUS else ''}
                ORDER BY c.display_order
                """,
                [slugs] if PET_TYPE_FOCUS else [],
            )
            categories = cur.fetchall()
            cat_ids = [c["id"] for c in categories] or [-1]
            cur.execute(
                f"SELECT * FROM subcategories {'WHERE category_id = ANY(%s)' if PET_TYPE_FOCUS else ''} ORDER BY name",
                [cat_ids] if PET_TYPE_FOCUS else [],
            )
            subcategories = cur.fetchall()
            cur.execute(
                f"SELECT * FROM category_attributes {'WHERE category_id = ANY(%s)' if PET_TYPE_FOCUS else ''} ORDER BY id",
                [cat_ids] if PET_TYPE_FOCUS else [],
            )
            attributes = cur.fetchall()
            cur.execute("SELECT * FROM brands ORDER BY name")
            brands = cur.fetchall()
            cur.execute(
                """
                SELECT tag_name, COUNT(*) AS product_count
                FROM master_products mp
                CROSS JOIN LATERAL unnest(mp.tags) AS tag(tag_name)
                GROUP BY tag_name
                ORDER BY COUNT(*) DESC, tag_name
                LIMIT 60
                """
            )
            tags = cur.fetchall()
            return {
                "pet_types": pet_types,
                "categories": categories,
                "subcategories": subcategories,
                "attributes": attributes,
                "brands": brands,
                "tags": tags,
            }


class CreateBrandRequest(BaseModel):
    name: str


@router.post("/brands")
def create_brand(body: CreateBrandRequest, user: dict = Depends(require_role("admin"))):
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Brand name cannot be empty")
    base_slug = _slugify(name)
    if not base_slug:
        raise HTTPException(status_code=400, detail="Brand name cannot be empty")
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM brands WHERE LOWER(name) = LOWER(%s)", (name,))
            existing = cur.fetchone()
            if existing:
                return {"brand": existing, "created": False}
            cur.execute(
                "SELECT slug FROM brands WHERE slug = %s OR slug LIKE %s",
                (base_slug, f"{base_slug}-%"),
            )
            taken = {r["slug"] for r in cur.fetchall()}
            slug, n = base_slug, 2
            while slug in taken:
                slug = f"{base_slug}-{n}"
                n += 1
            cur.execute(
                "INSERT INTO brands (name, slug) VALUES (%s, %s) RETURNING *",
                (name, slug),
            )
            brand = cur.fetchone()
            _audit(cur, user, "brand_created", "brand", brand["id"], {"name": name, "slug": slug})
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"brand": brand, "created": True}


def _product_where(
    q: Optional[str],
    pet_type_id: Optional[int],
    category_id: Optional[int],
    subcategory_id: Optional[int],
    brand_id: Optional[int],
    status: Optional[str],
    needs_review: Optional[bool] = None,
    exclude: Optional[str] = None,
) -> tuple[str, list]:
    """Shared WHERE builder for admin product queries. `exclude` drops one
    dimension so filter-option counts are disjunctive (each facet counted with
    all *other* filters applied)."""
    where = ["TRUE"]
    params: list = []
    if q:
        where.append(
            "(mp.name ILIKE %s OR b.name ILIKE %s OR mp.slug ILIKE %s OR EXISTS ("
            "SELECT 1 FROM product_variants v WHERE v.master_product_id = mp.id AND v.sku ILIKE %s))"
        )
        like = f"%{q}%"
        params.extend([like, like, like, like])
    if pet_type_id and exclude != "pet":
        where.append("mp.pet_type_id = %s")
        params.append(pet_type_id)
    if category_id and exclude != "cat":
        where.append("mp.category_id = %s")
        params.append(category_id)
    if subcategory_id and exclude != "sub":
        where.append("mp.subcategory_id = %s")
        params.append(subcategory_id)
    if brand_id and exclude != "brand":
        where.append("mp.brand_id = %s")
        params.append(brand_id)
    if status == "active" and exclude != "status":
        where.append("mp.is_active = TRUE")
    elif status == "inactive" and exclude != "status":
        where.append("mp.is_active = FALSE")
    if needs_review:
        where.append(
            "(COALESCE(jsonb_array_length(mp.specifications_json -> '_low_confidence'), 0) > 0"
            " OR COALESCE(mp.image_url, '') = '')"
        )
    # Same PET_TYPE_FOCUS scoping as customer/shop surfaces — non-focus
    # species (e.g. birds) stay in the DB but are unreachable in admin lists.
    if PET_TYPE_FOCUS:
        where.append("mp.pet_type_id IN (SELECT id FROM pet_types WHERE slug = ANY(%s))")
        params.append(focus_slugs())
    return " AND ".join(where), params


@router.get("/products")
def admin_products(
    q: Optional[str] = None,
    pet_type_id: Optional[int] = None,
    category_id: Optional[int] = None,
    subcategory_id: Optional[int] = None,
    brand_id: Optional[int] = None,
    status: Optional[str] = None,
    needs_review: Optional[bool] = None,
    sort: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    user: dict = Depends(require_role("admin")),
):
    if sort == "recent":
        ensure_catalog_audit_schema()
    order_sql = "mp.updated_at DESC NULLS LAST" if sort == "recent" else "mp.created_at DESC"
    with get_db() as conn:
        with conn.cursor() as cur:
            where_sql, params = _product_where(
                q, pet_type_id, category_id, subcategory_id, brand_id, status, needs_review
            )

            cur.execute(
                f"""
                SELECT COUNT(*) AS cnt
                FROM master_products mp
                JOIN brands b ON b.id = mp.brand_id
                WHERE {where_sql}
                """,
                params,
            )
            total = cur.fetchone()["cnt"]
            cur.execute(
                f"""
                SELECT mp.*, b.name AS brand_name, pt.name AS pet_type_name, c.name AS category_name,
                       mp.specifications_json -> '_low_confidence' AS low_confidence
                FROM master_products mp
                JOIN brands b ON b.id = mp.brand_id
                JOIN pet_types pt ON pt.id = mp.pet_type_id
                JOIN categories c ON c.id = mp.category_id
                WHERE {where_sql}
                ORDER BY {order_sql}
                LIMIT %s OFFSET %s
                """,
                [*params, page_size, (page - 1) * page_size],
            )
            products = cur.fetchall()
            for p in products:
                p["needs_review"] = bool(p["low_confidence"]) or not (p["image_url"] or "").strip()
                cur.execute(
                    """
                    SELECT pv.*, COUNT(sl.id) AS active_shops
                    FROM product_variants pv
                    LEFT JOIN shop_listings sl ON sl.variant_id = pv.id AND sl.is_active = TRUE
                    WHERE pv.master_product_id = %s
                    GROUP BY pv.id
                    ORDER BY pv.weight_grams ASC
                    """,
                    (p["id"],),
                )
                p["variants"] = cur.fetchall()
            return {"products": products, "total": total, "page": page, "page_size": page_size}


@router.get("/products/filter-options")
def admin_product_filter_options(
    q: Optional[str] = None,
    pet_type_id: Optional[int] = None,
    category_id: Optional[int] = None,
    subcategory_id: Optional[int] = None,
    brand_id: Optional[int] = None,
    status: Optional[str] = None,
    needs_review: Optional[bool] = None,
    user: dict = Depends(require_role("admin")),
):
    """Disjunctive filter options for the master catalog list: each dimension's
    options are counted with all *other* filters applied, so picking a pet type
    shrinks the category/brand lists to values that actually have products."""
    with get_db() as conn:
        with conn.cursor() as cur:
            def counts(group_col: str, exclude: str) -> dict:
                where_sql, params = _product_where(
                    q, pet_type_id, category_id, subcategory_id, brand_id, status, needs_review, exclude=exclude
                )
                cur.execute(
                    f"""
                    SELECT mp.{group_col} AS id, COUNT(*) AS cnt
                    FROM master_products mp
                    JOIN brands b ON b.id = mp.brand_id
                    WHERE {where_sql} AND mp.{group_col} IS NOT NULL
                    GROUP BY mp.{group_col}
                    """,
                    params,
                )
                return {r["id"]: r["cnt"] for r in cur.fetchall()}

            pet_counts = counts("pet_type_id", "pet")
            cat_counts = counts("category_id", "cat")
            sub_counts = counts("subcategory_id", "sub")
            brand_counts = counts("brand_id", "brand")

            where_sql, params = _product_where(
                q, pet_type_id, category_id, subcategory_id, brand_id, status, needs_review, exclude="status"
            )
            cur.execute(
                f"""
                SELECT mp.is_active, COUNT(*) AS cnt
                FROM master_products mp
                JOIN brands b ON b.id = mp.brand_id
                WHERE {where_sql}
                GROUP BY mp.is_active
                """,
                params,
            )
            status_counts = {bool(r["is_active"]): r["cnt"] for r in cur.fetchall()}

            slugs = focus_slugs()
            cur.execute(
                f"SELECT id, name FROM pet_types {'WHERE slug = ANY(%s)' if PET_TYPE_FOCUS else ''} ORDER BY display_order",
                [slugs] if PET_TYPE_FOCUS else [],
            )
            pet_types = [{**r, "count": pet_counts.get(r["id"], 0)} for r in cur.fetchall()]
            cur.execute(
                f"SELECT id, name, pet_type_id FROM categories {'WHERE pet_type_id IN (SELECT id FROM pet_types WHERE slug = ANY(%s)) OR pet_type_id IS NULL' if PET_TYPE_FOCUS else ''} ORDER BY display_order",
                [slugs] if PET_TYPE_FOCUS else [],
            )
            categories = [{**r, "count": cat_counts.get(r["id"], 0)} for r in cur.fetchall()]
            cat_ids = [c["id"] for c in categories] or [-1]
            cur.execute(
                f"SELECT id, name, category_id FROM subcategories {'WHERE category_id = ANY(%s)' if PET_TYPE_FOCUS else ''} ORDER BY name",
                [cat_ids] if PET_TYPE_FOCUS else [],
            )
            subcategories = [{**r, "count": sub_counts.get(r["id"], 0)} for r in cur.fetchall()]
            cur.execute("SELECT id, name FROM brands ORDER BY name")
            brands = [{**r, "count": brand_counts.get(r["id"], 0)} for r in cur.fetchall()]

            return {
                "pet_types": pet_types,
                "categories": categories,
                "subcategories": subcategories,
                "brands": brands,
                "statuses": [
                    {"value": "active", "label": "Active", "count": status_counts.get(True, 0)},
                    {"value": "inactive", "label": "Inactive", "count": status_counts.get(False, 0)},
                ],
            }


@router.get("/products/recently-updated")
def admin_recently_updated_products(
    limit: int = Query(20, ge=1, le=100),
    user: dict = Depends(require_role("admin")),
):
    """Products whose row (or one of their variants) was touched after creation.
    `updated_by` resolves to the admin's latest audit row when its timestamp
    matches the write; bot/seed writes have no audit row → null → 'catalog sync'."""
    ensure_catalog_audit_schema()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT mp.id, mp.name, mp.slug, mp.image_url, mp.is_active, mp.created_at,
                       GREATEST(mp.updated_at, COALESCE(v.max_updated, mp.updated_at)) AS updated_at
                FROM master_products mp
                LEFT JOIN LATERAL (
                    SELECT MAX(pv.updated_at) AS max_updated
                    FROM product_variants pv WHERE pv.master_product_id = mp.id
                ) v ON TRUE
                WHERE GREATEST(mp.updated_at, COALESCE(v.max_updated, mp.updated_at))
                      > mp.created_at + INTERVAL '1 second'
                ORDER BY updated_at DESC
                LIMIT %s
                """,
                (limit,),
            )
            products = cur.fetchall()
            if not products:
                return {"products": []}
            ids = [p["id"] for p in products]
            cur.execute(
                """
                SELECT DISTINCT ON (al.entity_id)
                       al.entity_id, al.action, al.details_json, al.created_at,
                       u.full_name AS actor_name, u.email AS actor_email
                FROM audit_logs al
                LEFT JOIN users u ON u.id = al.actor_user_id
                WHERE al.entity_type = 'master_product' AND al.entity_id = ANY(%s)
                ORDER BY al.entity_id, al.created_at DESC
                """,
                (ids,),
            )
            audits = {r["entity_id"]: r for r in cur.fetchall()}
            for p in products:
                audit = audits.get(p["id"])
                close = audit and abs(audit["created_at"] - p["updated_at"]) < timedelta(seconds=90)
                p["updated_by"] = (
                    {
                        "name": audit["actor_name"],
                        "email": audit["actor_email"],
                        "action": audit["action"],
                        "details": audit["details_json"],
                        "at": audit["created_at"],
                    }
                    if close
                    else None
                )
            return {"products": products}


@router.get("/products/{product_id}")
def admin_product_detail(product_id: int, user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT mp.*, b.name AS brand_name, pt.name AS pet_type_name,
                       c.name AS category_name, sc.name AS subcategory_name
                FROM master_products mp
                LEFT JOIN brands b ON b.id = mp.brand_id
                LEFT JOIN pet_types pt ON pt.id = mp.pet_type_id
                LEFT JOIN categories c ON c.id = mp.category_id
                LEFT JOIN subcategories sc ON sc.id = mp.subcategory_id
                WHERE mp.id = %s
                """,
                (product_id,),
            )
            product = cur.fetchone()
            if not product:
                raise HTTPException(status_code=404, detail="Product not found")
            cur.execute(
                """
                SELECT pv.*, COUNT(sl.id) AS total_listings,
                       COUNT(sl.id) FILTER (WHERE sl.is_active) AS active_shops
                FROM product_variants pv
                LEFT JOIN shop_listings sl ON sl.variant_id = pv.id
                WHERE pv.master_product_id = %s
                GROUP BY pv.id
                ORDER BY pv.weight_grams ASC
                """,
                (product_id,),
            )
            product["variants"] = cur.fetchall()
            cur.execute(
                "SELECT * FROM product_images WHERE master_product_id = %s ORDER BY sort_order, id",
                (product_id,),
            )
            product["images"] = cur.fetchall()
            ensure_product_facet_schema()
            cur.execute(
                "SELECT facet_type, facet_value FROM product_facets WHERE master_product_id = %s ORDER BY facet_type, facet_value",
                (product_id,),
            )
            facets: dict = {}
            for r in cur.fetchall():
                facets.setdefault(r["facet_type"], []).append(r["facet_value"])
            product["facets"] = facets
            return {"product": product}


class UpdateMasterProductRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    brand_id: Optional[int] = None
    pet_type_id: Optional[int] = None
    category_id: Optional[int] = None
    subcategory_id: Optional[int] = None
    tags: Optional[list[str]] = None
    specifications_json: Optional[dict] = None
    is_featured: Optional[bool] = None
    is_active: Optional[bool] = None


_EDITABLE_PRODUCT_FIELDS = (
    "name", "description", "image_url", "brand_id", "pet_type_id", "category_id",
    "subcategory_id", "tags", "specifications_json", "is_featured", "is_active",
)


@router.patch("/products/{product_id}")
def update_master_product(
    product_id: int,
    body: UpdateMasterProductRequest,
    user: dict = Depends(require_role("admin")),
):
    updates = body.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM master_products WHERE id = %s FOR UPDATE", (product_id,))
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Product not found")

            pet_id = updates.get("pet_type_id", existing["pet_type_id"])
            cat_id = updates.get("category_id", existing["category_id"])
            sub_id = updates.get("subcategory_id", existing["subcategory_id"])

            for required in ("name", "description", "image_url"):
                if required in updates and not (updates[required] or "").strip():
                    raise HTTPException(status_code=400, detail=f"{required} cannot be empty")
            if "pet_type_id" in updates and updates["pet_type_id"] is not None:
                cur.execute("SELECT id FROM pet_types WHERE id = %s", (updates["pet_type_id"],))
                if not cur.fetchone():
                    raise HTTPException(status_code=400, detail="Pet type not found")
            if "brand_id" in updates and updates["brand_id"] is not None:
                cur.execute("SELECT id FROM brands WHERE id = %s", (updates["brand_id"],))
                if not cur.fetchone():
                    raise HTTPException(status_code=400, detail="Brand not found")
            if cat_id is not None:
                cur.execute("SELECT pet_type_id FROM categories WHERE id = %s", (cat_id,))
                row = cur.fetchone()
                if not row:
                    raise HTTPException(status_code=400, detail="Category not found")
                if pet_id is not None and row["pet_type_id"] is not None and row["pet_type_id"] != pet_id:
                    raise HTTPException(status_code=400, detail="Category does not belong to the selected pet type")
            if sub_id is not None:
                cur.execute("SELECT category_id FROM subcategories WHERE id = %s", (sub_id,))
                row = cur.fetchone()
                if not row:
                    raise HTTPException(status_code=400, detail="Subcategory not found")
                if cat_id is not None and row["category_id"] != cat_id:
                    raise HTTPException(status_code=400, detail="Subcategory does not belong to the selected category")

            set_parts: list = []
            params: list = []
            changed: dict = {}
            for field in _EDITABLE_PRODUCT_FIELDS:
                if field not in updates:
                    continue
                value = updates[field]
                if field == "name":
                    value = value.strip()
                if field == "specifications_json" and value is not None and not isinstance(value, dict):
                    raise HTTPException(status_code=400, detail="specifications_json must be an object")
                if existing[field] != value:
                    changed[field] = {"from": existing[field], "to": value}
                set_parts.append(f"{field} = %s")
                params.append(json.dumps(value) if field == "specifications_json" else value)

            if not set_parts:
                raise HTTPException(status_code=400, detail="No fields to update")
            params.append(product_id)
            cur.execute(
                f"UPDATE master_products SET {', '.join(set_parts)} WHERE id = %s RETURNING *",
                params,
            )
            updated = cur.fetchone()

            # Replacing the main image removes the old primary gallery row; its
            # storage object is deleted after commit when it lives in our bucket.
            replaced_urls: list[str] = []
            if "image_url" in updates and updates["image_url"] != existing["image_url"]:
                cur.execute(
                    "DELETE FROM product_images WHERE master_product_id = %s AND is_primary = TRUE RETURNING image_url",
                    (product_id,),
                )
                replaced_urls = [r["image_url"] for r in cur.fetchall()]
                if existing["image_url"] and existing["image_url"] not in replaced_urls:
                    replaced_urls.append(existing["image_url"])

            if any(k in updates for k in ("name", "tags", "specifications_json", "category_id", "is_active")):
                ensure_product_facet_schema()
                _refresh_product_facets(cur, updated)
                refresh_product_embedding(cur, updated["id"])
            _audit(cur, user, "master_product_updated", "master_product", product_id,
                   {"name": updated["name"], "changed": changed})
            conn.commit()
            cache.invalidate_prefix("storefront:")
            for old_url in replaced_urls:
                if old_url != updated["image_url"]:
                    delete_from_supabase_storage(old_url)
            return {"product": updated}


class UpdateVariantRequest(BaseModel):
    sku: Optional[str] = None
    label: Optional[str] = None
    weight_grams: Optional[int] = None
    mrp_inr: Optional[float] = None
    image_url: Optional[str] = None
    is_active: Optional[bool] = None


@router.patch("/variants/{variant_id}")
def update_product_variant(
    variant_id: int,
    body: UpdateVariantRequest,
    user: dict = Depends(require_role("admin")),
):
    updates = body.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    with get_db() as conn:
        ensure_variant_image_schema(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM product_variants WHERE id = %s FOR UPDATE", (variant_id,))
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Variant not found")

            if "sku" in updates:
                sku = (updates["sku"] or "").strip().upper()
                if not sku:
                    raise HTTPException(status_code=400, detail="SKU cannot be empty")
                cur.execute("SELECT id FROM product_variants WHERE sku = %s AND id <> %s", (sku, variant_id))
                if cur.fetchone():
                    raise HTTPException(status_code=409, detail=f"SKU {sku} is already used by another variant")
                updates["sku"] = sku
            if "label" in updates and not (updates["label"] or "").strip():
                raise HTTPException(status_code=400, detail="Label cannot be empty")
            if "weight_grams" in updates and (updates["weight_grams"] is None or updates["weight_grams"] < 0):
                raise HTTPException(status_code=400, detail="Weight cannot be negative")
            if "mrp_inr" in updates and (updates["mrp_inr"] is None or updates["mrp_inr"] <= 0):
                raise HTTPException(status_code=400, detail="MRP must be greater than 0")
            if "image_url" in updates:
                updates["image_url"] = (updates["image_url"] or "").strip() or None

            cur.execute(
                "SELECT COUNT(*) AS cnt FROM shop_listings WHERE variant_id = %s AND is_active = TRUE",
                (variant_id,),
            )
            active_listings = cur.fetchone()["cnt"]

            set_parts: list = []
            params: list = []
            changed: dict = {}
            for field in ("sku", "label", "weight_grams", "mrp_inr", "is_active", "image_url"):
                if field not in updates:
                    continue
                value = updates[field].strip() if field == "label" else updates[field]
                if field == "mrp_inr":
                    same = float(existing[field]) == float(value)
                elif field == "image_url":
                    same = (existing.get(field) or None) == value
                else:
                    same = existing[field] == value
                if not same:
                    changed[field] = {"from": existing.get(field), "to": value}
                set_parts.append(f"{field} = %s")
                params.append(value)
            params.append(variant_id)
            cur.execute(
                f"UPDATE product_variants SET {', '.join(set_parts)} WHERE id = %s RETURNING *",
                params,
            )
            updated = cur.fetchone()
            _audit(cur, user, "variant_updated", "master_product", existing["master_product_id"],
                   {"variant_id": variant_id, "sku": updated["sku"], "changed": changed})
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"variant": updated, "active_listings": active_listings}


@router.post("/variants/{variant_id}/image-upload")
async def upload_variant_image(
    variant_id: int,
    file: UploadFile = File(...),
    user: dict = Depends(require_role("admin")),
):
    """Direct file upload for a single variant (e.g. a "with container" pack
    shot): pushes bytes to Supabase Storage and sets product_variants.image_url.
    The previous file is deleted after commit when it lives in our bucket."""
    file_bytes = await file.read()
    if not file_bytes or len(file_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image must be between 1 byte and 10 MB")
    content_type = file.content_type or ""
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Only image files are allowed")
    with get_db() as conn:
        ensure_variant_image_schema(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT pv.id, pv.image_url, pv.master_product_id, mp.name
                FROM product_variants pv
                JOIN master_products mp ON mp.id = pv.master_product_id
                WHERE pv.id = %s
                """,
                (variant_id,),
            )
            variant = cur.fetchone()
            if not variant:
                raise HTTPException(status_code=404, detail="Variant not found")
            try:
                uploaded = upload_to_supabase_storage(
                    file_bytes=file_bytes,
                    filename=file.filename or f"variant-{variant_id}",
                    content_type=content_type,
                    folder=f"products/{variant['master_product_id']}",
                    bucket=PRODUCTS_BUCKET,
                )
            except RuntimeError as e:
                raise HTTPException(status_code=502, detail=str(e))
            old_url = variant["image_url"]
            cur.execute(
                "UPDATE product_variants SET image_url = %s WHERE id = %s RETURNING *",
                (uploaded["url"], variant_id),
            )
            updated = cur.fetchone()
            _audit(cur, user, "variant_image_uploaded", "master_product", variant["master_product_id"],
                   {"variant_id": variant_id, "name": variant["name"], "replaced_url": old_url})
            conn.commit()
            cache.invalidate_prefix("storefront:")
            if old_url and old_url != uploaded["url"]:
                delete_from_supabase_storage(old_url)
            return {"variant": updated, "url": uploaded["url"]}


class AddProductImageRequest(BaseModel):
    image_url: str
    alt_text: str = ""
    is_primary: bool = False


@router.post("/products/{product_id}/images")
def add_product_image(
    product_id: int,
    body: AddProductImageRequest,
    user: dict = Depends(require_role("admin")),
):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name FROM master_products WHERE id = %s", (product_id,))
            product = cur.fetchone()
            if not product:
                raise HTTPException(status_code=404, detail="Product not found")
            if body.is_primary:
                cur.execute(
                    "UPDATE product_images SET is_primary = FALSE WHERE master_product_id = %s",
                    (product_id,),
                )
            cur.execute(
                "SELECT COALESCE(MAX(sort_order), -1) + 1 AS next FROM product_images WHERE master_product_id = %s",
                (product_id,),
            )
            sort_order = cur.fetchone()["next"]
            cur.execute(
                """
                INSERT INTO product_images (master_product_id, image_url, alt_text, is_primary, sort_order)
                VALUES (%s, %s, %s, %s, %s) RETURNING *
                """,
                (product_id, body.image_url, body.alt_text, body.is_primary, sort_order),
            )
            image = cur.fetchone()
            if body.is_primary:
                cur.execute(
                    "UPDATE master_products SET image_url = %s WHERE id = %s",
                    (body.image_url, product_id),
                )
            _audit(cur, user, "product_image_added", "master_product", product_id,
                   {"name": product["name"], "image_id": image["id"], "is_primary": body.is_primary})
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"image": image}


@router.post("/products/{product_id}/image-upload")
async def upload_product_image(
    product_id: int,
    file: UploadFile = File(...),
    is_primary: bool = Form(False),
    user: dict = Depends(require_role("admin")),
):
    """Direct file upload (drag & drop in the product editor): pushes bytes to
    Supabase Storage and registers them as a product_images row. A primary
    upload replaces the previous main image: its gallery row is removed and
    its storage object deleted when it lives in our bucket."""
    file_bytes = await file.read()
    if not file_bytes or len(file_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image must be between 1 byte and 10 MB")
    content_type = file.content_type or ""
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Only image files are allowed")
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, image_url FROM master_products WHERE id = %s", (product_id,))
            product = cur.fetchone()
            if not product:
                raise HTTPException(status_code=404, detail="Product not found")
            try:
                uploaded = upload_to_supabase_storage(
                    file_bytes=file_bytes,
                    filename=file.filename or f"product-{product_id}",
                    content_type=content_type,
                    folder=f"products/{product_id}",
                    bucket=PRODUCTS_BUCKET,
                )
            except RuntimeError as e:
                raise HTTPException(status_code=502, detail=str(e))
            replaced_urls: list[str] = []
            if is_primary:
                cur.execute(
                    "DELETE FROM product_images WHERE master_product_id = %s AND is_primary = TRUE RETURNING image_url",
                    (product_id,),
                )
                replaced_urls = [r["image_url"] for r in cur.fetchall()]
                if product["image_url"] and product["image_url"] not in replaced_urls:
                    replaced_urls.append(product["image_url"])
            cur.execute(
                "SELECT COALESCE(MAX(sort_order), -1) + 1 AS next FROM product_images WHERE master_product_id = %s",
                (product_id,),
            )
            sort_order = cur.fetchone()["next"]
            cur.execute(
                """
                INSERT INTO product_images (master_product_id, image_url, alt_text, is_primary, sort_order)
                VALUES (%s, %s, %s, %s, %s) RETURNING *
                """,
                (product_id, uploaded["url"], file.filename or "", is_primary, sort_order),
            )
            image = cur.fetchone()
            if is_primary:
                cur.execute(
                    "UPDATE master_products SET image_url = %s WHERE id = %s",
                    (uploaded["url"], product_id),
                )
            _audit(cur, user, "product_image_uploaded", "master_product", product_id,
                   {"name": product["name"], "image_id": image["id"], "is_primary": is_primary,
                    "replaced_urls": replaced_urls})
            conn.commit()
            cache.invalidate_prefix("storefront:")
            for old_url in replaced_urls:
                if old_url != uploaded["url"]:
                    delete_from_supabase_storage(old_url)
            return {"image": image, "url": uploaded["url"], "replaced_urls": replaced_urls}


class UpdateProductImageRequest(BaseModel):
    image_url: Optional[str] = None
    alt_text: Optional[str] = None
    is_primary: Optional[bool] = None
    sort_order: Optional[int] = None


@router.patch("/images/{image_id}")
def update_product_image(
    image_id: int,
    body: UpdateProductImageRequest,
    user: dict = Depends(require_role("admin")),
):
    updates = body.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM product_images WHERE id = %s FOR UPDATE", (image_id,))
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Image not found")
            if updates.get("is_primary"):
                cur.execute(
                    "UPDATE product_images SET is_primary = FALSE WHERE master_product_id = %s AND id <> %s",
                    (existing["master_product_id"], image_id),
                )
            set_parts: list = []
            params: list = []
            for field in ("image_url", "alt_text", "is_primary", "sort_order"):
                if field not in updates:
                    continue
                set_parts.append(f"{field} = %s")
                params.append(updates[field])
            params.append(image_id)
            cur.execute(
                f"UPDATE product_images SET {', '.join(set_parts)} WHERE id = %s RETURNING *",
                params,
            )
            image = cur.fetchone()
            if image["is_primary"]:
                cur.execute(
                    "UPDATE master_products SET image_url = %s WHERE id = %s",
                    (image["image_url"], existing["master_product_id"]),
                )
            _audit(cur, user, "product_image_updated", "master_product", existing["master_product_id"],
                   {"image_id": image_id, "changed": {k: updates[k] for k in updates}})
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"image": image}


@router.delete("/images/{image_id}")
def delete_product_image(image_id: int, user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM product_images WHERE id = %s RETURNING id, master_product_id, is_primary, image_url",
                (image_id,),
            )
            deleted = cur.fetchone()
            if not deleted:
                raise HTTPException(status_code=404, detail="Image not found")
            if deleted["is_primary"]:
                cur.execute(
                    """
                    SELECT image_url FROM product_images
                    WHERE master_product_id = %s ORDER BY sort_order, id LIMIT 1
                    """,
                    (deleted["master_product_id"],),
                )
                row = cur.fetchone()
                if row:
                    cur.execute(
                        "UPDATE product_images SET is_primary = TRUE WHERE master_product_id = %s AND image_url = %s",
                        (deleted["master_product_id"], row["image_url"]),
                    )
                    cur.execute(
                        "UPDATE master_products SET image_url = %s WHERE id = %s",
                        (row["image_url"], deleted["master_product_id"]),
                    )
            _audit(cur, user, "product_image_deleted", "master_product", deleted["master_product_id"],
                   {"image_id": image_id, "was_primary": deleted["is_primary"]})
            conn.commit()
            cache.invalidate_prefix("storefront:")
            storage_deleted = delete_from_supabase_storage(deleted["image_url"])
            return {"deleted": deleted["id"], "storage_deleted": storage_deleted}


class CreateMasterProductRequest(BaseModel):
    name: str
    brand_id: int
    pet_type_id: int
    category_id: int
    description: str
    image_url: str = "/images/prod-dog-dry-food.jpg"
    variant_sku: str
    variant_label: str
    variant_weight_grams: int = 1000
    variant_mrp_inr: float
    is_featured: bool = False


@router.post("/products")
def create_master_product(body: CreateMasterProductRequest, user: dict = Depends(require_role("admin"))):
    slug = _slugify(body.name)
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM master_products WHERE slug = %s", (slug,))
            if cur.fetchone():
                slug = f"{slug}-{body.variant_weight_grams}"
            cur.execute(
                """
                INSERT INTO master_products (name, slug, brand_id, pet_type_id, category_id, description, image_url, is_featured)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (body.name, slug, body.brand_id, body.pet_type_id, body.category_id, body.description, body.image_url, body.is_featured),
            )
            product = cur.fetchone()
            cur.execute(
                """
                INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr, display_name)
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING *
                """,
                (product["id"], body.variant_sku.upper(), body.variant_label, body.variant_weight_grams, body.variant_mrp_inr,
                 variant_display_name(body.name, body.variant_label)),
            )
            variant = cur.fetchone()
            ensure_product_facet_schema()
            _refresh_product_facets(cur, product)
            refresh_product_embedding(cur, product["id"])
            _audit(cur, user, "master_product_created", "master_product", product["id"],
                   {"name": body.name, "sku": variant["sku"]})
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"product": product, "variant": variant}


class CreateVariantRequest(BaseModel):
    sku: str
    label: str
    weight_grams: int = 1000
    mrp_inr: float


@router.post("/products/{product_id}/variants")
def add_product_variant(product_id: int, body: CreateVariantRequest, user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT name FROM master_products WHERE id = %s", (product_id,))
            master = cur.fetchone()
            cur.execute(
                "INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr, display_name) VALUES (%s, %s, %s, %s, %s, %s) RETURNING *",
                (product_id, body.sku.upper(), body.label, body.weight_grams, body.mrp_inr,
                 variant_display_name(master["name"] if master else "", body.label)),
            )
            variant = cur.fetchone()
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"variant": variant}


# ---------------------------------------------------------------------------
# Seed catalog review: surface low-confidence master products per category
# ---------------------------------------------------------------------------
@router.get("/catalog/review")
def admin_catalog_review(user: dict = Depends(require_role("admin"))):
    """Per pet-type/category rollup of uploaded master products and the ones
    still flagged for human review (non-empty _low_confidence or missing image)."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT mp.id, mp.name, mp.slug, mp.image_url, mp.is_active,
                       mp.specifications_json -> '_low_confidence' AS low_confidence,
                       mp.specifications_json ->> '_verified_on' AS verified_on,
                       b.name AS brand_name,
                       pt.id AS pet_type_id, pt.name AS pet_type_name, pt.slug AS pet_type_slug,
                       c.id AS category_id, c.name AS category_name, c.slug AS category_slug,
                       (SELECT COUNT(*) FROM product_variants pv WHERE pv.master_product_id = mp.id) AS variant_count
                FROM master_products mp
                JOIN brands b ON b.id = mp.brand_id
                JOIN pet_types pt ON pt.id = mp.pet_type_id
                JOIN categories c ON c.id = mp.category_id
                {'WHERE pt.slug = ANY(%s)' if PET_TYPE_FOCUS else ''}
                ORDER BY pt.display_order, c.display_order, mp.name
                """
            , [focus_slugs()] if PET_TYPE_FOCUS else [])
            rows = cur.fetchall()

    pet_types: dict = {}
    totals = {"products": 0, "needs_review": 0}
    for r in rows:
        pt = pet_types.setdefault(
            r["pet_type_id"],
            {
                "pet_type_id": r["pet_type_id"],
                "pet_type_name": r["pet_type_name"],
                "pet_type_slug": r["pet_type_slug"],
                "total_products": 0,
                "needs_review": 0,
                "categories": {},
            },
        )
        cat = pt["categories"].setdefault(
            r["category_id"],
            {
                "category_id": r["category_id"],
                "category_name": r["category_name"],
                "category_slug": r["category_slug"],
                "total_products": 0,
                "needs_review": 0,
                "flagged_products": [],
            },
        )
        low_conf = r["low_confidence"] if isinstance(r["low_confidence"], list) else []
        has_image = bool((r["image_url"] or "").strip())
        needs_review = bool(low_conf) or not has_image

        pt["total_products"] += 1
        cat["total_products"] += 1
        totals["products"] += 1
        if needs_review:
            pt["needs_review"] += 1
            cat["needs_review"] += 1
            totals["needs_review"] += 1
            cat["flagged_products"].append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "slug": r["slug"],
                    "brand_name": r["brand_name"],
                    "category_slug": r["category_slug"],
                    "has_image": has_image,
                    "image_url": r["image_url"],
                    "low_confidence_fields": low_conf,
                    "verified_on": r["verified_on"],
                    "variant_count": r["variant_count"],
                    "is_active": r["is_active"],
                }
            )

    for pt in pet_types.values():
        pt["categories"] = list(pt["categories"].values())

    return {"pet_types": list(pet_types.values()), "totals": totals}


class ApproveProductRequest(BaseModel):
    # When given, only these _low_confidence field names are cleared;
    # omitted/empty body keeps the original approve-everything behaviour.
    fields: Optional[list[str]] = None


@router.post("/products/{product_id}/approve")
def approve_master_product(
    product_id: int,
    body: Optional[ApproveProductRequest] = None,
    user: dict = Depends(require_role("admin")),
):
    """Human approval of a seeded product: clears the _low_confidence/_verified_on
    markers. Pass {"fields": [...]} to approve only the listed flagged fields —
    clearing the last one finishes the approval."""
    fields = body.fields if body else None
    with get_db() as conn:
        with conn.cursor() as cur:
            if fields is None:
                cur.execute(
                    """
                    UPDATE master_products
                    SET specifications_json = COALESCE(specifications_json, '{}'::jsonb) - '_low_confidence' - '_verified_on'
                    WHERE id = %s
                    RETURNING id, name, slug, is_active
                    """,
                    (product_id,),
                )
                product = cur.fetchone()
            else:
                cur.execute(
                    "SELECT id, name, slug, is_active, specifications_json FROM master_products WHERE id = %s FOR UPDATE",
                    (product_id,),
                )
                product = cur.fetchone()
                if product:
                    specs = product["specifications_json"] if isinstance(product["specifications_json"], dict) else {}
                    approved = set(fields)
                    low = specs.get("_low_confidence")
                    if isinstance(low, list):
                        kept = [f for f in low if f not in approved]
                        if kept:
                            specs["_low_confidence"] = kept
                        else:
                            specs.pop("_low_confidence", None)
                            specs.pop("_verified_on", None)
                    if approved & {"image", "image_url"}:
                        specs.pop("_image_rejected", None)
                        specs.pop("_image_unverified", None)
                        specs["_image_verified"] = "admin"
                    cur.execute(
                        "UPDATE master_products SET specifications_json = %s WHERE id = %s",
                        (json.dumps(specs), product_id),
                    )
            if not product:
                raise HTTPException(status_code=404, detail="Product not found")
            _audit(cur, user, "master_product_approved", "master_product", product_id,
                   {"name": product["name"], "slug": product["slug"],
                    **({"fields": fields} if fields is not None else {})})
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"product": product}


@router.post("/products/{product_id}/deactivate")
def deactivate_master_product(product_id: int, user: dict = Depends(require_role("admin"))):
    """Hide a flagged product from the catalog (is_active = FALSE)."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE master_products SET is_active = FALSE WHERE id = %s RETURNING *",
                (product_id,),
            )
            product = cur.fetchone()
            if not product:
                raise HTTPException(status_code=404, detail="Product not found")
            ensure_product_facet_schema()
            _refresh_product_facets(cur, product)
            refresh_product_embedding(cur, product_id)
            _audit(cur, user, "master_product_deactivated", "master_product", product_id,
                   {"name": product["name"], "slug": product["slug"]})
            conn.commit()
            cache.invalidate_prefix("storefront:")
            return {"product": product}


@router.get("/shops")
def admin_shops(user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT s.*, u.full_name AS owner_name, u.email AS owner_email,
                       (SELECT COUNT(*) FROM shop_listings sl WHERE sl.shop_id = s.id) AS listing_count,
                       (SELECT COUNT(*) FROM orders o WHERE o.shop_id = s.id) AS order_count
                FROM shops s
                LEFT JOIN users u ON u.id = s.owner_user_id
                ORDER BY s.created_at DESC
                """
            )
            return {"shops": cur.fetchall()}


class ShopStatusUpdate(BaseModel):
    status: str


@router.patch("/shops/{shop_id}/status")
def update_shop_status(shop_id: int, body: ShopStatusUpdate, user: dict = Depends(require_role("admin"))):
    if body.status not in ("pending", "approved", "suspended"):
        raise HTTPException(status_code=400, detail="Invalid status")
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE shops SET status = %s WHERE id = %s RETURNING *", (body.status, shop_id))
            shop = cur.fetchone()
            if not shop:
                raise HTTPException(status_code=404, detail="Shop not found")
            cur.execute(
                "INSERT INTO audit_logs (actor_user_id, actor_role, action, entity_type, entity_id, details_json) VALUES (%s, 'admin', 'shop_status_updated', 'shop', %s, %s)",
                (user["id"], shop_id, json.dumps({"status": body.status})),
            )
            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
            return {"shop": shop}


@router.get("/custom-requests")
def admin_custom_requests(user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT cpr.*, s.name AS shop_name, s.locality AS shop_locality,
                       pt.name AS pet_type_name, c.name AS category_name
                FROM custom_product_requests cpr
                JOIN shops s ON s.id = cpr.shop_id
                LEFT JOIN pet_types pt ON pt.id = cpr.pet_type_id
                LEFT JOIN categories c ON c.id = cpr.category_id
                ORDER BY (cpr.status = 'pending') DESC, cpr.created_at DESC
                """
            )
            reqs = cur.fetchall()

            # Load existing master variants for duplicate detection
            cur.execute(
                """
                SELECT pv.id AS variant_id, pv.sku, pv.label AS variant_label, pv.mrp_inr,
                       mp.id AS product_id, mp.name AS product_name, b.name AS brand_name
                FROM product_variants pv
                JOIN master_products mp ON mp.id = pv.master_product_id
                JOIN brands b ON b.id = mp.brand_id
                WHERE mp.is_active = TRUE
                """
            )
            all_variants = cur.fetchall()

            for r in reqs:
                query_text = f"{r['brand_name']} {r['product_name']} {r['variant_label']}"
                matches = []
                for v in all_variants:
                    target_text = f"{v['brand_name']} {v['product_name']} {v['variant_label']}"
                    score = _similarity_score(query_text, target_text)
                    if score >= 0.35:
                        matches.append({**v, "match_score": int(score * 100)})
                matches.sort(key=lambda m: m["match_score"], reverse=True)
                r["duplicate_matches"] = matches[:3]

            return {"requests": reqs, "all_variants": all_variants}


class ApproveLinkRequest(BaseModel):
    variant_id: int
    admin_notes: str = "Linked to existing master variant"


@router.post("/custom-requests/{req_id}/approve-link")
def approve_link_custom_request(req_id: int, body: ApproveLinkRequest, user: dict = Depends(require_role("admin"))):
    """Outcome 1: Link shop submission to an existing master product variant and publish shop listing."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM custom_product_requests WHERE id = %s AND status = 'pending'", (req_id,))
            req = cur.fetchone()
            if not req:
                raise HTTPException(status_code=404, detail="Pending custom request not found")

            cur.execute(
                """
                INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty, is_active)
                VALUES (%s, %s, %s, %s, TRUE)
                ON CONFLICT (shop_id, variant_id) DO UPDATE
                SET price_inr = EXCLUDED.price_inr, stock_qty = EXCLUDED.stock_qty, is_active = TRUE, updated_at = NOW()
                RETURNING id
                """,
                (req["shop_id"], body.variant_id, req["proposed_price_inr"], req["initial_stock"]),
            )
            listing_id = cur.fetchone()["id"]

            cur.execute(
                """
                UPDATE custom_product_requests
                SET status = 'approved_linked', linked_variant_id = %s, admin_notes = %s, reviewed_by = %s, reviewed_at = NOW()
                WHERE id = %s RETURNING *
                """,
                (body.variant_id, body.admin_notes, user["id"], req_id),
            )
            updated = cur.fetchone()
            cur.execute(
                "INSERT INTO audit_logs (actor_user_id, actor_role, action, entity_type, entity_id, details_json) VALUES (%s, 'admin', 'custom_product_linked', 'custom_product_request', %s, %s)",
                (user["id"], req_id, json.dumps({"variant_id": body.variant_id, "listing_id": listing_id})),
            )
            events.notify(cur, events.shop_topic(req["shop_id"]))
            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
    cache.invalidate_prefix("storefront:")
    return {"request": updated, "listing_id": listing_id}


class ApproveCreateRequest(BaseModel):
    sku: Optional[str] = None
    admin_notes: str = "Created new centrally managed master product"


@router.post("/custom-requests/{req_id}/approve-create")
def approve_create_custom_request(req_id: int, body: ApproveCreateRequest, user: dict = Depends(require_role("admin"))):
    """Outcome 2: Create new centrally managed master product & variant and publish shop listing."""
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM custom_product_requests WHERE id = %s AND status = 'pending'", (req_id,))
            req = cur.fetchone()
            if not req:
                raise HTTPException(status_code=404, detail="Pending custom request not found")
            result = create_master_product_for_request(
                cur, req, sku=body.sku, admin_notes=body.admin_notes,
                actor_user_id=user["id"], actor_role="admin",
            )
            events.notify(cur, events.shop_topic(req["shop_id"]))
            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
    cache.invalidate_prefix("storefront:")
    return result


class RejectRequest(BaseModel):
    admin_notes: str = "Incomplete product details"


@router.post("/custom-requests/{req_id}/reject")
def reject_custom_request(req_id: int, body: RejectRequest, user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE custom_product_requests
                SET status = 'rejected', admin_notes = %s, reviewed_by = %s, reviewed_at = NOW()
                WHERE id = %s AND status = 'pending' RETURNING *
                """,
                (body.admin_notes, user["id"], req_id),
            )
            updated = cur.fetchone()
            if not updated:
                raise HTTPException(status_code=404, detail="Pending request not found")
            events.notify(cur, events.shop_topic(updated["shop_id"]))
            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
            return {"request": updated}


# ---------------------------------------------------------------------------
# Shop branding storefront requests (subdomain approvals)
# ---------------------------------------------------------------------------

@router.get("/storefront-requests")
def admin_storefront_requests(user: dict = Depends(require_role("admin"))):
    from app.services.shop_storefront import BRAND_COLORS, ensure_shop_storefront_schema
    ensure_shop_storefront_schema()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, slug, phone, locality, subdomain, subdomain_status,
                       subdomain_requested_at, subdomain_reviewed_at, subdomain_admin_notes,
                       brand_logo_url, brand_color, brand_primary, brand_secondary, brand_tagline
                FROM shops
                WHERE subdomain_status IN ('pending','approved','rejected')
                ORDER BY (subdomain_status = 'pending') DESC, subdomain_requested_at DESC
                LIMIT 100
                """,
            )
            return {"requests": cur.fetchall(), "brand_colors": BRAND_COLORS}


@router.post("/storefront-requests/{shop_id}/approve")
def approve_storefront_request(shop_id: int, user: dict = Depends(require_role("admin"))):
    from app.services.shop_storefront import ensure_shop_storefront_schema
    ensure_shop_storefront_schema()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM shops WHERE id = %s AND subdomain_status = 'pending'", (shop_id,))
            shop = cur.fetchone()
            if not shop:
                raise HTTPException(status_code=404, detail="Pending storefront request not found")
            cur.execute(
                "SELECT 1 FROM shops WHERE subdomain = %s AND subdomain_status = 'approved' AND id <> %s",
                (shop["subdomain"], shop_id),
            )
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="Another shop already owns this site name")
            cur.execute(
                "UPDATE shops SET subdomain_status = 'approved', subdomain_reviewed_at = NOW(), "
                "subdomain_admin_notes = NULL WHERE id = %s",
                (shop_id,),
            )
            _audit(cur, user, "storefront_approved", "shop", shop_id, {"subdomain": shop["subdomain"]})
            events.notify(cur, events.shop_topic(shop_id))
            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
    cache.invalidate_prefix("storefront:")
    # Post-commit side effect: register the FQDN on the customer Vercel
    # project so Vercel verifies (wildcard CNAME) + issues TLS. Never
    # blocks the approval — a failure is reported for manual follow-up.
    from app.services.shop_storefront import STOREFRONT_BASE_DOMAIN
    from app.services import vercel_domains
    fqdn = f"{shop['subdomain']}.{STOREFRONT_BASE_DOMAIN}"
    vercel = vercel_domains.add_project_domain(fqdn)
    message = f"{shop['subdomain']} approved"
    if not vercel.get("ok"):
        message += " — but Vercel domain registration failed; add " + fqdn + " manually in the customer project's Domains page"
    elif vercel.get("skipped"):
        message += " — register " + fqdn + " in Vercel manually (UYIMO_CUSTOMER_PORTAL_TOKEN not configured)"
    return {"message": message, "subdomain": shop["subdomain"], "vercel": vercel}


@router.post("/storefront-requests/{shop_id}/reject")
def reject_storefront_request(shop_id: int, body: RejectRequest, user: dict = Depends(require_role("admin"))):
    from app.services.shop_storefront import ensure_shop_storefront_schema
    ensure_shop_storefront_schema()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE shops SET subdomain_status = 'rejected', subdomain_reviewed_at = NOW(), "
                "subdomain_admin_notes = %s WHERE id = %s AND subdomain_status = 'pending' RETURNING id",
                (body.admin_notes, shop_id),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Pending storefront request not found")
            _audit(cur, user, "storefront_rejected", "shop", shop_id, {"admin_notes": body.admin_notes})
            events.notify(cur, events.shop_topic(shop_id))
            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
    cache.invalidate_prefix("storefront:")
    return {"request": {"id": shop_id, "subdomain_status": "rejected", "admin_notes": body.admin_notes}}
def admin_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: dict = Depends(require_role("admin")),
):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM orders")
            total = cur.fetchone()["cnt"]
            cur.execute(
                """
                SELECT o.*, s.name AS shop_name, u.full_name AS customer_name
                FROM orders o
                JOIN shops s ON s.id = o.shop_id
                JOIN users u ON u.id = o.customer_id
                ORDER BY o.created_at DESC
                LIMIT %s OFFSET %s
                """,
                (page_size, (page - 1) * page_size),
            )
            return {"orders": cur.fetchall(), "total": total, "page": page, "page_size": page_size}


# ---------------------------------------------------------------------------
# Delivery coverage administration
# ---------------------------------------------------------------------------
@router.get("/delivery-overview")
def admin_delivery_overview(user: dict = Depends(require_role("admin"))):
    """All shops with delivery configuration; flags shops missing coverage."""
    with get_db() as conn:
        with conn.cursor() as cur:
            rows = dc.admin_delivery_overview(cur)
    return {
        "shops": rows,
        "unconfigured": [r for r in rows if not r["coverage_configured"]],
    }


class AdminDeliveryConfigUpdate(BaseModel):
    delivery_enabled: Optional[bool] = None
    delivery_mode: Optional[str] = None
    min_order_inr: Optional[float] = None
    default_eta_label: Optional[str] = None
    serviceable_pincodes: Optional[list[str]] = None
    excluded_pincodes: Optional[list[str]] = None


@router.get("/shops/{shop_id}/delivery-config")
def admin_get_shop_delivery(shop_id: int, user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM shops WHERE id = %s", (shop_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Shop not found")
            return dc.get_delivery_config(cur, shop_id)


@router.patch("/shops/{shop_id}/delivery-config")
def admin_override_shop_delivery(shop_id: int, body: AdminDeliveryConfigUpdate, user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM shops WHERE id = %s", (shop_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Shop not found")
            try:
                dc.update_delivery_config(
                    cur, shop_id,
                    delivery_enabled=body.delivery_enabled,
                    delivery_mode=body.delivery_mode,
                    min_order_inr=body.min_order_inr,
                    default_eta_label=body.default_eta_label,
                    updated_by_user_id=user["id"],
                )
                if body.serviceable_pincodes is not None or body.excluded_pincodes is not None:
                    cfg = dc.get_delivery_config(cur, shop_id)
                    dc.set_pincodes(
                        cur, shop_id,
                        body.serviceable_pincodes if body.serviceable_pincodes is not None else cfg["serviceable_pincodes"],
                        body.excluded_pincodes if body.excluded_pincodes is not None else cfg["excluded_pincodes"],
                    )
            except ValueError as e:
                raise HTTPException(status_code=400, detail=str(e))
            dc.audit(cur, user, "delivery_config_overridden", shop_id, body.model_dump(exclude_none=True))
            conn.commit()
            return dc.get_delivery_config(cur, shop_id)
