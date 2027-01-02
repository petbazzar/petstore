# Spec: Tiered Service Pricing & Multi-Service Bookings

**Status: Implemented.**

## 1. Overview

Real grooming menus (e.g. the Fur'Tails consent/price sheet) price each service
across **pet weight categories** — Small (<5 kg) → Giant (>40 kg) — plus flat
add-ons and per-hour services. Modelling every band as a separate variant would
force the shop to enter 25+ rows and the customer to scroll a long, confusing
list ("Premium Bath – Small", "Premium Bath – Medium", …).

This spec adds tiered pricing to `shop_service_packages`: **one variant, one
price matrix**. The customer sees a single "Premium Bath · From ₹199" row and
enters their pet's weight at booking; the backend resolves the band and
snapshots the exact price. Fully generic — bands, labels, limits and prices are
all shop-editable, so it works for any shop, not just Fur'Tails.

## 2. Data model (`database/migrations/021_service_pricing_modes.sql`)

```sql
shop_service_packages.pricing_mode VARCHAR(20) NOT NULL DEFAULT 'flat'
    CHECK (pricing_mode IN ('flat','weight_band','hourly'))
shop_service_packages.price_bands JSONB NOT NULL DEFAULT '[]'
service_bookings.pet_weight_kg NUMERIC(5,2)
service_bookings.price_band_label VARCHAR(80) NOT NULL DEFAULT ''
```

`database/migrations/022_service_booking_items.sql` adds
`service_booking_items` — one row per **add-on** service in a booking
(package/variant/band/price snapshots). `service_bookings.package_id` keeps the
PRIMARY selection for backward compat; `total_inr` = primary + add-ons +
pickup.

- `price_bands`: ordered `[{label, min_kg, max_kg, price_inr}]`; `max_kg: null`
  = open-ended top band. Ceilings are **exclusive** — bands partition
  `[min_kg, max_kg)` so adjacent bands never overlap on whole numbers.
- `price_inr` on the package always stores the **"from" display price**
  (min band price for `weight_band`), so all existing storefront sorting,
  `starting_price_inr`, and display logic works unchanged.
- Lazily ensured by `ensure_service_pricing_schema()` in
  `app/services/service_pricing.py` (write paths + booking; DB role permitting).

## 3. Backend contract

- `POST/PATCH /api/shop/service-packages` accept `pricing_mode` +
  `price_bands`. `package_insert_values`/`validate_service_package_update`
  normalize bands (sorted by ceiling) and validate: labels required, prices >
  0, `max_kg > min_kg` when set. `weight_band` requires ≥1 priced band.
- `POST /api/services/bookings` accepts `pet_weight_kg` and
  `addon_package_ids: int[]` (same shop, active, deduped, primary excluded;
  400 if any unavailable). For `weight_band` packages the server resolves the
  band via `resolve_band` (authoritative — client never sets price), 400s on
  missing/out-of-range weight, and snapshots `price_band_label` + resolved
  `package_price_inr`. **One declared `pet_weight_kg` drives band resolution
  for every weight-banded service in the selection** — a single pet has one
  weight. `hourly` snapshots the rate with `price_band_label = 'per hour'`
  (final bill settled at service).
- `GET /api/services/bookings/my` returns `addons[]` (json_agg of
  `service_booking_items`) per booking.
- `DELETE /api/shop/service-packages/{id}` counts references from BOTH
  `service_bookings.package_id` and `service_booking_items.package_id` — a
  package used as an add-on can't be hard-deleted either.

## 4. Shop portal (`shop-portal/src/app/page.tsx`)

The variant form gains a **Pricing type** selector: One price / By pet weight /
Per hour. "By pet weight" renders an editable band grid (label, min kg, max kg,
price, add/remove rows) pre-seeded with the standard Small→Giant bands —
onboarding a Fur'Tails-style menu = filling ~25 price cells. Rows without a
price are skipped on save. The published-variant list shows "From ₹X · N weight
bands" / "₹X / hr".

## 5. Customer portals

- `features/services/api.ts`: `packagePriceLabel(pkg)` → "From ₹X" / "₹X / hr"
  / "On request"; `resolvePriceBand(bands, kg)` mirrors backend resolution for
  live price preview.
- Web `/services` and mobile `/m/services`: compact single price per variant;
  the booking dialog adds a required **Pet weight (kg)** field when ANY
  selected service is banded, with a live band+price preview; an **"Add extra
  services"** checkbox/chip row lists the shop's other packages (banded add-ons
  show the resolved price once weight is entered); the estimate updates to
  primary + add-ons + pickup.

## 6. Tests & rollout

- `python -m unittest test_service_pricing -v` (pure + mocked-DB, no DB needed).
- Apply `database/migrations/021_service_pricing_modes.sql` and
  `022_service_booking_items.sql` before deploying the API to an existing
  database (both lazily ensured by `ensure_service_pricing_schema` on
  write/booking paths).

## 7. Deliberately out of scope (per product decision)

- The Fur'Tails **consent/intake form** stays a paper/in-shop process — not
  digitized.
- GST handling (form notes 18% ex-GST) — follow-up if shops need tax-split
  billing.
