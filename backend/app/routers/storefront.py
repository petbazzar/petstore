import random
from datetime import date
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
from app.config import MADURAI_LOCALITIES
from app.db import get_db, calc_distance_km, compute_delivery_quote
from app.cache import cache
from app.auth import get_current_user

router = APIRouter(prefix="/api", tags=["storefront"])


@router.get("/storefront/localities")
def list_localities():
    return {"localities": MADURAI_LOCALITIES}


@router.get("/storefront/home")
def storefront_home(
    lat: float = Query(9.9252),
    lng: float = Query(78.1490),
):
    cache_key = f"storefront:home:{round(lat, 2)}:{round(lng, 2)}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM pet_types ORDER BY display_order ASC")
            pet_types = cur.fetchall()

            cur.execute(
                """
                SELECT c.*, pt.slug AS pet_slug, pt.name AS pet_name
                FROM categories c
                LEFT JOIN pet_types pt ON pt.id = c.pet_type_id
                ORDER BY c.display_order ASC
                """
            )
            categories = cur.fetchall()

            cur.execute(
                """
                SELECT
                    mp.id, mp.name, mp.slug, mp.image_url, mp.tags, mp.is_featured,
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
                WHERE mp.is_active = TRUE
                GROUP BY mp.id, b.name, pt.name, pt.slug, c.name, c.slug
                ORDER BY mp.is_featured DESC, mp.id ASC
                LIMIT 12
                """
            )
            featured_products = cur.fetchall()

            cur.execute("SELECT * FROM shops WHERE status = 'approved' ORDER BY rating DESC")
            shops = cur.fetchall()
            cur.execute("SELECT * FROM shop_delivery_slabs ORDER BY min_km ASC")
            all_slabs = cur.fetchall()
            slabs_by_shop = {}
            for sl in all_slabs:
                slabs_by_shop.setdefault(sl["shop_id"], []).append(sl)

            enriched_shops = []
            for s in shops:
                dist = calc_distance_km(lat, lng, float(s["latitude"]), float(s["longitude"]))
                quote = compute_delivery_quote(
                    dist, float(s["max_delivery_km"]), float(s["free_delivery_above_inr"]), slabs_by_shop.get(s["id"], [])
                )
                s_copy = dict(s)
                s_copy["distance_km"] = dist
                s_copy["delivery"] = quote
                s_copy["slabs"] = slabs_by_shop.get(s["id"], [])
                enriched_shops.append(s_copy)
            enriched_shops.sort(key=lambda x: x["distance_km"])

            cur.execute("SELECT * FROM services ORDER BY rating DESC LIMIT 4")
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


