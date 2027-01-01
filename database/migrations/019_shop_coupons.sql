-- P5 shop coupons: per-shop promo codes applied to that shop's order group
-- at checkout. Lets shops run offers without undercutting sticker price.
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
);

CREATE INDEX IF NOT EXISTS idx_shop_coupons_shop ON shop_coupons(shop_id);

ALTER TABLE orders ADD COLUMN IF NOT EXISTS discount_inr NUMERIC(10, 2) NOT NULL DEFAULT 0;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS coupon_code VARCHAR(40);
