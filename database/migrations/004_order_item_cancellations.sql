BEGIN;

ALTER TABLE orders ADD COLUMN IF NOT EXISTS item_cancellation_version INT NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS order_item_cancellations (
    id SERIAL PRIMARY KEY,
    order_item_id INT NOT NULL REFERENCES order_items(id) ON DELETE CASCADE,
    quantity INT NOT NULL CHECK (quantity > 0),
    reason VARCHAR(60) NOT NULL,
    delivery_charge_waived_inr NUMERIC(10, 2) NOT NULL DEFAULT 0,
    created_by INT NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_item_cancellations_item ON order_item_cancellations(order_item_id);

COMMIT;
