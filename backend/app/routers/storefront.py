import asyncio
import json
import random
import re
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from app.config import MADURAI_LOCALITIES
from app.db import get_db, calc_distance_km, compute_delivery_quote
from app.services import events
from app.services.orders import ORDER_ITEMS_JOIN
from app.services.serviceability import serviceability_by_id, check_serviceability
from app.services.product_facets import (
    ensure_product_facet_schema,
    pack_size_bands,
    pack_size_case_sql,
    pack_size_predicate,
)
from app.services.product_search import (
    embed_query,
    ensure_product_embedding_schema,
    semantic_candidates,
    semantic_enabled,
)
from app.services.tables import ensure_location_tables, preferred_shop_id as _preferred_shop_id
from app.services.service_pricing import ensure_service_pricing_schema, resolve_band
from app.services.coupons import coupon_discount, coupon_error, lookup_coupon, normalize_code
from app.services.variant_images import ensure_variant_image_schema
from app.services.pet_focus import focus_pet_type, focus_pet_types, focus_slugs, service_pet_slugs, service_pet_types
from app.services.offer_ranking import prefer_shop, rank_offers
from app.services.quick_add import attach_shop_offers
from app.config import PET_TYPE_FOCUS
from app.cache import cache
from app.auth import get_current_user, get_optional_user

router = APIRouter(prefix="/api", tags=["storefront"])

# Products whose whole listing is still flagged for human approval
# (_low_confidence contains "product") must not surface to customers.
APPROVED_FILTER = "(mp.specifications_json -> '_low_confidence' ? 'product') IS NOT TRUE"


@router.get("/storefront/localities")
def list_localities():
    return {"localities": MADURAI_LOCALITIES}


@router.get("/storefront/resolve-site")
def resolve_site(host: str = Query(..., min_length=1, max_length=253)):
    """Map a request host to an approved shop site. The customer frontend's
    middleware calls this for `<sub>.<STOREFRONT_BASE_DOMAIN>` hosts; the
    shop-mode layer then scopes + brands every page to that shop."""
    from app.services.shop_storefront import extract_subdomain, ensure_shop_storefront_schema, resolve_brand
    ensure_shop_storefront_schema()
    sub = extract_subdomain(host)
    if not sub:
        raise HTTPException(status_code=404, detail="Not a shop site")
    cache_key = f"storefront:resolve:{sub}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, slug, subdomain, brand_logo_url, brand_color,
                       brand_primary, brand_secondary, brand_tagline,
                       brand_hero_headline, brand_hero_text, brand_hero_cta,
                       brand_hero_image_url,
                       image_url, description, locality, address, phone, rating,
                       offers_products, offers_grooming, offers_hostel, offers_vet,
                       offers_training, offers_mating
                FROM shops
                WHERE subdomain = %s AND subdomain_status = 'approved' AND status = 'approved'
                """,
                (sub,),
            )
            shop = cur.fetchone()
    if not shop:
        raise HTTPException(status_code=404, detail="Shop site not found")
    palette = resolve_brand(shop)
    payload = {
        "shop_id": shop["id"],
        "slug": shop["slug"],
        "name": shop["name"],
        "subdomain": shop["subdomain"],
        "brand_logo_url": shop["brand_logo_url"],
        "brand_color": shop["brand_color"],
        "brand_primary": palette["primary"],
        "brand_secondary": palette["secondary"],
        "brand_accent": palette["secondary"],
        "brand_tagline": shop["brand_tagline"],
        "brand_hero_headline": shop["brand_hero_headline"],
        "brand_hero_text": shop["brand_hero_text"],
        "brand_hero_cta": shop["brand_hero_cta"],
        "brand_hero_image_url": shop["brand_hero_image_url"],
        "image_url": shop["image_url"],
        "description": shop["description"],
        "locality": shop["locality"],
        "address": shop["address"],
        "phone": shop["phone"],
        "rating": float(shop["rating"]) if shop["rating"] is not None else None,
        "offers": {
            "products": bool(shop["offers_products"]),
            "grooming": bool(shop["offers_grooming"]),
            "hostel": bool(shop["offers_hostel"]),
            "vet": bool(shop["offers_vet"]),
            "training": bool(shop["offers_training"]),
            "mating": bool(shop["offers_mating"]),
        },
    }
    cache.set(cache_key, payload)
    return payload


def _enrich_shops(cur, shops: list, lat: float, lng: float, pincode: str) -> list:
    """Attach per-customer serviceability (distance, fee, ETA, slabs) to shop
    rows, deliverable-first then nearest. Shared by home + /storefront/shops."""
    cur.execute("SELECT * FROM shop_delivery_slabs ORDER BY min_km ASC")
    slabs_by_shop = {}
    for sl in cur.fetchall():
        slabs_by_shop.setdefault(sl["shop_id"], []).append(sl)

    enriched = []
    for s in shops:
        res = check_serviceability(cur, s, lat, lng, pincode)
        s_copy = dict(s)
        s_copy["distance_km"] = res["distance_km"]
        s_copy["delivery"] = {
            "can_deliver": res["deliverable"],
            "distance_km": res["distance_km"],
            "delivery_charge_inr": res["delivery_fee_inr"],
            "estimated_time": res["estimated_time"],
            "reason": res["reason"],
            "min_order_inr": res.get("min_order_inr", 0),
            "delivery_mode": res.get("delivery_mode"),
            "max_delivery_km": float(s["max_delivery_km"]),
            "free_delivery_above_inr": float(s["free_delivery_above_inr"]),
        }
        s_copy["deliverable"] = res["deliverable"]
        s_copy["slabs"] = slabs_by_shop.get(s["id"], [])
        enriched.append(s_copy)
    # Deliverable shops first, then nearest — browsing never restricted
    enriched.sort(key=lambda x: (not x["deliverable"], x["distance_km"]))
    return enriched


@router.get("/storefront/shops")
def list_shops(
    lat: float = Query(9.9252),
    lng: float = Query(78.1490),
    pincode: str = Query(""),
):
    """P3: shops as first-class browse targets — every approved shop with
    per-customer delivery terms + a link to its own branded subdomain."""
    cache_key = f"storefront:shops:{round(lat, 2)}:{round(lng, 2)}:{pincode}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT s.*,
                       (SELECT COUNT(*) FROM shop_listings sl JOIN product_variants pv ON pv.id = sl.variant_id
                        JOIN master_products mp ON mp.id = pv.master_product_id
                        WHERE sl.shop_id = s.id AND sl.is_active = TRUE AND sl.stock_qty > 0 AND mp.is_active = TRUE) AS product_count,
                       (SELECT COUNT(*) FROM pet_listings pl
                        WHERE pl.shop_id = s.id AND pl.approval_status IN ('approved','published')
                          AND pl.availability_status IN ('available','reserved')) AS pet_count
                FROM shops s
                WHERE s.status = 'approved'
                ORDER BY s.rating DESC
                """
            )
            enriched = _enrich_shops(cur, cur.fetchall(), lat, lng, pincode)
    payload = {
        "shops": [
            {
                "id": s["id"], "name": s["name"], "slug": s["slug"],
                "locality": s["locality"], "city": s.get("city"), "pincode": s.get("pincode"),
                "image_url": s.get("image_url"), "rating": s.get("rating"),
                "review_count": s.get("review_count"), "phone": s.get("phone"),
                "distance_km": s["distance_km"], "delivery": s["delivery"],
                "deliverable": s["deliverable"], "slabs": s["slabs"],
                "subdomain": s.get("subdomain"),
                "subdomain_status": s.get("subdomain_status"),
                "product_count": s.get("product_count", 0),
                "pet_count": s.get("pet_count", 0),
                "offers": {
                    "products": bool(s.get("offers_products")),
                    "grooming": bool(s.get("offers_grooming")),
                    "hostel": bool(s.get("offers_hostel")),
                    "vet": bool(s.get("offers_vet")),
                    "training": bool(s.get("offers_training")),
                    "mating": bool(s.get("offers_mating")),
                },
            }
            for s in enriched
        ]
    }
    cache.set(cache_key, payload, ttl=120)
    return payload


@router.get("/storefront/home")
def storefront_home(
    lat: float = Query(9.9252),
    lng: float = Query(78.1490),
    pincode: str = Query(""),
    shop_id: Optional[int] = None,
):
    cache_key = f"storefront:home:{round(lat, 2)}:{round(lng, 2)}:{pincode}:{PET_TYPE_FOCUS}:{shop_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    with get_db() as conn:
        with conn.cursor() as cur:
            pt_where = "WHERE slug = ANY(%s)" if PET_TYPE_FOCUS else ""
            cur.execute(f"SELECT * FROM pet_types {pt_where} ORDER BY display_order ASC", [focus_slugs()] if PET_TYPE_FOCUS else [])
            pet_types = cur.fetchall()

            cur.execute(
                f"""
                SELECT c.*, pt.slug AS pet_slug, pt.name AS pet_name
                FROM categories c
                LEFT JOIN pet_types pt ON pt.id = c.pet_type_id
                {"WHERE pt.slug = ANY(%s)" if PET_TYPE_FOCUS else ""}
                ORDER BY c.display_order ASC
                """,
                [focus_slugs()] if PET_TYPE_FOCUS else [],
            )
            categories = cur.fetchall()

            cur.execute(
                f"""
                SELECT
                    mp.id, mp.name, mp.slug,
                    COALESCE(NULLIF(mp.image_url, ''), MIN(NULLIF(pv.image_url, ''))) AS image_url,
                    mp.tags, mp.is_featured,
                    b.name AS brand_name, pt.name AS pet_type_name, pt.slug AS pet_type_slug,
                    c.name AS category_name, c.slug AS category_slug,
                    MIN(sl.price_inr) AS min_price_inr,
                    MIN(pv.mrp_inr) AS min_mrp_inr,
                    COUNT(DISTINCT sl.shop_id) AS shop_count,
                    COUNT(DISTINCT pv.id) AS variant_count
                FROM master_products mp
                JOIN brands b ON b.id = mp.brand_id
                JOIN pet_types pt ON pt.id = mp.pet_type_id
                JOIN categories c ON c.id = mp.category_id
                JOIN product_variants pv ON pv.master_product_id = mp.id AND pv.is_active = TRUE
                LEFT JOIN shop_listings sl ON sl.variant_id = pv.id AND sl.is_active = TRUE AND sl.stock_qty > 0
                    {"AND sl.shop_id = %s" if shop_id else ""}
                WHERE mp.is_active = TRUE
                  AND (mp.specifications_json -> '_low_confidence' ? 'product') IS NOT TRUE
                  {"AND pt.slug = ANY(%s)" if PET_TYPE_FOCUS else ""}
                GROUP BY mp.id, b.name, pt.name, pt.slug, c.name, c.slug
                HAVING COUNT(DISTINCT sl.shop_id) > 0
                ORDER BY mp.is_featured DESC, mp.id ASC
                LIMIT 12
                """,
                ([shop_id] if shop_id else []) + ([focus_slugs()] if PET_TYPE_FOCUS else []),
            )
            featured_products = cur.fetchall()

            cur.execute(
                f"SELECT * FROM shops WHERE status = 'approved' {'AND id = %s' if shop_id else ''} ORDER BY rating DESC",
                [shop_id] if shop_id else [],
            )
            enriched_shops = _enrich_shops(cur, cur.fetchall(), lat, lng, pincode)

            cur.execute(f"SELECT * FROM services {'WHERE FALSE' if shop_id else ''} ORDER BY rating DESC LIMIT 4")
            services = cur.fetchall()
            for sv in services:
                sv["distance_km"] = calc_distance_km(lat, lng, float(sv["latitude"]), float(sv["longitude"]))

            payload = {
                "pet_types": pet_types,
                "categories": categories,
                "featured_products": featured_products,
                "shops": enriched_shops,
                "featured_services": services,
            }
            cache.set(cache_key, payload, ttl=120)
            return payload