@router.get("/storefront/products")
def list_products(
    pet: Optional[str] = None,
    category: Optional[str] = None,
    brand: Optional[str] = None,
    tag: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    in_stock: bool = False,
    q: Optional[str] = None,
    sort: str = "featured",
):
    cache_key = f"storefront:products:{pet}:{category}:{brand}:{tag}:{min_price}:{max_price}:{in_stock}:{q}:{sort}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    with get_db() as conn:
        with conn.cursor() as cur:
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

            where = ["mp.is_active = TRUE"]
            params: list = []
            if effective_pet:
                where.append("pt.slug = %s")
                params.append(effective_pet)
            if category:
                where.append("c.slug = %s")
                params.append(category)
            if brand:
                brand_list = [b.strip() for b in brand.split(",") if b.strip()]
                if len(brand_list) == 1:
                    where.append("b.slug = %s")
                    params.append(brand_list[0])
                elif brand_list:
                    where.append("b.slug = ANY(%s)")
                    params.append(brand_list)
            if tag:
                where.append("%s = ANY(mp.tags)")
                params.append(tag)
            if q:
                where.append("(mp.name ILIKE %s OR b.name ILIKE %s OR mp.description ILIKE %s OR c.name ILIKE %s)")
                like = f"%{q}%"
                params.extend([like, like, like, like])

            having = []
            having_params: list = []
            if in_stock:
                having.append("COUNT(DISTINCT sl.shop_id) > 0")
            if min_price is not None:
                having.append("MIN(sl.price_inr) >= %s")
                having_params.append(min_price)
            if max_price is not None:
                having.append("MIN(sl.price_inr) <= %s")
                having_params.append(max_price)

            having_sql = f"HAVING {' AND '.join(having)}" if having else ""

            order_sql = "mp.is_featured DESC, mp.id ASC"
            if sort == "price_asc":
                order_sql = "MIN(sl.price_inr) ASC NULLS LAST"
            elif sort == "price_desc":
                order_sql = "MIN(sl.price_inr) DESC NULLS LAST"
            elif sort == "newest":
                order_sql = "mp.created_at DESC, mp.id DESC"

            cur.execute(
                f"""
                SELECT
                    mp.id, mp.name, mp.slug, mp.description, mp.image_url, mp.tags, mp.is_featured,
                    b.name AS brand_name, b.slug AS brand_slug,
                    pt.name AS pet_type_name, pt.slug AS pet_type_slug,
                    c.name AS category_name, c.slug AS category_slug,
                    MIN(sl.price_inr) AS min_price_inr,
                    MAX(sl.price_inr) AS max_price_inr,
                    MIN(pv.mrp_inr) AS min_mrp_inr,
                    COUNT(DISTINCT sl.shop_id) AS shop_count,
                    COUNT(DISTINCT pv.id) AS variant_count
                FROM master_products mp
                JOIN brands b ON b.id = mp.brand_id
                JOIN pet_types pt ON pt.id = mp.pet_type_id
                JOIN categories c ON c.id = mp.category_id
                JOIN product_variants pv ON pv.master_product_id = mp.id AND pv.is_active = TRUE
                LEFT JOIN shop_listings sl ON sl.variant_id = pv.id AND sl.is_active = TRUE AND sl.stock_qty > 0
                WHERE {' AND '.join(where)}
                GROUP BY mp.id, b.name, b.slug, pt.name, pt.slug, c.name, c.slug
                {having_sql}
                ORDER BY {order_sql}
                """,
                params + having_params,
            )
            products = cur.fetchall()

            # Pet types with product counts
            cur.execute(
                """
                SELECT pt.*, COUNT(mp.id) AS product_count
                FROM pet_types pt
                LEFT JOIN master_products mp ON mp.pet_type_id = pt.id AND mp.is_active = TRUE
                GROUP BY pt.id
                ORDER BY pt.display_order
                """
            )
            pet_types = cur.fetchall()

            # Categories strictly scoped to effective_pet (if chosen) with product counts!
            if effective_pet:
                cur.execute(
                    """
                    SELECT c.*, pt.slug AS pet_type_slug, COUNT(mp.id) AS product_count
                    FROM categories c
                    JOIN pet_types pt ON pt.id = c.pet_type_id
                    LEFT JOIN master_products mp ON mp.category_id = c.id AND mp.is_active = TRUE
                    WHERE pt.slug = %s
                    GROUP BY c.id, pt.slug
                    ORDER BY c.display_order
                    """,
                    (effective_pet,),
                )
            else:
                cur.execute(
                    """
                    SELECT c.*, pt.slug AS pet_type_slug, COUNT(mp.id) AS product_count
                    FROM categories c
                    JOIN pet_types pt ON pt.id = c.pet_type_id
                    LEFT JOIN master_products mp ON mp.category_id = c.id AND mp.is_active = TRUE
                    GROUP BY c.id, pt.slug
                    ORDER BY c.display_order
                    """
                )
            categories = cur.fetchall()

            # Brands scoped to effective_pet + category
            facet_where = ["mp.is_active = TRUE"]
            facet_params: list = []
            if effective_pet:
                facet_where.append("pt.slug = %s")
                facet_params.append(effective_pet)
            if category:
                facet_where.append("c.slug = %s")
                facet_params.append(category)

            cur.execute(
                f"""
                SELECT b.id, b.name, b.slug, COUNT(DISTINCT mp.id) AS product_count
                FROM brands b
                JOIN master_products mp ON mp.brand_id = b.id
                JOIN pet_types pt ON pt.id = mp.pet_type_id
                JOIN categories c ON c.id = mp.category_id
                WHERE {' AND '.join(facet_where)}
                GROUP BY b.id, b.name, b.slug
                ORDER BY product_count DESC, b.name ASC
                """,
                facet_params,
            )
            brands = cur.fetchall()

            # Tags scoped to effective_pet + category
            cur.execute(
                f"""
                SELECT tag_name, COUNT(*) AS product_count
                FROM (
                    SELECT unnest(mp.tags) AS tag_name
                    FROM master_products mp
                    JOIN pet_types pt ON pt.id = mp.pet_type_id
                    JOIN categories c ON c.id = mp.category_id
                    WHERE {' AND '.join(facet_where)}
                ) t
                GROUP BY tag_name
                ORDER BY product_count DESC, tag_name ASC
                LIMIT 12
                """,
                facet_params,
            )
            tags = cur.fetchall()

            payload = {
                "products": products,
                "effective_pet": effective_pet,
                "filters": {
                    "pet_types": pet_types,
                    "categories": categories,
                    "brands": brands,
                    "tags": tags,
                },
            }
            cache.set(cache_key, payload, ttl=120)
            return payload


