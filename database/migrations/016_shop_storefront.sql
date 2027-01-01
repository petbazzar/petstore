BEGIN;

-- Shop branding storefronts (spec docs/specs/shop-branding-storefronts.md):
-- admin-approved per-shop subdomains (<name>.uyimo.in) plus the shop's
-- branding fields (logo, preset color, tagline) served to the customer
-- frontend via GET /api/storefront/resolve-site.
-- The backend applies this lazily via ensure_shop_storefront_schema() in
-- app/services/shop_storefront.py; restricted DB roles should run this
-- file ahead of deployment.

ALTER TABLE shops
    ADD COLUMN IF NOT EXISTS subdomain TEXT,
    ADD COLUMN IF NOT EXISTS subdomain_status VARCHAR(12) CHECK (subdomain_status IN ('pending', 'approved', 'rejected')),
    ADD COLUMN IF NOT EXISTS subdomain_requested_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS subdomain_reviewed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS subdomain_admin_notes TEXT,
    ADD COLUMN IF NOT EXISTS brand_logo_url TEXT,
    ADD COLUMN IF NOT EXISTS brand_color VARCHAR(20),
    ADD COLUMN IF NOT EXISTS brand_tagline VARCHAR(120);

CREATE UNIQUE INDEX IF NOT EXISTS shops_subdomain_key
    ON shops (subdomain) WHERE subdomain IS NOT NULL;

COMMIT;
