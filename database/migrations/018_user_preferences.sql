-- P4 "My shop": a customer's preferred neighborhood shop, used to rank
-- storefront offers (preferred shop wins when it can fulfill).
CREATE TABLE IF NOT EXISTS user_preferences (
    user_id INT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    preferred_shop_id INT REFERENCES shops(id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_user_preferences_shop ON user_preferences(preferred_shop_id);
