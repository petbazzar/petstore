-- 020_shop_hero_card.sql
-- Shop-branded storefronts: shops can customize the home hero card on their
-- subdomain site — headline, intro text, CTA label and a dedicated banner
-- image (falls back to the shop photo, then the default hero image).
-- Applied lazily by ensure_shop_storefront_schema too; run ahead of deploy
-- for restricted DB roles.

ALTER TABLE shops
    ADD COLUMN IF NOT EXISTS brand_hero_headline VARCHAR(140),
    ADD COLUMN IF NOT EXISTS brand_hero_text VARCHAR(240),
    ADD COLUMN IF NOT EXISTS brand_hero_cta VARCHAR(40),
    ADD COLUMN IF NOT EXISTS brand_hero_image_url TEXT;