def _csv_list(value: Optional[str]) -> list:
    return [s.strip() for s in (value or "").split(",") if s.strip()]


def _search_term_patterns(q: str) -> list:
    """Split a free-text query into AND-matched LIKE patterns (one per term).

    "%"/"_" are escaped so user input can't act as wildcards; capped so a
    pasted paragraph can't explode the WHERE clause."""
    patterns = []
    for term in re.split(r"\s+", (q or "").strip().lower()):
        term = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        if term:
            patterns.append(f"%{term}%")
    return patterns[:8]


@router.get("/storefront/products")
def list_products(
    pet: Optional[str] = None,
    category: Optional[str] = None,
    subcategory: Optional[str] = None,
    brand: Optional[str] = None,
    tag: Optional[str] = None,
    tags: Optional[str] = None,
    life_stage: Optional[str] = None,
    breed_size: Optional[str] = None,
    diet: Optional[str] = None,
    concern: Optional[str] = None,
    pack_size: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_discount: Optional[float] = None,
    in_stock: bool = False,
    deliverable_only: bool = False,
    q: Optional[str] = None,
    shop_id: Optional[int] = None,
    variant_view: bool = False,
    lat: float = Query(9.9252),
    lng: float = Query(78.1490),
    pincode: str = Query(""),
    sort: str = "featured",
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=60),
):
    cache_key = (
        f"storefront:products:{pet}:{category}:{subcategory}:{brand}:{tag}:{tags}"
        f":{life_stage}:{breed_size}:{diet}:{concern}:{pack_size}"
        f":{min_price}:{max_price}:{min_discount}:{in_stock}:{deliverable_only}"
        f":{q}:{shop_id}:{variant_view}:{round(lat, 2)}:{round(lng, 2)}:{pincode}:{sort}:{page}:{page_size}"
        f":{PET_TYPE_FOCUS}"
    )
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    with get_db() as conn:
        with conn.cursor() as cur:
            ensure_product_facet_schema()

            # If category is selected without pet, infer pet_slug so sibling categories are scoped cleanly
            effective_pet = pet
            if category and not effective_pet:
                cur.execute(
                    """
                    SELECT pt.slug FROM categories c
                    JOIN pet_types pt ON pt.id = c.pet_type_id
                    WHERE c.slug = %s
                    """,
                    (category,),
                )
                row = cur.fetchone()
                if row:
                    effective_pet = row["slug"]
            # "all" is an explicit request for every species (within the focus
            # set); without it, array order in PET_TYPE_FOCUS = priority and
            # slugs[0] is the primary species applied when nothing is picked.
            show_all_species = effective_pet == "all"
            if show_all_species:
                effective_pet = None
            if PET_TYPE_FOCUS:
                slugs = focus_slugs()
                if not show_all_species and effective_pet not in slugs:
                    effective_pet = slugs[0] if slugs else None

            brand_list = _csv_list(brand)
            tag_list = _csv_list(tags)
            if tag and tag.strip() and tag.strip() not in tag_list:
                tag_list.append(tag.strip())
            facet_selections = {
                ftype: _csv_list(param_value)
                for ftype, param_value in (
                    ("life_stage", life_stage),
                    ("breed_size", breed_size),
                    ("special_diet", diet),
                    ("concern", concern),
                )
            }
            pack_bands = _csv_list(pack_size)
            pack_pred = pack_size_predicate(pack_bands)

            # Scoped to a single shop's live listings (seller storefront view),
            # or restricted to shops that can deliver to the given locality.
            join_params: list = []
            sl_join = "LEFT JOIN shop_listings sl ON sl.variant_id = pv.id AND sl.is_active = TRUE AND sl.stock_qty > 0"
            if shop_id is not None:
                sl_join += " AND sl.shop_id = %s"
                join_params.append(shop_id)
            elif deliverable_only:
                cur.execute("SELECT * FROM shops WHERE status = 'approved'")
                deliverable_ids = sorted(
                    s["id"]
                    for s in cur.fetchall()
                    if check_serviceability(cur, s, lat, lng, pincode)["deliverable"]
                )
                sl_join += " AND sl.shop_id = ANY(%s)"
                join_params.append(deliverable_ids or [-1])

            base_from = f"""
                FROM master_products mp
                JOIN brands b ON b.id = mp.brand_id
                JOIN pet_types pt ON pt.id = mp.pet_type_id
                JOIN categories c ON c.id = mp.category_id
                LEFT JOIN subcategories sc ON sc.id = mp.subcategory_id
                JOIN product_variants pv ON pv.master_product_id = mp.id AND pv.is_active = TRUE
                {sl_join}
            """

            def build_where(exclude=None):
                where = ["mp.is_active = TRUE", APPROVED_FILTER]
                params: list = []
                if effective_pet and exclude != "pet":
                    where.append("pt.slug = %s")
                    params.append(effective_pet)
                if category and exclude != "category":
                    where.append("c.slug = %s")
                    params.append(category)
                if subcategory and exclude != "subcategory":
                    where.append("sc.slug = %s")
                    params.append(subcategory)
                if brand_list and exclude != "brand":
                    where.append("b.slug = ANY(%s)")
                    params.append(brand_list)
                if tag_list and exclude != "tags":
                    where.append("mp.tags && %s::text[]")
                    params.append(tag_list)
                for ftype, vals in facet_selections.items():
                    if vals and exclude != ftype:
                        where.append(
                            "EXISTS (SELECT 1 FROM product_facets pf WHERE pf.master_product_id = mp.id "
                            "AND pf.facet_type = %s AND pf.facet_value = ANY(%s))"
                        )
                        params.extend([ftype, vals])
                if pack_pred and exclude != "pack_size":
                    where.append(
                        "EXISTS (SELECT 1 FROM product_variants pvb WHERE pvb.master_product_id = mp.id "
                        f"AND pvb.is_active = TRUE AND pvb.weight_grams > 0 AND ({pack_pred}))"
                    )
                if q and exclude != "q":
                    # Multi-term search: every term must match (AND) somewhere —
                    # product/brand/category/subcategory/pet-type names, tags, or
                    # a variant's label/SKU. Terms are compared space-insensitively
                    # on the text fields so "10kg" matches variant label "10 kg".
                    for like in _search_term_patterns(q):
                        where.append(
                            "(replace(lower(mp.name), ' ', '') LIKE %s"
                            " OR replace(lower(b.name), ' ', '') LIKE %s"
                            " OR replace(lower(COALESCE(mp.description, '')), ' ', '') LIKE %s"
                            " OR c.name ILIKE %s OR COALESCE(sc.name, '') ILIKE %s OR pt.name ILIKE %s"
                            " OR EXISTS (SELECT 1 FROM unnest(mp.tags) tg WHERE tg ILIKE %s)"
                            " OR EXISTS (SELECT 1 FROM product_variants vs WHERE vs.master_product_id = mp.id"
                            "            AND (replace(lower(vs.label), ' ', '') LIKE %s OR vs.sku ILIKE %s)))"
                        )
                        params.extend([like] * 9)
                return where, params

            discount_expr = "(MIN(pv.mrp_inr) - MIN(sl.price_inr)) * 100.0 / NULLIF(MIN(pv.mrp_inr), 0)"

            def build_having():
                # Customers only see buyable products: require >=1 active
                # in-stock shop listing.
                having = ["COUNT(DISTINCT sl.shop_id) > 0"]
                having_params: list = []
                if min_price is not None:
                    having.append("MIN(sl.price_inr) >= %s")
                    having_params.append(min_price)
                if max_price is not None:
                    having.append("MIN(sl.price_inr) <= %s")
                    having_params.append(max_price)
                if min_discount is not None:
                    having.append(
                        "MIN(sl.price_inr) IS NOT NULL AND MIN(pv.mrp_inr) > 0 "
                        f"AND {discount_expr} >= %s"
                    )
                    having_params.append(min_discount)
                return having, having_params

            having, having_params = build_having()
            having_sql = f"HAVING {' AND '.join(having)}" if having else ""

            # variant_view: one card per sellable variant (Amazon-style)
            # instead of one per master product. Facet counts stay
            # product-level via facet_query's own GROUP BY mp.id.
            if variant_view:
                img_col = "COALESCE(NULLIF(pv.image_url, ''), NULLIF(mp.image_url, ''))"
                name_col = "COALESCE(pv.display_name, mp.name)"
                variant_cols = ", pv.id AS variant_id, pv.label AS variant_label, pv.weight_grams"
                group_cols = "mp.id, pv.id, pv.label, pv.image_url, pv.weight_grams, pv.display_name, b.name, b.slug, pt.name, pt.slug, c.name, c.slug, sc.name, sc.slug"
            else:
                img_col = "COALESCE(NULLIF(mp.image_url, ''), MIN(NULLIF(pv.image_url, '')))"
                name_col = "mp.name"
                variant_cols = ""
                group_cols = "mp.id, b.name, b.slug, pt.name, pt.slug, c.name, c.slug, sc.name, sc.slug"

            def facet_query(dim_col, dim_from, dim_label_cols, dim_alias, exclude, scope_where="", scope_params=None):
                """Disjunctive facet counts: all filters applied except `exclude`'s own dimension.

                Returns rows of dim metadata + product_count keyed on the dim's id column.
                """
                w, p = build_where(exclude)
                cur.execute(
                    f"""
                    SELECT {dim_label_cols}, COALESCE(t.product_count, 0) AS product_count
                    FROM {dim_from}
                    LEFT JOIN (
                        SELECT g.{dim_col} AS dim_id, COUNT(*) AS product_count FROM (
                            SELECT mp.id, mp.{dim_col}
                            {base_from}
                            WHERE {' AND '.join(w)}
                            GROUP BY mp.id
                            {having_sql}
                        ) g GROUP BY g.{dim_col}
                    ) t ON t.dim_id = {dim_alias}.id
                    {f'WHERE {scope_where}' if scope_where else ''}
                    """,
                    join_params + p + having_params + (scope_params or []),
                )
                return cur.fetchall()

            # ---- total + page of products ----
            where, params = build_where()

            cur.execute(
                f"""
                SELECT COUNT(*) AS cnt FROM (
                    SELECT mp.id
                    {base_from}
                    WHERE {' AND '.join(where)}
                    GROUP BY {group_cols}
                    {having_sql}
                ) t
                """,
                join_params + params + having_params,
            )
            total = cur.fetchone()["cnt"]

            order_sql = "mp.is_featured DESC, mp.id ASC"
            oi_join = ""
            if sort == "price_asc":
                order_sql = "MIN(sl.price_inr) ASC NULLS LAST"
            elif sort == "price_desc":
                order_sql = "MIN(sl.price_inr) DESC NULLS LAST"
            elif sort == "newest":
                order_sql = "mp.created_at DESC, mp.id DESC"
            elif sort == "discount":
                order_sql = "discount_pct DESC NULLS LAST, mp.is_featured DESC, mp.id ASC"
            elif sort == "popular":
                # Popularity counts orders across all historical listings, not
                # just listings currently in stock.
                oi_join = (
                    "LEFT JOIN shop_listings sl_hist ON sl_hist.variant_id = pv.id "
                    "LEFT JOIN order_items oi ON oi.shop_listing_id = sl_hist.id"
                )
                order_sql = "COUNT(DISTINCT oi.order_id) DESC, mp.is_featured DESC, mp.id ASC"

            cur.execute(
                f"""
                SELECT
                    mp.id, {name_col} AS name, mp.slug, mp.description,
                    {img_col} AS image_url{variant_cols},
                    mp.tags, mp.is_featured,
                    b.name AS brand_name, b.slug AS brand_slug,
                    pt.name AS pet_type_name, pt.slug AS pet_type_slug,
                    c.name AS category_name, c.slug AS category_slug,
                    sc.name AS subcategory_name, sc.slug AS subcategory_slug,
                    MIN(sl.price_inr) AS min_price_inr,
                    MAX(sl.price_inr) AS max_price_inr,
                    MIN(pv.mrp_inr) AS min_mrp_inr,
                    CASE WHEN MIN(pv.mrp_inr) > 0 AND MIN(sl.price_inr) IS NOT NULL
                              AND MIN(sl.price_inr) < MIN(pv.mrp_inr)
                         THEN ROUND({discount_expr})::int ELSE 0 END AS discount_pct,
                    COUNT(DISTINCT sl.shop_id) AS shop_count,
                    COUNT(DISTINCT pv.id) AS variant_count
                {base_from}
                {oi_join}
                WHERE {' AND '.join(where)}
                GROUP BY {group_cols}
                {having_sql}
                ORDER BY {order_sql}
                LIMIT %s OFFSET %s
                """,
                [*join_params, *params, *having_params, page_size, (page - 1) * page_size],
            )
            products = cur.fetchall()

            # ---- semantic fill (hybrid search): free/open-source embeddings
            # rank near-matches after the keyword hits. Only for the default
            # "featured" sort so price/discount ordering stays strict; facet
            # counts stay keyword-based. Degrades silently to keyword-only when
            # the embedder or pgvector is unavailable.
            kw_total = total
            semantic_count = 0
            if (
                q
                and sort == "featured"
                and semantic_enabled()
                and ensure_product_embedding_schema()
            ):
                qvec = embed_query(q)
                if qvec:
                    sem_ids = semantic_candidates(cur, qvec)
                    if sem_ids:
                        # Semantic candidates must satisfy every non-q filter
                        # (pet, category, facets, price, stock).
                        nw, np_ = build_where("q")
                        cur.execute(
                            f"""
                            SELECT mp.id
                            {base_from}
                            WHERE {' AND '.join(nw)} AND mp.id = ANY(%s)
                            GROUP BY mp.id
                            {having_sql}
                            """,
                            join_params + np_ + [sem_ids] + having_params,
                        )
                        eligible = {r["id"] for r in cur.fetchall()}
                        # Full keyword id set so semantic extras never duplicate
                        # a keyword hit on another page.
                        cur.execute(
                            f"""
                            SELECT mp.id
                            {base_from}
                            WHERE {' AND '.join(where)}
                            GROUP BY mp.id
                            {having_sql}
                            """,
                            join_params + params + having_params,
                        )
                        kw_ids = {r["id"] for r in cur.fetchall()}
                        extras = [i for i in sem_ids if i in eligible and i not in kw_ids]
                        semantic_count = len(extras)
                        total = kw_total + semantic_count
                        fill = extras[
                            max(0, (page - 1) * page_size - kw_total) : max(0, page * page_size - kw_total)
                        ]
                        if fill:
                            cur.execute(
                                f"""
                                SELECT
                                    mp.id, {name_col} AS name, mp.slug, mp.description,
                                    {img_col} AS image_url{variant_cols},
                                    mp.tags, mp.is_featured,
                                    b.name AS brand_name, b.slug AS brand_slug,
                                    pt.name AS pet_type_name, pt.slug AS pet_type_slug,
                                    c.name AS category_name, c.slug AS category_slug,
                                    sc.name AS subcategory_name, sc.slug AS subcategory_slug,
                                    MIN(sl.price_inr) AS min_price_inr,
                                    MAX(sl.price_inr) AS max_price_inr,
                                    MIN(pv.mrp_inr) AS min_mrp_inr,
                                    CASE WHEN MIN(pv.mrp_inr) > 0 AND MIN(sl.price_inr) IS NOT NULL
                                              AND MIN(sl.price_inr) < MIN(pv.mrp_inr)
                                         THEN ROUND({discount_expr})::int ELSE 0 END AS discount_pct,
                                    COUNT(DISTINCT sl.shop_id) AS shop_count,
                                    COUNT(DISTINCT pv.id) AS variant_count
                                {base_from}
                                WHERE mp.id = ANY(%s)
                                GROUP BY {group_cols}
                                {having_sql}
                                ORDER BY array_position(%s::int[], mp.id)
                                """,
                                join_params + [fill] + having_params + [fill],
                            )
                            for r in cur.fetchall():
                                r["semantic"] = True
                                products.append(r)

            # ---- disjunctive facets: counts ignore their own dimension's selection ----
            pet_types = facet_query(
                "pet_type_id", "pet_types pt", "pt.*", "pt", "pet",
                "pt.slug = ANY(%s)" if PET_TYPE_FOCUS else "", [focus_slugs()] if PET_TYPE_FOCUS else [],
            )
            pet_types.sort(key=lambda r: r["display_order"])

            categories = facet_query(
                "category_id", "categories c JOIN pet_types pt ON pt.id = c.pet_type_id",
                "c.*, pt.slug AS pet_type_slug", "c", "category",
                "pt.slug = %s" if effective_pet else "", [effective_pet] if effective_pet else [],
            )
            categories.sort(key=lambda r: r["display_order"])

            subcategories = []
            if category:
                subcategories = facet_query(
                    "subcategory_id", "subcategories sc",
                    "sc.*", "sc", "subcategory",
                    "sc.category_id = (SELECT id FROM categories WHERE slug = %s)", [category],
                )
                subcategories.sort(key=lambda r: r["name"])

            brands = [
                b for b in facet_query("brand_id", "brands b", "b.*", "b", "brand")
                if b["product_count"] > 0
            ]
            brands.sort(key=lambda r: (-r["product_count"], r["name"]))

            # Tags facet (multi-valued): unnest in the inner query.
            tw, tp = build_where("tags")
            cur.execute(
                f"""
                SELECT tag_name, COUNT(*) AS product_count FROM (
                    SELECT mp.id, tag.tag_name
                    {base_from}
                    CROSS JOIN LATERAL unnest(mp.tags) AS tag(tag_name)
                    WHERE {' AND '.join(tw)}
                    GROUP BY mp.id, tag.tag_name
                    {having_sql}
                ) t
                GROUP BY tag_name
                ORDER BY product_count DESC, tag_name ASC
                LIMIT 30
                """,
                join_params + tp + having_params,
            )
            tags_rows = cur.fetchall()

            # Typed facet groups — each excludes only its own group's selection.
            facet_groups = {}
            for ftype in ("life_stage", "breed_size", "special_diet", "concern"):
                fw, fp = build_where(ftype)
                cur.execute(
                    f"""
                    SELECT t.facet_value AS value, COUNT(*) AS product_count FROM (
                        SELECT mp.id, pf.facet_value
                        {base_from}
                        JOIN product_facets pf ON pf.master_product_id = mp.id AND pf.facet_type = %s
                        WHERE {' AND '.join(fw)}
                        GROUP BY mp.id, pf.facet_value
                        {having_sql}
                    ) t
                    GROUP BY t.facet_value
                    ORDER BY product_count DESC, t.facet_value ASC
                    """,
                    join_params + [ftype] + fp + having_params,
                )
                facet_groups[ftype] = cur.fetchall()

            # Pack-size bands derived from variant weights.
            pw, pp = build_where("pack_size")
            cur.execute(
                f"""
                SELECT band, COUNT(DISTINCT t.id) AS product_count FROM (
                    SELECT mp.id, {pack_size_case_sql()} AS band
                    {base_from}
                    WHERE {' AND '.join(pw)} AND pv.weight_grams > 0
                    GROUP BY mp.id, {pack_size_case_sql()}
                    {having_sql}
                ) t
                GROUP BY band
                """,
                join_params + pp + having_params,
            )
            band_counts = {r["band"]: r["product_count"] for r in cur.fetchall()}
            pack_sizes = [
                {"band": b["band"], "label": b["label"], "product_count": band_counts.get(b["band"], 0)}
                for b in pack_size_bands()
            ]

            # Global price range over the filtered set (for slider/presets).
            cur.execute(
                f"""
                SELECT MIN(t.lo) AS min_price, MAX(t.hi) AS max_price FROM (
                    SELECT mp.id, MIN(sl.price_inr) AS lo, MAX(sl.price_inr) AS hi
                    {base_from}
                    WHERE {' AND '.join(where)}
                    GROUP BY mp.id
                    {having_sql}
                ) t
                """,
                join_params + params + having_params,
            )
            price_range = cur.fetchone()

            # Single-seller view (shop subdomain or ?shop_id=): attach the
            # shop's cheapest in-stock listing per product so cards can offer
            # one-tap Add to Cart without opening the detail page.
            attach_shop_offers(cur, products, shop_id, lat, lng, pincode, variant_level=variant_view)

            payload = {
                "products": products,
                "total": total,
                "semantic_count": semantic_count,
                "page": page,
                "page_size": page_size,
                "effective_pet": effective_pet,
                "filters": {
                    "pet_types": pet_types,
                    "categories": categories,
                    "subcategories": subcategories,
                    "brands": brands,
                    "tags": tags_rows,
                    "facet_groups": facet_groups,
                    "pack_sizes": pack_sizes,
                    "price_range": {
                        "min": float(price_range["min_price"]) if price_range["min_price"] is not None else None,
                        "max": float(price_range["max_price"]) if price_range["max_price"] is not None else None,
                    },
                },
            }
            cache.set(cache_key, payload, ttl=120)
            return payload


