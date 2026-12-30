# Spec: First-Party Site Analytics

**Status: Implemented.**

## 1. Problem

The platform had no visibility into storefront traffic: how many visitors load
the site, which sections they visit (especially Pets), and how browsing turns
into purchases. Pet listing detail views were already deduped in `pet_views`,
but there was no site-wide page-view or funnel tracking and no admin surface
for it.

## 2. Design

First-party event log in Postgres — no third-party tracker, no IP or
user-agent stored.

- **Table** — `site_events` (migration `010_site_analytics.sql`, also in
  `schema.sql`): one row per event, **no dedupe** — "visits" means page loads.
  Columns: `event_type` (`page_view` | `add_to_cart` | `checkout_started` |
  `contact_click` — added by migration `013_enquiry_analytics.sql`),
  `portal` (default `customer`), `page` (normalized bucket), `path` (raw path),
  `user_id` (nullable, SET NULL on user delete), `visitor_key` (anonymous id),
  `meta` JSONB, `created_at`. Unique visitors are computed as
  `COUNT(DISTINCT COALESCE(user_id::text, visitor_key))` per window.

- **Service** — `backend/app/services/analytics.py`:
  - `ensure_analytics_schema(cur)` — lazy create once per process
    (`_schema_ready` flag, same pattern as `app/otp.py`). Also creates
    `pet_views` / `pet_favorites` with identical DDL to
    `pet_discovery.py` so the admin summary never fails on a fresh database.
  - `normalize_page(path)` — buckets: `home`, `pets`, `pet_detail`,
    `products`, `product_detail`, `services`, `cart`, `orders`, `my_pets`,
    `other`.
  - `record_event(...)` — INSERT + `events.notify(cur, ADMIN_TOPIC,
    "analytics")` **inside** the transaction (transactional NOTIFY; the
    existing `/api/admin/events` stream emits `event: analytics`).
  - `summary(cur, days)` — ~12 read queries: KPI totals (today / 7d / window,
    including contact taps and pending enquiries), gap-filled daily series
    (visits, uniques, orders, GMV, pet views, contact taps, enquiries),
    per-page breakdown, top pet listings (views/enquiries/favorites), top
    products (qty/revenue), the purchase funnel (visitors → detail views →
    cart adds → checkouts → orders), the pet-enquiry funnel (pet detail
    views → call/WhatsApp/share taps → enquiries), and `enquiry_detail`:
    enquiry status split (new/contacted/closed), enquiries by shop with
    pending counts, a recent-enquiries feed, and contact-click channels from
    `meta->>'channel'`.

- **Endpoints** — `backend/app/routers/analytics.py`:
  - `POST /api/analytics/event` — public, fire-and-forget; optional Bearer
    (`get_optional_user`) links the row to a user and the visitor_key is
    dropped when authed. Whitelisted event types, `path` ≤ 300 chars,
    `visitor_key` ≤ 80, serialized `meta` ≤ 4000 bytes, non-`/` paths rejected.
  - `GET /api/admin/analytics?days=N` (1–365, default 30) —
    `require_role("admin")`; returns the full summary payload.

- **Customer portal** — `frontend/src/lib/analytics.ts` (`trackEvent`,
  fire-and-forget, errors swallowed; anonymous `pb_client_key` localStorage
  id shared with guest location recents) and
  `frontend/src/components/AnalyticsTracker.tsx` (mounted once in the root
  layout inside `<Suspense>`; `usePathname` + `useSearchParams` fire one
  `page_view` per load and per client-side navigation). `add_to_cart` is
  emitted from `AppContext.addToCart`, `checkout_started` from the cart
  submit handler, and `contact_click` from the `tel:` / `wa.me` / share
  buttons on the pet detail page and the feed enquiry dialog
  (`meta.channel` = call | whatsapp | share_copy | share_whatsapp) — these
  capture pre-purchase / pre-enquiry intent that no table records.

- **Admin portal** — new "Site Analytics" tab
  (`admin-portal/src/components/AdminAnalyticsTab.tsx`, `?tab=analytics`):
  KPI cards, purchase funnel strip, visits-by-page, top pets, daily activity
  table with CSS bars, top products; 7/30/90-day window selector and manual
  refresh (`ActionButton`).

## 3. Live updates and DB cost

Each tracked event emits `event: analytics` on the existing admin SSE stream
(the `pg_notify` rides inside the INSERT transaction — no extra round trip).
Enquiry creation, enquiry status changes, and order placement emit the same
`analytics` ping alongside their existing topic notifications, so the tab
live-updates for those metrics too. The admin page's `subscribeEvents`
callback branches on the event name: `analytics` events bump the tab's
`refreshSignal` **debounced to ≥ 5 s** and skip the metrics refetch entirely;
all other events keep existing behavior. When no admin is subscribed the
NOTIFY is dropped (`publish()` sees an empty subscriber set), so tracking
costs zero extra DB reads. The aggregation queries run only while an admin
has the tab open.

## 4. Verification

- `backend`: `.venv312/Scripts/python.exe -m unittest test_analytics -v`
  (pure + mocked-DB tests, no DB needed). Set `ANALYTICS_DB_TESTS=1` and
  `DATABASE_URL` (disposable DB) for the PostgreSQL integration test.
- `frontend` + `admin-portal`: `npx tsc --noEmit --incremental false`,
  `npm run build`.

## 5. Rollout

Apply `database/migrations/010_site_analytics.sql` and
`013_enquiry_analytics.sql` (widens the `event_type` CHECK for
`contact_click`) before deploying the API on an existing database — both are
also applied lazily by `ensure_analytics_schema` when the DB role allows
(the 013 ALTER is idempotent DROP/ADD). Deploy order: migration → API →
portals (the tracker no-ops harmlessly if the endpoint isn't live yet).

## 6. Non-goals

IP/UA/fingerprinting, third-party analytics (GA/Mixpanel), shop/admin portal
tracking, session duration, and retention pruning/rollups (raw events are
cheap at pilot scale; a daily rollup can be added later if volume grows).