@router.get("/storefront/products/{slug}")
def product_detail(
    slug: str,
    lat: float = Query(9.9252),
    lng: float = Query(78.1490),
):
    cache_key = f"storefront:product:{slug}:{round(lat, 2)}:{round(lng, 2)}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    with get_db() as conn:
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
                """,
                (slug,),
            )
            product = cur.fetchone()
            if not product:
                raise HTTPException(status_code=404, detail="Product not found")

            cur.execute(
                "SELECT * FROM product_variants WHERE master_product_id = %s AND is_active = TRUE ORDER BY weight_grams ASC",
                (product["id"],),
            )
            variants = cur.fetchall()

            cur.execute("SELECT * FROM shop_delivery_slabs ORDER BY min_km ASC")
            slabs_by_shop = {}
            for sl in cur.fetchall():
                slabs_by_shop.setdefault(sl["shop_id"], []).append(sl)

            enriched_variants = []
            for v in variants:
                cur.execute(
                    """
                    SELECT sl.id AS listing_id, sl.price_inr, sl.stock_qty, sl.low_stock_threshold,
                           s.id AS shop_id, s.name AS shop_name, s.slug AS shop_slug, s.locality, s.address,
                           s.pincode, s.latitude, s.longitude, s.rating, s.review_count,
                           s.max_delivery_km, s.free_delivery_above_inr, s.phone
                    FROM shop_listings sl
                    JOIN shops s ON s.id = sl.shop_id
                    WHERE sl.variant_id = %s AND sl.is_active = TRUE AND s.status = 'approved'
                    ORDER BY sl.price_inr ASC
                    """,
                    (v["id"],),
                )
                offers = []
                for row in cur.fetchall():
                    dist = calc_distance_km(lat, lng, float(row["latitude"]), float(row["longitude"]))
                    quote = compute_delivery_quote(
                        dist,
                        float(row["max_delivery_km"]),
                        float(row["free_delivery_above_inr"]),
                        slabs_by_shop.get(row["shop_id"], []),
                        order_subtotal=float(row["price_inr"]),
                    )
                    offer = dict(row)
                    offer["distance_km"] = dist
                    offer["delivery"] = quote
                    offer["stock_status"] = (
                        "out_of_stock"
                        if row["stock_qty"] <= 0
                        else ("low_stock" if row["stock_qty"] <= row["low_stock_threshold"] else "in_stock")
                    )
                    offers.append(offer)
                # Deliverable & in-stock offers first, sorted by total landed price
                offers.sort(
                    key=lambda o: (
                        not o["delivery"]["can_deliver"],
                        o["stock_qty"] <= 0,
                        float(o["price_inr"]) + float(o["delivery"]["delivery_charge_inr"] or 0),
                    )
                )
                v_copy = dict(v)
                v_copy["offers"] = offers
                enriched_variants.append(v_copy)

            payload = {"product": product, "variants": enriched_variants}
            cache.set(cache_key, payload, ttl=90)
            return payload


@router.get("/storefront/services")
def list_services(
    pet: Optional[str] = None,
    service_type: Optional[str] = None,
    q: Optional[str] = None,
    lat: float = Query(9.9252),
    lng: float = Query(78.1490),
):
    cache_key = f"storefront:services:{pet}:{service_type}:{q}:{round(lat, 2)}:{round(lng, 2)}"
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
    type_flag_col = {
        "grooming": "offers_grooming",
        "hostel": "offers_hostel",
        "boarding": "offers_hostel",
        "vet": "offers_vet",
        "training": "offers_training",
    }
    norm_type = "hostel" if service_type == "boarding" else service_type
    pet_label = pet_slug_to_label.get(pet or "", None)

    with get_db() as conn:
        with conn.cursor() as cur:
            where = [
                "s.status = 'approved'",
                "(s.offers_grooming = TRUE OR s.offers_hostel = TRUE OR s.offers_vet = TRUE OR s.offers_training = TRUE)",
            ]
            params: list = []
            if norm_type and norm_type != "all" and norm_type in type_flag_col:
                where.append(f"s.{type_flag_col[norm_type]} = TRUE")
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

                cur.execute(
                    f"SELECT * FROM shop_service_packages WHERE {' AND '.join(pkg_where)} ORDER BY service_type, price_inr ASC",
                    pkg_params,
                )
                packages = cur.fetchall()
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
                    "grooming_pickup_drop": bool(s.get("grooming_pickup_drop", False)),
                    "hostel_pickup_drop": bool(s.get("hostel_pickup_drop", False)),
                    "pickup_drop_available": pickup_available,
                    "pickup_drop_per_km_inr": per_km,
                    "pickup_drop_one_way_inr": pickup_one_way,
                    "pickup_drop_roundtrip_inr": pickup_roundtrip,
                    "distance_km": dist,
                    "latitude": float(s["latitude"]),
                    "longitude": float(s["longitude"]),
                    "image_url": s.get("image_url") or "/images/service-grooming.jpg",
                    "starting_price_inr": float(min(p["price_inr"] for p in packages)),
                    "packages": packages,
                })

            results.sort(key=lambda x: x["distance_km"])

            cur.execute("SELECT * FROM pet_types ORDER BY display_order")
            pet_types = cur.fetchall()
            payload = {"services": results, "pet_types": pet_types}
            cache.set(cache_key, payload, ttl=90)
            return payload


class ServiceBookingCreate(BaseModel):
    shop_id: int
    package_id: int
    pet_type: str = "Dogs"
    pet_name: str = ""
    booking_date: date
    time_slot: str
    include_pickup_drop: bool = False
    customer_phone: str
    customer_address: str = ""
    lat: float = 9.9252
    lng: float = 78.1490
    notes: str = ""


@router.post("/services/bookings")
def create_service_booking(body: ServiceBookingCreate, user: dict = Depends(get_current_user)):
    with get_db() as conn:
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
            pkg_price = float(pkg["price_inr"])
            total_inr = pkg_price + pickup_fee
            booking_number = f"PBS-2026-{random.randint(1000, 9999)}"

            cur.execute(
                """
                INSERT INTO service_bookings (
                    booking_number, customer_user_id, shop_id, package_id,
                    service_type, variant_name, pet_type, pet_name,
                    booking_date, time_slot, include_pickup_drop, distance_km,
                    package_price_inr, pickup_drop_fee_inr, total_inr,
                    customer_phone, customer_address, notes, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'requested')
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
                    total_inr,
                    body.customer_phone.strip(),
                    body.customer_address.strip(),
                    body.notes.strip(),
                ),
            )
            booking = cur.fetchone()
            conn.commit()
            booking["shop_name"] = shop["name"]
            booking["shop_locality"] = shop["locality"]
            booking["shop_phone"] = shop["phone"]
            return {"booking": booking}