@router.get("/storefront/products/{slug}")
def product_detail(
    slug: str,
    lat: float = Query(9.9252),
    lng: float = Query(78.1490),
    pincode: str = Query(""),
    shop_id: Optional[int] = None,
    user: Optional[dict] = Depends(get_optional_user),
):
    # Preferred shop (P4) re-ranks offers after the cache — the cached payload
    # itself stays user-agnostic.
    preferred_shop_id: Optional[int] = None
    if user:
        with get_db() as _conn:
            ensure_location_tables(_conn)
            with _conn.cursor() as _cur:
                preferred_shop_id = _preferred_shop_id(_cur, user["id"])
    cache_key = f"storefront:product:{slug}:{round(lat, 2)}:{round(lng, 2)}:{pincode}:{PET_TYPE_FOCUS}:{shop_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return prefer_shop(cached, preferred_shop_id)
    with get_db() as conn:
        ensure_variant_image_schema(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT mp.*, b.name AS brand_name, pt.name AS pet_type_name, pt.slug AS pet_type_slug,
                       c.name AS category_name, c.slug AS category_slug
                FROM master_products mp
                JOIN brands b ON b.id = mp.brand_id
                JOIN pet_types pt ON pt.id = mp.pet_type_id
                JOIN categories c ON c.id = mp.category_id
                WHERE mp.slug = %s AND mp.is_active = TRUE
                  AND (mp.specifications_json -> '_low_confidence' ? 'product') IS NOT TRUE
                """,
                (slug,),
            )
            product = cur.fetchone()
            if not product or (PET_TYPE_FOCUS and product["pet_type_slug"] not in focus_slugs()):
                raise HTTPException(status_code=404, detail="Product not found")

            cur.execute(
                "SELECT * FROM product_variants WHERE master_product_id = %s AND is_active = TRUE ORDER BY weight_grams ASC",
                (product["id"],),
            )
            variants = cur.fetchall()

            cur.execute(
                """
                SELECT image_url, alt_text, is_primary, sort_order
                FROM product_images
                WHERE master_product_id = %s
                ORDER BY is_primary DESC, sort_order, id
                """,
                (product["id"],),
            )
            gallery = cur.fetchall()

            enriched_variants = []
            for v in variants:
                cur.execute(
                    f"""
                    SELECT sl.id AS listing_id, sl.price_inr, sl.stock_qty, sl.low_stock_threshold,
                           s.id AS shop_id, s.name AS shop_name, s.slug AS shop_slug, s.locality, s.address,
                           s.pincode, s.latitude, s.longitude, s.rating, s.review_count,
                           s.max_delivery_km, s.free_delivery_above_inr, s.phone
                    FROM shop_listings sl
                    JOIN shops s ON s.id = sl.shop_id
                    WHERE sl.variant_id = %s AND sl.is_active = TRUE AND s.status = 'approved'
                    {'AND sl.shop_id = %s' if shop_id else ''}
                    ORDER BY sl.price_inr ASC
                    """,
                    (v["id"], shop_id) if shop_id else (v["id"],),
                )
                offers = []
                for row in cur.fetchall():
                    shop_row = {"id": row["shop_id"], "name": row["shop_name"], "status": "approved",
                                "latitude": row["latitude"], "longitude": row["longitude"],
                                "max_delivery_km": row["max_delivery_km"],
                                "free_delivery_above_inr": row["free_delivery_above_inr"]}
                    res = check_serviceability(
                        cur, shop_row, lat, lng, pincode, order_subtotal=float(row["price_inr"])
                    )
                    dist = res["distance_km"]
                    offer = dict(row)
                    offer["distance_km"] = dist
                    offer["delivery"] = {
                        "can_deliver": res["deliverable"],
                        "distance_km": dist,
                        "delivery_charge_inr": res["delivery_fee_inr"],
                        "estimated_time": res["estimated_time"],
                        "reason": res["reason"],
                        "below_min_order": res.get("below_min_order", False),
                        "min_order_inr": res.get("min_order_inr", 0),
                        "max_delivery_km": float(row["max_delivery_km"]),
                        "free_delivery_above_inr": float(row["free_delivery_above_inr"]),
                    }
                    offer["stock_status"] = (
                        "out_of_stock"
                        if row["stock_qty"] <= 0
                        else ("low_stock" if row["stock_qty"] <= row["low_stock_threshold"] else "in_stock")
                    )
                    offers.append(offer)
                # P2 ranking: preferred > fulfillable > distance > rating > landed price.
                # Price is never the primary sort — no sticker-price leaderboard.
                offers = rank_offers(offers)
                v_copy = dict(v)
                v_copy["offers"] = offers
                enriched_variants.append(v_copy)

            if not product["image_url"]:
                fallback_img = next(
                    (
                        u
                        for u in [
                            *(g["image_url"] for g in gallery),
                            *(v["image_url"] for v in variants),
                        ]
                        if u
                    ),
                    None,
                )
                if fallback_img:
                    product = dict(product)
                    product["image_url"] = fallback_img

            payload = {"product": product, "variants": enriched_variants, "images": gallery}
            cache.set(cache_key, payload, ttl=90)
            return prefer_shop(payload, preferred_shop_id)


SERVICE_TYPE_FLAG_COL = {
    "grooming": "offers_grooming",
    "hostel": "offers_hostel",
    "boarding": "offers_hostel",
    "vet": "offers_vet",
    "training": "offers_training",
    "mating": "offers_mating",
}


def packages_for_enabled_types(packages: list, shop_row: dict) -> list:
    """Drop packages under capabilities the shop has disabled, so the "all"
    services view can't surface e.g. vet variants when offers_vet is off."""
    return [
        p for p in packages
        if shop_row.get(SERVICE_TYPE_FLAG_COL.get(p["service_type"], ""), False)
    ]


@router.get("/storefront/services")
def list_services(
    pet: Optional[str] = None,
    service_type: Optional[str] = None,
    q: Optional[str] = None,
    lat: float = Query(9.9252),
    lng: float = Query(78.1490),
    shop_id: Optional[int] = None,
):
    cache_key = f"storefront:services:{pet}:{service_type}:{q}:{round(lat, 2)}:{round(lng, 2)}:{PET_TYPE_FOCUS}:{shop_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    """Return ONLY registered & verified shops that opted into Grooming, Hostel, Vet, or Training."""
    pet_slug_to_label = {
        "dogs": "Dogs",
        "cats": "Cats",
        "birds": "Birds",
        "fish": "Fish & Aquatics",
        "small-pets": "Small Pets",
    }
    type_flag_col = SERVICE_TYPE_FLAG_COL
    norm_type = "hostel" if service_type == "boarding" else service_type
    pet_label = pet_slug_to_label.get(pet or "", None)

    with get_db() as conn:
        with conn.cursor() as cur:
            allowed_service_pets = service_pet_types(cur) or []
            allowed_labels = [t["name"] for t in allowed_service_pets]
            if PET_TYPE_FOCUS:
                match = next((t for t in allowed_service_pets if t["slug"] == pet), None)
                pet_label = match["name"] if match else None
            where = [
                "s.status = 'approved'",
                "(s.offers_grooming = TRUE OR s.offers_hostel = TRUE OR s.offers_vet = TRUE OR s.offers_training = TRUE OR s.offers_mating = TRUE)",
            ]
            params: list = []
            if norm_type and norm_type != "all" and norm_type in type_flag_col:
                where.append(f"s.{type_flag_col[norm_type]} = TRUE")
            if shop_id:
                where.append("s.id = %s")
                params.append(shop_id)
            if q:
                where.append("(s.name ILIKE %s OR s.locality ILIKE %s OR s.vet_specialization ILIKE %s)")
                like = f"%{q}%"
                params.extend([like, like, like])

            cur.execute(
                f"SELECT * FROM shops s WHERE {' AND '.join(where)} ORDER BY s.rating DESC, s.id ASC",
                params,
            )
            shops = cur.fetchall()

            results = []
            for s in shops:
                pkg_where = ["shop_id = %s", "is_active = TRUE"]
                pkg_params: list = [s["id"]]
                if norm_type and norm_type != "all":
                    pkg_where.append("service_type = %s")
                    pkg_params.append(norm_type)
                if pet_label:
                    pkg_where.append("%s = ANY(pet_types)")
                    pkg_params.append(pet_label)
                elif allowed_labels:
                    pkg_where.append("pet_types && %s::text[]")
                    pkg_params.append(allowed_labels)

                cur.execute(
                    f"SELECT * FROM shop_service_packages WHERE {' AND '.join(pkg_where)} ORDER BY service_type, price_inr ASC",
                    pkg_params,
                )
                packages = cur.fetchall()
                packages = packages_for_enabled_types(packages, s)
                if not packages:
                    continue

                dist = calc_distance_km(lat, lng, float(s["latitude"]), float(s["longitude"]))
                per_km = float(s.get("pickup_drop_per_km_inr") or 0)
                active_types = sorted(list({p["service_type"] for p in packages}))
                primary_type = norm_type if (norm_type and norm_type != "all") else active_types[0]

                # Pickup & Drop applies specifically to Grooming and Pet Hostel
                pickup_available = False
                if primary_type == "grooming" and s.get("grooming_pickup_drop"):
                    pickup_available = True
                elif primary_type == "hostel" and s.get("hostel_pickup_drop"):
                    pickup_available = True
                elif (not norm_type or norm_type == "all") and (s.get("grooming_pickup_drop") or s.get("hostel_pickup_drop")):
                    pickup_available = True

                pickup_one_way = round(dist * per_km) if pickup_available else 0
                pickup_roundtrip = round(dist * 2 * per_km) if pickup_available else 0

                results.append({
                    "id": s["id"],
                    "shop_id": s["id"],
                    "name": s["name"],
                    "slug": s["slug"],
                    "service_type": primary_type,
                    "service_types": active_types,
                    "locality": s["locality"],
                    "address": s["address"],
                    "pincode": s["pincode"],
                    "phone": s["phone"],
                    "rating": float(s["rating"] or 4.8),
                    "review_count": int(s.get("review_count") or 0),
                    "is_verified": bool(s.get("is_verified", True)),
                    "vet_specialization": s.get("vet_specialization") or "",
                    "offers_products": bool(s.get("offers_products", True)),
                    "offers_grooming": bool(s.get("offers_grooming", False)),
                    "offers_hostel": bool(s.get("offers_hostel", False)),
                    "offers_vet": bool(s.get("offers_vet", False)),
                    "offers_training": bool(s.get("offers_training", False)),
                    "offers_mating": bool(s.get("offers_mating", False)),
                    "grooming_pickup_drop": bool(s.get("grooming_pickup_drop", False)),
                    "hostel_pickup_drop": bool(s.get("hostel_pickup_drop", False)),
                    "pickup_drop_available": pickup_available,
                    "pickup_drop_per_km_inr": per_km,
                    "pickup_drop_one_way_inr": pickup_one_way,
                    "pickup_drop_roundtrip_inr": pickup_roundtrip,
                    "distance_km": dist,
                    "latitude": float(s["latitude"]),
                    "longitude": float(s["longitude"]),
                    "image_url": s.get("image_url") or "/images/services-grooming-banner.jpg",
                    "starting_price_inr": (
                        float(min(p["price_inr"] for p in packages if not p.get("price_on_request")))
                        if any(not p.get("price_on_request") for p in packages) else None
                    ),
                    "packages": packages,
                })

            results.sort(key=lambda x: x["distance_km"])

            svc_slugs = service_pet_slugs()
            cur.execute(
                f"SELECT * FROM pet_types {'WHERE slug = ANY(%s)' if svc_slugs else ''} ORDER BY display_order",
                [svc_slugs] if svc_slugs else [],
            )
            pet_types = cur.fetchall()
            payload = {"services": results, "pet_types": pet_types}
            cache.set(cache_key, payload, ttl=90)
            return payload


class ServiceBookingCreate(BaseModel):
    shop_id: int
    package_id: int
    addon_package_ids: list[int] = []  # extra services in the same appointment
    pet_type: str = "Dogs"
    pet_name: str = ""
    pet_weight_kg: Optional[float] = None
    booking_date: date
    time_slot: str
    include_pickup_drop: bool = False
    customer_phone: str
    customer_address: str = ""
    lat: float = 9.9252
    lng: float = 78.1490
    notes: str = ""


def resolve_booking_price(pkg: dict, pet_weight_kg) -> tuple[float, str]:
    """Effective (package_price_inr, band_label) for a booking.

    weight_band packages resolve the declared pet weight against the shop's
    price matrix; hourly stores the per-hour rate (final bill set at service
    completion); flat uses the package price.
    """
    if pkg.get("pricing_mode") == "weight_band":
        if pet_weight_kg is None or float(pet_weight_kg) <= 0:
            raise HTTPException(status_code=400, detail="Pet weight is required for this service's pricing")
        band = resolve_band(pkg.get("price_bands") or [], float(pet_weight_kg))
        if not band:
            raise HTTPException(status_code=400, detail="Pet weight is outside this service's price bands")
        return float(band["price_inr"]), band["label"]
    if pkg.get("pricing_mode") == "hourly":
        return float(pkg["price_inr"]), "per hour"
    return float(pkg["price_inr"]), ""


@router.post("/services/bookings")
def create_service_booking(body: ServiceBookingCreate, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        ensure_service_pricing_schema(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM shops WHERE id = %s AND status = 'approved'", (body.shop_id,))
            shop = cur.fetchone()
            if not shop:
                raise HTTPException(status_code=404, detail="Registered shop not found")

            cur.execute(
                "SELECT * FROM shop_service_packages WHERE id = %s AND shop_id = %s AND is_active = TRUE",
                (body.package_id, body.shop_id),
            )
            pkg = cur.fetchone()
            if not pkg:
                raise HTTPException(status_code=404, detail="Service package not found")

            dist = calc_distance_km(body.lat, body.lng, float(shop["latitude"]), float(shop["longitude"]))
            per_km = float(shop.get("pickup_drop_per_km_inr") or 0)
            pickup_allowed = (
                (pkg["service_type"] == "grooming" and bool(shop.get("grooming_pickup_drop")))
                or (pkg["service_type"] == "hostel" and bool(shop.get("hostel_pickup_drop")))
            )
            include_pickup = bool(body.include_pickup_drop and pickup_allowed)
            pickup_fee = round(dist * 2 * per_km) if include_pickup else 0
            pkg_price, band_label = resolve_booking_price(pkg, body.pet_weight_kg)

            # Add-on services: same shop, active, deduped, excluding the
            # primary package. The one declared pet weight drives band
            # resolution for every weight-banded service in the selection.
            addon_ids = [i for i in dict.fromkeys(body.addon_package_ids) if i != body.package_id]
            addons = []
            if addon_ids:
                cur.execute(
                    "SELECT * FROM shop_service_packages WHERE id = ANY(%s) AND shop_id = %s AND is_active = TRUE",
                    (addon_ids, body.shop_id),
                )
                addons = cur.fetchall()
                if len(addons) != len(addon_ids):
                    raise HTTPException(status_code=400, detail="One or more add-on services are unavailable")
            addon_rows = [
                (a, *resolve_booking_price(a, body.pet_weight_kg))
                for a in addons
            ]
            total_inr = pkg_price + sum(p for _, p, _ in addon_rows) + pickup_fee
            booking_number = f"PBS-2026-{random.randint(1000, 9999)}"

            cur.execute(
                """
                INSERT INTO service_bookings (
                    booking_number, customer_user_id, shop_id, package_id,
                    service_type, variant_name, pet_type, pet_name,
                    booking_date, time_slot, include_pickup_drop, distance_km,
                    package_price_inr, pickup_drop_fee_inr, pet_weight_kg, price_band_label, total_inr,
                    customer_phone, customer_address, notes, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'requested')
                RETURNING *
                """,
                (
                    booking_number,
                    user["id"],
                    shop["id"],
                    pkg["id"],
                    pkg["service_type"],
                    pkg["variant_name"],
                    body.pet_type.strip() or "Dogs",
                    body.pet_name.strip(),
                    body.booking_date,
                    body.time_slot.strip(),
                    include_pickup,
                    dist,
                    pkg_price,
                    pickup_fee,
                    body.pet_weight_kg,
                    band_label,
                    total_inr,
                    body.customer_phone.strip(),
                    body.customer_address.strip(),
                    body.notes.strip(),
                ),
            )
            booking = cur.fetchone()
            for i, (a, a_price, a_band) in enumerate(addon_rows):
                cur.execute(
                    """
                    INSERT INTO service_booking_items
                        (booking_id, package_id, service_type, variant_name, pet_weight_kg, price_band_label, price_inr, sort_order)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (booking["id"], a["id"], a["service_type"], a["variant_name"], body.pet_weight_kg, a_band, a_price, i),
                )
            booking["addons"] = [
                {"package_id": a["id"], "service_type": a["service_type"], "variant_name": a["variant_name"],
                 "price_band_label": a_band, "price_inr": a_price}
                for a, a_price, a_band in addon_rows
            ]
            events.notify(cur, events.shop_topic(shop["id"]))
            conn.commit()
            booking["shop_name"] = shop["name"]
            booking["shop_locality"] = shop["locality"]
            booking["shop_phone"] = shop["phone"]
            return {"booking": booking}


