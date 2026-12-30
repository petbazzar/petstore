BEGIN;

-- Enquiry analytics (spec docs/specs/site-analytics.md): allow `contact_click`
-- events — call / WhatsApp / share taps on pet listings, the intent step
-- before a pet_enquiries row exists. The lazy ensure_analytics_schema() also
-- applies this ALTER idempotently; restricted DB roles should run this file
-- ahead of deployment.

ALTER TABLE site_events DROP CONSTRAINT IF EXISTS site_events_event_type_check;
ALTER TABLE site_events ADD CONSTRAINT site_events_event_type_check
    CHECK (event_type IN ('page_view', 'add_to_cart', 'checkout_started', 'contact_click'));

COMMIT;
