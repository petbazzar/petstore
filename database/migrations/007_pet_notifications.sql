BEGIN;

-- Shop-portal attention badges: unseen customer enquiries and admin decisions
-- on breed requests / pet listing reviews. reviewed_at is stamped only by the
-- admin review endpoint so a shop's own edits (which bump updated_at) never
-- create false alerts. The *_seen_at columns record when the shop last opened
-- the matching section. The backend applies these lazily via
-- ensure_pet_notification_schema() in app/routers/pet_discovery.py; restricted
-- DB roles should run this file ahead of deployment.

ALTER TABLE pet_listings ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;
ALTER TABLE shops ADD COLUMN IF NOT EXISTS pet_listing_seen_at TIMESTAMPTZ;
ALTER TABLE shops ADD COLUMN IF NOT EXISTS breed_request_seen_at TIMESTAMPTZ;

COMMIT;