@router.get("/services/bookings/my")
def my_service_bookings(user: dict = Depends(get_current_user)):
    with get_db() as conn:
        ensure_service_pricing_schema(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT sb.*, s.name AS shop_name, s.locality AS shop_locality, s.phone AS shop_phone,
                    COALESCE((
                        SELECT json_agg(json_build_object(
                            'package_id', i.package_id, 'service_type', i.service_type,
                            'variant_name', i.variant_name, 'price_band_label', i.price_band_label,
                            'price_inr', i.price_inr
                        ) ORDER BY i.sort_order, i.id)
                        FROM service_booking_items i WHERE i.booking_id = sb.id
                    ), '[]'::json) AS addons
                FROM service_bookings sb
                JOIN shops s ON s.id = sb.shop_id
                WHERE sb.customer_user_id = %s
                ORDER BY sb.created_at DESC
                """,
                (user["id"],),
            )
            return {"bookings": cur.fetchall()}


# =============================================================================
# COD CHECKOUT & ORDER TRACKING
# =============================================================================
class CartItemIn(BaseModel):
    listing_id: int
    quantity: int


class CheckoutRequest(BaseModel):
    items: list[CartItemIn]
    delivery_address: str
    delivery_locality: str
    delivery_pincode: str = ""
    customer_phone: str
    lat: float
    lng: float
    notes: str = ""
    # P5: per-shop promo codes, keyed by shop_id — a multi-shop cart can apply
    # one coupon per shop group.
    coupons: dict[str, str] = {}


@router.get("/storefront/coupons/validate")
def validate_coupon(
    shop_id: int = Query(...),
    code: str = Query("", max_length=40),
    subtotal: float = Query(0, ge=0),
):
    """Preview a shop coupon for the cart UI — same rules as checkout."""
    with get_db() as conn:
        ensure_location_tables(conn)
        with conn.cursor() as cur:
            row = lookup_coupon(cur, shop_id, code)
            err = coupon_error(row, subtotal)
            return {
                "code": normalize_code(code),
                "valid": err is None,
                "reason": err,
                "discount_inr": 0 if err else coupon_discount(row, subtotal),
            }


@router.post("/orders")
def create_cod_order(body: CheckoutRequest, user: dict = Depends(get_current_user)):
    if not body.items:
        raise HTTPException(status_code=400, detail="Cart is empty")

    requested_quantities: dict[int, int] = {}
    for item in body.items:
        if item.quantity <= 0:
            raise HTTPException(status_code=400, detail="Quantity must be positive")
        requested_quantities[item.listing_id] = requested_quantities.get(item.listing_id, 0) + item.quantity

    with get_db() as conn:
        ensure_location_tables(conn)
        ensure_variant_image_schema(conn)
        with conn.cursor() as cur:
            # Group items by shop
            by_shop: dict[int, list[dict]] = {}
            for listing_id, quantity in sorted(requested_quantities.items()):
                cur.execute(
                    """
                    SELECT sl.*, pv.label AS variant_label, pv.id AS variant_id,
                           mp.name AS product_name, COALESCE(pv.image_url, mp.image_url) AS image_url,
                           s.name AS shop_name, s.latitude, s.longitude, s.max_delivery_km, s.free_delivery_above_inr
                    FROM shop_listings sl
                    JOIN product_variants pv ON pv.id = sl.variant_id
                    JOIN master_products mp ON mp.id = pv.master_product_id
                    JOIN shops s ON s.id = sl.shop_id
                    WHERE sl.id = %s AND sl.is_active = TRUE
                      AND (mp.specifications_json -> '_low_confidence' ? 'product') IS NOT TRUE
                    FOR UPDATE OF sl
                    """,
                    (listing_id,),
                )
                listing = cur.fetchone()
                if not listing:
                    raise HTTPException(status_code=404, detail=f"Listing {listing_id} unavailable")
                if listing["stock_qty"] < quantity:
                    raise HTTPException(
                        status_code=400,
                        detail=f"The requested quantity of {listing['product_name']} is unavailable at {listing['shop_name']}. Reduce the quantity or remove this item.",
                    )
                by_shop.setdefault(listing["shop_id"], []).append({"listing": listing, "qty": quantity})

            created_orders = []
            for shop_id, entries in by_shop.items():
                shop_info = entries[0]["listing"]
                subtotal = sum(float(e["listing"]["price_inr"]) * e["qty"] for e in entries)
                # Server-side serviceability re-validation: never trust the
                # frontend quote — checks enabled flag, mode, excluded and
                # serviceable pincodes, radius, and min order.
                res = serviceability_by_id(
                    cur, shop_id, body.lat, body.lng, body.delivery_pincode, order_subtotal=subtotal
                )
                if not res["deliverable"]:
                    raise HTTPException(
                        status_code=400,
                        detail=f"{shop_info['shop_name']}: {res['reason'] or 'does not deliver to this address'}",
                    )
                if res.get("below_min_order"):
                    raise HTTPException(status_code=400, detail=f"{shop_info['shop_name']}: {res['reason']}")
                dist = res["distance_km"]
                delivery_charge = float(res["delivery_fee_inr"] or 0)

                # P5: apply this shop's coupon against its item subtotal.
                coupon_code = normalize_code((body.coupons or {}).get(str(shop_id)))
                discount = 0.0
                if coupon_code:
                    coupon = lookup_coupon(cur, shop_id, coupon_code)
                    err = coupon_error(coupon, subtotal)
                    if err:
                        raise HTTPException(status_code=400, detail=f"{shop_info['shop_name']}: {err}")
                    discount = coupon_discount(coupon, subtotal)
                total = subtotal - discount + delivery_charge
                order_num = f"PB-2026-{random.randint(1100, 9999)}"

                cur.execute(
                    """
                    INSERT INTO orders
                        (order_number, customer_id, shop_id, status, payment_method, subtotal_inr, discount_inr, coupon_code, delivery_charge_inr, total_inr, distance_km,
                         delivery_address, delivery_locality, delivery_pincode, delivery_lat, delivery_lng, customer_phone, notes)
                    VALUES (%s, %s, %s, 'placed', 'COD', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *
                    """,
                    (
                        order_num, user["id"], shop_id, subtotal, discount, coupon_code or None, delivery_charge, total, dist,
                        body.delivery_address, body.delivery_locality, body.delivery_pincode, body.lat, body.lng,
                        body.customer_phone, body.notes,
                    ),
                )
                order_row = dict(cur.fetchone())
                order_row["shop_name"] = shop_info["shop_name"]

                for e in entries:
                    l = e["listing"]
                    qty = e["qty"]
                    line_total = float(l["price_inr"]) * qty
                    cur.execute(
                        """
                        INSERT INTO order_items (order_id, shop_listing_id, variant_id, product_name, variant_label, image_url, quantity, unit_price_inr, line_total_inr)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (order_row["id"], l["id"], l["variant_id"], l["product_name"], l["variant_label"], l["image_url"], qty, l["price_inr"], line_total),
                    )
                    new_qty = l["stock_qty"] - qty
                    cur.execute("UPDATE shop_listings SET stock_qty = %s, updated_at = NOW() WHERE id = %s", (new_qty, l["id"]))
                    cur.execute(
                        """
                        INSERT INTO stock_movements (shop_listing_id, shop_id, change_qty, previous_qty, new_qty, reason, note, created_by)
                        VALUES (%s, %s, %s, %s, %s, 'order_placed', %s, %s)
                        """,
                        (l["id"], shop_id, -qty, l["stock_qty"], new_qty, f"Order {order_num} (COD)", user["id"]),
                    )
                created_orders.append(order_row)

            for sid in by_shop:
                events.notify(cur, events.shop_topic(sid))
            events.notify(cur, events.ADMIN_TOPIC)
            events.notify(cur, events.ADMIN_TOPIC, "analytics")
            events.notify(cur, events.user_topic(user["id"]))
            conn.commit()
            return {"orders": created_orders, "message": "Cash on Delivery order placed successfully"}


@router.get("/orders/my")
def my_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(8, ge=1, le=50),
    user: dict = Depends(get_current_user),
):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM orders WHERE customer_id = %s", (user["id"],))
            total = cur.fetchone()["cnt"]
            cur.execute(
                f"""
                SELECT o.*, s.name AS shop_name, s.locality AS shop_locality, s.phone AS shop_phone, order_lines.items
                FROM orders o
                JOIN shops s ON s.id = o.shop_id
                {ORDER_ITEMS_JOIN}
                WHERE o.customer_id = %s
                ORDER BY o.created_at DESC
                LIMIT %s OFFSET %s
                """,
                (user["id"], page_size, (page - 1) * page_size),
            )
            orders = cur.fetchall()
            return {"orders": orders, "total": total, "page": page, "page_size": page_size}


