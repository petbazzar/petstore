BEGIN;

-- Track last-modified timestamps on the master catalog so the admin portal
-- can surface a "Recently Updated" feed. BEFORE UPDATE triggers catch every
-- writer (admin API, catalog bot, seed scripts) without cooperation.
-- The backend also applies this lazily via ensure_catalog_audit_schema() in
-- app/routers/admin.py; restricted DB roles should run this file ahead of time.

ALTER TABLE master_products ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ;
ALTER TABLE product_variants ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ;

UPDATE master_products SET updated_at = created_at WHERE updated_at IS NULL;
UPDATE product_variants pv
SET updated_at = mp.created_at
FROM master_products mp
WHERE mp.id = pv.master_product_id AND pv.updated_at IS NULL;

ALTER TABLE master_products ALTER COLUMN updated_at SET DEFAULT NOW();
ALTER TABLE product_variants ALTER COLUMN updated_at SET DEFAULT NOW();

CREATE OR REPLACE FUNCTION touch_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_master_products_updated_at ON master_products;
CREATE TRIGGER trg_master_products_updated_at
    BEFORE UPDATE ON master_products
    FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

DROP TRIGGER IF EXISTS trg_product_variants_updated_at ON product_variants;
CREATE TRIGGER trg_product_variants_updated_at
    BEFORE UPDATE ON product_variants
    FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

COMMIT;
