import json
import re
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
from app.db import get_db
from app.auth import require_role
from app.services import delivery_config as dc

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _similarity_score(a: str, b: str) -> float:
    ta = set(re.findall(r"[a-z0-9]+", a.lower()))
    tb = set(re.findall(r"[a-z0-9]+", b.lower()))
    if not ta or not tb:
        return 0.0
    return round(len(ta & tb) / len(ta | tb), 2)


@router.get("/dashboard")
def admin_dashboard(user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM master_products WHERE is_active = TRUE")
            products_cnt = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt FROM product_variants WHERE is_active = TRUE")
            variants_cnt = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt FROM shops WHERE status = 'approved'")
            shops_cnt = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt FROM custom_product_requests WHERE status = 'pending'")
            pending_cpr = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(total_inr), 0) AS gmv FROM orders WHERE status != 'cancelled'")
            order_stats = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'customer'")
            customers_cnt = cur.fetchone()["cnt"]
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
            return {
                "metrics": {
                    "master_products": products_cnt,
                    "product_variants": variants_cnt,
                    "approved_shops": shops_cnt,
                    "pending_approvals": pending_cpr,
                    "total_orders": order_stats["cnt"],
                    "platform_gmv_inr": float(order_stats["gmv"]),
                    "total_customers": customers_cnt,
                },
                "audit_logs": audit_logs,
            }


@router.get("/taxonomy")
def admin_taxonomy(user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM pet_types ORDER BY display_order")
            pet_types = cur.fetchall()
            cur.execute(
                """
                SELECT c.*, pt.name AS pet_type_name
                FROM categories c
                LEFT JOIN pet_types pt ON pt.id = c.pet_type_id
                ORDER BY c.display_order
                """
            )
            categories = cur.fetchall()
            cur.execute("SELECT * FROM subcategories ORDER BY name")
            subcategories = cur.fetchall()
            cur.execute("SELECT * FROM category_attributes ORDER BY id")
            attributes = cur.fetchall()
            cur.execute("SELECT * FROM brands ORDER BY name")
            brands = cur.fetchall()
            return {
                "pet_types": pet_types,
                "categories": categories,
                "subcategories": subcategories,
                "attributes": attributes,
                "brands": brands,
            }


@router.get("/products")
def admin_products(
    q: Optional[str] = None,
    pet_type_id: Optional[int] = None,
    category_id: Optional[int] = None,
    brand_id: Optional[int] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    user: dict = Depends(require_role("admin")),
):
    with get_db() as conn:
        with conn.cursor() as cur:
            where = ["TRUE"]
            params: list = []
            if q:
                where.append(
                    "(mp.name ILIKE %s OR b.name ILIKE %s OR mp.slug ILIKE %s OR EXISTS ("
                    "SELECT 1 FROM product_variants v WHERE v.master_product_id = mp.id AND v.sku ILIKE %s))"
                )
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
            if status == "active":
                where.append("mp.is_active = TRUE")
            elif status == "inactive":
                where.append("mp.is_active = FALSE")
            where_sql = " AND ".join(where)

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
                SELECT mp.*, b.name AS brand_name, pt.name AS pet_type_name, c.name AS category_name
                FROM master_products mp
                JOIN brands b ON b.id = mp.brand_id
                JOIN pet_types pt ON pt.id = mp.pet_type_id
                JOIN categories c ON c.id = mp.category_id
                WHERE {where_sql}
                ORDER BY mp.created_at DESC
                LIMIT %s OFFSET %s
                """,
                [*params, page_size, (page - 1) * page_size],
            )
            products = cur.fetchall()
            for p in products:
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
                VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
                RETURNING *
                """,
                (body.name, slug, body.brand_id, body.pet_type_id, body.category_id, body.description, body.image_url),
            )
            product = cur.fetchone()
            cur.execute(
                """
                INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr)
                VALUES (%s, %s, %s, %s, %s) RETURNING *
                """,
                (product["id"], body.variant_sku.upper(), body.variant_label, body.variant_weight_grams, body.variant_mrp_inr),
            )
            variant = cur.fetchone()
            cur.execute(
                "INSERT INTO audit_logs (actor_user_id, actor_role, action, entity_type, entity_id, details_json) VALUES (%s, 'admin', 'master_product_created', 'master_product', %s, %s)",
                (user["id"], product["id"], json.dumps({"name": body.name, "sku": variant["sku"]})),
            )
            conn.commit()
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
            cur.execute(
                "INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr) VALUES (%s, %s, %s, %s, %s) RETURNING *",
                (product_id, body.sku.upper(), body.label, body.weight_grams, body.mrp_inr),
            )
            variant = cur.fetchone()
            conn.commit()
            return {"variant": variant}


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
            conn.commit()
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

            # Ensure brand exists
            brand_slug = _slugify(req["brand_name"])
            cur.execute("SELECT id FROM brands WHERE slug = %s", (brand_slug,))
            b_row = cur.fetchone()
            if b_row:
                brand_id = b_row["id"]
            else:
                cur.execute(
                    "INSERT INTO brands (name, slug, country, is_featured) VALUES (%s, %s, 'Imported', TRUE) RETURNING id",
                    (req["brand_name"], brand_slug),
                )
                brand_id = cur.fetchone()["id"]

            prod_slug = _slugify(req["product_name"])
            cur.execute("SELECT id FROM master_products WHERE slug = %s", (prod_slug,))
            if cur.fetchone():
                prod_slug = f"{prod_slug}-{req_id}"

            cur.execute(
                """
                INSERT INTO master_products (name, slug, brand_id, pet_type_id, category_id, description, image_url, tags, is_featured)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                RETURNING id
                """,
                (
                    req["product_name"],
                    prod_slug,
                    brand_id,
                    req["pet_type_id"] or 1,
                    req["category_id"] or 1,
                    req["description"] or f"Centrally approved {req['brand_name']} product.",
                    req["image_url"] or "/images/prod-dog-dry-food.jpg",
                    ["New Arrival", "Admin Approved"],
                ),
            )
            product_id = cur.fetchone()["id"]

            sku = (body.sku or f"NEW-{brand_slug[:4].upper()}-{req_id}").upper()
            cur.execute(
                """
                INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr)
                VALUES (%s, %s, %s, 1000, %s) RETURNING id
                """,
                (product_id, sku, req["variant_label"], req["mrp_inr"]),
            )
            variant_id = cur.fetchone()["id"]

            cur.execute(
                """
                INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty, is_active)
                VALUES (%s, %s, %s, %s, TRUE) RETURNING id
                """,
                (req["shop_id"], variant_id, req["proposed_price_inr"], req["initial_stock"]),
            )
            listing_id = cur.fetchone()["id"]

            cur.execute(
                """
                UPDATE custom_product_requests
                SET status = 'approved_created', linked_variant_id = %s, admin_notes = %s, reviewed_by = %s, reviewed_at = NOW()
                WHERE id = %s RETURNING *
                """,
                (variant_id, body.admin_notes, user["id"], req_id),
            )
            updated = cur.fetchone()
            cur.execute(
                "INSERT INTO audit_logs (actor_user_id, actor_role, action, entity_type, entity_id, details_json) VALUES (%s, 'admin', 'custom_product_created_master', 'master_product', %s, %s)",
                (user["id"], product_id, json.dumps({"request_id": req_id, "sku": sku, "listing_id": listing_id})),
            )
            conn.commit()
            return {"request": updated, "product_id": product_id, "variant_id": variant_id, "listing_id": listing_id}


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
            conn.commit()
            return {"request": updated}


@router.get("/orders")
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
