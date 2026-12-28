# Spec: Live Badge & Notification Updates via SSE

**Status: Implemented.**

## 1. Problem

Shop and admin sidebar badges (new orders, pet enquiries, breed-request /
listing-review decisions, pending approvals) and the customer order-status
view only refreshed on page load or manual action. The shop portal fetched
`GET /api/shop/dashboard` once on login; the admin portal did the same with
`GET /api/admin/dashboard`; the customer orders page polled every 30s.

## 2. Design

Server-Sent Events (SSE), one read-only stream per role. Streams are "dumb":
they emit a named event and the client re-fetches the existing REST data, so
the stream carries no DB access and no payload schema to version.

- **Broker** — `backend/app/services/events.py`: Postgres `LISTEN`/`NOTIFY`
  + per-worker fan-out. Mutation sites call `notify(cur, topic)` **inside**
  their transaction — `pg_notify` is transactional, so the event is delivered
  iff the surrounding commit succeeds (no publish-after-commit bookkeeping).
  Each worker runs one `uyimo-events-listener` daemon thread (started in the
  FastAPI lifespan) holding a dedicated sync psycopg `LISTEN uyimo_events`
  connection; each notification is dispatched to that worker's in-process
  subscriber queues via `loop.call_soon_threadsafe`. Works identically with
  any number of uvicorn workers. The listener uses a sync connection on a
  thread because psycopg async is incompatible with uvicorn's
  `ProactorEventLoop` on Windows dev machines. Topics: `shop:{id}`,
  `user:{id}`, `admin`. Bounded queues (16) coalesce bursts — one pending
  refresh is enough. Payload format: `topic|event`. NOTE: needs a
  session-mode Postgres connection — Supabase pooler port 5432 is session
  mode and relays LISTEN/NOTIFY (verified); a transaction-mode pooler
  (e.g. port 6543) would not.

- **Stream endpoints** (all `GET`, `text/event-stream`, `Cache-Control:
  no-cache`, `X-Accel-Buffering: no`, `: hb` comment heartbeat every 25s):
  - `GET /api/shop/events` (`shop.py`) — `require_role("shop_owner","admin")`,
    resolves the caller's shop, subscribes `shop:{id}`, emits `event: metrics`.
  - `GET /api/admin/events` (`admin.py`) — `require_role("admin")`, subscribes
    `admin`, emits `event: metrics`.
  - `GET /api/events` (`storefront.py`) — `get_current_user`, subscribes
    `user:{id}`, emits `event: orders`.

- **Lightweight re-fetch endpoints** used by clients on each event:
  - `GET /api/shop/metrics` — the badge dict previously computed inline in
    `/dashboard` (extracted to `_badge_metrics`, shared by both).
  - `GET /api/admin/metrics` — same extraction (`_admin_metrics`).
  - Customer portal reuses the existing `GET /api/orders/my`.

- **Gzip bypass** — `GZipExceptEvents` in `main.py` wraps `GZipMiddleware` and
  passes `*/events` paths through uncompressed: `GZipResponder` buffers small
  streaming writes inside the compressor (no per-chunk flush), which would
  delay SSE frames for browsers that send `Accept-Encoding: gzip`.

## 3. Notify sites (inside the transaction, before commit)

