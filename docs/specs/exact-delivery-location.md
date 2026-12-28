# Spec: Exact Delivery Location, Post-Order Address Change & Shop Map/WhatsApp Tools

**Status: Implemented** (see §10a for as-built notes).

## 1. Overview

Four related changes around the delivery-location experience:

1. **Exact locations only** — remove the curated `MADURAI_LOCALITIES`
   centroid fallback (the "Or Pick a Madurai Area" list). Every customer
   location must be a real point: live GPS, a pin dropped on the map, or a
   free-text address/area search resolved to an exact pin. Location remains
   mandatory before browsing.
2. **Change-location affordances** — a "Change" control on the cart checkout
   card, and a "Pin on map" / "Search address" entry in the header location
   dropdown (today the dropdown only offers GPS + centroid list).
3. **Post-order delivery change** — a customer-facing
   `PATCH /api/orders/{id}/delivery` that lets a customer move the delivery
   pin / edit address / phone while the order is `placed` or `confirmed`,
   with server-side serviceability re-validation and COD fee recompute.
4. **Shop delivery tools** — an inline map preview of the delivery pin on
   the shop order card, and a "Send to WhatsApp" action that hands the
   address + Google Maps link to a delivery driver's WhatsApp number.

## 2. Current state (evidence)

### Customer location selection

- `frontend/src/context/AppContext.tsx` holds `locality` (persisted to
  `localStorage["pb_locality"]`), `localities` (fetched once from
  `GET /api/storefront/localities`), `setLocality`, and
  `detectCurrentLocation` (browser GPS → Nominatim reverse geocode).
- `backend/app/config.py:55-63` — `MADURAI_LOCALITIES`: 8 hardcoded areas
  with **centroid** lat/lng + pincode, served by
  `GET /api/storefront/localities` (`storefront.py:27`) and searched by
  `GET /api/storefront/localities/search` (`locations.py:23`).
- `LocationModal` (`frontend/src/components/LocationModal.tsx`, mounted
  globally in `layout.tsx:34`) offers: GPS, the curated list, a Leaflet map
  pin (`MapPicker`, reverse-geocoded via Nominatim), saved addresses and
  recent locations. It auto-opens when no saved location exists and cannot
  be closed until a locality is set (`canClose = Boolean(locality)`), so it
  is already a hard browse gate — but only via the modal overlay.
- `LocationGate` (same file) is rendered when `!locality` on **home**
  (`app/page.tsx:40`), **product detail** (`products/[slug]/page.tsx:51`),
  and **services** (`services/page.tsx:159`) — but **not** on
  `/products` (list) or `/pets` (list + detail). Those pages only avoid
  anonymous browsing because the modal happens to be open; there is no
  explicit gate.
- Header dropdown (`StorefrontHeader.tsx:100-169`): GPS button + the
  curated area list. No map-pin or address-search entry. Mobile drawer
  (`:284-328`): GPS button + an area `<select>`.
- Cart checkout card (`cart/page.tsx:362-405`): shows the locality
  read-only with only a "Use Current GPS" action — no way to open the modal
  or drop a pin without leaving for the header.

### Why the centroid fallback hurts

- A customer in e.g. SS Colony gets that area's **centroid** coordinates
  (`config.py:61`: `9.9162, 78.1045`), so `distance_km`, the delivery fee,
  the ETA, the serviceability check, and the shop's Google Maps delivery pin
  are all computed for the centroid — not the customer's house.
- `CheckoutRequest` (`storefront.py:863-871`) defaults `lat=9.9252,
  lng=78.1490` — if coords were ever omitted the order silently lands on a
  Madurai-center pin.

### Orders today

- `POST /api/orders` snapshots `delivery_address`, `delivery_locality`,
  `delivery_pincode`, `delivery_lat`, `delivery_lng`, `customer_phone`
  (`storefront.py:938-951`) after a server-side `serviceability_by_id`
  re-validation (`:923-932`).
