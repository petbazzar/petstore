BEGIN;

-- Per-sex pricing for Pair pet listings. When a shop lists a male+female pair,
-- the animals are often priced differently, so the listing can carry an
-- optional pair (bundle) price in price_inr plus individual prices here.
-- The backend applies this lazily via _ensure_pair_price_columns() in
-- app/routers/pet_discovery.py; restricted DB roles should run this file
-- ahead of deployment.

ALTER TABLE pet_listings ADD COLUMN IF NOT EXISTS male_price_inr NUMERIC(10, 2);
ALTER TABLE pet_listings ADD COLUMN IF NOT EXISTS female_price_inr NUMERIC(10, 2);

COMMIT;
