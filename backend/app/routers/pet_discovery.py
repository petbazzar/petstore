import re
from datetime import date, datetime, timezone
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query, UploadFile, File, Form
from pydantic import BaseModel
from app.db import get_db
from app.auth import get_current_user, get_optional_user, require_role
from app.cache import cache
from app.config import AUTO_APPROVE_SHOP_REQUESTS, PET_TYPE_FOCUS
from app.services.pet_focus import focus_pet_type, focus_pet_types, focus_slugs
from app.services import events
from app.storage import upload_to_supabase_storage, delete_from_supabase_storage

router = APIRouter(prefix="/api", tags=["pet-discovery"])


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "pet").lower()).strip("-") or "pet"


def _compute_age_label(age_months: float, dob: Optional[date] = None) -> tuple[float, str]:
    if dob:
        today = date.today()
        months = round(max(0.2, (today - dob).days / 30.4375), 1)
    else:
        months = float(age_months or 2)
    if months < 12:
        m = int(months)
        d = round((months - m) * 30.4375)
        if m == 0:
            d = max(1, d)
            return months, f"{d} day{'s' if d != 1 else ''}"
        label = f"{m} mo{'s' if m != 1 else ''}"
        return months, f"{label} {d} d" if d else label
    yrs = int(months // 12)
    rem = int(round(months - yrs * 12))
    if rem == 0:
        return months, f"{yrs} yr{'s' if yrs != 1 else ''}"
    return months, f"{yrs} yr{'s' if yrs != 1 else ''} {rem} mo{'s' if rem != 1 else ''}"


def _attach_media_and_age(cur, listings: list[dict], hide_private_phone: bool = True) -> list[dict]:
    if not listings:
        return []
    media_by_listing: dict[int, list[dict]] = {}
    # Rows may already carry media as JSON (single-round-trip query); only
    # fetch media for listings missing it.
    missing_ids = [row["id"] for row in listings if "media_json" not in row]
    if missing_ids:
        cur.execute(
            """
            SELECT * FROM pet_listing_media
            WHERE listing_id = ANY(%s)
            ORDER BY is_primary DESC, display_order ASC, id ASC
            """,
            (missing_ids,),
        )
        for m in cur.fetchall():
            media_by_listing.setdefault(m["listing_id"], []).append(dict(m))

    enriched = []
    for row in listings:
        item = dict(row)
        media = item.pop("media_json", None) or media_by_listing.get(item["id"], [])
        main_video = next((m for m in media if m["media_category"] == "MAIN_VIDEO" and m["is_primary"]), None)
        if not main_video:
            main_video = next((m for m in media if m["media_type"] == "video"), None)
        thumb = (
            (main_video.get("thumbnail_url") if main_video else "")
            or next((m["url"] for m in media if m["media_type"] == "image"), "")
            or item.get("default_pet_image")
            or "/images/pet-dog.jpg"
        )
        computed_months, age_label = _compute_age_label(float(item.get("age_months") or 2), item.get("date_of_birth"))
        item["computed_age_months"] = computed_months
        item["age_label"] = age_label
        item["main_video"] = main_video
        item["thumbnail_url"] = thumb
        item["media"] = media
        if hide_private_phone and not item.get("show_shop_phone", True):
            item["shop_phone"] = None
        enriched.append(item)
    return enriched


# =============================================================================
# PUBLIC PET DISCOVERY (FEED, BROWSE, FILTERS, DETAIL, ENQUIRIES)
# =============================================================================
@router.get("/pets/filters")
def get_pet_discovery_filters(shop_id: Optional[int] = None):
    cache_key = f"pet_discovery:filters:{PET_TYPE_FOCUS}:{shop_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    live = "pl.approval_status IN ('approved', 'published') AND pl.availability_status IN ('available', 'reserved')"
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {'DISTINCT' if shop_id else ''} pt.id, pt.name, pt.slug, pt.image_url{', pt.display_order' if shop_id else ''}
                FROM pet_types pt
                {f"JOIN pet_listings pl ON pl.pet_type_id = pt.id AND pl.shop_id = %s AND {live}" if shop_id else ""}
                {'WHERE pt.slug = ANY(%s)' if PET_TYPE_FOCUS else ''}
                ORDER BY pt.display_order ASC
                """,
                ([shop_id] if shop_id else []) + ([focus_slugs()] if PET_TYPE_FOCUS else []),
            )
            species = cur.fetchall()
            cur.execute(
                f"""
                SELECT {'DISTINCT' if shop_id else ''} b.id, b.pet_type_id, b.name, b.slug, b.origin, b.size_category,
                       pt.slug AS species_slug, pt.name AS species_name{', pt.display_order' if shop_id else ''}
                FROM breeds b
                JOIN pet_types pt ON pt.id = b.pet_type_id
                {f"JOIN pet_listings pl ON pl.breed_id = b.id AND pl.pet_type_id = b.pet_type_id AND pl.shop_id = %s AND {live}" if shop_id else ""}
                WHERE b.is_active = TRUE
                {'AND pt.slug = ANY(%s)' if PET_TYPE_FOCUS else ''}
                ORDER BY pt.display_order ASC, b.name ASC
                """,
                ([shop_id] if shop_id else []) + ([focus_slugs()] if PET_TYPE_FOCUS else []),
            )
            breeds = cur.fetchall()
            cur.execute(
                f"""
                SELECT DISTINCT s.id, s.name, s.locality
                FROM shops s
                JOIN pet_listings pl ON pl.shop_id = s.id
                WHERE s.status = 'approved'
                  AND pl.approval_status IN ('approved', 'published')
                  AND pl.availability_status IN ('available', 'reserved')
                  {'AND s.id = %s' if shop_id else ''}
                ORDER BY s.name ASC
                """,
                [shop_id] if shop_id else [],
            )
            shops = cur.fetchall()
            locations = sorted({s["locality"] for s in shops if s.get("locality")})
            payload = {"species": species, "breeds": breeds, "shops": shops, "locations": locations}
            cache.set(cache_key, payload, ttl=90)
            return payload


@router.get("/pets")
def discover_pets(
    species: Optional[str] = None,
    breed_id: Optional[int] = None,
    gender: Optional[str] = None,
    min_age: Optional[float] = None,
    max_age: Optional[float] = None,
    location: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    shop_id: Optional[int] = None,
    availability: Optional[str] = None,
    q: Optional[str] = None,
    sort: str = Query("newest"),
    mode: str = Query("browse"),
    limit: Optional[int] = Query(None, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """
    Public Pet Discovery endpoint for both Video Feed & Browse Grid.
    Strictly returns ONLY approved/published listings and NEVER returns SOLD or ARCHIVED pets.
    """
    if PET_TYPE_FOCUS:
        slugs = focus_slugs()
        if len(slugs) == 1:
            species = slugs[0]
        elif species not in slugs:
            species = None  # query then scopes to the whole focus set
    cache_key = (
        f"pet_discovery:list:{species}:{breed_id}:{gender}:{min_age}:{max_age}:"
        f"{location}:{min_price}:{max_price}:{shop_id}:{availability}:{q}:{sort}:{mode}:{limit}:{offset}"
        f":{PET_TYPE_FOCUS}"
    )
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    with get_db() as conn:
        with conn.cursor() as cur:
            where = [
                "pl.approval_status IN ('approved', 'published')",
                "pl.availability_status IN ('available', 'reserved')",
                "s.status = 'approved'",
            ]
            params = []

            if availability in ("available", "reserved"):
                where.append("pl.availability_status = %s")
                params.append(availability)
            if species:
                where.append("pt.slug = %s")
                params.append(species)
            elif PET_TYPE_FOCUS:
                where.append("pt.slug = ANY(%s)")
                params.append(focus_slugs())
            if breed_id:
                where.append("pl.breed_id = %s")
                params.append(breed_id)
            if gender:
                where.append("pl.gender = %s")
                params.append(gender)
            if min_age is not None:
                where.append("pl.age_months >= %s")
                params.append(min_age)
            if max_age is not None:
                where.append("pl.age_months <= %s")
                params.append(max_age)
            if location:
                where.append("LOWER(s.locality) LIKE %s")
                params.append(f"%{location.lower()}%")
            if min_price is not None:
                where.append("pl.price_inr >= %s")
                params.append(min_price)
            if max_price is not None:
                where.append("pl.price_inr <= %s")
                params.append(max_price)
            if shop_id:
                where.append("pl.shop_id = %s")
                params.append(shop_id)
            if q:
                like = f"%{q.lower()}%"
                where.append("(LOWER(pl.pet_name) LIKE %s OR LOWER(b.name) LIKE %s OR LOWER(pl.description) LIKE %s OR LOWER(s.name) LIKE %s)")
                params.extend([like, like, like, like])

            order_clause = "pl.created_at DESC, pl.id DESC"
            if sort == "price_asc":
                order_clause = "pl.price_inr ASC NULLS LAST, pl.created_at DESC"
            elif sort == "price_desc":
                order_clause = "pl.price_inr DESC NULLS LAST, pl.created_at DESC"
            elif sort == "youngest":
                order_clause = "pl.age_months ASC, pl.created_at DESC"
            elif sort == "popular":
                order_clause = "pl.views_count DESC, pl.created_at DESC"

            # In feed mode, push listings that have a video to the front (in SQL so pagination works)
            feed_order = ""
            if mode == "feed":
                feed_order = (
                    "EXISTS(SELECT 1 FROM pet_listing_media pm "
                    "WHERE pm.listing_id = pl.id AND pm.media_type = 'video') DESC, "
                )

            limit_clause = ""
            if limit is not None:
                # Fetch one extra row to determine whether more results exist
                limit_clause = "LIMIT %s OFFSET %s"
                params.extend([limit + 1, offset])

            cur.execute(
                f"""
                SELECT pl.*,
                       b.name AS breed_name, b.slug AS breed_slug, b.origin AS breed_origin,
                       pt.name AS species_name, pt.slug AS species_slug, pt.image_url AS default_pet_image,
                       s.name AS shop_name, s.locality AS shop_locality, s.city AS shop_city,
                       s.phone AS shop_phone, s.rating AS shop_rating, s.status AS shop_status,
                       (SELECT COUNT(*) FROM pet_favorites pf WHERE pf.listing_id = pl.id) AS favorites_count,
                       (SELECT COALESCE(json_agg(m ORDER BY m.is_primary DESC, m.display_order ASC, m.id ASC), '[]'::json)
                        FROM pet_listing_media m
                        WHERE m.listing_id = pl.id) AS media_json
                FROM pet_listings pl
                JOIN breeds b ON b.id = pl.breed_id
                JOIN pet_types pt ON pt.id = pl.pet_type_id
                JOIN shops s ON s.id = pl.shop_id
                WHERE {' AND '.join(where)}
                ORDER BY {feed_order}{order_clause}
                {limit_clause}
                """,
                params,
            )
            fetched = cur.fetchall()
            has_more = limit is not None and len(fetched) > limit
            rows = _attach_media_and_age(cur, fetched[:limit] if limit else fetched, hide_private_phone=True)
            payload = {"pets": rows, "total": offset + len(rows), "has_more": has_more}
            cache.set(cache_key, payload, ttl=60)
            return payload


@router.get("/pets/{slug}/{listing_id}")
def get_pet_detail(slug: str, listing_id: int, viewer: Optional[str] = Query(None), user: Optional[dict] = Depends(get_optional_user), shop_id: Optional[int] = None):
    with get_db() as conn:
        with conn.cursor() as cur:
            _ensure_views_table(cur)
            cur.execute(
                """
                SELECT pl.*,
                       b.name AS breed_name, b.slug AS breed_slug, b.description AS breed_description,
                       b.origin AS breed_origin, b.size_category AS breed_size,
                       pt.name AS species_name, pt.slug AS species_slug, pt.image_url AS default_pet_image,
                       s.name AS shop_name, s.locality AS shop_locality, s.city AS shop_city,
                       s.address AS shop_address, s.phone AS shop_phone, s.rating AS shop_rating,
                       s.status AS shop_status
                FROM pet_listings pl
                JOIN breeds b ON b.id = pl.breed_id
                JOIN pet_types pt ON pt.id = pl.pet_type_id
                JOIN shops s ON s.id = pl.shop_id
                WHERE pl.id = %s
                """,
                (listing_id,),
            )
            row = cur.fetchone()
            if (
                not row
                or row["approval_status"] not in ("approved", "published")
                or row["availability_status"] == "archived"
                or (shop_id and row["shop_id"] != shop_id)
                or (PET_TYPE_FOCUS and row["species_slug"] not in focus_slugs())
            ):
                raise HTTPException(status_code=404, detail="Pet listing not found")

            # Increment views — one count per unique viewer per day (logged-in
            # user or browser session id); requests without a viewer key
            # always count.
            viewer_key = _viewer_key(user, viewer)
            new_view = viewer_key is None
            if viewer_key:
                cur.execute(
                    "INSERT INTO pet_views (listing_id, viewer_key, user_id) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING RETURNING id",
                    (listing_id, viewer_key, user["id"] if user else None),
                )
                new_view = cur.fetchone() is not None
            if new_view:
                cur.execute("UPDATE pet_listings SET views_count = views_count + 1 WHERE id = %s", (listing_id,))
                row["views_count"] = (row["views_count"] or 0) + 1
            conn.commit()

            pet = _attach_media_and_age(cur, [row], hide_private_phone=True)[0]

            # Other available pets from the same shop
            cur.execute(
                """
                SELECT pl.*, b.name AS breed_name, pt.name AS species_name, pt.slug AS species_slug,
                       pt.image_url AS default_pet_image, s.name AS shop_name, s.locality AS shop_locality, s.phone AS shop_phone
                FROM pet_listings pl
                JOIN breeds b ON b.id = pl.breed_id
                JOIN pet_types pt ON pt.id = pl.pet_type_id
                JOIN shops s ON s.id = pl.shop_id
                WHERE pl.shop_id = %s AND pl.id <> %s
                  AND pl.approval_status IN ('approved', 'published')
                  AND pl.availability_status IN ('available', 'reserved')
                ORDER BY pl.created_at DESC
                LIMIT 4
                """,
                (pet["shop_id"], listing_id),
            )
            shop_other_pets = _attach_media_and_age(cur, cur.fetchall(), hide_private_phone=True)

            # Related pets (same breed / species, active & approved only, exclude SOLD)
            cur.execute(
                """
                SELECT pl.*, b.name AS breed_name, pt.name AS species_name, pt.slug AS species_slug,
                       pt.image_url AS default_pet_image, s.name AS shop_name, s.locality AS shop_locality, s.phone AS shop_phone
                FROM pet_listings pl
                JOIN breeds b ON b.id = pl.breed_id
                JOIN pet_types pt ON pt.id = pl.pet_type_id
                JOIN shops s ON s.id = pl.shop_id
                WHERE pl.id <> %s
                  AND pl.approval_status IN ('approved', 'published')
                  AND pl.availability_status = 'available'
                  AND (pl.breed_id = %s OR pl.pet_type_id = %s)
                  {'AND pl.shop_id = %s' if shop_id else ''}
                ORDER BY (CASE WHEN pl.breed_id = %s THEN 0 ELSE 1 END), ABS(pl.age_months - %s) ASC
                LIMIT 4
                """,
                (listing_id, pet["breed_id"], pet["pet_type_id"], *((shop_id,) if shop_id else ()), pet["breed_id"], pet["age_months"]),
            )
            related_pets = _attach_media_and_age(cur, cur.fetchall(), hide_private_phone=True)

            return {
                "pet": pet,
                "shop_other_pets": shop_other_pets,
                "related_pets": related_pets,
            }


class PetEnquiryCreate(BaseModel):
    customer_name: str
    customer_phone: str
    customer_email: str = ""
    message: str = ""


@router.post("/pets/{listing_id}/enquiries")
def create_pet_enquiry(listing_id: int, body: PetEnquiryCreate, user: Optional[dict] = Depends(get_optional_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT pl.id, pl.shop_id, pl.availability_status, pl.approval_status, pt.slug AS species_slug
                FROM pet_listings pl JOIN pet_types pt ON pt.id = pl.pet_type_id
                WHERE pl.id = %s
                """,
                (listing_id,),
            )
            pl = cur.fetchone()
            if not pl or pl["approval_status"] not in ("approved", "published") or (PET_TYPE_FOCUS and pl["species_slug"] not in focus_slugs()):
                raise HTTPException(status_code=404, detail="Pet listing not found")
            if pl["availability_status"] in ("sold", "archived"):
                raise HTTPException(status_code=400, detail="This pet is no longer available for enquiries.")

            cur.execute(
                """
                INSERT INTO pet_enquiries (listing_id, shop_id, customer_user_id, customer_name, customer_phone, customer_email, message)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    listing_id,
                    pl["shop_id"],
                    user["id"] if user else None,
                    body.customer_name.strip(),
                    body.customer_phone.strip(),
                    body.customer_email.strip(),
                    body.message.strip(),
                ),
            )
            enq = cur.fetchone()
            events.notify(cur, events.shop_topic(pl["shop_id"]))
            events.notify(cur, events.ADMIN_TOPIC, "analytics")
            conn.commit()
            return {"enquiry": enq}


# =============================================================================
# CUSTOMER FAVORITES / SHORTLIST
# =============================================================================
def _ensure_favorites_table(cur):
    cur.execute("SET LOCAL lock_timeout = '2500'")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pet_favorites (
            id SERIAL PRIMARY KEY,
            user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            listing_id INT NOT NULL REFERENCES pet_listings(id) ON DELETE CASCADE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (user_id, listing_id)
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS pet_favorites_listing ON pet_favorites (listing_id)")


def _viewer_key(user: Optional[dict], viewer: Optional[str]) -> Optional[str]:
    """Dedupe key for pet_views: one view per viewer per UTC day per listing.

    Returns None for requests with no identifiable viewer — those always
    count (no dedupe possible).
    """
    base = f"user:{user['id']}" if user else (f"anon:{viewer[:48]}" if viewer else None)
    return f"{base}:{datetime.now(timezone.utc).date().isoformat()}" if base else None


def _ensure_views_table(cur):
    cur.execute("SET LOCAL lock_timeout = '2500'")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pet_views (
            id SERIAL PRIMARY KEY,
            listing_id INT NOT NULL REFERENCES pet_listings(id) ON DELETE CASCADE,
            viewer_key TEXT NOT NULL,
            user_id INT REFERENCES users(id) ON DELETE CASCADE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (listing_id, viewer_key)
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS pet_views_listing ON pet_views (listing_id)")


def _ensure_sold_at_column(cur):
    cur.execute("SET LOCAL lock_timeout = '2500'")
    cur.execute("ALTER TABLE pet_listings ADD COLUMN IF NOT EXISTS sold_at TIMESTAMPTZ")


def _ensure_pair_price_columns(cur):
    """Per-sex prices for Pair listings (migration 012)."""
    cur.execute("SET LOCAL lock_timeout = '2500'")
    cur.execute("ALTER TABLE pet_listings ADD COLUMN IF NOT EXISTS male_price_inr NUMERIC(10, 2)")
    cur.execute("ALTER TABLE pet_listings ADD COLUMN IF NOT EXISTS female_price_inr NUMERIC(10, 2)")


def _resolve_pair_prices(gender: str, price_type: str, male: Optional[float], female: Optional[float]) -> tuple[Optional[float], Optional[float]]:
    """Per-sex prices only apply to Pair listings carrying a numeric price."""
    if gender != "Pair" or price_type == "contact_for_price":
        return None, None
    return male, female


_pet_notif_schema_ready = False


def ensure_pet_notification_schema(cur):
    """Seen-tracking columns powering the shop portal's attention badges.

    - pet_listings.reviewed_at: stamped only by admin review, so a shop's own
      edits (which bump updated_at) never create false alerts.
    - shops.pet_listing_seen_at / breed_request_seen_at: last time the shop
      opened the corresponding section, used to count "decisions since then".
    """
    global _pet_notif_schema_ready
    if _pet_notif_schema_ready:
        return
    cur.execute("SET LOCAL lock_timeout = '2500'")
    cur.execute("ALTER TABLE pet_listings ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ")
    cur.execute("ALTER TABLE shops ADD COLUMN IF NOT EXISTS pet_listing_seen_at TIMESTAMPTZ")
    cur.execute("ALTER TABLE shops ADD COLUMN IF NOT EXISTS breed_request_seen_at TIMESTAMPTZ")
    _pet_notif_schema_ready = True


def _purge_sold_listings(cur) -> list[str]:
    """Auto-delete listings marked sold more than 24h ago; returns their media URLs for storage cleanup."""
    cur.execute(
        """
        SELECT m.url FROM pet_listing_media m
        JOIN pet_listings pl ON pl.id = m.listing_id
        WHERE pl.availability_status = 'sold' AND pl.sold_at < NOW() - INTERVAL '24 hours'
        """
    )
    urls = [r["url"] for r in cur.fetchall() if r.get("url")]
    cur.execute(
        "DELETE FROM pet_listings WHERE availability_status = 'sold' AND sold_at < NOW() - INTERVAL '24 hours'"
    )
    return urls


@router.get("/pets/favorites")
def list_my_favorite_pets(user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            _ensure_favorites_table(cur)
            cur.execute(
                """
                SELECT pl.*, b.name AS breed_name, b.slug AS breed_slug,
                       pt.name AS species_name, pt.slug AS species_slug, pt.image_url AS default_pet_image,
                       s.name AS shop_name, s.locality AS shop_locality, s.city AS shop_city,
                       s.phone AS shop_phone, pf.created_at AS favorited_at,
                       (SELECT COUNT(*) FROM pet_favorites pfc WHERE pfc.listing_id = pl.id) AS favorites_count,
                       (SELECT COALESCE(json_agg(m ORDER BY m.is_primary DESC, m.display_order ASC, m.id ASC), '[]'::json)
                        FROM pet_listing_media m
                        WHERE m.listing_id = pl.id) AS media_json
                FROM pet_favorites pf
                JOIN pet_listings pl ON pl.id = pf.listing_id
                JOIN breeds b ON b.id = pl.breed_id
                JOIN pet_types pt ON pt.id = pl.pet_type_id
                JOIN shops s ON s.id = pl.shop_id
                WHERE pf.user_id = %s
                {'AND pt.slug = ANY(%s)' if PET_TYPE_FOCUS else ''}
                ORDER BY pf.created_at DESC
                """,
                (user["id"], focus_slugs()) if PET_TYPE_FOCUS else (user["id"],),
            )
            rows = _attach_media_and_age(cur, cur.fetchall(), hide_private_phone=True)
            return {"pets": rows, "favorite_ids": [r["id"] for r in rows]}


@router.post("/pets/{listing_id}/favorite")
def toggle_pet_favorite(listing_id: int, user: dict = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            _ensure_favorites_table(cur)
            cur.execute(
                """
                SELECT pl.id, pt.slug AS species_slug
                FROM pet_listings pl JOIN pet_types pt ON pt.id = pl.pet_type_id
                WHERE pl.id = %s
                """,
                (listing_id,),
            )
            fav_row = cur.fetchone()
            if not fav_row or (PET_TYPE_FOCUS and fav_row["species_slug"] not in focus_slugs()):
                raise HTTPException(status_code=404, detail="Pet listing not found")
            cur.execute(
                "DELETE FROM pet_favorites WHERE user_id = %s AND listing_id = %s RETURNING id",
                (user["id"], listing_id),
            )
            removed = cur.fetchone() is not None
            if not removed:
                cur.execute(
                    "INSERT INTO pet_favorites (user_id, listing_id) VALUES (%s, %s) ON CONFLICT (user_id, listing_id) DO NOTHING",
                    (user["id"], listing_id),
                )
            cur.execute("SELECT COUNT(*) AS c FROM pet_favorites WHERE listing_id = %s", (listing_id,))
            count = cur.fetchone()["c"]
            conn.commit()
            return {"favorited": not removed, "favorites_count": count}


# =============================================================================
# SHOP PORTAL: MY PETS LISTINGS, SUPABASE STORAGE MEDIA UPLOAD & BREED REQUESTS
# =============================================================================
def _get_owner_shop(cur, user_id: int) -> dict:
    cur.execute("SELECT * FROM shops WHERE owner_user_id = %s LIMIT 1", (user_id,))
    shop = cur.fetchone()
    if not shop:
        raise HTTPException(status_code=404, detail="No shop found for this owner")
    return shop


class ShopPetListingCreate(BaseModel):
    pet_type_id: int
    breed_id: int
    pet_name: str = ""
    age_months: float = 2
    date_of_birth: Optional[date] = None
    gender: str = "Male"
    color: str = ""
    description: str = ""
    price_inr: Optional[float] = None
    male_price_inr: Optional[float] = None
    female_price_inr: Optional[float] = None
    price_type: str = "fixed"
    availability_status: str = "available"
    submit_for_approval: bool = True
    vaccination_details: str = ""
    deworming_details: str = ""
    vet_exam_details: str = ""
    mother_name: str = ""
    mother_description: str = ""
    father_name: str = ""
    father_description: str = ""
    show_shop_phone: bool = True
    whatsapp_number: str = ""


class ShopPetListingUpdate(BaseModel):
    pet_name: Optional[str] = None
    age_months: Optional[float] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    color: Optional[str] = None
    description: Optional[str] = None
    price_inr: Optional[float] = None
    male_price_inr: Optional[float] = None
    female_price_inr: Optional[float] = None
    price_type: Optional[str] = None
    availability_status: Optional[str] = None
    submit_for_approval: Optional[bool] = None
    vaccination_details: Optional[str] = None
    deworming_details: Optional[str] = None
    vet_exam_details: Optional[str] = None
    mother_name: Optional[str] = None
    mother_description: Optional[str] = None
    father_name: Optional[str] = None
    father_description: Optional[str] = None
    show_shop_phone: Optional[bool] = None
    whatsapp_number: Optional[str] = None


class BreedRequestCreate(BaseModel):
    pet_type_id: int
    proposed_name: str
    description: str = ""
    reference_image_url: str = ""
    reason: str = ""


@router.get("/shop/pets")
def shop_list_pets(user: dict = Depends(require_role("shop_owner", "admin"))):
    purged_urls: list[str] = []
    with get_db() as conn:
        with conn.cursor() as cur:
            _ensure_favorites_table(cur)
            _ensure_sold_at_column(cur)
            _ensure_pair_price_columns(cur)
            ensure_pet_notification_schema(cur)
            purged_urls = _purge_sold_listings(cur)
            conn.commit()
            shop = _get_owner_shop(cur, user["id"])
            cur.execute(
                "SELECT pet_listing_seen_at, breed_request_seen_at FROM shops WHERE id = %s",
                (shop["id"],),
            )
            seen_row = cur.fetchone()
            listing_seen_at = seen_row["pet_listing_seen_at"]
            breed_req_seen_at = seen_row["breed_request_seen_at"]
            cur.execute(
                f"""
                SELECT pl.*, b.name AS breed_name, pt.name AS species_name, pt.slug AS species_slug,
                       pt.image_url AS default_pet_image, s.name AS shop_name, s.locality AS shop_locality, s.phone AS shop_phone,
                       (SELECT COUNT(*) FROM pet_favorites pf WHERE pf.listing_id = pl.id) AS favorites_count,
                       (SELECT COUNT(*) FROM pet_enquiries pe WHERE pe.listing_id = pl.id) AS enquiries_count
                FROM pet_listings pl
                JOIN breeds b ON b.id = pl.breed_id
                JOIN pet_types pt ON pt.id = pl.pet_type_id
                JOIN shops s ON s.id = pl.shop_id
                WHERE pl.shop_id = %s
                {'AND pl.pet_type_id IN (SELECT id FROM pet_types WHERE slug = ANY(%s))' if PET_TYPE_FOCUS else ''}
                ORDER BY pl.created_at DESC
                """,
                (shop["id"], *([focus_slugs()] if PET_TYPE_FOCUS else [])),
            )
            listings = _attach_media_and_age(cur, cur.fetchall(), hide_private_phone=False)

            stats = {
                "total": len(listings),
                "available": sum(1 for x in listings if x["availability_status"] == "available" and x["approval_status"] in ("approved", "published")),
                "reserved": sum(1 for x in listings if x["availability_status"] == "reserved"),
                "sold": sum(1 for x in listings if x["availability_status"] == "sold"),
                "pending_approval": sum(1 for x in listings if x["approval_status"] == "pending_approval"),
                "rejected": sum(1 for x in listings if x["approval_status"] in ("rejected", "modifications_requested")),
                "total_favorites": sum(int(x.get("favorites_count") or 0) for x in listings),
                "total_views": sum(int(x.get("views_count") or 0) for x in listings),
            }

            cur.execute(
                f"""
                SELECT pe.*, pl.pet_name, b.name AS breed_name
                FROM pet_enquiries pe
                JOIN pet_listings pl ON pl.id = pe.listing_id
                JOIN breeds b ON b.id = pl.breed_id
                WHERE pe.shop_id = %s
                {'AND pl.pet_type_id IN (SELECT id FROM pet_types WHERE slug = ANY(%s))' if PET_TYPE_FOCUS else ''}
                ORDER BY pe.created_at DESC
                LIMIT 50
                """,
                (shop["id"], *([focus_slugs()] if PET_TYPE_FOCUS else [])),
            )
            enquiries = cur.fetchall()

            cur.execute(
                f"""
                SELECT br.*, pt.name AS species_name
                FROM breed_requests br
                JOIN pet_types pt ON pt.id = br.pet_type_id
                WHERE br.shop_id = %s
                {'AND br.pet_type_id IN (SELECT id FROM pet_types WHERE slug = ANY(%s))' if PET_TYPE_FOCUS else ''}
                ORDER BY br.created_at DESC
                """,
                (shop["id"], *([focus_slugs()] if PET_TYPE_FOCUS else [])),
            )
            breed_requests = cur.fetchall()

            # Highlight admin decisions the shop has not opened yet. The seen
            # stamps are per-section: listings clear when this endpoint runs
            # (listings is the default view), breed requests via
            # POST /shop/breed-requests/seen, enquiries via PATCH status.
            for l in listings:
                l["is_new_update"] = bool(
                    l.get("reviewed_at") and (listing_seen_at is None or l["reviewed_at"] > listing_seen_at)
                )
            for br in breed_requests:
                br["is_new_update"] = br["status"] != "pending" and (
                    breed_req_seen_at is None or br["updated_at"] > breed_req_seen_at
                )
            cur.execute("UPDATE shops SET pet_listing_seen_at = NOW() WHERE id = %s", (shop["id"],))
            events.notify(cur, events.shop_topic(shop["id"]))
            conn.commit()

            payload = {"listings": listings, "stats": stats, "enquiries": enquiries, "breed_requests": breed_requests}
    for url in purged_urls:
        delete_from_supabase_storage(url)
    return payload


@router.post("/shop/pets")
def shop_create_pet(body: ShopPetListingCreate, user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            _ensure_pair_price_columns(cur)
            shop = _get_owner_shop(cur, user["id"])
            cur.execute("SELECT id, name, pet_type_id FROM breeds WHERE id = %s AND is_active = TRUE", (body.breed_id,))
            breed = cur.fetchone()
            if not breed or breed["pet_type_id"] != body.pet_type_id:
                raise HTTPException(status_code=400, detail="Selected breed is not valid for this species")
            if PET_TYPE_FOCUS:
                allowed = focus_pet_types(cur)
                if allowed and body.pet_type_id not in {t["id"] for t in allowed}:
                    names = " or ".join(t["name"] for t in allowed)
                    raise HTTPException(status_code=422, detail={"code": "pet_type_not_allowed", "message": f"Only {names} listings are supported right now"})

            slug = _slugify(f"{breed['name']}-{body.pet_name or 'pet'}")
            # Listings go live immediately — no admin approval required.
            approval_status = "approved"
            price_val = None if body.price_type == "contact_for_price" else body.price_inr
            male_price, female_price = _resolve_pair_prices(
                body.gender, body.price_type, body.male_price_inr, body.female_price_inr
            )

            cur.execute(
                """
                INSERT INTO pet_listings (
                    shop_id, pet_type_id, breed_id, slug, pet_name, age_months, date_of_birth,
                    gender, color, description, price_inr, male_price_inr, female_price_inr,
                    price_type, availability_status,
                    approval_status, vaccination_details, deworming_details, vet_exam_details,
                    mother_name, mother_description, father_name, father_description,
                    show_shop_phone, whatsapp_number
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s
                )
                RETURNING *
                """,
                (
                    shop["id"], body.pet_type_id, body.breed_id, slug, body.pet_name.strip(),
                    body.age_months, body.date_of_birth, body.gender, body.color.strip(),
                    body.description.strip(), price_val, male_price, female_price,
                    body.price_type, body.availability_status,
                    approval_status, body.vaccination_details.strip(), body.deworming_details.strip(),
                    body.vet_exam_details.strip(), body.mother_name.strip(), body.mother_description.strip(),
                    body.father_name.strip(), body.father_description.strip(),
                    body.show_shop_phone, (body.whatsapp_number or shop.get("phone") or "").strip(),
                ),
            )
            listing = cur.fetchone()
            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
            cache.invalidate_prefix("pet_discovery:")
            return {"listing": listing}


@router.patch("/shop/pets/{listing_id}")
def shop_update_pet(listing_id: int, body: ShopPetListingUpdate, user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user["id"])
            cur.execute("SELECT * FROM pet_listings WHERE id = %s AND shop_id = %s", (listing_id, shop["id"]))
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Pet listing not found")

            _ensure_sold_at_column(cur)
            _ensure_pair_price_columns(cur)
            new_approval = existing["approval_status"]
            if body.submit_for_approval is True:
                # Publishing is instant — shops no longer wait for admin approval.
                new_approval = "approved"
            elif body.submit_for_approval is False and existing["approval_status"] in ("draft", "pending_approval"):
                new_approval = "approved"

            new_price_type = body.price_type if body.price_type is not None else existing["price_type"]
            new_price = None if new_price_type == "contact_for_price" else (body.price_inr if body.price_inr is not None else existing["price_inr"])

            # Per-sex prices: explicit keys (even null) overwrite; omitted keys
            # keep the stored value; non-Pair/contact-for-price clears both.
            new_gender = body.gender if body.gender is not None else existing["gender"]
            male_in = body.male_price_inr if "male_price_inr" in body.model_fields_set else existing.get("male_price_inr")
            female_in = body.female_price_inr if "female_price_inr" in body.model_fields_set else existing.get("female_price_inr")
            new_male_price, new_female_price = _resolve_pair_prices(new_gender, new_price_type, male_in, female_in)

            new_availability = body.availability_status if body.availability_status is not None else existing["availability_status"]
            cur.execute(
                """
                UPDATE pet_listings
                SET pet_name = %s, age_months = %s, date_of_birth = %s, gender = %s, color = %s,
                    description = %s, price_inr = %s, male_price_inr = %s, female_price_inr = %s,
                    price_type = %s, availability_status = %s,
                    sold_at = CASE WHEN %s = 'sold' THEN COALESCE(sold_at, NOW()) ELSE NULL END,
                    approval_status = %s, vaccination_details = %s, deworming_details = %s,
                    vet_exam_details = %s, mother_name = %s, mother_description = %s,
                    father_name = %s, father_description = %s, show_shop_phone = %s,
                    whatsapp_number = %s, updated_at = NOW()
                WHERE id = %s AND shop_id = %s
                RETURNING *
                """,
                (
                    body.pet_name if body.pet_name is not None else existing["pet_name"],
                    body.age_months if body.age_months is not None else existing["age_months"],
                    body.date_of_birth if body.date_of_birth is not None else existing["date_of_birth"],
                    new_gender,
                    body.color if body.color is not None else existing["color"],
                    body.description if body.description is not None else existing["description"],
                    new_price,
                    new_male_price,
                    new_female_price,
                    new_price_type,
                    new_availability,
                    new_availability,
                    new_approval,
                    body.vaccination_details if body.vaccination_details is not None else existing["vaccination_details"],
                    body.deworming_details if body.deworming_details is not None else existing["deworming_details"],
                    body.vet_exam_details if body.vet_exam_details is not None else existing["vet_exam_details"],
                    body.mother_name if body.mother_name is not None else existing["mother_name"],
                    body.mother_description if body.mother_description is not None else existing["mother_description"],
                    body.father_name if body.father_name is not None else existing["father_name"],
                    body.father_description if body.father_description is not None else existing["father_description"],
                    body.show_shop_phone if body.show_shop_phone is not None else existing["show_shop_phone"],
                    body.whatsapp_number if body.whatsapp_number is not None else existing["whatsapp_number"],
                    listing_id,
                    shop["id"],
                ),
            )
            updated = cur.fetchone()
            conn.commit()
            cache.invalidate_prefix("pet_discovery:")
            return {"listing": updated}


@router.post("/shop/pets/{listing_id}/media")
async def shop_upload_pet_media(
    listing_id: int,
    file: UploadFile = File(...),
    media_category: str = Form("PET_PHOTO"),
    is_primary: bool = Form(False),
    replace: bool = Form(False),
    user: dict = Depends(require_role("shop_owner", "admin")),
):
    allowed_cats = {"MAIN_VIDEO", "PET_PHOTO", "PLAYING_VIDEO", "MOTHER_PHOTO", "MOTHER_VIDEO", "FATHER_PHOTO", "FATHER_VIDEO", "OTHER"}
    if media_category not in allowed_cats:
        raise HTTPException(status_code=400, detail="Invalid media_category")

    file_bytes = await file.read()
    if not file_bytes or len(file_bytes) > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File must be between 1 byte and 50 MB")

    ct = file.content_type or "application/octet-stream"
    media_type = "video" if ct.startswith("video/") else ("document" if ct == "application/pdf" else "image")

    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user["id"])
            cur.execute("SELECT id FROM pet_listings WHERE id = %s AND shop_id = %s", (listing_id, shop["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Pet listing not found")

            uploaded = upload_to_supabase_storage(
                file_bytes=file_bytes,
                filename=file.filename or f"pet-{listing_id}",
                content_type=ct,
                folder=f"shop-{shop['id']}/listing-{listing_id}",
            )

            replaced_urls: list[str] = []
            # MAIN_VIDEO is single-slot and always replaces. Other slots
            # (photo, mother, father) replace only when replace=true — the
            # Upload Media modal appends instead.
            slot_categories = {
                "PET_PHOTO": ("PET_PHOTO",),
                "MOTHER_PHOTO": ("MOTHER_PHOTO", "MOTHER_VIDEO"),
                "MOTHER_VIDEO": ("MOTHER_PHOTO", "MOTHER_VIDEO"),
                "FATHER_PHOTO": ("FATHER_PHOTO", "FATHER_VIDEO"),
                "FATHER_VIDEO": ("FATHER_PHOTO", "FATHER_VIDEO"),
            }
            slot_cats = ["MAIN_VIDEO"] if media_category == "MAIN_VIDEO" else (list(slot_categories.get(media_category, ())) if replace else [])
            if slot_cats:
                cur.execute("SELECT url FROM pet_listing_media WHERE listing_id = %s AND media_category = ANY(%s)", (listing_id, slot_cats))
                replaced_urls = [r["url"] for r in cur.fetchall() if r.get("url")]
                cur.execute("DELETE FROM pet_listing_media WHERE listing_id = %s AND media_category = ANY(%s)", (listing_id, slot_cats))
            elif is_primary:
                cur.execute("UPDATE pet_listing_media SET is_primary = FALSE WHERE listing_id = %s AND media_category = 'MAIN_VIDEO'", (listing_id,))

            cur.execute(
                """
                INSERT INTO pet_listing_media (listing_id, media_category, media_type, url, thumbnail_url, storage_path, is_primary)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    listing_id,
                    media_category,
                    media_type,
                    uploaded["url"],
                    uploaded["url"] if media_type == "image" else "",
                    uploaded["storage_path"],
                    bool(is_primary or media_category == "MAIN_VIDEO"),
                ),
            )
            media = cur.fetchone()
            conn.commit()
            cache.invalidate_prefix("pet_discovery:")
            for url in replaced_urls:
                delete_from_supabase_storage(url)
            return {"media": media}


