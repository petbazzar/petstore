"""Quick-add offers for single-shop storefronts.

When the catalog is pinned to one seller (shop subdomain / ?shop_id=), each
product card can offer a one-tap "Add to Cart" without opening the detail
page. For that the card needs a concrete listing: the shop's cheapest
in-stock variant listing plus the delivery quote. Delivery is shop-level
(same distance/slabs for every product), so the quote is computed once and
only the free-delivery threshold is re-applied per item price — matching how
the product-detail endpoint passes the item price as order_subtotal.
"""
from typing import Optional

from app.services.serviceability import check_serviceability


def build_quick_add_offer(listing: dict, svc: dict, free_above: float) -> dict:
    """Pure shaping of one product's quick-add payload.

    `listing` is a shop_listings+product_variants row, `svc` the shop's
    check_serviceability result, `free_above` the shop's free-delivery
    threshold. Returns the dict attached as `shop_offer` on the product row.
    """
    price = float(listing["price_inr"])
    fee = svc.get("delivery_fee_inr")
    if fee is not None and free_above > 0 and price >= free_above:
        fee = 0.0
    min_order = float(svc.get("min_order_inr") or 0)
    return {
        "listing_id": listing["listing_id"],
        "variant_id": listing["variant_id"],
        "variant_label": listing["variant_label"],
        "price_inr": price,
        "stock_qty": listing["stock_qty"],
        "image_url": listing["image_url"],
        "can_deliver": bool(svc.get("deliverable")),
        "delivery_charge_inr": fee,
        "distance_km": svc.get("distance_km"),
        "estimated_time": svc.get("estimated_time"),
        "free_delivery_above_inr": free_above,
        "below_min_order": min_order > 0 and price < min_order,
    }


def attach_shop_offers(
    cur,
    products: list,
    shop_id: Optional[int],
    lat: float,
    lng: float,
    pincode: str = "",
    variant_level: bool = False,
) -> None:
    """Attach `shop_offer` to each product row in-place when the request is
    scoped to one shop. Product-level rows get the shop's cheapest in-stock
    listing; variant_view rows get the listing for that exact variant."""
    if shop_id is None:
        return
    for p in products:
        p["shop_offer"] = None
    if not products:
        return
    cur.execute(
        "SELECT id, name, locality, status, latitude, longitude, max_delivery_km, "
        "free_delivery_above_inr FROM shops WHERE id = %s",
        (shop_id,),
    )
    shop = cur.fetchone()
    if not shop:
        return
    svc = check_serviceability(cur, shop, lat, lng, pincode)
    if variant_level:
        # One listing exists per (shop, variant) — match rows 1:1 by variant.
        cur.execute(
            """
            SELECT pv.master_product_id,
                sl.id AS listing_id,
                pv.id AS variant_id,
                pv.label AS variant_label,
                sl.price_inr,
                sl.stock_qty,
                NULLIF(pv.image_url, '') AS image_url
            FROM shop_listings sl
            JOIN product_variants pv ON pv.id = sl.variant_id AND pv.is_active = TRUE
            WHERE sl.shop_id = %s AND sl.is_active = TRUE AND sl.stock_qty > 0
              AND sl.variant_id = ANY(%s)
            """,
            (shop_id, [p["variant_id"] for p in products]),
        )
        by_row = {r["variant_id"]: r for r in cur.fetchall()}
    else:
        cur.execute(
            """
            SELECT DISTINCT ON (pv.master_product_id)
                pv.master_product_id,
                sl.id AS listing_id,
                pv.id AS variant_id,
                pv.label AS variant_label,
                sl.price_inr,
                sl.stock_qty,
                NULLIF(pv.image_url, '') AS image_url
            FROM shop_listings sl
            JOIN product_variants pv ON pv.id = sl.variant_id AND pv.is_active = TRUE
            WHERE sl.shop_id = %s AND sl.is_active = TRUE AND sl.stock_qty > 0
              AND pv.master_product_id = ANY(%s)
            ORDER BY pv.master_product_id, sl.price_inr ASC, pv.weight_grams ASC
            """,
            (shop_id, [p["id"] for p in products]),
        )
        by_row = {r["master_product_id"]: r for r in cur.fetchall()}
    free_above = float(shop["free_delivery_above_inr"] or 0)
    for p in products:
        row = by_row.get(p["variant_id"] if variant_level else p["id"])
        if row:
            offer = build_quick_add_offer(row, svc, free_above)
            # Shop identity rides along so any single-shop context (subdomain
            # or ?shop_id=) can build a complete cart item client-side.
            offer["shop_id"] = shop["id"]
            offer["shop_name"] = shop["name"]
            offer["shop_locality"] = shop.get("locality")
            p["shop_offer"] = offer