@router.get("/events")
async def customer_events_stream(user: dict = Depends(get_current_user)):
    """Server-Sent Events stream for the signed-in customer. Emits
    `event: orders` whenever their orders change; clients should re-fetch
    GET /api/orders/my on each event. `: hb` comments keep proxies alive."""
    topic = events.user_topic(user["id"])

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


DELIVERY_EDITABLE_STATUSES = ("placed", "confirmed")


class OrderDeliveryUpdate(BaseModel):
    delivery_address: str
    delivery_locality: str
    delivery_pincode: str = ""
    customer_phone: Optional[str] = None
    lat: float
    lng: float
    expected_item_cancellation_version: Optional[int] = Field(default=None, ge=0, strict=True)


def validate_delivery_update(body: OrderDeliveryUpdate, order: dict) -> dict:
    """Pure preflight for PATCH /orders/{id}/delivery — raises HTTPException so it
    is unit-testable without a DB. Returns cleaned fields."""
    if order["status"] not in DELIVERY_EDITABLE_STATUSES:
        raise HTTPException(
            status_code=409,
            detail="Delivery details can only be changed before the order is packed.",
        )
    if (
        body.expected_item_cancellation_version is not None
        and order["item_cancellation_version"] != body.expected_item_cancellation_version
    ):
        raise HTTPException(
            status_code=409,
            detail="This order has changed. Review the latest quantities and COD amount.",
        )
    if not (-90 <= body.lat <= 90 and -180 <= body.lng <= 180):
        raise HTTPException(status_code=400, detail="Invalid delivery coordinates")
    address = body.delivery_address.strip()
    locality = body.delivery_locality.strip()
    if not address or not locality:
        raise HTTPException(status_code=400, detail="Delivery address and locality are required")
    phone = body.customer_phone.strip() if body.customer_phone is not None else None
    if phone is not None and not phone:
        raise HTTPException(status_code=400, detail="Contact phone cannot be empty")
    return {
        "address": address,
        "locality": locality,
        "pincode": body.delivery_pincode.strip(),
        "phone": phone,
    }


