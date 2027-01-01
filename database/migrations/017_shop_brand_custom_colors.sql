-- 017_shop_brand_custom_colors.sql
-- Shop-branded storefronts: shops can override the preset palette with their
-- own hex colors (brand_primary / brand_secondary). Applied lazily by
-- ensure_shop_storefront_schema too; run ahead of deploy for restricted roles.

ALTER TABLE shops
    ADD COLUMN IF NOT EXISTS brand_primary VARCHAR(7),
    ADD COLUMN IF NOT EXISTS brand_secondary VARCHAR(7);
