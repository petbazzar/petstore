"""ServiceabilityService — decides whether a shop can deliver to a location.

Inputs : customer lat/lng, customer pincode, shop_id, optional order subtotal.
Outputs: deliverable, distance_km, delivery_fee_inr, estimated_time,
         min_order_inr, below_min_order, reason.

Eligibility: radius-based (shops.max_delivery_km), pincode-based
(shop_serviceable_pincodes), or both — per shop_delivery_settings.delivery_mode.
Excluded pincodes always win over both modes. Disabled delivery always fails.
"""
from typing import Optional

from app.db import calc_distance_km, compute_delivery_quote
from app.services.tables import ensure_location_tables

DEFAULT_SETTINGS = {
    "delivery_enabled": True,
    "delivery_mode": "radius",
    "min_order_inr": 0.0,
    "default_eta_label": "Same Day",
}


def _settings_for(cur, shop_id: int) -> dict:
    cur.execute(
        "SELECT delivery_enabled, delivery_mode, min_order_inr, default_eta_label "
        "FROM shop_delivery_settings WHERE shop_id = %s",
        (shop_id,),
    )
    row = cur.fetchone()
    if not row:
        return dict(DEFAULT_SETTINGS)
    return {
        "delivery_enabled": bool(row["delivery_enabled"]),
        "delivery_mode": row["delivery_mode"],
        "min_order_inr": float(row["min_order_inr"]),
        "default_eta_label": row["default_eta_label"] or "Same Day",
    }


def _pincode_config(cur, shop_id: int) -> tuple[set[str], set[str]]:
    cur.execute(
        "SELECT pincode, is_excluded FROM shop_serviceable_pincodes WHERE shop_id = %s",
        (shop_id,),
    )
    included, excluded = set(), set()
    for r in cur.fetchall():
        (excluded if r["is_excluded"] else included).add(str(r["pincode"]))
    return included, excluded


def check_serviceability(
    cur,
    shop: dict,
    lat: float,
    lng: float,
    pincode: str = "",
    order_subtotal: float = 0.0,
) -> dict:
    """Evaluate one shop row (must include id, name, latitude, longitude,
    max_delivery_km, free_delivery_above_inr, status). Never raises."""
    ensure_location_tables(cur.connection)

    pincode = (pincode or "").strip()
    dist = calc_distance_km(lat, lng, float(shop["latitude"]), float(shop["longitude"]))
    settings = _settings_for(cur, shop["id"])
    included_pins, excluded_pins = _pincode_config(cur, shop["id"])
    cur.execute(
        "SELECT min_km, max_km, charge_inr, estimated_time_label "
        "FROM shop_delivery_slabs WHERE shop_id = %s ORDER BY min_km",
        (shop["id"],),
    )
    slabs = cur.fetchall()

    result = {
        "shop_id": shop["id"],
        "shop_name": shop.get("name"),
        "deliverable": False,
        "distance_km": dist,
        "delivery_fee_inr": None,
        "estimated_time": None,
        "delivery_mode": settings["delivery_mode"],
        "delivery_enabled": settings["delivery_enabled"],
        "min_order_inr": settings["min_order_inr"],
        "below_min_order": False,
        "reason": None,
    }

    if shop.get("status") != "approved":
        result["reason"] = "Shop is not active"
        return result
    if not settings["delivery_enabled"]:
        result["reason"] = "Delivery is currently disabled by this shop"
        return result
    if pincode and pincode in excluded_pins:
        result["reason"] = f"Does not deliver to pincode {pincode} (excluded area)"
        return result

    max_km = float(shop["max_delivery_km"])
    within_radius = dist <= max_km
    pincode_match = bool(pincode) and pincode in included_pins
    mode = settings["delivery_mode"]

    if mode == "radius":
        eligible, reason = within_radius, f"{dist} km away — delivers within {max_km} km only"
    elif mode == "pincode":
        if not included_pins:
            eligible, reason = False, "Shop has no serviceable pincodes configured"
        elif not pincode:
            eligible, reason = False, "Shop delivers by pincode only — enter your pincode"
        else:
            eligible, reason = pincode_match, f"Does not deliver to pincode {pincode}"
    else:  # both
        if within_radius or pincode_match:
            eligible, reason = True, None
        elif not pincode:
            eligible, reason = False, f"{dist} km away — outside {max_km} km radius and no pincode match"
        else:
            eligible, reason = False, f"{dist} km away — outside {max_km} km radius and pincode {pincode} not served"

    if not eligible:
        result["reason"] = reason or "Not deliverable to this location"
        return result

    quote = compute_delivery_quote(
        dist, max_km, float(shop["free_delivery_above_inr"]), slabs, order_subtotal=order_subtotal
    )
    if quote["can_deliver"]:
        fee, eta = float(quote["delivery_charge_inr"]), quote["estimated_time"]
    else:
        # Deliverable via pincode but beyond slab/radius coverage: use top slab
        # fee and the shop's default ETA so checkout still gets a charge.
        fee = float(slabs[-1]["charge_inr"]) if slabs else 40.0
        eta = settings["default_eta_label"]

    result["deliverable"] = True
    result["delivery_fee_inr"] = fee
    result["estimated_time"] = eta
    result["max_delivery_km"] = max_km
    result["free_delivery_above_inr"] = float(shop["free_delivery_above_inr"])
    if settings["min_order_inr"] > 0 and order_subtotal and order_subtotal < settings["min_order_inr"]:
        result["below_min_order"] = True
        result["reason"] = f"Minimum order ₹{settings['min_order_inr']:.0f} for this shop"
    return result


def serviceability_by_id(
    cur,
    shop_id: int,
    lat: float,
    lng: float,
    pincode: str = "",
    order_subtotal: float = 0.0,
) -> dict:
    cur.execute(
        "SELECT id, name, status, latitude, longitude, max_delivery_km, "
        "free_delivery_above_inr FROM shops WHERE id = %s",
        (shop_id,),
    )
    shop = cur.fetchone()
    if not shop:
        return {
            "shop_id": shop_id,
            "deliverable": False,
            "distance_km": None,
            "delivery_fee_inr": None,
            "estimated_time": None,
            "reason": "Shop not found",
        }
    return check_serviceability(cur, shop, lat, lng, pincode, order_subtotal)
