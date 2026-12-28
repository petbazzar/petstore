BEGIN;

-- First-party site analytics (spec docs/specs/site-analytics.md). One row per
-- tracked client event — every page load counts (no dedupe); unique visitors
-- are computed as DISTINCT COALESCE(user_id::text, visitor_key) per window.
-- Anonymous visitors are keyed by the pb_client_key localStorage id shared with
-- guest location recents. No IP or user-agent is stored. The backend applies
-- this lazily via ensure_analytics_schema() in app/services/analytics.py;
-- restricted DB roles should run this file ahead of deployment.

CREATE TABLE IF NOT EXISTS site_events (
    id BIGSERIAL PRIMARY KEY,
    event_type VARCHAR(40) NOT NULL
      CHECK (event_type IN ('page_view', 'add_to_cart', 'checkout_started')),
    portal VARCHAR(20) NOT NULL DEFAULT 'customer',
    page VARCHAR(60) NOT NULL,
    path TEXT NOT NULL,
    user_id INT REFERENCES users(id) ON DELETE SET NULL,
    visitor_key TEXT,
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_site_events_created ON site_events(created_at);
CREATE INDEX IF NOT EXISTS idx_site_events_type_created ON site_events(event_type, created_at);
CREATE INDEX IF NOT EXISTS idx_site_events_page_created ON site_events(page, created_at);

COMMIT;