@router.delete("/shop/pets/{listing_id}")
def shop_delete_pet(listing_id: int, user: dict = Depends(require_role("shop_owner", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user["id"])
            cur.execute("SELECT id FROM pet_listings WHERE id = %s AND shop_id = %s", (listing_id, shop["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Pet listing not found")
            cur.execute("SELECT url FROM pet_listing_media WHERE listing_id = %s", (listing_id,))
            urls = [r["url"] for r in cur.fetchall() if r.get("url")]
            cur.execute("DELETE FROM pet_listings WHERE id = %s", (listing_id,))
            conn.commit()
    cache.invalidate_prefix("pet_discovery:")
    for url in urls:
        delete_from_supabase_storage(url)
    return {"deleted": True}


def _approve_breed_request(cur, request_id: int, admin_notes: str) -> dict:
    """Approve a breed request: create/reactivate the centralized breed and mark
    the request approved. Caller owns commit + cache invalidation."""
    cur.execute(
        """
        SELECT br.*, pt.slug AS species_slug
        FROM breed_requests br
        JOIN pet_types pt ON pt.id = br.pet_type_id
        WHERE br.id = %s
        """,
        (request_id,),
    )
    br = cur.fetchone()
    bslug = _slugify(f"{br['species_slug']}-{br['proposed_name']}")
    cur.execute(
        """
        INSERT INTO breeds (pet_type_id, name, normalized_name, slug, description, reference_image_url)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (pet_type_id, normalized_name) DO UPDATE SET is_active = TRUE
        RETURNING id
        """,
        (br["pet_type_id"], br["proposed_name"], br["normalized_name"], bslug, br["description"], br["reference_image_url"]),
    )
    created_breed_id = cur.fetchone()["id"]
    cur.execute(
        """
        UPDATE breed_requests
        SET status = 'approved', admin_notes = %s, created_breed_id = %s, updated_at = NOW()
        WHERE id = %s
        RETURNING *
        """,
        (admin_notes, created_breed_id, request_id),
    )
    return cur.fetchone()


@router.post("/shop/breed-requests")
def shop_request_breed(body: BreedRequestCreate, user: dict = Depends(require_role("shop_owner", "admin"))):
    norm = body.proposed_name.strip().lower()
    if len(norm) < 2:
        raise HTTPException(status_code=400, detail="Breed name is too short")
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user["id"])
            if PET_TYPE_FOCUS:
                allowed = focus_pet_types(cur)
                if allowed and body.pet_type_id not in {t["id"] for t in allowed}:
                    names = " or ".join(t["name"] for t in allowed)
                    raise HTTPException(status_code=422, detail={"code": "pet_type_not_allowed", "message": f"Only {names} breeds are supported right now"})
            # Prevent duplicate existing breed
            cur.execute("SELECT id, name FROM breeds WHERE pet_type_id = %s AND normalized_name = %s", (body.pet_type_id, norm))
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="This breed already exists in the centralized breed master")
            # Prevent duplicate pending request
            cur.execute(
                "SELECT id FROM breed_requests WHERE pet_type_id = %s AND normalized_name = %s AND status = 'pending'",
                (body.pet_type_id, norm),
            )
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="A pending request for this breed already exists")

            cur.execute(
                """
                INSERT INTO breed_requests (shop_id, pet_type_id, proposed_name, normalized_name, description, reference_image_url, reason)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (shop["id"], body.pet_type_id, body.proposed_name.strip(), norm, body.description.strip(), body.reference_image_url.strip(), body.reason.strip()),
            )
            req_row = cur.fetchone()
            if AUTO_APPROVE_SHOP_REQUESTS:
                req_row = _approve_breed_request(cur, req_row["id"], "Auto-approved (pilot mode)")
            events.notify(cur, events.shop_topic(shop["id"]))
            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
    if AUTO_APPROVE_SHOP_REQUESTS:
        cache.invalidate_prefix("pet_discovery:")
    return {"breed_request": req_row}


@router.post("/shop/breed-requests/seen")
def shop_mark_breed_requests_seen(user: dict = Depends(require_role("shop_owner", "admin"))):
    """Stamp that the shop opened the Breed Requests section; clears the
    decision badge (breed_request_updates) until the next admin action."""
    with get_db() as conn:
        with conn.cursor() as cur:
            ensure_pet_notification_schema(cur)
            shop = _get_owner_shop(cur, user["id"])
            cur.execute("UPDATE shops SET breed_request_seen_at = NOW() WHERE id = %s", (shop["id"],))
            events.notify(cur, events.shop_topic(shop["id"]))
            conn.commit()
            return {"seen": True}


class ShopEnquiryUpdate(BaseModel):
    status: str


@router.patch("/shop/enquiries/{enquiry_id}")
def shop_update_enquiry_status(enquiry_id: int, body: ShopEnquiryUpdate, user: dict = Depends(require_role("shop_owner", "admin"))):
    """Let the shop track enquiry follow-up: new → contacted → closed."""
    if body.status not in ("new", "contacted", "closed"):
        raise HTTPException(status_code=400, detail="Invalid status")
    with get_db() as conn:
        with conn.cursor() as cur:
            shop = _get_owner_shop(cur, user["id"])
            cur.execute(
                "UPDATE pet_enquiries SET status = %s WHERE id = %s AND shop_id = %s RETURNING *",
                (body.status, enquiry_id, shop["id"]),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Enquiry not found")
            events.notify(cur, events.shop_topic(shop["id"]))
            events.notify(cur, events.ADMIN_TOPIC, "analytics")
            conn.commit()
            return {"enquiry": row}


# =============================================================================
# ADMIN PORTAL: BREED MASTER, BREED REQUESTS, PET LISTING MODERATION
# =============================================================================
class AdminBreedCreate(BaseModel):
    pet_type_id: int
    name: str
    description: str = ""
    origin: str = ""
    size_category: str = ""


class AdminBreedToggle(BaseModel):
    is_active: bool


class AdminBreedRequestReview(BaseModel):
    action: str  # approve | reject | clarification_requested
    admin_notes: str = ""


class AdminPetReview(BaseModel):
    action: str  # approve | reject | modifications_requested | suspend
    admin_review_notes: str = ""
    health_verified_by_platform: Optional[bool] = None


@router.get("/admin/pet-discovery")
def admin_pet_discovery_overview(user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT pl.*, b.name AS breed_name, pt.name AS species_name, pt.slug AS species_slug,
                       pt.image_url AS default_pet_image, s.name AS shop_name, s.locality AS shop_locality, s.phone AS shop_phone
                FROM pet_listings pl
                JOIN breeds b ON b.id = pl.breed_id
                JOIN pet_types pt ON pt.id = pl.pet_type_id
                JOIN shops s ON s.id = pl.shop_id
                {'WHERE pt.slug = ANY(%s)' if PET_TYPE_FOCUS else ''}
                ORDER BY (CASE WHEN pl.approval_status = 'pending_approval' THEN 0 ELSE 1 END), pl.created_at DESC
                """
            , [focus_slugs()] if PET_TYPE_FOCUS else [])
            listings = _attach_media_and_age(cur, cur.fetchall(), hide_private_phone=False)

            cur.execute(
                f"""
                SELECT b.*, pt.name AS species_name, pt.slug AS species_slug,
                       (SELECT COUNT(*) FROM pet_listings pl WHERE pl.breed_id = b.id) AS listing_count
                FROM breeds b
                JOIN pet_types pt ON pt.id = b.pet_type_id
                {'WHERE pt.slug = ANY(%s)' if PET_TYPE_FOCUS else ''}
                ORDER BY pt.display_order ASC, b.name ASC
                """
            , [focus_slugs()] if PET_TYPE_FOCUS else [])
            breeds = cur.fetchall()

            cur.execute(
                f"""
                SELECT br.*, s.name AS shop_name, pt.name AS species_name
                FROM breed_requests br
                JOIN shops s ON s.id = br.shop_id
                JOIN pet_types pt ON pt.id = br.pet_type_id
                {'WHERE pt.slug = ANY(%s)' if PET_TYPE_FOCUS else ''}
                ORDER BY (CASE WHEN br.status = 'pending' THEN 0 ELSE 1 END), br.created_at DESC
                """
            , [focus_slugs()] if PET_TYPE_FOCUS else [])
            breed_requests = cur.fetchall()

            return {"listings": listings, "breeds": breeds, "breed_requests": breed_requests}


@router.post("/admin/breeds")
def admin_create_breed(body: AdminBreedCreate, user: dict = Depends(require_role("admin"))):
    norm = body.name.strip().lower()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT slug FROM pet_types WHERE id = %s", (body.pet_type_id,))
            pt = cur.fetchone()
            if not pt:
                raise HTTPException(status_code=404, detail="Species not found")
            if PET_TYPE_FOCUS:
                allowed = focus_pet_types(cur)
                if allowed and body.pet_type_id not in {t["id"] for t in allowed}:
                    names = ", ".join(t["name"] for t in allowed)
                    raise HTTPException(status_code=422, detail={"code": "pet_type_not_allowed", "message": f"Only {names} breeds are supported right now"})
            bslug = _slugify(f"{pt['slug']}-{body.name}")
            cur.execute(
                """
                INSERT INTO breeds (pet_type_id, name, normalized_name, slug, description, origin, size_category)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (pet_type_id, normalized_name) DO UPDATE SET is_active = TRUE, description = COALESCE(NULLIF(EXCLUDED.description, ''), breeds.description)
                RETURNING *
                """,
                (body.pet_type_id, body.name.strip(), norm, bslug, body.description.strip(), body.origin.strip(), body.size_category.strip()),
            )
            breed = cur.fetchone()
            conn.commit()
            cache.invalidate_prefix("pet_discovery:")
            return {"breed": breed}


@router.patch("/admin/breeds/{breed_id}")
def admin_toggle_breed(breed_id: int, body: AdminBreedToggle, user: dict = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE breeds SET is_active = %s WHERE id = %s RETURNING *", (body.is_active, breed_id))
            b = cur.fetchone()
            if not b:
                raise HTTPException(status_code=404, detail="Breed not found")
            conn.commit()
            cache.invalidate_prefix("pet_discovery:")
            return {"breed": b}


@router.patch("/admin/breed-requests/{request_id}")
def admin_review_breed_request(request_id: int, body: AdminBreedRequestReview, user: dict = Depends(require_role("admin"))):
    if body.action not in ("approve", "reject", "clarification_requested"):
        raise HTTPException(status_code=400, detail="Invalid review action")
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT br.*, pt.slug AS species_slug
                FROM breed_requests br
                JOIN pet_types pt ON pt.id = br.pet_type_id
                WHERE br.id = %s
                """,
                (request_id,),
            )
            br = cur.fetchone()
            if not br:
                raise HTTPException(status_code=404, detail="Breed request not found")

            if body.action == "approve":
                updated = _approve_breed_request(cur, request_id, body.admin_notes.strip())
            else:
                new_status = "rejected" if body.action == "reject" else "clarification_requested"
                cur.execute(
                    """
                    UPDATE breed_requests
                    SET status = %s, admin_notes = %s, updated_at = NOW()
                    WHERE id = %s
                    RETURNING *
                    """,
                    (new_status, body.admin_notes.strip(), request_id),
                )
                updated = cur.fetchone()
            events.notify(cur, events.shop_topic(br["shop_id"]))
            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
            cache.invalidate_prefix("pet_discovery:")
            return {"breed_request": updated}


@router.patch("/admin/pets/{listing_id}/review")
def admin_review_pet_listing(listing_id: int, body: AdminPetReview, user: dict = Depends(require_role("admin"))):
    mapping = {
        "approve": "published",
        "reject": "rejected",
        "modifications_requested": "modifications_requested",
        "suspend": "suspended",
    }
    if body.action not in mapping:
        raise HTTPException(status_code=400, detail="Invalid review action")
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT health_verified_by_platform FROM pet_listings WHERE id = %s", (listing_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Pet listing not found")

            verified = body.health_verified_by_platform if body.health_verified_by_platform is not None else row["health_verified_by_platform"]
            ensure_pet_notification_schema(cur)
            cur.execute(
                """
                UPDATE pet_listings
                SET approval_status = %s, admin_review_notes = %s, health_verified_by_platform = %s,
                    reviewed_at = NOW(), updated_at = NOW()
                WHERE id = %s
                RETURNING *
                """,
                (mapping[body.action], body.admin_review_notes.strip(), verified, listing_id),
            )
            updated = cur.fetchone()
            events.notify(cur, events.shop_topic(updated["shop_id"]))
            events.notify(cur, events.ADMIN_TOPIC)
            conn.commit()
            cache.invalidate_prefix("pet_discovery:")
            return {"listing": updated}