@router.get("/services/bookings/my")
def my_service_bookings(user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT sb.*, s.name AS shop_name, s.locality AS shop_locality, s.phone AS shop_phone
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
    lat: float = 9.9252
    lng: float = 78.1490
    notes: str = ""


@router.post("/orders")
def create_cod_order(body: CheckoutRequest, user: dict = Depends(get_current_user)):
    if not body.items:
        raise HTTPException(status_code=400, detail="Cart is empty")

    with get_db() as conn:
        with conn.cursor() as cur:
            # Group items by shop
            by_shop: dict[int, list[dict]] = {}
            for item in body.items:
                if item.quantity <= 0:
                    raise HTTPException(status_code=400, detail="Quantity must be positive")
                cur.execute(
                    """
                    SELECT sl.*, pv.label AS variant_label, pv.id AS variant_id,
                           mp.name AS product_name, mp.image_url,
                           s.name AS shop_name, s.latitude, s.longitude, s.max_delivery_km, s.free_delivery_above_inr
                    FROM shop_listings sl
                    JOIN product_variants pv ON pv.id = sl.variant_id
                    JOIN master_products mp ON mp.id = pv.master_product_id
                    JOIN shops s ON s.id = sl.shop_id
                    WHERE sl.id = %s AND sl.is_active = TRUE
                    FOR UPDATE OF sl
                    """,
                    (item.listing_id,),
                )
                listing = cur.fetchone()
                if not listing:
                    raise HTTPException(status_code=404, detail=f"Listing {item.listing_id} unavailable")
                if listing["stock_qty"] < item.quantity:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Only {listing['stock_qty']} units left for {listing['product_name']} at {listing['shop_name']}",
                    )
                by_shop.setdefault(listing["shop_id"], []).append({"listing": listing, "qty": item.quantity})

            created_orders = []
            for shop_id, entries in by_shop.items():
                shop_info = entries[0]["listing"]
                cur.execute("SELECT * FROM shop_delivery_slabs WHERE shop_id = %s ORDER BY min_km", (shop_id,))
                slabs = cur.fetchall()
                dist = calc_distance_km(body.lat, body.lng, float(shop_info["latitude"]), float(shop_info["longitude"]))
                subtotal = sum(float(e["listing"]["price_inr"]) * e["qty"] for e in entries)
                quote = compute_delivery_quote(
                    dist,
                    float(shop_info["max_delivery_km"]),
                    float(shop_info["free_delivery_above_inr"]),
                    slabs,
                    order_subtotal=subtotal,
                )
                if not quote["can_deliver"]:
                    raise HTTPException(
                        status_code=400,
                        detail=f"{shop_info['shop_name']} is {dist} km away and does not deliver beyond {shop_info['max_delivery_km']} km.",
                    )

                delivery_charge = float(quote["delivery_charge_inr"])
                total = subtotal + delivery_charge
                order_num = f"PB-2026-{random.randint(1100, 9999)}"

                cur.execute(
                    """
                    INSERT INTO orders
                        (order_number, customer_id, shop_id, status, payment_method, subtotal_inr, delivery_charge_inr, total_inr, distance_km,
                         delivery_address, delivery_locality, delivery_pincode, customer_phone, notes)
                    VALUES (%s, %s, %s, 'placed', 'COD', %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *
                    """,
                    (
                        order_num, user["id"], shop_id, subtotal, delivery_charge, total, dist,
                        body.delivery_address, body.delivery_locality, body.delivery_pincode, body.customer_phone, body.notes,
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

            conn.commit()
            return {"orders": created_orders, "message": "Cash on Delivery order placed successfully"}


@router.get("/orders/my")
def my_orders(user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT o.*, s.name AS shop_name, s.locality AS shop_locality, s.phone AS shop_phone
                FROM orders o
                JOIN shops s ON s.id = o.shop_id
                WHERE o.customer_id = %s
                ORDER BY o.created_at DESC
                """,
                (user["id"],),
            )
            orders = cur.fetchall()
            for o in orders:
                cur.execute("SELECT * FROM order_items WHERE order_id = %s", (o["id"],))
                o["items"] = cur.fetchall()
            return {"orders": orders}


# =============================================================================
# MY PETS MODULE
# =============================================================================
class PetCreate(BaseModel):
    name: str
    pet_type_id: int
    breed: str
    age_months: int = 12
    weight_kg: Optional[float] = None
    gender: str = "Male"
    notes: str = ""


class HealthRecordCreate(BaseModel):
    record_type: str
    title: str
    due_date: Optional[date] = None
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
            for p in pets:
                cur.execute(
                    "SELECT * FROM pet_health_records WHERE pet_id = %s ORDER BY completed ASC, due_date ASC NULLS LAST",
                    (p["id"],),
                )
                p["records"] = cur.fetchall()
            cur.execute("SELECT * FROM pet_types ORDER BY display_order")
            pet_types = cur.fetchall()
            return {"pets": pets, "pet_types": pet_types}


@router.post("/my-pets")
def create_pet(body: PetCreate, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT image_url FROM pet_types WHERE id = %s", (body.pet_type_id,))
            pt = cur.fetchone()
            img = pt["image_url"] if pt else "/images/pet-dog.jpg"
            cur.execute(
                """
                INSERT INTO user_pets (user_id, name, pet_type_id, breed, age_months, weight_kg, gender, image_url, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *
                """,
                (user["id"], body.name, body.pet_type_id, body.breed, body.age_months, body.weight_kg, body.gender, img, body.notes),
            )
            pet = cur.fetchone()
            conn.commit()
            return {"pet": pet}


@router.post("/my-pets/{pet_id}/records")
def add_pet_record(pet_id: int, body: HealthRecordCreate, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM user_pets WHERE id = %s AND user_id = %s", (pet_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Pet not found")
            cur.execute(
                """
                INSERT INTO pet_health_records (pet_id, record_type, title, due_date, value_text, notes)
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING *
                """,
                (pet_id, body.record_type, body.title, body.due_date, body.value_text, body.notes),
            )
            rec = cur.fetchone()
            conn.commit()
            return {"record": rec}


@router.patch("/my-pets/records/{record_id}/toggle")
def toggle_pet_record(record_id: int, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE pet_health_records phr
                SET completed = NOT phr.completed
                FROM user_pets up
                WHERE phr.id = %s AND phr.pet_id = up.id AND up.user_id = %s
                RETURNING phr.*
                """,
                (record_id, user["id"]),
            )
            rec = cur.fetchone()
            if not rec:
                raise HTTPException(status_code=404, detail="Record not found")
            conn.commit()
            return {"record": rec}
