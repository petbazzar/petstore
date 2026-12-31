BEGIN;

-- Per-variant product image. Marketplaces (e.g. Amazon variation families)
-- give each pack/packaging option its own photo — "with container" vs
-- "refill" variants look different, so customers should see the image of the
-- variant they selected. NULL falls back to master_products.image_url
-- everywhere (storefront detail, shop catalog, order_items snapshot).
-- The backend applies this lazily via ensure_variant_image_schema() in
-- app/services/variant_images.py; restricted DB roles should run this file
-- ahead of deployment.

ALTER TABLE product_variants ADD COLUMN IF NOT EXISTS image_url TEXT;

COMMIT;
