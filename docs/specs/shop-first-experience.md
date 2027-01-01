# Shop-First Experience — End-to-End Plan

Status: implemented (Phase 0–P5); P5's MRP-fixed-pricing variant and bundles remain pilot-decision gated
Depends on: `shop-branding-storefronts.md` (subdomain seam — shipped)

## Implementation notes (what actually landed)

- **Phase 0** — `shop_id` params added to `/storefront/home`,
  `/storefront/products/{slug}` (offers filter), `/storefront/services`,
  `/pets/filters`, `/pets/{slug}/{id}` (404 on cross-shop links); all cache
  keys carry `shop_id`. Hooks auto-scope via `useShopScopeQs()`
  (`features/storefront/hooks.ts`) + `usePetFeed`. `ShopComingSoon` branded
  empty state on every shop-mode surface; nav filtered by `offers` flags.
  Shop-mode `/` and `/m` land directly on the shop's catalog with a
  store-scoped search (`ShopStoreSection` / `ShopStoreGrid`).
- **P1** — fulfillment card + price-less "change shop" switcher on
  `products/[slug]` and `m/product`; "Best Offer" badge and price-asc sort
  removed.
- **P2** — `app/services/offer_ranking.py`: `rank_offers` /
  `prefer_shop` — preferred shop > deliverable+in-stock > distance > rating >
  landed cost. Sort happens post-cache so payloads stay user-agnostic.
- **P3** — `GET /api/storefront/shops` (shares `_enrich_shops` with home);
  `/shops` + `/m/shops` browse pages; linked from home sections + nav.
- **P4** — `user_preferences` table (migration 018, lazily ensured);
  `PUT /api/auth/me/preferred-shop`; `preferred_shop_id` on the session user;
  "Set as my shop" on `/shops`, `/m/shops`, and both fulfillment cards;
  "Buy again" on `/orders` + `/m/orders`; shop dashboard metric
  `preferred_by_customers`.
- **P5** — `shop_coupons` + `orders.discount_inr`/`coupon_code` (migration
  019, lazily ensured); `GET /api/storefront/coupons/validate`; per-shop
  `coupons` map on `POST /orders`; `CouponField` on both carts + discount
  lines in totals and order cards; shop-portal "Offers & Coupons" tab
  (`CouponsTab`).

## Strategy

Two-channel model:

- **`<shop>.<base-domain>` (shop mode)** — the shop's owned, branded store. Single
  seller, their catalog, their prices. "Customers see only your shop" must be
  literally true. No price comparison can exist here — the race is eliminated
  by construction.
- **`<base-domain>` (marketplace mode)** — discovery surface. The cross-shop
  catalog stays, but the price leaderboard is replaced by landed-cost +
  proximity + relationship ranking (P1–P2), and shops become first-class
  browse targets (P3–P4).

Phase order is designed so each phase ships independently and every phase
reduces the shop-trust problem incrementally.

---

## Phase 0 — Shop-mode catalog scoping (close the subdomain gap)

Goal: on an approved shop subdomain, every page shows only that shop's data.
Branding seam already exists (`x-shop-subdomain` header → `resolve-site` →
`AppContext.shopSite`).

### Backend

| Endpoint | Change |
|---|---|
| `GET /api/storefront/products` | Done — `shop_id` param exists |
| `GET /api/pets` | Done — `shop_id` param exists |
| `GET /api/storefront/home` | Add `shop_id`: scope `featured_products` to that shop's live listings (`AND sl.shop_id = %s`); return `shops: []` (or just that shop) in shop mode |
| `GET /api/storefront/products/{slug}` | Add `shop_id`: filter each variant's `offers[]` to that shop. Variant not stocked → `offers: []` (frontend renders "not stocked" state, not 404 — product info still useful) |
| `GET /api/storefront/services` | Add `shop_id`: `WHERE s.id = %s` — rows are per-shop already |
| `GET /api/pets/filters` | Add `shop_id`: breeds/species lists scoped to the shop's listings |
| `GET /api/pets/{slug}/{id}` | Pet detail is per-listing (single shop) — no param needed; verify "similar pets" query respects `shop_id` when passed |

