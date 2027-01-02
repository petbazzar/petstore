"""Idempotent provisioning for location/serviceability tables + PostGIS detection.

Mirrors database/migrations/001_location_serviceability.sql and
008_order_delivery_location.sql. Tables are created lazily on first use (same
convention as OTP challenge tables); restricted deployments can provision ahead
of time from the migration files.
"""
import threading
from typing import Optional

_lock = threading.Lock()
_ensured = False
_postgis: bool | None = None

_CORE_DDL = [
    """
    CREATE TABLE IF NOT EXISTS shop_delivery_settings (
        shop_id INT PRIMARY KEY REFERENCES shops(id) ON DELETE CASCADE,
        delivery_enabled BOOLEAN NOT NULL DEFAULT TRUE,
        delivery_mode VARCHAR(10) NOT NULL DEFAULT 'radius'
            CHECK (delivery_mode IN ('radius', 'pincode', 'both')),
        min_order_inr NUMERIC(10, 2) NOT NULL DEFAULT 0,
        default_eta_label VARCHAR(80) NOT NULL DEFAULT 'Same Day',
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_by_user_id INT REFERENCES users(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS shop_serviceable_pincodes (
        id SERIAL PRIMARY KEY,
        shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
        pincode VARCHAR(10) NOT NULL,
        is_excluded BOOLEAN NOT NULL DEFAULT FALSE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        UNIQUE (shop_id, pincode)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_serviceable_pincodes_shop ON shop_serviceable_pincodes(shop_id)",
    "CREATE INDEX IF NOT EXISTS idx_serviceable_pincodes_pin ON shop_serviceable_pincodes(pincode)",
    """
    CREATE TABLE IF NOT EXISTS customer_addresses (
        id SERIAL PRIMARY KEY,
        user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        label VARCHAR(60) NOT NULL DEFAULT 'Home',
        address_line TEXT NOT NULL DEFAULT '',
        locality VARCHAR(120) NOT NULL DEFAULT '',
        city VARCHAR(80) NOT NULL DEFAULT 'Madurai',
        pincode VARCHAR(10) NOT NULL DEFAULT '',
        lat DOUBLE PRECISION NOT NULL,
        lng DOUBLE PRECISION NOT NULL,
        is_default BOOLEAN NOT NULL DEFAULT FALSE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_customer_addresses_user ON customer_addresses(user_id)",
    """CREATE UNIQUE INDEX IF NOT EXISTS idx_customer_addresses_default
       ON customer_addresses(user_id) WHERE is_default""",
    """
    CREATE TABLE IF NOT EXISTS customer_recent_locations (
        id SERIAL PRIMARY KEY,
        user_id INT REFERENCES users(id) ON DELETE CASCADE,
        client_key VARCHAR(80),
        name VARCHAR(160) NOT NULL,
        pincode VARCHAR(10) NOT NULL DEFAULT '',
        lat DOUBLE PRECISION NOT NULL,
        lng DOUBLE PRECISION NOT NULL,
        is_gps BOOLEAN NOT NULL DEFAULT FALSE,
        last_used_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CHECK (user_id IS NOT NULL OR client_key IS NOT NULL)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_recent_locations_user ON customer_recent_locations(user_id, last_used_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_recent_locations_client ON customer_recent_locations(client_key, last_used_at DESC)",
    # Order delivery pin (migration 008) — ensured here because checkout already
    # calls ensure_location_tables before inserting into orders.
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_lat DOUBLE PRECISION",
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_lng DOUBLE PRECISION",
    # Post-order delivery change audit (migration 009).
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_change_count INT NOT NULL DEFAULT 0",
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_updated_at TIMESTAMPTZ",
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_change_log JSONB NOT NULL DEFAULT '[]'::jsonb",
    # P4 "My shop" (migration 018) — ensured here so checkout-time callers get
    # it for free; dedicated paths also call ensure_location_tables.
    """
    CREATE TABLE IF NOT EXISTS user_preferences (
        user_id INT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
        preferred_shop_id INT REFERENCES shops(id) ON DELETE SET NULL,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_user_preferences_shop ON user_preferences(preferred_shop_id)",
    # P5 shop coupons (migration 019) — ensured with checkout's ensure call.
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
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS discount_inr NUMERIC(10, 2) NOT NULL DEFAULT 0",
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS coupon_code VARCHAR(40)",
]


def preferred_shop_id(cur, user_id: int) -> Optional[int]:
    try:
        cur.execute("SELECT preferred_shop_id FROM user_preferences WHERE user_id = %s", (user_id,))
        row = cur.fetchone()
        return row["preferred_shop_id"] if row else None
    except Exception:
        return None


def _detect_postgis(conn) -> bool:
    global _postgis
    if _postgis is not None:
        return _postgis
    try:
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS postgis")
            cur.execute("SELECT PostGIS_Version()")
            cur.fetchone()
        _postgis = True
    except Exception:
        _postgis = False
    return _postgis


def ensure_location_tables(conn) -> None:
    """Create location/serviceability tables once per process. Never raises for
    missing PostGIS — falls back to plain lat/lng columns."""
    global _ensured
    if _ensured:
        return
    with _lock:
        if _ensured:
            return
        has_postgis = _detect_postgis(conn)
        with conn.cursor() as cur:
            # Bound lock waits: a stuck ALTER must abort fast and leave the
            # lock queue — an AccessExclusive waiter otherwise blocks every
            # reader behind it and wedges the API.
            cur.execute("SET LOCAL lock_timeout = '2500'")
            for stmt in _CORE_DDL:
                cur.execute(stmt)
            if has_postgis:
                cur.execute(
                    """
                    ALTER TABLE shops ADD COLUMN IF NOT EXISTS geog geography(Point, 4326)
                        GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography) STORED
                    """
                )
                cur.execute(
                    """
                    ALTER TABLE customer_addresses ADD COLUMN IF NOT EXISTS geog geography(Point, 4326)
                        GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography) STORED
                    """
                )
                cur.execute("CREATE INDEX IF NOT EXISTS idx_shops_geog ON shops USING GIST (geog)")
        conn.commit()
        _ensured = True


def postgis_enabled(conn) -> bool:
    ensure_location_tables(conn)
    return bool(_postgis)
