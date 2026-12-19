"""DeliveryConfigurationService — read/write a shop's delivery coverage:
enable/disable, mode (radius | pincode | both), min order, serviceable and
excluded pincodes. Radius (shops.max_delivery_km), fee slabs and free-delivery
threshold stay in their existing tables for backward compatibility.
"""
import json
import re
from typing import Optional

from app.services.tables import ensure_location_tables

_PINCODE_RE = re.compile(r"^\d{6}$")
VALID_MODES = ("radius", "pincode", "both")


def get_delivery_config(cur, shop_id: int) -> dict:
    ensure_location_tables(cur.connection)
    cur.execute(
        "SELECT max_delivery_km, free_delivery_above_inr FROM shops WHERE id = %s",
        (shop_id,),
    )
    shop = cur.fetchone()
    cur.execute(
        "SELECT delivery_enabled, delivery_mode, min_order_inr, default_eta_label "
        "FROM shop_delivery_settings WHERE shop_id = %s",
        (shop_id,),
    )
    settings = cur.fetchone()
    cur.execute(
        "SELECT pincode, is_excluded FROM shop_serviceable_pincodes WHERE shop_id = %s ORDER BY pincode",
        (shop_id,),
    )
    pincodes = cur.fetchall()
    cur.execute(
        "SELECT min_km, max_km, charge_inr, estimated_time_label FROM shop_delivery_slabs "
        "WHERE shop_id = %s ORDER BY min_km",
        (shop_id,),
    )
    slabs = cur.fetchall()
    return {
        "shop_id": shop_id,
        "delivery_enabled": bool(settings["delivery_enabled"]) if settings else True,
        "delivery_mode": settings["delivery_mode"] if settings else "radius",
        "min_order_inr": float(settings["min_order_inr"]) if settings else 0.0,
        "default_eta_label": (settings["default_eta_label"] if settings else "Same Day") or "Same Day",
        "configured": settings is not None,
        "radius_km": float(shop["max_delivery_km"]) if shop else None,
        "free_delivery_above_inr": float(shop["free_delivery_above_inr"]) if shop else None,
        "serviceable_pincodes": [p["pincode"] for p in pincodes if not p["is_excluded"]],
        "excluded_pincodes": [p["pincode"] for p in pincodes if p["is_excluded"]],
        "slabs": slabs,
    }


def update_delivery_config(
    cur,
    shop_id: int,
    *,
    delivery_enabled: Optional[bool] = None,
    delivery_mode: Optional[str] = None,
    min_order_inr: Optional[float] = None,
    default_eta_label: Optional[str] = None,
    updated_by_user_id: Optional[int] = None,
) -> None:
    ensure_location_tables(cur.connection)
    cur.execute(
        """
        INSERT INTO shop_delivery_settings (shop_id, updated_by_user_id)
        VALUES (%s, %s)
        ON CONFLICT (shop_id) DO NOTHING
        """,
        (shop_id, updated_by_user_id),
    )
    if delivery_enabled is not None:
        cur.execute(
            "UPDATE shop_delivery_settings SET delivery_enabled = %s, updated_at = NOW(), updated_by_user_id = %s WHERE shop_id = %s",
            (delivery_enabled, updated_by_user_id, shop_id),
        )
    if delivery_mode is not None:
        if delivery_mode not in VALID_MODES:
            raise ValueError(f"delivery_mode must be one of {VALID_MODES}")
        cur.execute(
            "UPDATE shop_delivery_settings SET delivery_mode = %s, updated_at = NOW(), updated_by_user_id = %s WHERE shop_id = %s",
            (delivery_mode, updated_by_user_id, shop_id),
        )
    if min_order_inr is not None:
        if min_order_inr < 0:
            raise ValueError("min_order_inr cannot be negative")
        cur.execute(
            "UPDATE shop_delivery_settings SET min_order_inr = %s, updated_at = NOW(), updated_by_user_id = %s WHERE shop_id = %s",
            (min_order_inr, updated_by_user_id, shop_id),
        )
    if default_eta_label is not None:
        cur.execute(
            "UPDATE shop_delivery_settings SET default_eta_label = %s, updated_at = NOW(), updated_by_user_id = %s WHERE shop_id = %s",
            (default_eta_label.strip() or "Same Day", updated_by_user_id, shop_id),
        )


def set_pincodes(cur, shop_id: int, serviceable: list[str], excluded: list[str]) -> None:
    """Replace the full pincode lists. Raises ValueError on bad pincode or overlap."""
    ensure_location_tables(cur.connection)
    svc = {p.strip() for p in serviceable if p and p.strip()}
    exc = {p.strip() for p in excluded if p and p.strip()}
    for p in svc | exc:
        if not _PINCODE_RE.match(p):
            raise ValueError(f"Invalid pincode: {p}")
    overlap = svc & exc
    if overlap:
        raise ValueError(f"Pincodes cannot be both serviceable and excluded: {sorted(overlap)}")
    cur.execute("DELETE FROM shop_serviceable_pincodes WHERE shop_id = %s", (shop_id,))
    for p in sorted(svc):
        cur.execute(
            "INSERT INTO shop_serviceable_pincodes (shop_id, pincode, is_excluded) VALUES (%s, %s, FALSE)",
            (shop_id, p),
        )
    for p in sorted(exc):
        cur.execute(
            "INSERT INTO shop_serviceable_pincodes (shop_id, pincode, is_excluded) VALUES (%s, %s, TRUE)",
            (shop_id, p),
        )


def admin_delivery_overview(cur) -> list[dict]:
    """All shops with their delivery configuration state (for platform admin)."""
    ensure_location_tables(cur.connection)
    cur.execute(
        """
        SELECT s.id, s.name, s.slug, s.locality, s.pincode, s.status,
               s.latitude, s.longitude, s.max_delivery_km, s.free_delivery_above_inr,
               ds.delivery_enabled, ds.delivery_mode, ds.min_order_inr, ds.updated_at AS config_updated_at,
               (SELECT COUNT(*) FROM shop_serviceable_pincodes sp WHERE sp.shop_id = s.id AND NOT sp.is_excluded) AS serviceable_count,
               (SELECT COUNT(*) FROM shop_serviceable_pincodes sp WHERE sp.shop_id = s.id AND sp.is_excluded) AS excluded_count,
               (SELECT COUNT(*) FROM shop_delivery_slabs sl WHERE sl.shop_id = s.id) AS slab_count
        FROM shops s
        LEFT JOIN shop_delivery_settings ds ON ds.shop_id = s.id
        ORDER BY s.name
        """
    )
    rows = cur.fetchall()
    for r in rows:
        r["coverage_configured"] = (
            r["delivery_mode"] is not None
            and (r["delivery_mode"] != "pincode" or r["serviceable_count"] > 0)
        )
    return rows


def audit(cur, actor: dict, action: str, shop_id: int, details: dict) -> None:
    cur.execute(
        "INSERT INTO audit_logs (actor_user_id, actor_role, action, entity_type, entity_id, details_json) "
        "VALUES (%s, %s, %s, 'shop', %s, %s)",
        (actor["id"], actor["role"], action, shop_id, json.dumps(details)),
    )