- Add `shop_id` to every touched cache key.
- All params additive and optional — zero risk to the marketplace build.

### Frontend (`frontend/`)

- New tiny helper, e.g. `useShopScope()` → `const { shopSite } = useApp()`;
  each ViewModel hook appends `shop_id=shopSite.shop_id` when set:
  - `useProducts` (`features/storefront/useProducts.ts`) — `query.shopId`
    already supported; default it from `shopSite` when no explicit param.
  - `useHome`, `useProductDetail`, `useServices`
    (`features/storefront/hooks.ts`) — append `&shop_id=`.
  - `usePetFeed` (`features/pets/usePetFeed.ts`) + `getPetFilters`
    (`features/pets/api.ts`) — append `shop_id`.
  - Web `products/[slug]/page.tsx` builds its detail URL manually — same
    append (or migrate to `useProductDetail`).
- Shop-mode-only rendering:
  - Home: hide "Shops near you" section; featured grid now shows shop's items.
  - Product detail: with one offer the comparison section collapses to a
    single fulfillment card; `offers: []` → "Not stocked by {shop} — ask them
    to add it" (WhatsApp/enquiry CTA, ties into missing-product requests).
  - Nav (`StorefrontHeader`, mobile layout): hide Pets/Services entries using
    the `offers` flags already returned by `resolve-site`.
  - Cart (`/cart`, `/m/cart`): keep showing all items (they're the customer's),
    grouped per shop as today. Optional later: a subtle "you're on {shop}'s
    site" banner.
  - Orders/my-pets/favorites: unchanged — customer account data, not shop
    catalog.
- `/m/*` pages share the same hooks → automatically scoped on subdomains too.
  Capacitor app never has a subdomain → unchanged.

### Tests / verification

- `backend`: new `test_shop_mode_scoping` (or extend `test_shop_storefront`) —
  mocked-DB asserts `shop_id` filters appear in queries + cache keys differ.
- `frontend`: `npx tsc --noEmit --incremental false`.
- Manual: `curl -H "Host: <sub>.localhost:3000"` (or hosts-file entry) →
  products page lists only that shop's catalog; a product the shop doesn't
  stock shows the not-stocked state.

---

## P1 — Remove the price leaderboard (marketplace mode)

Goal: product pages stop ranking shops by sticker price.

- `frontend/src/app/products/[slug]/page.tsx`: replace "Compare Madurai Shop
  Offers" list + "Best Offer" badge with a single fulfillment card:
  `Sold by {shop} · {distance} km · {ETA} · ₹{price} (+ delivery)`.
  "Change shop" → list of alternates with name / distance / ETA / stock —
  **no prices** (price revealed on selection).
- `frontend/src/app/m/product/page.tsx`: same — "AVAILABLE AT N SHOPS" becomes
  the fulfillment card + price-less shop switcher sheet.
- Keep `offers[]` in the API unchanged — selection still needs it.
- Reversible: put the comparison behind a flag, e.g. backend
  `SHOP_COMPARE_ENABLED` exposed via an existing config endpoint or a
  `NEXT_PUBLIC_` var, so the old UI can be restored during pilot.
- Product-list cards keep showing `min_price` ("from ₹X") — aggregate range,
  not a per-shop leaderboard.

## P2 — Landed-cost ranking (marketplace mode)

Goal: the default shop is chosen for the customer, not for a price war.

- `product_detail` offers sort key becomes:
  `preferred_shop > (deliverable && in_stock) > distance_km > rating > landed_price`
  — price last, never first. (Preferred-shop term is inert until P4.)
- "Change shop" list sorted by distance/ETA; decision point: whether each row
  shows **landed total** (item + delivery fee). Recommendation: yes — honest
  total cost without sticker-price ranking.
- Ranking extracted to a pure function in `app/services/` for unit tests.