| Mutation | Topics notified |
| --- | --- |
| `POST /api/orders` (COD checkout) | `shop:{each shop}`, `admin`, `user:{customer}` |
| `PATCH /api/shop/orders/{id}/status` | `shop:{id}`, `user:{customer}` |
| `POST /api/shop/orders/{id}/items/{iid}/cancel-unavailable` | `shop:{id}`, `user:{customer}` |
| `PATCH /api/orders/{id}/delivery` | `shop:{id}`, `user:{customer}` |
| `POST /api/services/bookings` | `shop:{id}` |
| `POST /api/pets/{id}/enquiries` | `shop:{id}` |
| `PATCH /api/shop/enquiries/{id}` | `shop:{id}` |
| `POST /api/shop/breed-requests/seen` | `shop:{id}` |
| `GET /api/shop/pets` (stamps `pet_listing_seen_at`) | `shop:{id}` |
| `POST /api/shop/pets` (new listing) | `admin` |
| `POST /api/shop/breed-requests` | `shop:{id}`, `admin` |
| `PATCH /api/admin/breed-requests/{id}` | `shop:{id}`, `admin` |
| `PATCH /api/admin/pets/{id}/review` | `shop:{id}`, `admin` |
| `POST /api/shop/custom-requests` (pending or auto-approved) | `shop:{id}`, `admin` |
| `POST /api/admin/custom-requests/{id}/approve-link|approve-create|reject` | `shop:{id}`, `admin` |
| `PATCH /api/admin/shops/{id}/status` | `admin` |
| `POST /api/shop/onboard` | `admin` |
| `POST/PATCH /api/shop/listings`, `adjust-stock` | `shop:{id}` |

## 4. Clients

Each portal has an identical `src/lib/events.ts`: `subscribeEvents(path,
onEvent)` reads the stream via `fetch` + `ReadableStream` (Bearer token —
native `EventSource` cannot send `Authorization`), parses `event:` frames,
reconnects with exponential backoff (2s → 30s) until the cleanup runs.

- `shop-portal/src/app/page.tsx` — on event, `GET /api/shop/metrics` merged
  into `dashboard.metrics` (sidebar badges + alert banner) AND the visible
  tab's data silently refetches (`loadTabData(tab, silent=true)`); the
  `my_pets` tab's child-owned data reloads via a `refreshSignal` prop on
  `ShopPetDiscoveryTab` (`loadAll(background=true)`, no spinner).
- `admin-portal/src/app/page.tsx` — same pattern: metrics merged +
  silent `loadTabData`; `pet_discovery` reloads via `refreshSignal` on
  `AdminPetDiscoveryTab`.
- `frontend/src/app/orders/page.tsx` — on `orders` event, re-fetch orders;
  the existing 30s interval stays as fallback while the stream reconnects.

## 5. Verification

- `backend`: `.venv312/Scripts/python.exe -m unittest test_shop_events -v`
  (broker unit tests + metrics endpoint shape; no DB). Regression:
  `test_auto_approve test_order_item_cancellations test_order_delivery_change
  test_service_packages` all pass.
- Live E2E against the dev DB (uvicorn on :8890, real OTP login as the
  `qa-shop-*` shop owner): `POST /api/shop/breed-requests/seen` produced an
  `event: metrics` frame on `/api/shop/events` via the real
  `pg_notify → LISTEN → dispatch` path; `/api/shop/metrics` returned live
  counts. `GET /api/events` (customer) delivered `event: orders` and
  `GET /api/admin/events` delivered `event: metrics` on `pg_notify` emitted
  from a separate connection (identical to another worker's mutation). Auth:
  401 unauthenticated on all three streams, 403 customer token on
  `/api/admin/events`. Streams stay uncompressed under
  `Accept-Encoding: gzip`.
- Portals: `npx tsc --noEmit --incremental false` clean in `frontend`,
  `shop-portal`, `admin-portal`.

## 6. Rollout notes

- No schema changes; no env vars. Deploy backend before/with portals.
- The `DATABASE_URL` must point at a session-mode Postgres connection for
  LISTEN/NOTIFY (Supabase pooler 5432 = session mode, verified; transaction
  poolers do not relay notifications). If LISTEN is unavailable the listener
  logs a warning and retries with backoff; clients degrade to manual refresh.
- Reverse proxies must not buffer SSE (`X-Accel-Buffering: no` is set; Render
  streams fine). If a proxy strips `*/events` streaming, clients degrade to
  the old manual-refresh behavior automatically.
- Multi-worker safe: NOTIFY fans out through Postgres to every worker's
  LISTEN connection — a shop connected to worker A still receives events
  committed on worker B.
