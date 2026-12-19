"""Idempotent provisioning for location/serviceability tables + PostGIS detection.

Mirrors database/migrations/001_location_serviceability.sql. Tables are created
lazily on first use (same convention as OTP challenge tables); restricted
deployments can provision ahead of time from the migration file.
"""
import threading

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
]


def _detect_postgis(conn) -> bool:
    global _postgis
    if _postgis is not None:
        return _postgis
    try:
        with conn.cursor() as cur:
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
        try:
            has_postgis = _detect_postgis(conn)
            with conn.cursor() as cur:
                for stmt in _CORE_DDL:
                    cur.execute(stmt)
                if has_postgis:
                    cur.execute(
                        """
                        DO $$
                        BEGIN
                            IF NOT EXISTS (
                                SELECT 1 FROM information_schema.columns
                                WHERE table_name = 'shops' AND column_name = 'geog'
                            ) THEN
                                ALTER TABLE shops
                                    ADD COLUMN geog geography(Point, 4326)
                                    GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography) STORED;
                            END IF;
                            IF NOT EXISTS (
                                SELECT 1 FROM information_schema.columns
                                WHERE table_name = 'customer_addresses' AND column_name = 'geog'
                            ) THEN
                                ALTER TABLE customer_addresses
                                    ADD COLUMN geog geography(Point, 4326)
                                    GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography) STORED;
                            END IF;
                        END $$
                        """
                    )
                    cur.execute("CREATE INDEX IF NOT EXISTS idx_shops_geog ON shops USING GIST (geog)")
            conn.commit()
        finally:
            _ensured = True


def postgis_enabled(conn) -> bool:
    ensure_location_tables(conn)
    return bool(_postgis)