## P3 — Shop discovery on the marketplace

Goal: shops are first-class browse targets on the main domain too.

- New `GET /api/storefront/shops` (paginated list + per-shop serviceability —
  reuse the home-endpoint enrichment loop).
- `/shops` browse page (web) + mobile equivalent; shop cards deep-link to
  `/products?shop_id=<id>&shop=<name>` (works today) — optionally a dedicated
  `/shops/[slug]` page reusing the shop-mode components.
- Search: results get a "Shops" section; tapping a product result can route
  through a shop context (preferred shop if it stocks the item, else ranked
  top shop) instead of the bare product page — deferred decision.
- Home "Shops near you" already exists → link to `/shops`.

## P4 — Preferred shop ("My shop")

Goal: digitize the neighborhood-shop relationship.

- Migration: `users.preferred_shop_id` (nullable FK) or a small
  `user_preferences` table; `PUT /api/me/preferred-shop {shop_id|null}`.
- Frontend: "Set as my shop" on shop cards/fulfillment card; product detail
  defaults fulfillment to it when in-stock + deliverable (consumed by P2's
  sort).
- Quick reorder: "Buy again" on `/orders` adds the same listings back to cart
  (already grouped per shop) — strong replenishment UX.
- Shop portal: optionally show "N customers set you as their shop" metric.

## P5 — Non-price competitive levers

Pilot-decision gated — ask shops first whether they'd accept
**MRP-fixed list prices + promotion-only differentiation**.

- `shop_coupons` table (code, %/flat, min_order, validity, active) + apply at
  checkout per shop group + shop-portal CRUD. Promotions compete without a
  permanent public price.
- Shop-curated bundles (later): `shop_bundles` — non-comparable units that
  break SKU-for-SKU matching, like restaurant menus.
- If shops prefer MRP-fixed pricing: enforce `price_inr == mrp` on listing
  create/update (config flag) → the leaderboard question disappears entirely.

---

## Explicitly out of scope / non-goals

- No hiding prices entirely anywhere — transparency stays, leaderboard goes.
- No single-shop cart restriction — multi-shop checkout stays (differentiator).
- No mobile-app shop mode — Capacitor app has no host subdomains; hooks shared
  means it'd work if ever needed.

## Dependencies / rollout order

```
Branding seam (shipped) → Phase 0 (scoping) → P1 → P2 → P3 → P4 → P5
```

- Phase 0 unblocks the shop pitch immediately; no other phase depends on it.
- P1 and P2 can ship together or separately; P2's preferred-shop term waits
  on P4's column.
- P5 is gated on a pilot-shop conversation, not on code.

## Metrics per phase

- Phase 0: subdomain catalog = 100% shop-scoped (audit: no cross-shop rows on
  any shop-mode page); subdomain traffic/orders once launched.
- P1/P2: product-detail conversion (watch for transparency drop), order
  distribution across shops (target: each shop wins its catchment, not one
  winner-take-all).
- P3: shop-page entries → product views conversion.
- P4: preferred-shop adoption, reorder rate.
- P5: coupon redemption, bundle attach rate.

## Open decisions (need product/shop input)

1. Change-shop switcher: no prices vs. landed totals (plan recommends landed
   totals).
2. Marketplace product-search routing: keep product-first detail vs. route
   into shop context.
3. P5 pricing autonomy: shop-set prices vs. MRP-fixed + coupons.
4. Subdomain cart: show all items (recommended) vs. scope to that shop only.

## Standard verification (all phases)

- `backend`: `.venv312/Scripts/python.exe -m unittest <suite> -v`; new pure +
  mocked-DB tests per phase; `*_DB_TESTS=1` + disposable `DATABASE_URL` for
  integration.
- `frontend` + `shop-portal` + `admin-portal`:
  `npx tsc --noEmit --incremental false` and `npm run build`.
- `frontend`: `node --test action-controls.test.cjs`.
- New migrations under `database/migrations/`; lazy-ensure helpers for
  restricted DB roles per existing pattern.
