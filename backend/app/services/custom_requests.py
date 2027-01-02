"""Shared resolution logic for shop custom product ("missing product") requests.

Used by the admin approve-create endpoint and by pilot-mode auto-approval on
shop submission (config.AUTO_APPROVE_SHOP_REQUESTS). Callers run inside an open
transaction and are responsible for committing and cache invalidation.
"""
import json
import re
from typing import Optional

from app.services.variant_names import variant_display_name


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def create_master_product_for_request(
    cur,
    req: dict,
    *,
    sku: Optional[str] = None,
    admin_notes: str,
    actor_user_id: Optional[int],
    actor_role: str,
) -> dict:
    """Approve a custom product request by creating a new centrally managed
    master product + variant and publishing the shop listing.

    `req` is the full custom_product_requests row (must still be pending).
    Returns {"request", "product_id", "variant_id", "listing_id"}.
    """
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
        prod_slug = f"{prod_slug}-{req['id']}"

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

    sku = (sku or f"NEW-{brand_slug[:4].upper()}-{req['id']}").upper()
    cur.execute(
        """
        INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr, display_name)
        VALUES (%s, %s, %s, 1000, %s, %s) RETURNING id
        """,
        (product_id, sku, req["variant_label"], req["mrp_inr"], variant_display_name(req["product_name"], req["variant_label"])),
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
        (variant_id, admin_notes, actor_user_id, req["id"]),
    )
    updated = cur.fetchone()
    cur.execute(
        "INSERT INTO audit_logs (actor_user_id, actor_role, action, entity_type, entity_id, details_json) VALUES (%s, %s, 'custom_product_created_master', 'master_product', %s, %s)",
        (actor_user_id, actor_role, product_id, json.dumps({"request_id": req["id"], "sku": sku, "listing_id": listing_id})),
    )
    return {"request": updated, "product_id": product_id, "variant_id": variant_id, "listing_id": listing_id}
