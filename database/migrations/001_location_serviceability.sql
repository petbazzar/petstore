-- 001_location_serviceability.sql
-- Swiggy-style location discovery & delivery serviceability.
-- Idempotent; safe to run on existing databases. PostGIS is optional — when the
-- extension cannot be created the backend falls back to Haversine distance.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- PostGIS for spatial queries (Supabase: already available; plain Postgres needs
-- the postgis package. If this statement fails, run the rest of the file minus
-- the geography parts — the app auto-detects and falls back.)
DO $$
BEGIN
    BEGIN
        CREATE EXTENSION IF NOT EXISTS postgis;
    EXCEPTION WHEN OTHERS THEN
        RAISE NOTICE 'postgis unavailable, continuing without geography columns';
    END;
END $$;

-- ---------------------------------------------------------------------------
-- Shop location: shops.latitude/longitude remain the source of truth; add a
-- generated PostGIS geography column + spatial index instead of a separate
-- shop_locations table (avoids dual source of truth).
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis')
       AND NOT EXISTS (
           SELECT 1 FROM information_schema.columns
           WHERE table_name = 'shops' AND column_name = 'geog'
       ) THEN
        ALTER TABLE shops
            ADD COLUMN geog geography(Point, 4326)
            GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography) STORED;
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis') THEN
        CREATE INDEX IF NOT EXISTS idx_shops_geog ON shops USING GIST (geog);
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- Shop delivery configuration (radius stays in shops.max_delivery_km and fees
-- in shop_delivery_slabs for backward compatibility).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS shop_delivery_settings (
    shop_id INT PRIMARY KEY REFERENCES shops(id) ON DELETE CASCADE,
    delivery_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    delivery_mode VARCHAR(10) NOT NULL DEFAULT 'radius'
        CHECK (delivery_mode IN ('radius', 'pincode', 'both')),
    min_order_inr NUMERIC(10, 2) NOT NULL DEFAULT 0,
    default_eta_label VARCHAR(80) NOT NULL DEFAULT 'Same Day',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_by_user_id INT REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS shop_serviceable_pincodes (
    id SERIAL PRIMARY KEY,
    shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    pincode VARCHAR(10) NOT NULL,
    is_excluded BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (shop_id, pincode)
);
CREATE INDEX IF NOT EXISTS idx_serviceable_pincodes_shop ON shop_serviceable_pincodes(shop_id);
CREATE INDEX IF NOT EXISTS idx_serviceable_pincodes_pin ON shop_serviceable_pincodes(pincode);

-- ---------------------------------------------------------------------------
-- Customer locations
-- ---------------------------------------------------------------------------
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
);
CREATE INDEX IF NOT EXISTS idx_customer_addresses_user ON customer_addresses(user_id);
-- At most one default address per user
CREATE UNIQUE INDEX IF NOT EXISTS idx_customer_addresses_default
    ON customer_addresses(user_id) WHERE is_default;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis')
       AND NOT EXISTS (
           SELECT 1 FROM information_schema.columns
           WHERE table_name = 'customer_addresses' AND column_name = 'geog'
       ) THEN
        ALTER TABLE customer_addresses
            ADD COLUMN geog geography(Point, 4326)
            GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography) STORED;
    END IF;
END $$;

-- Recent locations: logged-in users by user_id, guests by client_key.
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
);
CREATE INDEX IF NOT EXISTS idx_recent_locations_user ON customer_recent_locations(user_id, last_used_at DESC);
CREATE INDEX IF NOT EXISTS idx_recent_locations_client ON customer_recent_locations(client_key, last_used_at DESC);
