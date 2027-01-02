"""Tiered service pricing — weight-band & hourly modes for shop service packages.

A shop publishes ONE variant ("Premium Bath") with a weight→price matrix in
`price_bands` instead of one variant per weight category, so the customer
service list stays compact. `price_inr` on the package is always the "from"
display price (min band price) so existing list/sort logic is unchanged.

Band shape (ordered, ascending):
    [{"label": "Small (below 5 kg)", "min_kg": 0, "max_kg": 5, "price_inr": 199}]
`max_kg: null` = open-ended top band. Pure functions are unit-testable without
a DB; `ensure_service_pricing_schema` lazily applies migration 021.
"""

from __future__ import annotations

import threading
from typing import Optional

from psycopg.types.json import Jsonb

PRICING_MODES = ("flat", "weight_band", "hourly")

# Seed grid for the shop-portal editor — matches the standard grooming menu
# bands (Small → Giant). Shops can relabel, re-limit, add or remove rows.
STANDARD_WEIGHT_BANDS = [
    {"label": "Small (below 5 kg)", "min_kg": 0, "max_kg": 5, "price_inr": 0},
    {"label": "Medium (5 – 15 kg)", "min_kg": 5, "max_kg": 15, "price_inr": 0},
    {"label": "Large (15 – 25 kg)", "min_kg": 15, "max_kg": 25, "price_inr": 0},
    {"label": "XL (25 – 40 kg)", "min_kg": 25, "max_kg": 40, "price_inr": 0},
    {"label": "Giant (above 40 kg)", "min_kg": 40, "max_kg": None, "price_inr": 0},
]

_DDL = [
    "ALTER TABLE shop_service_packages ADD COLUMN IF NOT EXISTS pricing_mode VARCHAR(20) NOT NULL DEFAULT 'flat'",
    "ALTER TABLE shop_service_packages DROP CONSTRAINT IF EXISTS shop_service_packages_pricing_mode_check",
    "ALTER TABLE shop_service_packages ADD CONSTRAINT shop_service_packages_pricing_mode_check CHECK (pricing_mode IN ('flat','weight_band','hourly'))",
    "ALTER TABLE shop_service_packages ADD COLUMN IF NOT EXISTS price_bands JSONB NOT NULL DEFAULT '[]'::jsonb",
    "ALTER TABLE service_bookings ADD COLUMN IF NOT EXISTS pet_weight_kg NUMERIC(5,2)",
    "ALTER TABLE service_bookings ADD COLUMN IF NOT EXISTS price_band_label VARCHAR(80) NOT NULL DEFAULT ''",
    """CREATE TABLE IF NOT EXISTS service_booking_items (
        id SERIAL PRIMARY KEY,
        booking_id INT NOT NULL REFERENCES service_bookings(id) ON DELETE CASCADE,
        package_id INT NOT NULL REFERENCES shop_service_packages(id) ON DELETE CASCADE,
        service_type VARCHAR(30) NOT NULL DEFAULT 'grooming',
        variant_name VARCHAR(140) NOT NULL,
        pet_weight_kg NUMERIC(5,2),
        price_band_label VARCHAR(80) NOT NULL DEFAULT '',
        price_inr NUMERIC(10,2) NOT NULL,
        sort_order INT NOT NULL DEFAULT 0,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )""",
    "CREATE INDEX IF NOT EXISTS idx_service_booking_items_booking ON service_booking_items(booking_id)",
    "CREATE INDEX IF NOT EXISTS idx_service_booking_items_package ON service_booking_items(package_id)",
]

_ensured = False
_lock = threading.Lock()


def ensure_service_pricing_schema(conn) -> None:
    """Apply migration 021 lazily, once per process (DB role permitting)."""
    global _ensured
    if _ensured:
        return
    with _lock:
        if _ensured:
            return
        with conn.cursor() as cur:
            cur.execute("SET LOCAL lock_timeout = '2500'")
            for stmt in _DDL:
                cur.execute(stmt)
        conn.commit()
        _ensured = True


def normalize_price_bands(raw) -> list[dict]:
    """Validate + normalize a band list. Raises ValueError on bad input.

    Accepts dicts with label/min_kg/max_kg/price_inr (price also accepted as
    `price` or `price_inr` keys). Bands are returned sorted by band ceiling so
    resolution is deterministic regardless of entry order.
    """
    if not raw:
        return []
    bands = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"Band {i + 1} is invalid")
        label = str(item.get("label") or "").strip()
        if not label:
            raise ValueError(f"Band {i + 1} needs a label")
        try:
            price = float(item.get("price_inr", item.get("price")))
        except (TypeError, ValueError):
            raise ValueError(f"Band '{label}' needs a price")
        if price <= 0:
            raise ValueError(f"Band '{label}' price must be greater than 0")
        min_kg = item.get("min_kg")
        max_kg = item.get("max_kg")
        try:
            min_kg = float(min_kg) if min_kg is not None else 0.0
            max_kg = float(max_kg) if max_kg is not None else None
        except (TypeError, ValueError):
            raise ValueError(f"Band '{label}' has invalid weight limits")
        if min_kg < 0 or (max_kg is not None and max_kg <= min_kg):
            raise ValueError(f"Band '{label}' has invalid weight limits")
        bands.append({"label": label, "min_kg": min_kg, "max_kg": max_kg, "price_inr": price})
    bands.sort(key=lambda b: (b["max_kg"] is None, b["max_kg"] or 0, b["min_kg"]))
    return bands


def resolve_band(bands: list[dict], weight_kg: float) -> Optional[dict]:
    """Return the first (sorted) band containing `weight_kg`, or None.

    Bands partition [min_kg, max_kg) — the ceiling is exclusive so adjacent
    bands ("below 5" / "5 – 15") never overlap on whole numbers.
    """
    for band in normalize_price_bands(bands):
        lo = float(band["min_kg"])
        hi = band["max_kg"]
        if weight_kg >= lo and (hi is None or weight_kg < hi):
            return band
    return None


def effective_from_price(pricing_mode: str, price_inr, price_bands) -> Optional[float]:
    """The 'from' display price for a package (None → show 'On Request')."""
    if pricing_mode == "weight_band":
        bands = normalize_price_bands(price_bands)
        if bands:
            return min(b["price_inr"] for b in bands)
        return None
    try:
        price = float(price_inr or 0)
    except (TypeError, ValueError):
        return None
    return price if price > 0 else None


def as_jsonb(bands: list[dict]):
    return Jsonb(bands)