@router.patch("/orders/{order_id}/delivery")
def update_order_delivery(
    order_id: int,
    body: OrderDeliveryUpdate,
    user: dict = Depends(get_current_user),
):
    with get_db() as conn:
        ensure_location_tables(conn)
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM orders WHERE id = %s AND customer_id = %s FOR UPDATE",
                (order_id, user["id"]),
            )
            order = cur.fetchone()
            if not order:
                raise HTTPException(status_code=404, detail="Order not found")
            cleaned = validate_delivery_update(body, order)
            # Server-side serviceability re-validation — the shop must still
            # deliver to the new pin; the COD fee is recomputed on the current
            # (possibly already item-cancelled) subtotal.
            res = serviceability_by_id(
                cur,
                order["shop_id"],
                body.lat,
                body.lng,
                cleaned["pincode"],
                order_subtotal=float(order["subtotal_inr"]),
            )
            if not res["deliverable"]:
                raise HTTPException(
                    status_code=400,
                    detail=res["reason"] or "The shop does not deliver to this location",
                )
            new_fee = float(res["delivery_fee_inr"] or 0)
            new_dist = res["distance_km"]
            new_total = float(order["subtotal_inr"]) + new_fee
            previous = {
                "delivery_address": order["delivery_address"],
                "delivery_locality": order["delivery_locality"],
                "delivery_pincode": order["delivery_pincode"],
                "delivery_lat": order["delivery_lat"],
                "delivery_lng": order["delivery_lng"],
                "customer_phone": order["customer_phone"],
                "delivery_charge_inr": float(order["delivery_charge_inr"]),
            }
            log_entry = {
                "at": datetime.now(timezone.utc).isoformat(),
                "by": "customer",
                "old": previous,
                "new": {
                    "delivery_address": cleaned["address"],
                    "delivery_locality": cleaned["locality"],
                    "delivery_pincode": cleaned["pincode"],
                    "delivery_lat": body.lat,
                    "delivery_lng": body.lng,
                    "customer_phone": cleaned["phone"] or order["customer_phone"],
                    "delivery_charge_inr": new_fee,
                },
            }
            cur.execute(
                """
                UPDATE orders SET
                    delivery_address = %s, delivery_locality = %s, delivery_pincode = %s,
                    delivery_lat = %s, delivery_lng = %s,
                    customer_phone = COALESCE(%s, customer_phone),
                    distance_km = %s, delivery_charge_inr = %s, total_inr = %s,
                    delivery_change_count = delivery_change_count + 1,
                    delivery_updated_at = NOW(),
                    delivery_change_log = delivery_change_log || %s::jsonb,
                    item_cancellation_version = item_cancellation_version + 1,
                    updated_at = NOW()
                WHERE id = %s
                RETURNING *
                """,
                (
                    cleaned["address"],
                    cleaned["locality"],
                    cleaned["pincode"],
                    body.lat,
                    body.lng,
                    cleaned["phone"],
                    new_dist,
                    new_fee,
                    new_total,
                    json.dumps(log_entry),
                    order_id,
                ),
            )
            updated = cur.fetchone()
            events.notify(cur, events.shop_topic(order["shop_id"]))
            events.notify(cur, events.user_topic(order["customer_id"]))
            conn.commit()
            return {
                "order": updated,
                "previous_delivery": previous,
                "fee_change_inr": new_fee - previous["delivery_charge_inr"],
            }


