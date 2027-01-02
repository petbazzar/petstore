-- 022: Multi-service bookings — customers can book add-on services alongside
-- the primary package (e.g. Premium Bath + Nail Cut + Paw Care).
-- service_bookings.package_id / variant_name / package_price_inr keep the
-- PRIMARY selection unchanged for backward compat; extra services land here
-- with resolved-price snapshots. One pet_weight_kg on the booking drives band
-- resolution for every weight-banded service in the selection.

CREATE TABLE IF NOT EXISTS service_booking_items (
    id SERIAL PRIMARY KEY,
    booking_id INT NOT NULL REFERENCES service_bookings(id) ON DELETE CASCADE,
    package_id INT NOT NULL REFERENCES shop_service_packages(id) ON DELETE CASCADE,
    service_type VARCHAR(30) NOT NULL DEFAULT 'grooming',
    variant_name VARCHAR(140) NOT NULL,
    pet_weight_kg NUMERIC(5, 2),
    price_band_label VARCHAR(80) NOT NULL DEFAULT '',
    price_inr NUMERIC(10, 2) NOT NULL,
    sort_order INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_service_booking_items_booking ON service_booking_items(booking_id);
CREATE INDEX IF NOT EXISTS idx_service_booking_items_package ON service_booking_items(package_id);
