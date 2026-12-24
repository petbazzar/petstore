BEGIN;

-- Typed product facets powering grouped storefront filters
-- (life stage, breed size, special diet, health concern).
-- Populated by app.services.product_facets.rebuild_product_facets();
-- the backend also creates/backfills this table lazily on first products
-- request, mirroring ensure_otp_schema.

CREATE TABLE IF NOT EXISTS product_facets (
    id SERIAL PRIMARY KEY,
    master_product_id INT NOT NULL REFERENCES master_products(id) ON DELETE CASCADE,
    facet_type VARCHAR(40) NOT NULL,
    facet_value VARCHAR(80) NOT NULL,
    UNIQUE (master_product_id, facet_type, facet_value)
);

CREATE INDEX IF NOT EXISTS idx_product_facets_type_value ON product_facets(facet_type, facet_value);
CREATE INDEX IF NOT EXISTS idx_product_facets_product ON product_facets(master_product_id);

COMMIT;