- Customer `/orders` page is read-only tracking — no edit path.
- Shop status transitions: `ORDER_STATUS_TRANSITIONS`
  (`shop.py:488-495`); concurrency is guarded by
  `item_cancellation_version` + `expected_item_cancellation_version`
  (`shop.py:506-513`).
- Shop order card already has `orderMapUrl` (Google Maps link using
  `delivery_lat/lng`, falling back to an address query) and "Share with
  team" via Web Share/clipboard (`shop-portal/src/app/page.tsx:747-776`,
  UI at `:1744-1762`). No inline map, no WhatsApp-specific handoff.
- `GET /api/shop/orders` returns `o.*` (all delivery fields) +
  `customer_name`/`customer_email` (`shop.py:473`).

## 3. Scope

**In scope**

1. Remove the centroid area list from all customer UI; location sources
   become GPS, map pin, and address search (Nominatim forward geocode →
   confirm pin on map). Keep saved addresses + recents.
2. Explicit `LocationGate` on every browsing surface; keep the modal
   unclosable until a location is set.
3. "Change" control on the cart checkout card; header dropdown gains
   "Pin on map" and "Search address" entries that open the modal on the
   right tab; mobile drawer replaced by the same modal entries.
4. `PATCH /api/orders/{id}/delivery` (customer) — allowed while
   `status ∈ ('placed','confirmed')`; serviceability re-check + fee/COD
   recompute; audit log + version bump. Orders UI gains an "Edit delivery
   details" modal.
5. Shop portal: inline Leaflet map preview per order (delivery pin + shop
   marker), "Send to WhatsApp" action, and an "address updated" badge.
6. Tighten `CheckoutRequest`: `lat`/`lng` become required (drop the
   Madurai-center defaults).

**Out of scope**

- Server-side WhatsApp sending (Twilio/WhatsApp Business API) — v1 uses
  `wa.me` click-to-send from the shop's own device.
- Shop-managed "delivery team" contact list in DB — v1 persists the last
  used WhatsApp number in `localStorage` only (see §9).
- Customer address-book CRUD UI (saved addresses already selectable).
- Service bookings (`service_bookings`) address changes — products only.
- Removing the backend `MADURAI_LOCALITIES` endpoints (deprecated, kept for
  the QA harness; see §6).

## 4. Proposed design

### 4.1 Customer portal — exact location only

**`AppContext.tsx`**

- Remove `localities` state and the `GET /api/storefront/localities` fetch.
- Add `locationModalTab: "search" | "map"` state and
  `openLocationModal(tab = "search")` alongside `setLocationModalOpen`
  (keep the boolean setter for existing callers; `openLocationModal` sets
  both the flag and the initial tab).
- `setLocality`, `detectCurrentLocation`, persistence, and
  `recordRecentLocation` are unchanged — all sources already produce exact
  lat/lng.

**`LocationModal.tsx`**

- Replace the "areas" tab (curated list) with a **Search** tab:
  - Input + submit (debounced suggestion fetch optional; keep it simple —
    fetch on submit/Enter).
  - `GET https://nominatim.openstreetmap.org/search?format=jsonv2
    &q=<q>&countrycodes=in&limit=6&viewbox=77.8,10.3,78.7,9.6&bounded=0`
    — viewbox biases results to the Madurai region without hard-bounding
    (outside hits still surface; the 75 km gate warns after selection).
  - Results list (`display_name`). Selecting a result does **not** set the
    locality directly — it flies the map to that point, drops the marker
    there, and switches to the map tab so the customer confirms/nudges the
    pin ("Confirm pin" button). Two-step keeps every stored location a
    deliberate pin.
- Keep the **Map** tab (`MapPicker` — export it so the orders editor can
  reuse it). Reuse `reverseGeocode` for the confirmed pin's label.
- Keep saved addresses and recents sections (both already store exact
  lat/lng).
