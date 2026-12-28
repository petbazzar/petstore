# Uyimo Pet Care Marketplace — Complete System Flows Book

A detailed, end-to-end reference of every flow in the platform: how requests move
through the three frontends (customer, shop, admin), how the FastAPI backend
processes them, and how location, delivery pricing, inventory, and moderation
actually work — down to the SQL tables and edge cases.

**Source of truth:**
- Backend: `backend/app/` (FastAPI + psycopg3 + PostgreSQL)
- Customer portal: `frontend/` (Next.js App Router)
- Shop portal: `shop-portal/` (Next.js)
- Admin portal: `admin-portal/` (Next.js)
- Schema: `database/schema.sql`, `database/migrations/001_location_serviceability.sql`

---

## Table of Contents

1. [System Architecture & Request Plumbing](#1-system-architecture--request-plumbing)
2. [Authentication & OTP Login Flow](#2-authentication--otp-login-flow)
3. [Location Handling — The Complete Picture](#3-location-handling--the-complete-picture)
4. [Serviceability & Delivery Pricing Engine](#4-serviceability--delivery-pricing-engine)
5. [Shop Discovery Flow](#5-shop-discovery-flow)
6. [Product Catalog & Storefront Browsing](#6-product-catalog--storefront-browsing)
7. [Cart & COD Checkout Flow](#7-cart--cod-checkout-flow)
8. [Order Lifecycle & Tracking](#8-order-lifecycle--tracking)
9. [Pet Services (Grooming / Hostel / Vet / Training) & Service Booking](#9-pet-services--service-booking)
10. [My Pets & Pet Health Hub](#10-my-pets--pet-health-hub)
11. [Pet Discovery (Buy-a-Pet Marketplace)](#11-pet-discovery-buy-a-pet-marketplace)
12. [Shop Portal Flows](#12-shop-portal-flows)
13. [Admin Portal Flows](#13-admin-portal-flows)
14. [Caching, Storage, and Cross-Cutting Infrastructure](#14-caching-storage--cross-cutting-infrastructure)
15. [Data Model Reference](#15-data-model-reference)
16. [Environments, Test Accounts & Verification](#16-environments-test-accounts--verification)

---

## 1. System Architecture & Request Plumbing

### 1.1 Topology

Three Next.js frontends talk to one FastAPI backend over `/api/*`:

| Portal | Role | Default dev port | Auth mechanism |
|---|---|---|---|
| `frontend/` | customer | 3000 | Mobile OTP → JWT (localStorage `pb_token`) |
| `shop-portal/` | shop_owner | 3001 | Mobile OTP → JWT |
| `admin-portal/` | admin | 3002 | Email + password → JWT |

Backend (`backend/app/main.py`):
- `GZipMiddleware` (responses > 1 KB compressed)
- `CORSMiddleware` allowing `CORS_ORIGINS` env list plus `*`
- Routers mounted: `auth`, `storefront`, `shop`, `admin`, `pet_discovery`, `locations`
- Health probe: `GET /api/health` → `{status, service, cache}` where `cache` is `"redis"` or `"memory"`.

### 1.2 Database access

`backend/app/db.py` lazily creates a `psycopg_pool.ConnectionPool`
(min 1 / max 10 connections, `row_factory=dict_row`, prepared statements
disabled for pool compatibility). Every request handler uses
`with get_db() as conn: with conn.cursor() as cur:` and commits explicitly.
Nothing auto-commits; a handler that raises before `conn.commit()` rolls back.

### 1.3 Auth plumbing

`backend/app/auth.py`:
- Passwords: bcrypt.
- Tokens: HS256 JWT, `sub=user.id`, `email`, `role`, `full_name`, expiry
  `JWT_EXPIRE_HOURS` (default 72).
- `get_optional_user` — silently returns `None` on any failure (used for guests).
- `get_current_user` — 401 on missing/invalid/expired token; re-fetches the
  user row each call so role/phone changes take effect immediately.
- `require_role("customer" | "shop_owner" | "admin")` — 403 on role mismatch.
- `validate_session` additionally **kills sessions for OTP test numbers in
  production**: if `user.phone ∈ TEST_NUMBERS` and `OTP_TEST_ENABLED` is false,
  the request is rejected with 401 even with a valid JWT.

### 1.4 Lazy table provisioning

Both `otp.py::ensure_otp_tables` and `services/tables.py::ensure_location_tables`
create their tables/indexes idempotently on first use. The location one runs once
per process (`_ensured` flag + lock) and also detects PostGIS (see §3.6). For
restricted DB roles, provision ahead of time from the migration file.

---

## 2. Authentication & OTP Login Flow

### 2.1 Roles and identities

- Three roles: `customer`, `shop_owner`, `admin`.
- OTP login is for `customer` and `shop_owner` only; **admin always uses
  email+password** (`POST /api/auth/login`, bcrypt verify, rejects non-admin
  emails even if the password matches).
- A verified phone number produces **separate** user rows per role:
  `+91xxxxxxxxxx` can simultaneously have a `customer` row and a `shop_owner`
  row. The synthetic email is `{phone_without_plus}.{role}@mobile.invalid`,
  e.g. `919876543210.customer@mobile.invalid`.
- `POST /api/auth/register` is dead — returns **410 Gone** ("Use mobile OTP").

### 2.2 OTP request — `POST /api/auth/otp/request`

Body: `{phone, role: "customer"|"shop_owner"}`. Handler calls
`otp.py::request_otp(phone, role, source_ip)`.

Step by step:

1. **Phone normalization** (`normalize_phone`): strips spaces/`()`/`-`;
   accepts `+91`, `91`, or bare 10 digits; validates `^[6-9][0-9]{9}$`
   (Indian mobile). Stored canonically as `+91XXXXXXXXXX`. Test numbers
   (`+910000000001..3`) bypass the regex only when `OTP_TEST_ENABLED`.
2. **Challenge + code generation**: `challenge_id = secrets.token_urlsafe(32)`;
   code is `secrets.randbelow(1000000)` zero-padded to 6 digits (fixed
   `482619` for test numbers). Only the **HMAC-SHA256 digest**
   `HMAC(JWT_SECRET, "{challenge}:{code}")` is stored — the raw OTP never
   touches the DB.
3. **Advisory locks**: `pg_advisory_xact_lock(hashtextextended(key))` on both
   `otp-phone:{phone}` and `otp-ip:{source_ip}` (sorted order, avoiding
   deadlocks) so concurrent requests for the same phone/IP serialize.
4. **Rate limits** (all inside the locked txn):
   - IP: ≥20 OTP requests/hour → 429.
   - Phone: most recent request < 60 s ago → 429 ("wait 60 seconds").
   - Phone: ≥5 requests/hour → 429.
5. **Supersede + insert**: all previous challenges for `(phone, role)` are
   marked `consumed = TRUE` (only the newest OTP is ever valid), then the new
   row is inserted with `expires_at = now + 5 min`.
6. **SMS send** via 2Factor.in: `POST
   https://2factor.in/API/V1/{API_KEY}/SMS/{91phone}/{code}[/{TEMPLATE}]`.
   If the provider fails (502/503), the challenge row is immediately consumed
   so it can't be brute-forced without an SMS. Test numbers skip the SMS
   entirely.

Response: `{challenge_id, expires_in: 300, resend_after: 60}`.

### 2.3 OTP verify — `POST /api/auth/otp/verify`

Body: `{challenge_id, otp (6 digits), role, full_name?}`.

1. `consume_otp` selects the challenge `FOR UPDATE` and rejects (400 "OTP
   expired or unavailable") if: not found, wrong role, already consumed,
   attempts ≥ 5, expired, **or it's a test number while `OTP_TEST_ENABLED`
   is off**.
2. Code check via `hmac.compare_digest(stored_hash, otp_digest(challenge,
   code))`. Attempts increment every try; a wrong code also **auto-consumes
   on the 5th attempt** (`attempts >= 4` before increment).
3. On success, returns the phone. The router then, under another advisory
   lock keyed on the synthetic identity email:
   - `SELECT` an existing `(phone, role)` user (excluding `production-demo.%`
     seed accounts); or
   - `INSERT` a new user with a random unguessable password hash and
     `full_name` (fallback "Customer"/"Shop Owner"), `ON CONFLICT (email)`
     reconciling races. 409 if identity still can't be resolved.
4. `with_shop_status` adds `needs_shop_onboarding: true` to shop owners with
   no `shops` row yet.
5. Returns `{access_token, token_type: "bearer", user}`.

Frontend persistence: customer portal stores JWT in
`localStorage["pb_token"]`, replays `GET /api/auth/me` on boot, deletes the
key on 401.

### 2.4 Dev/test accounts

`GET /api/auth/otp/test-accounts` reveals the fixed OTP + test numbers and
test emails (`test1..3@uyimo.test`) only when `OTP_TEST_ENABLED` (requires
`APP_ENV ∈ {development, test}` **and** `OTP_TEST_ENABLED=true`). In
production those numbers/emails can't request OTP, can't verify, and their
existing JWTs are rejected (§1.3).

### 2.5 Email OTP channel

`OTP_CHANNEL=email` (default) collects email + mobile, emails the OTP and
identifies accounts by `users.verified_email` + role (one customer
and one shop-owner account per email). The mobile number is stored with
`phone_verified = FALSE` and is never used for SMS-OTP lookup.
`OTP_CHANNEL=sms` restores the mobile-only flow. Portals read the channel from
`GET /api/auth/otp/config`. Schema: `database/migrations/003_email_otp_login.sql`.

Email delivery requires `SMTP_FROM`. Resend uses HTTPS (port 443) with
`RESEND_API_KEY`, or with `SMTP_PASSWORD` when `SMTP_HOST=smtp.resend.com`
and no dedicated key is set. Other providers use SMTP.

---

## 3. Location Handling — The Complete Picture

Location is a **first-class input** to nearly every customer-facing query:
shop distance, deliverability, delivery fee, ETA, pickup-drop pricing, and
cache keys all derive from `(lat, lng, pincode)`.

### 3.1 Where the customer's location lives

- **Client (customer portal)** — `AppContext.locality: {name, pincode, lat,
  lng, isGps?}`, persisted in `localStorage["pb_locality"]`. On app boot:
  restore saved locality; if none, the `LocationModal` opens automatically and
  GPS detection is attempted.
- **Server-side per user** — `users.default_locality / default_pincode /
  default_lat / default_lng` (set during shop onboarding; seed default is
  Anna Nagar 9.9252, 78.1490). API calls otherwise always pass `lat`, `lng`,
  `pincode` as query/body params — the backend never geocodes.
- **Saved addresses** — `customer_addresses` (logged-in users only).
- **Recent locations** — `customer_recent_locations`, keyed by `user_id` for
  logged-in users or an opaque `client_key` (`localStorage["pb_client_key"]`,
  `g_<random><ts>`) for guests.

### 3.2 The ways a location is chosen (`LocationModal.tsx`)

Every stored location is an **exact pin** — the curated `MADURAI_LOCALITIES`
centroid list was removed from the UI so distance, fee, ETA and the shop's
delivery pin are always computed for the customer's real point. Sources:

1. **GPS**: `navigator.geolocation.getCurrentPosition`
   (`enableHighAccuracy`, 10 s timeout, 60 s max age). Coordinates are
   truncated to 5 decimals, then **reverse-geocoded client-side** via
   OpenStreetMap Nominatim (`/reverse?lat&lon`) picking
   `suburb|neighbourhood|city_district|town|village|road` + `city` +
   `postcode`. If reverse geocoding fails, the label falls back to
   `Current Location (lat, lng)` with empty pincode — GPS still works.
2. **Address/area search → confirm pin**: free-text Nominatim forward
   geocode (`/search?format=jsonv2&q=…&countrycodes=in&limit=6&viewbox=
   77.8,10.3,78.7,9.6` — viewbox biases toward Madurai without bounding).
   Picking a result flies the map there and drops a **draggable marker**;
   the customer confirms the exact pin. Never stores the result's
   coordinates without the map-confirm step.
3. **Map pin**: Leaflet 1.9.4 loaded on demand from unpkg + OSM tiles,
   centered on Madurai (9.9252, 78.1198). Tap → draggable marker → confirm →
   same Nominatim reverse geocode → `setLocality`.
4. **Saved address / recent**: logged-in users' `customer_addresses` (label,
   locality, city, pincode, lat/lng) and the last-used list
   (`GET /api/locations/recent`).

`GET /api/storefront/localities` (+ `/search`) and `MADURAI_LOCALITIES` are
deprecated — retained only for the QA harness; no app consumer remains.

Every selection goes through `setLocality()` → updates state +
localStorage + `recordRecentLocation()` (fire-and-forget `POST
/api/locations/recent`).

### 3.3 Recent locations bookkeeping (`services/addresses.py`)

- Insert a row on every selection; then delete older rows with the same
  `(identity, name)` keeping only the newest; then cap the identity's history
  at **20 rows** (delete `ORDER BY last_used_at DESC OFFSET 20`).
- Identity is `user_id` when logged in, else `client_key`; DB `CHECK`
  requires at least one.
- `GET /api/locations/recent` returns the last 6.

### 3.4 Service-area gate (client-side only)

`LocationModal` computes Haversine distance from Madurai center
(9.9252, 78.1198); if > **75 km** it warns "we currently serve Madurai
only… you can still browse". This is advisory UI — the real enforcement is
per-shop serviceability (§4) at checkout.

**Location is mandatory for catalog browsing.** The modal auto-opens on
first visit and cannot be dismissed until a location is set; `LocationGate`
also blocks rendering on `/`, `/products`, `/products/{slug}`, `/services`,
`/pets`, and `/pets/{slug}/{id}` when no locality exists. `/orders`,
`/my-pets`, and `/cart` (checkout still requires a location) are not gated.

### 3.5 Distance math (`db.py::calc_distance_km`)

Haversine on Earth radius 6371 km, then **× 1.22 road-routing factor** —
straight-line distance is inflated to approximate real road distance in
Madurai. Rounded to 2 decimals. Used everywhere except the optional PostGIS
path below.

### 3.6 PostGIS optimization (`services/tables.py`)

On first location-table check, the backend tries `CREATE EXTENSION postgis`.
If it works:
- `shops.geog` is added as a generated `geography(Point,4326)` column from
  `(longitude, latitude)` + GIST index; same for `customer_addresses.geog`.
- `discover_shops` uses `ST_Distance(...) / 1000 * 1.22` — identical math,
  computed in SQL.
If PostGIS is unavailable (or can't be created), everything falls back to the
Python Haversine silently; `_postgis` is cached per process.

---

## 4. Serviceability & Delivery Pricing Engine

`backend/app/services/serviceability.py` — the single arbiter of "can this
shop deliver to this customer". Used by discovery, product offers, home page,
and **re-checked server-side at checkout**.

### 4.1 Inputs & configuration tables

| Config | Table | Per shop |
|---|---|---|
| enable/disable, mode, min order, default ETA | `shop_delivery_settings` | `delivery_enabled`, `delivery_mode ∈ {radius, pincode, both}`, `min_order_inr`, `default_eta_label` |
| Radius & free-delivery threshold | `shops` | `max_delivery_km`, `free_delivery_above_inr` |
| Fee slabs | `shop_delivery_slabs` | `(min_km, max_km, charge_inr, estimated_time_label)` |
| Pincode lists | `shop_serviceable_pincodes` | `pincode`, `is_excluded` |

Missing `shop_delivery_settings` row ⇒ defaults: enabled, `radius` mode, no
min order, "Same Day" ETA.

### 4.2 Decision order (`check_serviceability`)

1. Shop `status != 'approved'` → fail ("Shop is not active").
2. `delivery_enabled = false` → fail.
3. `pincode ∈ excluded_pins` → fail. **Exclusions beat every mode.**
4. Mode evaluation:
   - `radius`: eligible iff `distance ≤ max_delivery_km`.
   - `pincode`: eligible iff `pincode ∈ included_pins`; fails with a helpful
     reason if no pincodes configured or customer pincode is empty.
   - `both`: eligible iff radius **or** pincode matches.
5. If eligible → `compute_delivery_quote(distance, max_km, free_above, slabs,
   subtotal)`:
   - Nearest matching slab by `min_km ≤ dist ≤ max_km`; if none matches, the
     **top slab** is used. No slabs at all → ₹40 fallback, "Same Day".
   - `subtotal ≥ free_delivery_above_inr` (when > 0) → charge **0**.
   - If distance > `max_delivery_km` but the shop qualified via pincode
     (`both`/`pincode` mode), the quote's `can_deliver=false` is overridden:
     fee = top slab charge (or ₹40), ETA = `default_eta_label`.
6. `below_min_order` flag set (with reason) when `0 < subtotal <
   min_order_inr` — still `deliverable: true`; checkout enforces the block.

Return: `{deliverable, distance_km, delivery_fee_inr, estimated_time,
delivery_mode, delivery_enabled, min_order_inr, below_min_order, reason,
max_delivery_km, free_delivery_above_inr}`. **Never raises** — unknown shop
returns `deliverable:false, reason:"Shop not found"`.

### 4.3 Where it's invoked

- `GET /api/storefront/serviceability` — single shop check (product pages,
  cart).
- `GET /api/storefront/shops/discover` — all shops (§5), cached 60 s keyed on
  rounded coords + pincode + service_type.
- `GET /api/storefront/home` — every shop row enriched, cached 120 s.
- `GET /api/storefront/products/{slug}` — per-offer enrichment with
  `order_subtotal = listing price`.
- `POST /api/orders` — authoritative re-validation per shop group (§7).

---

## 5. Shop Discovery Flow

`GET /api/storefront/shops/discover?lat&lng&pincode&service_type`

(`services/discovery.py`)

1. Optional capability filter: `service_type ∈ {grooming, hostel, vet,
   training, mating}` → adds `AND s.offers_<type>` to the query.
2. Select all `status='approved'` shops, computing distance via PostGIS if
   available else `NULL` (filled later by the serviceability result).
3. For each shop row, run `check_serviceability` and attach:
   `distance_km`, `deliverable`, `serviceability{...}`, `delivery{can_deliver,
   distance_km, delivery_charge_inr, estimated_time, reason, min_order_inr,
   delivery_mode}`.
4. Sort: **deliverable first, then ascending distance**. Non-deliverable
   shops are still returned — browsing is never restricted.
5. Response cached 60 s: `discover:{lat3}:{lng3}:{pincode}:{service_type}`.

`GET /api/storefront/home` does the same enrichment plus pet types,
categories, featured products, and top-rated `services` rows (with
distance), cached 120 s.

---

## 6. Product Catalog & Storefront Browsing

### 6.1 Catalog data model

`master_products` (platform-owned catalog) → `product_variants` (SKU, label,
weight, MRP) → `shop_listings` (per-shop price, stock, active flag).
`pet_types → categories` (→ `subcategories`, `category_attributes`) and
`brands` form the taxonomy.

### 6.2 `GET /api/storefront/products`

Filters: `pet` (slug), `category`, `subcategory`, `brand` (comma-separated
slugs), `tags` (comma-separated; legacy `tag` single value still honored),
typed facet CSV params `life_stage`, `breed_size`, `diet`, `concern`
(matched against `product_facets`), `pack_size` (weight bands on variant
`weight_grams`: `u1`, `1_3`, `3_10`, `10plus`), `q` (ILIKE across
product/brand/description/category), `min_price`/`max_price` (on min offer
price via HAVING), `min_discount` (% off MRP via HAVING), `in_stock` (≥1
active listing with stock), `deliverable_only` (listings restricted to
shops that pass `check_serviceability` for `lat`/`lng`/`pincode`),
`shop_id`, `sort ∈ {featured, popular, discount, price_asc, price_desc,
newest}`, `page`/`page_size` (≤60).

Notable behaviors:
- **Pet inference**: selecting a category without a pet infers
  `effective_pet` from the category's `pet_type`, so facets stay scoped.
- Aggregates per product: `min/max price` across active in-stock listings,
  `shop_count`, `variant_count`, `min_mrp`, `discount_pct` (min offer price
  vs min MRP).
- `sort=popular` counts distinct orders via `order_items`; `sort=discount`
  orders by `discount_pct`.
- **Disjunctive facet counts**: every facet list is computed with all other
  filters applied but its own selection excluded — options never lead to a
  zero-result dead end.
- Response `filters`: pet_types, categories (scoped to effective pet),
  subcategories (when a category is selected), brands, tags (top 30),
  `facet_groups` (`life_stage`, `breed_size`, `special_diet`, `concern`
  value counts), `pack_sizes` bands, and the global `price_range`.
- `product_facets` is created/backfilled lazily by
  `ensure_product_facet_schema` on first request per process (derivation
  rules in `app/services/product_facets.py`; rebuild after catalog changes
  via `python -m app.services.product_facets` or migration
  `005_product_facets.sql`).
- Cached 120 s on the full param tuple.

### 6.3 `GET /api/storefront/products/{slug}?lat&lng&pincode`

- Product + all active variants.
- Per variant, all **approved-shop** listings; each offer enriched with
  `check_serviceability` (subtotal = listing price so free-delivery/min-order
  apply correctly), plus `stock_status ∈ {out_of_stock, low_stock, in_stock}`
  (`stock_qty ≤ low_stock_threshold`).
- Offers sorted: deliverable first → in-stock first → **price + delivery fee
  ascending** (true landed cost).
- Cached 90 s.

---

## 7. Cart & COD Checkout Flow

### 7.1 Cart (client-side)

`AppContext` holds `CartItem{listing_id, variant_id, product_name,
variant_label, shop_id, shop_name, price_inr, delivery_charge_inr,
free_delivery_above_inr, distance_km, estimated_time, max_stock, quantity}` —
persisted in `localStorage["pb_cart"]`. Quantities clamp to `max_stock`.
Delivery fee is a **snapshot** from when the item was added; the server
recomputes at checkout.

### 7.2 `POST /api/orders` (auth required)

Body: `{items:[{listing_id, quantity}], delivery_address, delivery_locality,
delivery_pincode, customer_phone, lat, lng, notes}` — `lat`/`lng` are
required (a missing pin is a 422, never a silent Madurai-center order).

1. Empty cart or non-positive qty → 400.
2. Each listing loaded `FOR UPDATE` (locks stock row; join brings variant,
   product, shop columns). Inactive listing → 404; insufficient stock → 400
   with a human message naming product + shop.
3. Items grouped **by shop** — one order per shop (multi-vendor split).
4. Per shop group:
   - `subtotal = Σ price×qty`.
   - **Authoritative `serviceability_by_id`** with the submitted lat/lng/
     pincode/subtotal. Not deliverable → 400 `{shop}: {reason}`. Below min
     order → 400.
   - `total = subtotal + delivery_fee`; order number `PB-2026-<rand>`.
   - Insert `orders` (`status='placed'`, `payment_method='COD'`,
     `distance_km` recorded).
   - Per item: `order_items` row (denormalized product/variant names, unit
     price, line total), decrement `shop_listings.stock_qty`, insert
     `stock_movements` row (`reason='order_placed'`, `change_qty=-qty`,
     prev/new qty, actor).
5. Single transaction commits all orders atomically.

**No payments exist** — COD only. Idempotency relies on client behavior
(double-submit creates two orders; there is no idempotency key).

### 7.3 Customer order history

`GET /api/orders/my` — paginated (8/page), joins shop name/locality/phone,
embeds `order_items` per order.

### 7.4 Post-order delivery change — `PATCH /api/orders/{id}/delivery`

Customer-owned (`customer_id = user.id`, `FOR UPDATE` lock). Allowed only
while `status ∈ ('placed','confirmed')` — 409 afterwards. Requires
`delivery_address`, `delivery_locality`, `lat`, `lng` (optional
`delivery_pincode`, `customer_phone`, `expected_item_cancellation_version`
guard). Re-runs `serviceability_by_id` against the new pin — undeliverable
→ 400 with no mutation. On success recomputes `distance_km`,
`delivery_charge_inr`, `total_inr` on the current subtotal, appends an
old→new entry to `orders.delivery_change_log` (JSONB), bumps
`delivery_change_count`/`delivery_updated_at`, and increments
`item_cancellation_version` so any shop session acting on a stale order is
forced to re-read. The customer UI previews the new fee first via the
existing `GET /api/storefront/serviceability` endpoint; the shop portal
surfaces a "Customer updated delivery address" badge.

---

## 8. Order Lifecycle & Tracking

Statuses (enforced in `PATCH /api/shop/orders/{id}/status`):
`placed → confirmed → packed → out_for_delivery → delivered`, or
`cancelled`. Any transition to any listed status is accepted (no state
machine validation — the shop portal UI orders them).

- Shop sees orders via `GET /api/shop/orders?status&q&page` with per-status
  counts and search over order number, customer name/phone, locality.
- Admin sees all: `GET /api/admin/orders`.
- Cancelling does **not** restore stock (no `stock_movements` reversal is
  written) — noteworthy edge case.

---

## 9. Pet Services & Service Booking

### 9.1 `GET /api/storefront/services?pet&service_type&q&lat&lng`

Returns shops — not a `services` table list — filtered to those flagged
`offers_grooming|hostel|vet|training` and approved. `boarding` is normalized
to `hostel`; `all` returns everything. Optional `pet` filters packages by
`pet_types` array membership (`"Dogs"`, `"Cats"`, …).

Each result carries:
- The shop's active `shop_service_packages` (filtered to the requested type
  / pet), `service_types` list, `starting_price_inr` (min package price).
- `distance_km` via `calc_distance_km`.
- **Pickup & drop** (grooming/hostel only, per-shop flags
  `grooming_pickup_drop` / `hostel_pickup_drop`):
  `pickup_drop_per_km_inr`, `one_way = round(dist × per_km)`,
  `roundtrip = round(dist × 2 × per_km)`, `pickup_drop_available`.
- Sorted by distance; cached 90 s.

### 9.2 `POST /api/services/bookings` (auth required)

`{shop_id, package_id, pet_type, pet_name, booking_date, time_slot,
include_pickup_drop, customer_phone, customer_address, lat, lng, notes}`.

- Validates shop approved + package belongs to shop and active.
- Pickup-drop honored **only** if the package type matches the shop's flag
  (grooming→`grooming_pickup_drop`, hostel→`hostel_pickup_drop`); fee =
  `round(dist × 2 × per_km)` (round-trip).
- `total = package_price + pickup_fee`; booking number `PBS-2026-<rand>`;
  `status='requested'`; `distance_km` stored.
- `GET /api/services/bookings/my` lists the customer's bookings.

---

## 10. My Pets & Pet Health Hub

Tables: `user_pets`, `pet_health_records`.

### 10.1 Age computation (`_compute_pet_age_info`)

- `date_of_birth` missing → synthesized as `today − age_months×30`.
- Emits `computed_age_months`, `age_label` ("4 wks" / "8 mos" / "2 yrs 3
  mos"), `next_birthday_days` (Feb-29 safe), and species-aware `life_stage`:
  dogs Puppy<12mo / Adult / Senior≥84mo; cats Kitten<12mo / Senior≥120mo;
  small-pets Juvenile<6mo / Senior≥48mo; others Young<12mo / Adult.

### 10.2 Health reminders (`_enrich_health_record`)

Each record gets `reminder_status`: `completed` / `unscheduled` (no due
date) / `overdue` / `due_today` / `due_soon` (≤ `notify_before_days`) /
`upcoming`, plus `days_until_due`. `GET /api/my-pets` aggregates a summary
count per status and a sorted `action_reminders` list.

### 10.3 Auto-generated care schedules (`_recommended_schedule_for`)

On `POST /api/my-pets` (`auto_generate_schedule`, default true) or
`POST /api/my-pets/{id}/generate-schedule` (dedupes on lowercase title among
open records), species-specific reminders are seeded:

- **dogs**: rabies booster (365d), DHPPi+L (365d), deworming (90d; 30d if
  <6 mo), tick/flea (30d), grooming (30d), annual wellness (365d).
- **cats**: rabies, Tricat/FVRCP, deworming (90d), flea/ear-mite (30d),
  annual exam.
- **birds**: beak/nail/feather (90d), avian vet (180d), cage sanitize (30d).
- **fish**: water change (7d), filter rinse (30d).
- **small-pets/other**: dental/nail (60d), exotic vet (180d).

### 10.4 Record lifecycle

- `POST /my-pets/{id}/records` — types include `vaccination, medication,
  grooming, appointment, weight`. `weight` records auto-complete, set
  `value_text` = "X kg", and update `user_pets.weight_kg`.
- `PATCH /my-pets/records/{id}/toggle` — flips `completed`/`completed_at`.
  On completing a record with `recurrence_days > 0`, the **next occurrence
  is auto-created** (`due = today + recurrence`) unless an open record with
  the same title already exists; returned as `next_scheduled_record`.
- `DELETE` for pets and records; all queries scoped `WHERE user_id = %s`.

---

## 11. Pet Discovery (Buy-a-Pet Marketplace)

Tables: `pet_listings`, `pet_listing_media`, `pet_enquiries`, `pet_favorites`,
`breeds`, `breed_requests`.

### 11.1 Approval & availability states

- `approval_status`: `draft, pending_approval, approved, published,
  rejected, modifications_requested, suspended`. New shop submissions go
  live immediately (`approved`); admin can later re-publish/reject/etc.
- `availability_status`: `available, reserved, sold, archived`.
- **Public never sees** sold/archived or non-approved listings — enforced in
  both list and detail queries.

### 11.2 `GET /api/pets` (browse + video feed)

- Filters: species slug, breed_id, gender, age range, location (shop locality
  LIKE), price range, shop_id, availability, `q` (pet name/breed/
  description/shop name), `sort ∈ {newest, price_asc, price_desc, youngest,
  popular}`.
- `mode=feed` adds `EXISTS(video media) DESC` to ORDER BY **inside SQL** so
  videos lead the feed and pagination stays correct.
- `limit+1` fetch trick sets `has_more`; media is inlined via
  `json_agg` subquery (one round-trip). Each row gets `computed_age_months`,
  `age_label` (day-level precision under 1 month), `main_video`,
  `thumbnail_url` (video thumb → first image → species default).
- Phone privacy: `shop_phone` nulled when `show_shop_phone` false.
- Cached 60 s.

### 11.3 `GET /api/pets/{slug}/{listing_id}`

Detail (404 unless approved/published & not archived), **increments
`views_count`**, plus "other pets from this shop" (4) and "related pets"
(same breed preferred, else same species, closest age, 4).

### 11.4 Enquiries & favorites

- `POST /api/pets/{id}/enquiries` — **public** (no auth): name/phone/email/
  message into `pet_enquiries`; blocked on sold/archived.
- `PATCH /api/shop/enquiries/{id}` — shop moves status `new → contacted →
  closed` (reopen allowed); `status='new'` drives the portal badge.
- `POST /api/pets/{id}/favorite` toggles the `pet_favorites` row (lazy
  CREATE TABLE), returns new count. `GET /api/pets/favorites` lists them.

### 11.5 Shop side

`GET/POST/PATCH /api/shop/pets*` — owner's listings with stats
(total/available/reserved/sold/pending/rejected/favorites/views), enquiries,
and their `breed_requests`. Create validates breed↔species, supports
`price_type='contact_for_price'` (nulls price), parent info (mother/father
name+description), vet docs text, whatsapp override. **No admin approval
required to go live.**

Attention badges (lazily ensured by `ensure_pet_notification_schema`):
`GET /api/shop/pets` stamps `shops.pet_listing_seen_at` and flags rows with
`is_new_update`; `POST /api/shop/breed-requests/seen` stamps
`shops.breed_request_seen_at` when the shop opens that section. Admin listing
reviews stamp `pet_listings.reviewed_at`. `GET /api/shop/dashboard` metrics
expose `new_pet_enquiries`, `breed_request_updates`, `pet_review_updates`
which feed the "My Pets" nav badge + overview alert banner.

Media upload `POST /api/shop/pets/{id}/media` (multipart): categories
`MAIN_VIDEO, PET_PHOTO, PLAYING_VIDEO, MOTHER_PHOTO, MOTHER_VIDEO,
FATHER_PHOTO, FATHER_VIDEO, OTHER`; ≤50 MB; type inferred from content-type
(video/pdf→document/image); uploads to **Supabase Storage** public bucket
`pet-discovery-media` under `shop-{id}/listing-{id}/{uuid}-{safe_name}`;
`MAIN_VIDEO` or `is_primary` demotes previous primaries.

### 11.6 Breed governance

- Shops request missing breeds: `POST /api/shop/breed-requests` — normalized
  lowercase dedupe vs. `breeds` and pending `breed_requests` (409).
- Admin: `POST /api/admin/breeds` (upsert by `(pet_type_id,
  normalized_name)`), `PATCH /api/admin/breeds/{id}` toggle,
  `PATCH /api/admin/breed-requests/{id}` → approve creates the breed row and
  links `created_breed_id`; reject/clarification just sets status.
- `PATCH /api/admin/pets/{id}/review` — action → status map
  (`approve→published`, `reject`, `modifications_requested`, `suspend`) and
  `health_verified_by_platform` flag.
- All write paths invalidate `pet_discovery:` cache.

---

## 12. Shop Portal Flows

All under `/api/shop/*`, role `shop_owner` (admin allowed — `_get_owner_shop`
gives admin the first shop). One shop per owner.

### 12.1 Onboarding — `POST /api/shop/onboard`

- Requires ≥1 capability flag; per-km pickup rate ≥0.
- Locks the user row, rejects if a shop exists (409), slugifies the name
  (`{slug}-{user_id}` on collision), updates the user's full_name +
  default locality/pincode/lat/lng.
- Inserts shop **directly `status='approved'`** with defaults
  `max_delivery_km=10`, `free_delivery_above=999` and three default slabs:
  0–3 km ₹25 "1–2 hrs", 3–6 km ₹45 "2–4 hrs", 6–10 km ₹75 "Same Day".
- Optional `initial_packages` seeded; returns a fresh JWT.

### 12.2 Dashboard, listings & stock

- `GET /api/shop/dashboard` — shop + metrics (active listings, low-stock
  count, orders/revenue excl. cancelled, pending orders in
  placed/confirmed/packed, pending custom requests) + slabs.
- `GET /api/shop/master-catalog?q&pet_type_id` — platform catalog with this
  shop's listing (if any) joined per variant.
- `POST /api/shop/listings` — upsert on `(shop_id, variant_id)`; writes a
  `stock_movements` row (`listing_added`/`listing_updated`) when qty changes.
- `PATCH /api/shop/listings/{id}` — price>0, stock≥0; `manual_edit` movement
  on qty change.
- `POST /api/shop/listings/{id}/adjust-stock` — signed delta, clamps at 0,
  movement with caller `reason`/`note`.
- `GET /api/shop/stock-movements` — audit trail.

### 12.3 Orders

`GET /api/shop/orders` (status filter + counts + search), `PATCH
/orders/{id}/status` (§8).

### 12.4 Custom product requests

`POST /api/shop/custom-requests` — shop proposes a product not in the master
catalog (name, brand, pet/category, variant label, prices, stock) →
`status='pending'` for admin moderation (§13.3). `GET` lists own requests.

### 12.5 Delivery configuration

- `PUT /api/shop/delivery-slabs` — replaces `max_delivery_km`,
  `free_delivery_above_inr`, and **all** slabs wholesale.
- `GET/PUT /api/shop/delivery-config` — `delivery_enabled`,
  `delivery_mode` (validated `radius|pincode|both`), `min_order_inr` (≥0),
  `default_eta_label`, plus `serviceable_pincodes` / `excluded_pincodes`
  (each must match `^\d{6}$`, lists replace wholesale, overlap rejected with
  400). Settings row auto-created on first write. Cache prefixes
  `discover:`/`storefront:` invalidated.

### 12.6 Service capabilities

`GET/PATCH /api/shop/service-settings` — capability flags, vet
specialization, pickup-drop flags + per-km rate (flags auto-cleared when the
parent capability is off). `POST/PATCH/DELETE /api/shop/service-packages` —
service variants `(service_type, variant_name, pet_types[], price,
price_on_request, duration_label, is_active)`. `service_type` includes
`mating`; `price_on_request` variants show "On Request" instead of a price.

---

## 13. Admin Portal Flows

`/api/admin/*`, role `admin` (email+password login only).

- `GET /dashboard` — product/variant/shop/pending-approval counts, orders +
  GMV, customers, last 15 audit log rows.
- `GET /taxonomy` — pet_types, categories, subcategories, attributes, brands.
- `GET/POST /products`, `POST /products/{id}/variants` — create master
  products (slug collision → `…-{weight}g`) and variants; audit-logged.
  `GET /products` also accepts `subcategory_id` and `sort=recent`
  (`updated_at DESC`; needs migration 006, lazily ensured).
- `GET /products/filter-options` — disjunctive filter counts for the
  catalog list: each dimension (pet, category, subcategory, brand, status)
  is counted with all *other* filters applied, so selections shrink the
  remaining dropdowns to values that actually return products.
- `GET /products/recently-updated` — products touched after creation
  (product or variant `updated_at`; triggers from migration 006 catch all
  writers incl. the catalog bot). `updated_by` resolves to the admin's
  audit row when its timestamp matches, else null → "catalog sync".
- `GET /products/{id}` — full detail: all product fields, variants with
  listing counts, `product_images`, derived `product_facets`.
- `PATCH /products/{id}` — field-level edits (name, description, image,
  brand/pet/category/subcategory FKs validated, tags, specifications_json,
  is_featured, is_active). Re-derives facets, invalidates the `storefront:`
  cache prefix, audit-logs a changed-field diff.
- `PATCH /variants/{id}` — sku (409 on collision), label, weight_grams,
  mrp_inr, is_active; response includes `active_listings` for warnings.
- `POST /products/{id}/images`, `PATCH/DELETE /images/{id}` — gallery
  management; `is_primary` syncs `master_products.image_url`, deleting a
  primary promotes the next image.
- `GET /shops`, `PATCH /shops/{id}/status` —
  `pending|approved|suspended`; audit-logged.
- `GET /orders` — global order list.

### 13.1 Custom product request moderation

`GET /api/admin/custom-requests` returns pending-first requests **plus a
duplicate detector**: Jaccard word-token similarity
(`_similarity_score`) between `"{brand} {product} {variant}"` of request vs.
every active master variant; matches ≥0.35 (top 3) attached as
`duplicate_matches` with percent scores.

Three outcomes:
- **approve-link**: link to existing variant → upsert `shop_listings`
  (proposed price/stock) → status `approved_linked`.
- **approve-create**: create brand (if new slug), master product (tags
  `New Arrival`,`Admin Approved`), variant (`NEW-{BRAND}-{req}` SKU default),
  shop listing → status `approved_created`.
- **reject**: status `rejected` with notes.
Each writes an `audit_logs` row.

### 13.2 Delivery oversight

`GET /api/admin/delivery-overview` — all shops with settings, counts of
serviceable/excluded pincodes and slabs, plus `coverage_configured` flag and
an `unconfigured` shortlist (mode=pincode with zero pincodes counts as
unconfigured). `GET/PATCH /api/admin/shops/{id}/delivery-config` — same
update path as the shop portal, but audit-logged as
`delivery_config_overridden`.

### 13.3 Pet discovery admin

See §11.5–11.6: `GET /api/admin/pet-discovery` (listings pending-first,
breeds with counts, breed requests pending-first), breed CRUD/request
review, listing moderation.

---

## 14. Caching, Storage & Cross-Cutting Infrastructure

### 14.1 `HybridCache` (`app/cache.py`)

- Redis when `REDIS_URL` set **and** ping succeeds at startup (2 s timeouts);
  else thread-safe in-memory TTL dict (hard cap 500 entries, expired-first
  eviction then clear). Backend reported in `/api/health`.
- JSON serializer handles `Decimal` and dates.
- TTLs: discovery 60 s, home/products 120 s, product detail 90 s, services
  90 s, pet lists 60 s, pet filters 90 s. `CACHE_TTL_SECONDS` default 120.
- `invalidate_prefix` used on delivery-config and pet-discovery writes —
  SCAN+DELETE on Redis, prefix sweep in memory.
- **Caveat**: cache keys embed rounded coordinates (`round(lat,2..3)`), so
  nearby users share entries; pincode included where it matters.

### 14.2 Media storage (`app/storage.py`)

Supabase Storage public buckets. Pet-listing media uploads go to
`SUPABASE_STORAGE_BUCKET` (default `pet-discovery-media`); admin product
image uploads go to `SUPABASE_PRODUCTS_BUCKET` (default `product-media`,
same bucket as seeded catalog images). Upload via
`POST /storage/v1/object/{bucket}/{path}` with `x-upsert`; auth via
service-role key (falls back to publishable). Filename sanitized
`[a-zA-Z0-9._-]`, path `{folder}/{uuid12}-{name}`;
returns `{url(public), storage_path, bucket}`.

### 14.3 Concurrency primitives used

- `psycopg_pool` connection pool.
- `pg_advisory_xact_lock(hashtextextended(key))` for OTP dedupe and
  user-identity creation.
- `SELECT … FOR UPDATE` on `shop_listings` (checkout) and OTP challenges.
- `ON CONFLICT` upserts for listings, breeds, addresses default flag
  (partial unique index on `is_default`).
- Process-level locks: pool init, cache memory, `_ensured`/`_postgis` flags.

### 14.4 Audit trail

`audit_logs(actor_user_id, actor_role, action, entity_type, entity_id,
details_json)` written for: master product created, shop status changed,
custom request linked/created, admin delivery-config override.

---

## 15. Data Model Reference

Core tables (`database/schema.sql`):

| Domain | Tables |
|---|---|
| Users | `users` |
| Catalog | `pet_types, categories, subcategories, category_attributes, brands, master_products, product_variants, product_images` |
| Shops & services | `shops` (+`geog`), `shop_service_packages`, `service_bookings` |
| Delivery | `shop_delivery_slabs`, `shop_delivery_settings`, `shop_serviceable_pincodes` |
| Inventory | `shop_listings`, `stock_movements`, `custom_product_requests` |
| Orders | `orders`, `order_items` |
| Location | `customer_addresses` (+`geog`), `customer_recent_locations` |
| Pets hub | `user_pets`, `pet_health_records` |
| Pet marketplace | `breeds`, `breed_requests`, `pet_listings`, `pet_listing_media`, `pet_enquiries`, `pet_favorites` |
| Auth/admin | `auth_otp_challenges`, `audit_logs` |

Key `shops` columns: `status`, `latitude/longitude`, `max_delivery_km`,
`free_delivery_above_inr`, `offers_{products,grooming,hostel,vet,training}`,
`{grooming,hostel}_pickup_drop`, `pickup_drop_per_km_inr`,
`vet_specialization`, `owner_user_id`.

---

## 16. Environments, Test Accounts & Verification

### Env vars (`backend/app/config.py`)

`DATABASE_URL`, `JWT_SECRET`, `JWT_EXPIRE_HOURS`, `APP_ENV`,
`TWO_FACTOR_API_KEY` (+ optional `TWO_FACTOR_TEMPLATE_NAME` — sender ID
comes from the approved template), `OTP_TEST_ENABLED`, `REDIS_URL`,
`CACHE_TTL_SECONDS`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` /
`SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET`,
`SUPABASE_PRODUCTS_BUCKET`, `CORS_ORIGINS`.

### Test accounts

`+910000000001/2/3` with OTP `482619` — only when `APP_ENV ∈
{development,test}` AND `OTP_TEST_ENABLED=true`. They create real full-access
accounts; in production they're rejected at request, verify, **and** JWT
validation layers.

### Verification (from AGENTS.md)

- Backend unit tests: `cd backend && .venv312/Scripts/python.exe -m unittest test_otp -v` (Windows).
- DB integration: `OTP_DB_TESTS=1` + same command (uses `DATABASE_URL`, rolls back, no SMS).
- Portals: `npx tsc --noEmit --incremental false` in `frontend` and `shop-portal`; `npm run build` for production.
