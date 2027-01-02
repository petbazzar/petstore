"""Shop coupons (P5) — shop-scoped promo codes applied per shop group at
checkout. Shops compete via promotions instead of undercutting list price.

Mirrors database/migrations/019_shop_coupons.sql; the table + order columns
are also lazily ensured via ensure_location_tables (checkout already calls
it), so restricted DB roles can provision from the migration ahead of time.
"""

import re
import threading
from datetime import datetime, timezone
from typing import Optional

_lock = threading.Lock()
_ensured = False

_DDL = [
    """
    CREATE TABLE IF NOT EXISTS shop_coupons (
        id SERIAL PRIMARY KEY,
        shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
        code VARCHAR(40) NOT NULL,
        kind VARCHAR(10) NOT NULL CHECK (kind IN ('percent', 'flat')),
        percent NUMERIC(5, 2),
        value_inr NUMERIC(10, 2),
        max_discount_inr NUMERIC(10, 2),
        min_order_inr NUMERIC(10, 2) NOT NULL DEFAULT 0,
        active BOOLEAN NOT NULL DEFAULT TRUE,
        valid_from TIMESTAMPTZ,
        valid_until TIMESTAMPTZ,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        UNIQUE (shop_id, code)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_shop_coupons_shop ON shop_coupons(shop_id)",
    # Order bookkeeping for applied discounts.
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS discount_inr NUMERIC(10, 2) NOT NULL DEFAULT 0",
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS coupon_code VARCHAR(40)",
]

_CODE_RE = re.compile(r"[^A-Z0-9-]")


def ensure_coupon_schema(conn) -> None:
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


def normalize_code(code: Optional[str]) -> str:
    """Uppercase, alnum + dash only — pasted codes can't carry junk."""
    return _CODE_RE.sub("", (code or "").upper())


def coupon_discount(row: dict, subtotal: float) -> float:
    """Pure discount math — percent with optional cap, or flat; never more
    than the order subtotal."""
    if row["kind"] == "flat":
        disc = float(row["value_inr"] or 0)
    else:
        disc = subtotal * float(row["percent"] or 0) / 100.0
    if row["max_discount_inr"] is not None:
        disc = min(disc, float(row["max_discount_inr"]))
    return round(max(0.0, min(disc, subtotal)), 2)


def coupon_error(row: Optional[dict], subtotal: float, now: Optional[datetime] = None) -> Optional[str]:
    """None when the coupon applies to this subtotal, else a customer-safe
    reason string. `now` injectable for tests (DB rows may carry naive or
    aware timestamps — compare on the row's own basis)."""
    if not row or not row.get("active"):
        return "Invalid or inactive coupon code"
    vf, vu = row.get("valid_from"), row.get("valid_until")
    if vf or vu:
        now = now or datetime.now(timezone.utc)
        bound = vf if vf is not None else vu
        if getattr(bound, "tzinfo", None) is None:
            now = now.replace(tzinfo=None)
        if vf and now < vf:
            return "This coupon isn't active yet"
        if vu and now > vu:
            return "This coupon has expired"
    if subtotal < float(row.get("min_order_inr") or 0):
        return f"Minimum order of ₹{float(row['min_order_inr']):g} required for this coupon"
    return None


def lookup_coupon(cur, shop_id: int, code: str):
    cur.execute(
        "SELECT * FROM shop_coupons WHERE shop_id = %s AND code = %s",
        (shop_id, normalize_code(code)),
    )
    return cur.fetchone()