- Keep the >75 km advisory warning and the unclosable-until-set rule.
  Add `onClick` dismissal on the backdrop and an `Escape` key handler that
  both no-op when `!locality` (defense in depth).
- New tab order: `search` (default) | `map`. The modal's initial tab comes
  from `locationModalTab` each time it opens.

**`StorefrontHeader.tsx`**

- Header pill click behavior: if `locality` set → dropdown; else
  `openLocationModal("search")` (unchanged gate).
- Dropdown contents replace the area list with:
  - "Use My Current Location (GPS)" (existing).
  - "Pin exact point on map" → `openLocationModal("map")`.
  - "Search address / area" → `openLocationModal("search")`.
  - "Saved & recent locations" → `openLocationModal("search")` (those
    sections live in the modal).
- Mobile drawer: remove the area `<select>`; show the same three actions
  (GPS inline; pin/search open the modal).

**Browse gate**

- Add `LocationGate` (when `!locality`) to `/products` (list) and `/pets`
  (list + `[slug]/[id]` detail). Home, product detail, and services already
  gate. `/cart` remains viewable (checkout already blocks and opens the
  modal). `/orders`, `/my-pets` remain auth-gated only — no location needed.
- With the curated list gone, the only way to satisfy the gate is an exact
  point — matching "location is needed to browse".

**Cart checkout card (`cart/page.tsx`)**

- When `locality` is set, the location card becomes actionable: add a
  "Change" `ActionButton` (pencil icon) beside "Use Current GPS" that calls
  `openLocationModal("search")`. Copy: label stays "Delivery Location",
  sub-line shows `{locality.name}` + coordinates. After `setLocality`, the
  existing serviceability re-check effect already re-quotes every shop —
  no extra work needed.
- `CheckoutRequest.lat/lng`: remove the `9.9252 / 78.1490` defaults so a
  missing pin is a 422, not a silent Madurai-center order.

### 4.2 Backend — post-order delivery change

New endpoint in `storefront.py` (near the orders endpoints):

```
PATCH /api/orders/{order_id}/delivery
```

Request model `OrderDeliveryUpdate`:

```json
{
  "delivery_address": "12, 4th Cross St",          // required, non-empty
  "delivery_locality": "Anna Nagar, Madurai",      // required, non-empty
  "delivery_pincode": "625020",                    // optional
  "lat": 9.9252,                                    // required, -90..90
  "lng": 78.1490,                                   // required, -180..180
  "customer_phone": "98xxxxxxxx",                  // optional; keeps old if omitted
  "expected_item_cancellation_version": 3           // optional concurrency guard
}
```

Handler `update_order_delivery(order_id, body, user=Depends(get_current_user))`:

1. `SELECT * FROM orders WHERE id=%s AND customer_id=%s FOR UPDATE`
   → 404 if not found (mirrors `_lock_shop_order`, scoped to customer).
2. `status ∈ ('placed','confirmed')` else **409**
   `"Delivery details can only be changed before the order is packed."`
3. If `expected_item_cancellation_version` provided →
   `_check_order_version` (move the helper to a shared import or duplicate
   the 3-line check; reuse preferred).
4. `serviceability_by_id(cur, order.shop_id, body.lat, body.lng,
   body.delivery_pincode, order_subtotal=order.subtotal_inr)` —
   not deliverable → **400** with the shop-facing reason; the order is
   untouched (whole update is one transaction).
5. `UPDATE orders SET delivery_address, delivery_locality,
   delivery_pincode, delivery_lat, delivery_lng, customer_phone (COALESCE),
   distance_km, delivery_charge_inr, total_inr = subtotal_inr + new_fee,
   delivery_change_count = delivery_change_count + 1,
   delivery_updated_at = NOW(),
   delivery_change_log = delivery_change_log || <entry>::jsonb,
   item_cancellation_version = item_cancellation_version + 1,
   updated_at = NOW()`.
   - `item_cancellation_version` is bumped so any shop session holding a
     stale order gets the existing 409 "This order has changed…" on its
     next status action — forces a re-read of the new address.
   - `delivery_change_log` entry:
     `{at, by: "customer", old: {address, locality, pincode, lat, lng, fee},
       new: {...}}` (JSONB array append).
