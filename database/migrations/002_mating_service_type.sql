-- 002_mating_service_type.sql
-- Adds 'mating' as a shop service category (shop-configured, same model as
-- grooming/hostel/vet/training) plus a per-variant "price on request" flag so
-- shops can list services that are priced after discussion instead of a fixed
-- amount. Idempotent; safe to run on existing databases.

ALTER TABLE shops
    ADD COLUMN IF NOT EXISTS offers_mating BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE shop_service_packages
    ADD COLUMN IF NOT EXISTS price_on_request BOOLEAN NOT NULL DEFAULT FALSE;

-- Widen the service_type check to include 'mating'.
ALTER TABLE shop_service_packages
    DROP CONSTRAINT IF EXISTS shop_service_packages_service_type_check;
ALTER TABLE shop_service_packages
    ADD CONSTRAINT shop_service_packages_service_type_check
    CHECK (service_type IN ('grooming', 'hostel', 'vet', 'training', 'mating'));
