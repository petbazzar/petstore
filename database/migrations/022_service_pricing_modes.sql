-- 021: Tiered service pricing — weight-band / hourly modes for shop service packages.
-- Lets a shop publish ONE variant ("Premium Bath") with a weight→price matrix
-- instead of one variant per weight category, so customers see a compact list.
-- price_inr stays the "from" display price (min band price) for sorting/compat.

ALTER TABLE shop_service_packages
    ADD COLUMN IF NOT EXISTS pricing_mode VARCHAR(20) NOT NULL DEFAULT 'flat';

ALTER TABLE shop_service_packages
    DROP CONSTRAINT IF EXISTS shop_service_packages_pricing_mode_check;
ALTER TABLE shop_service_packages
    ADD CONSTRAINT shop_service_packages_pricing_mode_check
    CHECK (pricing_mode IN ('flat', 'weight_band', 'hourly'));

-- Ordered bands: [{"label":"Small (below 5 kg)","min_kg":0,"max_kg":5,"price_inr":199}, ...]
-- max_kg null = open-ended top band ("Giant, above 40 kg").
ALTER TABLE shop_service_packages
    ADD COLUMN IF NOT EXISTS price_bands JSONB NOT NULL DEFAULT '[]'::jsonb;

-- Booking snapshots: which band was priced + the weight the customer declared.
ALTER TABLE service_bookings
    ADD COLUMN IF NOT EXISTS pet_weight_kg NUMERIC(5, 2);
ALTER TABLE service_bookings
    ADD COLUMN IF NOT EXISTS price_band_label VARCHAR(80) NOT NULL DEFAULT '';