6. Return `{order, previous_delivery, fee_change_inr}`.

**Preview without a new endpoint**: the orders UI calls the existing
`GET /api/storefront/serviceability?shop_id&lat&lng&pincode&subtotal=`
(order's current `subtotal_inr`) before committing, so the customer sees
"new delivery fee ₹X (was ₹Y), new COD total ₹Z" and confirms.

### 4.3 Customer orders UI (`orders/page.tsx`)

- New component `OrderDeliveryEditor` (in `components/`): small modal with
  - the exported `MapPicker` initialized at the order's `delivery_lat/lng`
    (extend `MapPicker` with an optional `initial` prop),
  - `delivery_address` textarea + `customer_phone` input (prefilled),
  - live fee preview via the serviceability GET after a pin is picked,
  - confirm → `PATCH /api/orders/{id}/delivery`.
- Order card footer gains "Change delivery details" `ActionButton` when
  `status ∈ ('placed','confirmed')`; the existing `Order` interface gains
  `delivery_pincode`, `delivery_lat`, `delivery_lng`, `customer_phone`,
  `subtotal_inr`, `item_cancellation_version` (all already returned by
  `GET /api/orders/my`).
- On success: toast `"Delivery details updated — new COD total ₹X"` when
  `fee_change_inr != 0`, refresh orders.
- When `delivery_change_count > 0`, show "Delivery address updated" chip on
  the card (parity with shop side).

### 4.4 Shop portal (`shop-portal/src/app/page.tsx`)

- **Inline map**: extract a `OrderMapPreview` component (new file
  `src/components/OrderMapPreview.tsx`) with a copy of the `loadLeaflet`
  lazy-loader. Per order card, a "View pin" `ActionButton` toggles a 200px
  map: delivery marker at `delivery_lat/lng` (falls back to hiding the
  toggle when both are null — pre-migration-008 orders), shop marker at the
  shop's own `latitude/longitude` from dashboard config, fit-bounds to both.
  Leaflet + OSM tiles, same stack as the customer portal — no new deps.
- **WhatsApp**: "WhatsApp" button next to "Share with team" opens a small
  popover form: phone input (digits only, 10–15 chars; prefill from
  `localStorage["pb_delivery_whatsapp"]`, save on send) + "Open WhatsApp"
  → `window.open("https://wa.me/<digits>?text=" +
  encodeURIComponent(shareText), "_blank")`, where `shareText` reuses the
  `shareOrder` payload (order #, customer + phone, address, map URL, COD).
  Validation failure → inline hint. `wa.me` opens WhatsApp Web/app on the
  shop's device with the message pre-filled to the driver's number.
- **Address-updated badge**: when `o.delivery_change_count > 0`, render a
  warning chip "Customer updated delivery address" near the address line so
  a mid-fulfillment change can't be missed.

### 4.5 Docs

- Update `docs/SYSTEM_FLOWS.md` §3.2 (four sources → GPS / map pin /
  address-search→pin / saved-recent; curated list removed), add the new
  endpoint under §4, and note the mandatory-location gate list.
- Add this spec to `docs/README.md`.

## 5. API contract changes

| Endpoint | Change |
|---|---|
| `PATCH /api/orders/{id}/delivery` | **New** (customer auth). 200 `{order, previous_delivery, fee_change_inr}`; 400 invalid fields/undeliverable; 404 not own order; 409 wrong status or stale `expected_item_cancellation_version` |
| `POST /api/orders` | `lat`, `lng` become required (422 if omitted) — frontend already always sends them |
| `GET /api/orders/my`, `GET /api/shop/orders` | Response gains `delivery_change_count`, `delivery_updated_at` via `o.*` (no shape change) |
| `GET /api/storefront/localities(+ /search)` | Unchanged; deprecated, no app consumers |

## 6. Schema & compatibility

New migration `database/migrations/009_order_delivery_change_log.sql`,
mirrored in `services/tables.py` `_CORE_DDL` (checkout already calls
`ensure_location_tables`):

```sql
ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_change_count INT NOT NULL DEFAULT 0;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_updated_at TIMESTAMPTZ;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_change_log JSONB NOT NULL DEFAULT '[]'::jsonb;
```

- Backward compatible: additive columns only; the PATCH endpoint is new;
  the `lat`/`lng` request tightening only rejects payloads no portal sends.
- `MADURAI_LOCALITIES` + the two locality endpoints stay in code (QA
  harness consumes them) but are marked deprecated in comments and removed
  from all app UI; delete post-pilot.

## 7. Authorization / data handling

- PATCH is customer-scoped (`customer_id = user.id`); no shop/admin path in
  v1 (shops can already phone the customer — number is on the card).
- No new PII surface: WhatsApp handoff happens client-side; the driver
  number stays in the shop's `localStorage`, never sent to the backend.
- Serviceability math unchanged — address change cannot bypass a shop's
  radius/pincode rules because it re-runs `serviceability_by_id`.

## 8. Acceptance criteria → verification

| AC | Check |
|---|---|
| AC-1: No centroid-area selection anywhere in customer UI; only exact pins are stored | Manual pass on modal/header/mobile; `rg MADURAI_LOCALITIES localities frontend/src` shows no consumers |
| AC-2: `/products`, `/pets` gated when `!locality`; modal unclosable until set | Manual + deny-GPS browser pass |
| AC-3: Cart "Change" opens the modal; picking a new pin re-quotes every shop group | Manual; existing serviceability effect |
| AC-4: Address search resolves real places to a confirmable pin | Manual Nominatim pass (Madurai + out-of-area query) |
| AC-5: PATCH changes address within placed/confirmed, recomputes fee+total, writes audit row | New `backend/test_order_delivery_change.py`: pure validation + mocked-DB handler tests; `DELIVERY_DB_TESTS=1` + `DATABASE_URL` integration on disposable schema |
| AC-6: PATCH rejects: other user's order (404), packed+ status (409), undeliverable pin (400, no mutation), missing lat/lng (422) | Same test file |
| AC-7: Shop sees updated pin/address + "customer updated" badge; stale-version shop action → 409 | Mocked-DB test on version bump; manual shop pass |
| AC-8: Shop inline map renders pin; WhatsApp opens `wa.me` with prefilled text; bad number rejected | Manual shop-portal pass |
| AC-9: Async controls regression-free | `node --test action-controls.test.cjs` from `frontend` |
| AC-10: Typecheck/build clean | `npx tsc --noEmit --incremental false` + `npm run build` in `frontend` and `shop-portal` |

## 9. Risks & open questions

- **Nominatim usage policy**: forward + reverse geocoding against the
  public OSM endpoint is fine at pilot volume (debounce submit, one request
  per action, `Accept: application/json` already set). If volume grows or
  reliability dips, swap the URL for a self-hosted/commercial geocoder —
  the calls are isolated in `LocationModal.tsx`/`AppContext.tsx`.
- **`wa.me` needs WhatsApp on the shop's device** (web or app); the message
  is pre-filled but the shop taps send — no API dependency. Open question:
  promote the driver number to a shop setting (DB) so all staff devices
  share it — v1 keeps `localStorage`.
- **Fee changes on address edit**: preview shows the new fee before
  commit, but the customer can still be surprised if they skip reading —
  toast states the new COD total and the audit log preserves both values.
  Deliberately allowed (the alternative — freezing the fee — breaks
  distance pricing).
- **Address text vs pin divergence**: the PATCH stores both; nothing stops
  a pin in one locality and text naming another. Accepted — shop navigates
  by pin, calls if confused (same trust model as checkout today).
- **Shop mid-action race**: solved by the `item_cancellation_version`
  bump — a shop confirming an order exactly as the customer edits gets the
  existing 409 and re-fetches.
- **Removing the centroid list may raise support volume** from users who
  can't/won't drop a pin — mitigated by address search, which covers "type
  my area name" without inventing coordinates. Watch drop-off at the gate
  during pilot.

## 10. Recommendation

Implement in **two PRs**:

1. **Customer side** — exact-location modal rework, header/drawer/cart
   affordances, browse gates on `/products` + `/pets`, checkout `lat/lng`
   tightening. No migration needed.
2. **Order delivery change + shop tools** — migration 009 (+ `_CORE_DDL`
   mirror), `PATCH /api/orders/{id}/delivery`, orders-page editor, shop
   inline map + WhatsApp + updated badge, backend tests.

PR 2 is deployable independently if PR 1 slips; PR 1 has no backend
dependency beyond the checkout-model tightening (same deploy).

## 10a. As-built notes

Implemented as specified in a single change set:

- `AppContext`: `localities` state + `/api/storefront/localities` fetch
  removed; `locationModalTab` + `openLocationModal(tab)` added (the boolean
  `setLocationModalOpen` is kept for existing callers).
- `LocationModal`: `MapPicker` is now exported with `initial` + `focus`
  props and a `dragend` handler so nudging the marker updates the picked
  point. The areas tab is replaced by a Search tab (Nominatim
  `/search?format=jsonv2&countrycodes=in&limit=6&viewbox=77.8,10.3,78.7,9.6`)
  whose results fly the map to the point and drop a pin — the customer
  always confirms on the map. Backdrop-click and Escape close only when a
  locality is already set.
- `StorefrontHeader`: dropdown offers GPS + "Pin exact point on map" +
  "Search address or area"; the mobile drawer shows the current locality
  plus Pin-on-map/Search buttons (area `<select>` removed).
- Cart checkout card: "Change" `ActionButton` beside "Use Current GPS";
  gates added on `/products`, `/pets`, `/pets/{slug}/{id}` (pet detail also
  skips its fetch until a locality exists).
- `CheckoutRequest.lat/lng` are now required (422, no Madurai-center
  default). `test_order_item_cancellations.py::place` updated accordingly.
- `PATCH /api/orders/{order_id}/delivery` in `storefront.py`:
  `validate_delivery_update(body, order)` is the pure preflight (409 past
  `confirmed`, 409 stale version, 400 bad coords/blank fields); the handler
  locks the customer's order `FOR UPDATE`, re-runs `serviceability_by_id`,
  recomputes fee/distance/total, appends to `delivery_change_log`, bumps
  `item_cancellation_version`. Migration `009_order_delivery_change_log.sql`
  (+ `schema.sql` + `_CORE_DDL` mirrors).
- Customer orders page: `OrderDeliveryEditor` modal (reuses `MapPicker`,
  previews via `GET /api/storefront/serviceability`), "Change delivery
  details" button while `placed`/`confirmed`, "Address updated" chip on
  `delivery_change_count > 0`.
- Shop portal: `OrderMapPreview` (lazy Leaflet, delivery marker + shop
  circle marker, fitBounds), "View pin" toggle, "WhatsApp" button →
  `wa.me/<number>?text=<orderShareText>` with the number persisted to
  `localStorage["pb_delivery_whatsapp"]`, and a "Customer updated delivery
  address" badge.
- Tests: `backend/test_order_delivery_change.py` — pure validation cases,
  mocked-DB handler cases (404 scope, 400 undeliverable-no-mutation, fee
  recompute/audit/version bump, phone COALESCE), migration/DDL assertions,
  and `DELIVERY_DB_TESTS=1` PostgreSQL integration tests.