# =============================================================================
# MY PETS & HEALTH HUB (AUTO-AGE, SMART REMINDERS, RECURRING VET SCHEDULES)
# =============================================================================
def _compute_pet_age_info(dob: Optional[date], fallback_months: int, pet_slug: str) -> dict:
    today = date.today()
    if dob is None:
        dob = today - timedelta(days=max(1, fallback_months or 12) * 30)
    total_days = max(0, (today - dob).days)
    years = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    months_rem = (today.month - dob.month - (today.day < dob.day)) % 12
    total_months = max(0, years * 12 + months_rem)

    if total_days < 60:
        weeks = max(1, total_days // 7)
        age_label = f"{weeks} wk{'s' if weeks != 1 else ''}"
    elif years == 0:
        age_label = f"{total_months} mo{'s' if total_months != 1 else ''}"
    elif months_rem == 0:
        age_label = f"{years} yr{'s' if years != 1 else ''}"
    else:
        age_label = f"{years} yr{'s' if years != 1 else ''} {months_rem} mo{'s' if months_rem != 1 else ''}"

    # Next birthday countdown
    try:
        next_bday = dob.replace(year=today.year)
    except ValueError:
        next_bday = date(today.year, 2, 28)
    if next_bday < today:
        try:
            next_bday = dob.replace(year=today.year + 1)
        except ValueError:
            next_bday = date(today.year + 1, 2, 28)
    next_birthday_days = (next_bday - today).days

    # Species-aware life stage
    slug = (pet_slug or "dogs").lower()
    if slug == "dogs":
        life_stage = "Puppy" if total_months < 12 else ("Senior" if total_months >= 84 else "Adult")
    elif slug == "cats":
        life_stage = "Kitten" if total_months < 12 else ("Senior" if total_months >= 120 else "Adult")
    elif slug == "small-pets":
        life_stage = "Juvenile" if total_months < 6 else ("Senior" if total_months >= 48 else "Adult")
    else:
        life_stage = "Young" if total_months < 12 else "Adult"

    return {
        "date_of_birth": dob.isoformat(),
        "computed_age_months": total_months,
        "age_label": age_label,
        "life_stage": life_stage,
        "next_birthday_days": next_birthday_days,
    }


def _enrich_health_record(rec: dict, pet_name: str = "", pet_slug: str = "dogs") -> dict:
    r = dict(rec)
    today = date.today()
    due = r.get("due_date")
    notify_days = int(r.get("notify_before_days") or 7)
    r["pet_name"] = pet_name
    r["pet_slug"] = pet_slug
    r["recurrence_days"] = int(r.get("recurrence_days") or 0)
    r["notify_before_days"] = notify_days

    if r.get("completed"):
        r["reminder_status"] = "completed"
        r["days_until_due"] = None
    elif due is None:
        r["reminder_status"] = "unscheduled"
        r["days_until_due"] = None
    else:
        delta = (due - today).days
        r["days_until_due"] = delta
        if delta < 0:
            r["reminder_status"] = "overdue"
        elif delta == 0:
            r["reminder_status"] = "due_today"
        elif delta <= notify_days:
            r["reminder_status"] = "due_soon"
        else:
            r["reminder_status"] = "upcoming"
    return r


def _recommended_schedule_for(pet_slug: str, age_months: int) -> list[dict]:
    today = date.today()
    slug = (pet_slug or "dogs").lower()
    if slug == "dogs":
        items = [
            {"record_type": "vaccination", "title": "Anti-Rabies Annual Booster", "due_date": today + timedelta(days=14), "recurrence_days": 365, "notify_before_days": 14, "notes": "Core mandatory vaccine (WSAVA / India vet standard)."},
            {"record_type": "vaccination", "title": "DHPPi + L (9-in-1) Core Booster", "due_date": today + timedelta(days=21), "recurrence_days": 365, "notify_before_days": 14, "notes": "Protects against Distemper, Parvo, Hepatitis, Parainfluenza & Leptospirosis."},
            {"record_type": "medication", "title": "Broad-Spectrum Deworming Dose", "due_date": today + timedelta(days=5), "recurrence_days": 90, "notify_before_days": 5, "notes": "Every 3 months for adult dogs (or monthly under 6 months)."},
            {"record_type": "medication", "title": "Tick & Flea Spot-On / Chewable", "due_date": today + timedelta(days=3), "recurrence_days": 30, "notify_before_days": 3, "notes": "Monthly protection against ticks, fleas, and tick fever."},
            {"record_type": "grooming", "title": "Full Bath, Nail Trim & Ear Cleaning", "due_date": today + timedelta(days=10), "recurrence_days": 30, "notify_before_days": 3, "notes": "Book with a registered Uyimo grooming salon."},
            {"record_type": "appointment", "title": "Annual Vet Wellness & Dental Checkup", "due_date": today + timedelta(days=60), "recurrence_days": 365, "notify_before_days": 14, "notes": "Full physical, weight, teeth, and heart check."},
        ]
        if age_months < 6:
            items[2]["recurrence_days"] = 30
            items[2]["notes"] = "Monthly deworming recommended for puppies under 6 months."
        return items
    if slug == "cats":
        return [
            {"record_type": "vaccination", "title": "Anti-Rabies Annual Booster", "due_date": today + timedelta(days=14), "recurrence_days": 365, "notify_before_days": 14, "notes": "Core mandatory vaccine for indoor & outdoor cats."},
            {"record_type": "vaccination", "title": "Tricat / FVRCP Core Booster", "due_date": today + timedelta(days=21), "recurrence_days": 365, "notify_before_days": 14, "notes": "Protects against Feline Panleukopenia, Herpesvirus & Calicivirus."},
            {"record_type": "medication", "title": "Feline Deworming Tablet / Paste", "due_date": today + timedelta(days=5), "recurrence_days": 90, "notify_before_days": 5, "notes": "Quarterly internal parasite protection."},
            {"record_type": "medication", "title": "Flea & Ear-Mite Spot-On Treatment", "due_date": today + timedelta(days=3), "recurrence_days": 30, "notify_before_days": 3, "notes": "Monthly spot-on protection."},
            {"record_type": "appointment", "title": "Annual Feline Vet Wellness Exam", "due_date": today + timedelta(days=60), "recurrence_days": 365, "notify_before_days": 14, "notes": "Weight, kidney, urinary & dental checkup."},
        ]
    if slug == "birds":
        return [
            {"record_type": "grooming", "title": "Beak, Nail & Feather Check", "due_date": today + timedelta(days=14), "recurrence_days": 90, "notify_before_days": 7, "notes": "Trim overgrown nails and inspect plumage."},
            {"record_type": "appointment", "title": "Avian Vet Wellness Checkup", "due_date": today + timedelta(days=30), "recurrence_days": 180, "notify_before_days": 14, "notes": "Respiratory, weight & nutritional check."},
            {"record_type": "medication", "title": "Cage Deep-Sanitization & Mite Check", "due_date": today + timedelta(days=7), "recurrence_days": 30, "notify_before_days": 3, "notes": "Sanitize perches, feeders & check for mites."},
        ]
    if slug == "fish":
        return [
            {"record_type": "medication", "title": "25% Water Change + AquaSafe Conditioner", "due_date": today + timedelta(days=3), "recurrence_days": 7, "notify_before_days": 1, "notes": "Dechlorinate tap water and siphon gravel."},
            {"record_type": "appointment", "title": "Filter Sponge Rinse & Air Stone Check", "due_date": today + timedelta(days=14), "recurrence_days": 30, "notify_before_days": 3, "notes": "Rinse filter media in old tank water to preserve beneficial bacteria."},
        ]
    return [
        {"record_type": "grooming", "title": "Dental & Nail Trim Check", "due_date": today + timedelta(days=14), "recurrence_days": 60, "notify_before_days": 5, "notes": "Check front incisors and trim nails safely."},
        {"record_type": "appointment", "title": "Exotic Vet Wellness Checkup", "due_date": today + timedelta(days=45), "recurrence_days": 180, "notify_before_days": 14, "notes": "Weight, coat, and GI health check."},
    ]


class PetCreate(BaseModel):
    name: str
    pet_type_id: int
    breed: str
    date_of_birth: Optional[date] = None
    age_months: int = 12
    weight_kg: Optional[float] = None
    gender: str = "Male"
    is_neutered: bool = False
    microchip_id: str = ""
    allergies: str = ""
    vet_name: str = ""
    vet_phone: str = ""
    notes: str = ""
    auto_generate_schedule: bool = True


class PetUpdate(BaseModel):
    name: Optional[str] = None
    breed: Optional[str] = None
    date_of_birth: Optional[date] = None
    weight_kg: Optional[float] = None
    gender: Optional[str] = None
    is_neutered: Optional[bool] = None
    microchip_id: Optional[str] = None
    allergies: Optional[str] = None
    vet_name: Optional[str] = None
    vet_phone: Optional[str] = None
    notes: Optional[str] = None


class HealthRecordCreate(BaseModel):
    record_type: str
    title: str
    due_date: Optional[date] = None
    recurrence_days: int = 0
    notify_before_days: int = 7
    weight_kg: Optional[float] = None
    value_text: str = ""
    notes: str = ""


@router.get("/my-pets")
def get_my_pets(user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT up.*, pt.name AS pet_type_name, pt.slug AS pet_type_slug, pt.image_url AS default_pet_image
                FROM user_pets up
                LEFT JOIN pet_types pt ON pt.id = up.pet_type_id
                WHERE up.user_id = %s
                ORDER BY up.created_at ASC
                """,
                (user["id"],),
            )
            pets = cur.fetchall()
            summary = {
                "overdue_count": 0,
                "due_today_count": 0,
                "due_soon_count": 0,
                "upcoming_count": 0,
                "completed_count": 0,
            }
            action_reminders = []
            enriched_pets = []

            for p in pets:
                p_dict = dict(p)
                age_info = _compute_pet_age_info(p_dict.get("date_of_birth"), p_dict.get("age_months") or 12, p_dict.get("pet_type_slug") or "dogs")
                p_dict.update(age_info)
                p_dict["age_months"] = age_info["computed_age_months"]

                cur.execute(
                    "SELECT * FROM pet_health_records WHERE pet_id = %s ORDER BY completed ASC, due_date ASC NULLS LAST, created_at DESC",
                    (p["id"],),
                )
                raw_records = cur.fetchall()
                records = [_enrich_health_record(r, p_dict["name"], p_dict.get("pet_type_slug") or "dogs") for r in raw_records]
                p_dict["records"] = records

                for r in records:
                    st = r["reminder_status"]
                    if st == "overdue":
                        summary["overdue_count"] += 1
                        action_reminders.append(r)
                    elif st == "due_today":
                        summary["due_today_count"] += 1
                        action_reminders.append(r)
                    elif st == "due_soon":
                        summary["due_soon_count"] += 1
                        action_reminders.append(r)
                    elif st == "upcoming":
                        summary["upcoming_count"] += 1
                    elif st == "completed":
                        summary["completed_count"] += 1

                enriched_pets.append(p_dict)

            action_reminders.sort(key=lambda x: (x["days_until_due"] if x["days_until_due"] is not None else 9999))
            cur.execute(
                f"SELECT * FROM pet_types {'WHERE slug = ANY(%s)' if PET_TYPE_FOCUS else ''} ORDER BY display_order",
                [focus_slugs()] if PET_TYPE_FOCUS else [],
            )
            pet_types = cur.fetchall()
            return {
                "pets": enriched_pets,
                "pet_types": pet_types,
                "summary": summary,
                "action_reminders": action_reminders,
            }


@router.post("/my-pets")
def create_pet(body: PetCreate, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            pet_type_id = body.pet_type_id
            if PET_TYPE_FOCUS:
                allowed = focus_pet_types(cur)
                allowed_ids = {t["id"] for t in allowed}
                if allowed_ids and pet_type_id not in allowed_ids:
                    pet_type_id = allowed[0]["id"]
            cur.execute("SELECT slug, image_url FROM pet_types WHERE id = %s", (pet_type_id,))
            pt = cur.fetchone()
            img = pt["image_url"] if pt else "/images/pet-dog.jpg"
            pet_slug = pt["slug"] if pt else "dogs"
            dob = body.date_of_birth or (date.today() - timedelta(days=max(1, body.age_months) * 30))
            age_info = _compute_pet_age_info(dob, body.age_months, pet_slug)

            cur.execute(
                """
                INSERT INTO user_pets (
                    user_id, name, pet_type_id, breed, date_of_birth, age_months,
                    weight_kg, gender, is_neutered, microchip_id, allergies,
                    vet_name, vet_phone, image_url, notes
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    user["id"], body.name.strip(), pet_type_id, body.breed.strip(),
                    dob, age_info["computed_age_months"], body.weight_kg, body.gender,
                    body.is_neutered, body.microchip_id.strip(), body.allergies.strip(),
                    body.vet_name.strip(), body.vet_phone.strip(), img, body.notes.strip(),
                ),
            )
            pet = dict(cur.fetchone())
            pet.update(age_info)

            # Log initial weight record if weight provided
            if body.weight_kg is not None and body.weight_kg > 0:
                cur.execute(
                    """
                    INSERT INTO pet_health_records (pet_id, record_type, title, due_date, completed, completed_at, weight_kg, value_text, notes)
                    VALUES (%s, 'weight', 'Initial Weight Log', CURRENT_DATE, TRUE, NOW(), %s, %s, 'Recorded at profile creation')
                    """,
                    (pet["id"], body.weight_kg, f"{body.weight_kg} kg"),
                )

            # Auto-generate recommended species care schedule if requested
            created_reminders = 0
            if body.auto_generate_schedule:
                for item in _recommended_schedule_for(pet_slug, age_info["computed_age_months"]):
                    cur.execute(
                        """
                        INSERT INTO pet_health_records (pet_id, record_type, title, due_date, recurrence_days, notify_before_days, notes)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            pet["id"], item["record_type"], item["title"], item["due_date"],
                            item["recurrence_days"], item["notify_before_days"], item["notes"],
                        ),
                    )
                    created_reminders += 1

            conn.commit()
            return {"pet": pet, "generated_reminders": created_reminders}


@router.patch("/my-pets/{pet_id}")
def update_pet(pet_id: int, body: PetUpdate, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT up.*, pt.slug AS pet_type_slug
                FROM user_pets up
                LEFT JOIN pet_types pt ON pt.id = up.pet_type_id
                WHERE up.id = %s AND up.user_id = %s
                """,
                (pet_id, user["id"]),
            )
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Pet not found")

            new_dob = body.date_of_birth if body.date_of_birth is not None else existing.get("date_of_birth")
            age_info = _compute_pet_age_info(new_dob, existing.get("age_months") or 12, existing.get("pet_type_slug") or "dogs")

            cur.execute(
                """
                UPDATE user_pets
                SET name = %s, breed = %s, date_of_birth = %s, age_months = %s,
                    weight_kg = %s, gender = %s, is_neutered = %s, microchip_id = %s,
                    allergies = %s, vet_name = %s, vet_phone = %s, notes = %s
                WHERE id = %s AND user_id = %s
                RETURNING *
                """,
                (
                    (body.name if body.name is not None else existing["name"]).strip(),
                    (body.breed if body.breed is not None else existing["breed"] or "").strip(),
                    new_dob,
                    age_info["computed_age_months"],
                    body.weight_kg if body.weight_kg is not None else existing["weight_kg"],
                    body.gender if body.gender is not None else existing["gender"],
                    body.is_neutered if body.is_neutered is not None else bool(existing.get("is_neutered")),
                    (body.microchip_id if body.microchip_id is not None else existing.get("microchip_id") or "").strip(),
                    (body.allergies if body.allergies is not None else existing.get("allergies") or "").strip(),
                    (body.vet_name if body.vet_name is not None else existing.get("vet_name") or "").strip(),
                    (body.vet_phone if body.vet_phone is not None else existing.get("vet_phone") or "").strip(),
                    (body.notes if body.notes is not None else existing.get("notes") or "").strip(),
                    pet_id,
                    user["id"],
                ),
            )
            pet = dict(cur.fetchone())
            pet.update(age_info)
            conn.commit()
            return {"pet": pet}


@router.delete("/my-pets/{pet_id}")
def delete_pet(pet_id: int, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM user_pets WHERE id = %s AND user_id = %s RETURNING id", (pet_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Pet not found")
            conn.commit()
            return {"deleted": True, "id": pet_id}


@router.post("/my-pets/{pet_id}/generate-schedule")
def generate_pet_schedule(pet_id: int, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT up.*, pt.slug AS pet_type_slug
                FROM user_pets up
                LEFT JOIN pet_types pt ON pt.id = up.pet_type_id
                WHERE up.id = %s AND up.user_id = %s
                """,
                (pet_id, user["id"]),
            )
            pet = cur.fetchone()
            if not pet:
                raise HTTPException(status_code=404, detail="Pet not found")

            age_info = _compute_pet_age_info(pet.get("date_of_birth"), pet.get("age_months") or 12, pet.get("pet_type_slug") or "dogs")
            cur.execute("SELECT LOWER(title) AS t FROM pet_health_records WHERE pet_id = %s AND completed = FALSE", (pet_id,))
            existing_titles = {row["t"] for row in cur.fetchall()}

            added = 0
            for item in _recommended_schedule_for(pet.get("pet_type_slug") or "dogs", age_info["computed_age_months"]):
                if item["title"].lower() in existing_titles:
                    continue
                cur.execute(
                    """
                    INSERT INTO pet_health_records (pet_id, record_type, title, due_date, recurrence_days, notify_before_days, notes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        pet_id, item["record_type"], item["title"], item["due_date"],
                        item["recurrence_days"], item["notify_before_days"], item["notes"],
                    ),
                )
                added += 1
            conn.commit()
            return {"added_count": added}


@router.post("/my-pets/{pet_id}/records")
def add_pet_record(pet_id: int, body: HealthRecordCreate, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM user_pets WHERE id = %s AND user_id = %s", (pet_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Pet not found")

            is_weight = body.record_type == "weight"
            val_text = body.value_text.strip()
            if is_weight and body.weight_kg is not None and not val_text:
                val_text = f"{body.weight_kg} kg"

            cur.execute(
                """
                INSERT INTO pet_health_records (
                    pet_id, record_type, title, due_date, recurrence_days,
                    notify_before_days, completed, completed_at, weight_kg, value_text, notes
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    pet_id, body.record_type, body.title.strip(),
                    body.due_date or (date.today() if is_weight else None),
                    max(0, body.recurrence_days), max(0, body.notify_before_days),
                    is_weight, date.today() if is_weight else None,
                    body.weight_kg, val_text, body.notes.strip(),
                ),
            )
            rec = cur.fetchone()

            if is_weight and body.weight_kg is not None and body.weight_kg > 0:
                cur.execute("UPDATE user_pets SET weight_kg = %s WHERE id = %s", (body.weight_kg, pet_id))

            conn.commit()
            return {"record": _enrich_health_record(rec)}


@router.patch("/my-pets/records/{record_id}/toggle")
def toggle_pet_record(record_id: int, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE pet_health_records phr
                SET completed = NOT phr.completed,
                    completed_at = CASE WHEN NOT phr.completed THEN NOW() ELSE NULL END
                FROM user_pets up
                WHERE phr.id = %s AND phr.pet_id = up.id AND up.user_id = %s
                RETURNING phr.*
                """,
                (record_id, user["id"]),
            )
            rec = cur.fetchone()
            if not rec:
                raise HTTPException(status_code=404, detail="Record not found")

            next_record = None
            recur = int(rec.get("recurrence_days") or 0)
            if rec["completed"] and recur > 0:
                base_date = date.today()
                next_due = base_date + timedelta(days=recur)
                # Avoid duplicate open reminder for the same title & next due date
                cur.execute(
                    "SELECT id FROM pet_health_records WHERE pet_id = %s AND LOWER(title) = LOWER(%s) AND completed = FALSE",
                    (rec["pet_id"], rec["title"]),
                )
                if not cur.fetchone():
                    cur.execute(
                        """
                        INSERT INTO pet_health_records (
                            pet_id, record_type, title, due_date, recurrence_days, notify_before_days, notes
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        RETURNING *
                        """,
                        (
                            rec["pet_id"], rec["record_type"], rec["title"], next_due,
                            recur, int(rec.get("notify_before_days") or 7), rec.get("notes") or "",
                        ),
                    )
                    next_record = _enrich_health_record(cur.fetchone())

            conn.commit()
            return {"record": _enrich_health_record(rec), "next_scheduled_record": next_record}


@router.delete("/my-pets/records/{record_id}")
def delete_pet_record(record_id: int, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM pet_health_records phr
                USING user_pets up
                WHERE phr.id = %s AND phr.pet_id = up.id AND up.user_id = %s
                RETURNING phr.id
                """,
                (record_id, user["id"]),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Record not found")
            conn.commit()
            return {"deleted": True, "id": record_id}
