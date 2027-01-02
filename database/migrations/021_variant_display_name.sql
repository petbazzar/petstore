-- Variant-level display name: "Master Name — 6 kg" instead of the shared
-- master_products.name on every pack size. NULL falls back to the master
-- name everywhere; variant_view cards and deep-linked detail pages show it.
ALTER TABLE product_variants ADD COLUMN IF NOT EXISTS display_name TEXT;
