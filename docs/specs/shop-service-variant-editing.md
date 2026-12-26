# Spec: Shop Service Variant Editing (edit & update every field)

**Status: Implemented** (single PR per §10; see §10a for as-built notes).

## 1. Overview

Shop owners can already toggle business capabilities, edit pickup/drop
pricing, and **add / pause / delete** service variants (Grooming, Hostel, Vet,
Training, Mating) from the shop portal's "Services & Settings" tab. What they
**cannot** do is edit the fields of an existing variant — name, service
category, supported pets, description, price, price-on-request, or duration.

Today the only way to fix a typo or change a price is to **delete the variant
and re-create it**. That is a real data-loss path: `service_bookings.package_id
→ shop_service_packages.id ON DELETE CASCADE`, so deleting a variant silently
deletes its booking history rows, and the re-created variant gets a new `id`
that pending bookings no longer reference.

This spec adds first-class per-field editing of service variants, hardens the
update endpoint's validation, closes the storefront-cache staleness gap, and
guards the destructive delete path.

## 2. Current state (evidence)

### Backend — `backend/app/routers/shop.py` (mostly implemented)

| Endpoint | Status |
|---|---|
| `GET /api/shop/service-settings` | ✅ returns `{settings, packages}` |
| `PATCH /api/shop/service-settings` | ✅ updates all shop-level fields (capabilities, `vet_specialization`, `grooming_pickup_drop`, `hostel_pickup_drop`, `pickup_drop_per_km_inr`) |
| `POST /api/shop/service-packages` | ✅ creates a variant; validates `service_type` ∈ `SERVICE_TYPES`, `price_inr ≥ 0` |
| `PATCH /api/shop/service-packages/{id}` | ⚠️ partial update of `variant_name`, `pet_types`, `description`, `price_inr`, `price_on_request`, `duration_label`, `is_active` — but **no `service_type`** field, and **no validation** |
| `DELETE /api/shop/service-packages/{id}` | ⚠️ hard-deletes; cascades booking history |

Gaps in the PATCH path (`shop.py:970-1007`):

- `ServicePackageUpdate` has no `service_type`, so a variant's category is
  immutable — delete+recreate is required to move a variant between e.g.
  Grooming and Training.
- No validation: `price_inr < 0` reaches Postgres and fails the
  `CHECK (price_inr >= 0)` constraint → unhandled 500; empty `variant_name`
  and empty `pet_types` are accepted.
- None of the four mutating endpoints (settings PATCH, package POST/PATCH/
  DELETE) call `cache.invalidate_prefix("storefront:")`, while
  `GET /api/storefront/services` caches its payload for 90 s
  (`storefront.py:736`). A price change or pause can stay live for ~90 s.
- `DELETE` on a variant cascades `service_bookings` rows
  (`database/schema.sql:160`). Bookings already snapshot `service_type`,
  `variant_name`, `package_price_inr`, etc., so the FK cascade buys nothing
  and loses auditable history.

### Shop portal — `shop-portal/src/app/page.tsx`

- Services tab (`page.tsx:2044-2316`) renders:
  - "Shop Business Capabilities & Pickup/Drop Settings" — **fully editable** ✅
    (`saveServiceSettings`, `page.tsx:421`).
  - "Add Service Variant & Price" form — create only (`addServicePackage`,
    `page.tsx:439`).
  - "Your Published Service Variants" list — per row only **Pause/Activate**
    (`is_active` toggle) and **Delete** (`page.tsx:2292-2307`). **No Edit.**
- No shop-side view of `service_bookings` exists (customers see theirs via
  `GET /api/services/bookings/my`); out of scope here.

### Storefront — `backend/app/routers/storefront.py:606-737`

- `GET /api/storefront/services` requires the shop to have ≥1 `offers_*` flag
  and filters packages only by `is_active = TRUE` (+ optional
  `service_type`/`pet`). An active package under a **disabled** capability
  still surfaces in the "all" view — worth tightening so capability toggles
  truthfully gate what's shown ("no dummy listings" promise in the UI copy).

## 3. Scope

**In scope**

1. Edit every field of an existing service variant from the shop portal:
   `variant_name`, `service_type`, `pet_types`, `description`, `price_inr`,
   `price_on_request`, `duration_label`, `is_active`.
2. Backend: accept `service_type` in `ServicePackageUpdate`; add the same
   validation POST has (plus non-empty `variant_name`/`pet_types`);
   invalidate the `storefront:` cache on every service mutation.
3. Guard `DELETE` so it can't cascade away booking history.
4. Shop-portal UX: Edit affordance per variant row, prefilled edit form,
   save/cancel, consistent `ActionForm`/`ActionButton` pending states.

**Out of scope**

- Shop-side service-booking inbox / status management (separate spec).
- Shop profile editing (name/address/locality) — no endpoint exists yet.
- Changing `service_bookings` snapshot semantics or FK constraints (listed
  under open questions).

## 4. Proposed design

### 4.1 Backend

- **`ServicePackageUpdate`**: add `service_type: Optional[str]`.
- **Validation in `update_service_package`** (mirror POST + close gaps):
  - `service_type` (when provided) ∈ `SERVICE_TYPES` → else 400.
  - `price_inr` (when provided) ≥ 0 → else 400.
  - `variant_name` (when provided) non-empty after strip → else 400.
  - `pet_types` (when provided) non-empty → else 400.
  - Rule of coherence: if the effective result is `price_on_request=False`
    and `price_inr == 0`, reject 400 (mirrors the add-form's client check so
    a variant can't be saved with neither a price nor on-request).
- **Cache**: call `cache.invalidate_prefix("storefront:")` after commit in
  `update_service_settings`, `create_service_package`,
  `update_service_package`, `delete_service_package` (same pattern as
  `onboard_shop` at `shop.py:871`).
- **Delete guard**: before deleting, `SELECT COUNT(*) FROM service_bookings
  WHERE package_id = %s`. If > 0 → `409` with detail like `"This variant has
  N booking(s). Pause it instead to preserve booking history."` (pause is
  always available and hides it from the storefront). No `force` override in
  v1 — keep history sacrosanct; revisit if ops needs hard delete.
- No new endpoints; auth unchanged (`require_role("shop_owner", "admin")` +
  `_get_owner_shop` ownership scoping already in place).

### 4.2 Shop portal (`shop-portal/src/app/page.tsx`, services tab)

- Add `editingPkg` state (`pkg | null`) beside the existing `newPkg` state.
- Each row in "Your Published Service Variants" gains an **Edit** button
  (`Pencil` icon, matching the existing `Trash2` button styling).
- Clicking Edit turns the left card into **"Edit Service Variant"** mode:
  - All fields prefilled from the row, including the Service Category select
    (`service_type` now editable — the PATCH accepts it).
  - Submit label changes to "Save Changes" and calls
    `PATCH /api/shop/service-packages/{id}` with the full field set
    (partial-update semantics make sending all fields safe and simple).
  - A secondary "Cancel Edit" button resets the card to add mode.
- Validation mirrors the add path: variant name required; either a positive
  price **or** price-on-request; ≥1 pet type (existing
  `next.length ? next : ["Dogs"]` fallback).
- On successful save: `showToast("Service variant updated")`, reset to add
  mode, `refreshAll()`.
- Keep `ActionForm` for submit and `ActionButton` for row actions so the
  async-controls harness (`node --test action-controls.test.cjs`) still
  applies and pending state lasts until completion (per `AGENTS.md`).
- Delete button: keep, but surface the backend 409 via the existing
  `apiFetch` error → toast path (no extra UI needed). Optionally add a
  `window.confirm` beforehand for parity with the listing delete UX.

### 4.3 Storefront consistency (small, same PR)

- In `list_services`, add `service_type` packages only when the shop's
  matching `offers_*` flag is TRUE (reuse `type_flag_col`), so disabling a
  capability immediately hides its packages in the "all" view — consistent
  with the per-type filter path which already enforces the flag.

## 5. API contract changes

`PATCH /api/shop/service-packages/{pkg_id}` — request model gains one
optional field; semantics otherwise unchanged:

```json
{
  "service_type": "grooming | hostel | vet | training | mating",   // NEW, optional
  "variant_name": "Premium Spa & Full Styling",
  "pet_types": ["Dogs", "Cats"],
  "description": "...",
  "price_inr": 999,
  "price_on_request": false,
  "duration_label": "90 mins",
  "is_active": true
}
```

Responses/errors:

| Case | Status |
|---|---|
| Invalid `service_type`, negative `price_inr`, blank `variant_name`, empty `pet_types`, or priced-variant with `price_inr == 0` and `price_on_request = false` | 400 |
| `pkg_id` not owned by caller's shop | 404 (unchanged) |
| `DELETE` on a variant with ≥1 `service_bookings` row | **409 (new)** |
| Success | 200 `{package, message}` (unchanged shape) |

No changes to `GET /service-settings`, `PATCH /service-settings`, or the
storefront response shape.

## 6. Schema & compatibility

- **No migration required.** All columns (`service_type`, `variant_name`,
  `pet_types`, `description`, `price_inr`, `price_on_request`,
  `duration_label`, `is_active`, `updated_at`) already exist on
  `shop_service_packages` (`database/schema.sql:140-153`).
- Backward compatible: `service_type` is optional on PATCH; existing clients
  (toggle/delete callers) keep working.
- Optional follow-up (separate decision): change
  `service_bookings.package_id` FK from `ON DELETE CASCADE` to `RESTRICT`,
  enforcing at the DB level what §4.1 enforces in code — bookings snapshot
  everything they display, so `SET NULL` is also viable if a `package_id`
  NULL is acceptable.

## 7. Authorization / data handling

- Auth surface unchanged: `shop_owner` (own shop) and `admin`; ownership
  enforced by `_get_owner_shop` + `shop_id` match on every query.
- No PII or secrets involved. Variants are public storefront data.
- Edits take effect on the storefront immediately (cache invalidated);
  already-placed bookings keep their snapshotted price/name — editing a
  variant does **not** rewrite historical or pending bookings.

## 8. Acceptance criteria → verification

| AC | Check |
|---|---|
| AC-1: Shop owner can edit and save every field of a variant; storefront reflects it after cache invalidation | Backend unit test on PATCH validation + manual shop-portal pass |
| AC-2: `service_type` change moves the variant's category and validates against `SERVICE_TYPES` | Test: PATCH `service_type:"training"` → 200; `"spa"` → 400 |
| AC-3: Invalid updates return 400, not 500 (negative price, blank name, empty pets, 0-price non-request) | New `backend/test_service_packages.py` validation tests (pure handler or service-layer, mirroring `test_product_facets.py` style where DB-free; DB-gated cases behind `COD_DB_TESTS`-style flag) |
| AC-4: Deleting a variant with bookings returns 409 and preserves rows | DB-gated test with `DATABASE_URL` on disposable schema |
| AC-5: `storefront:` cache invalidated on settings/package writes | Unit test asserting `invalidate_prefix` call, or manual TTL check |
| AC-6: Packages under disabled capabilities hidden in "all" services view | DB-gated test or manual `?service_type=all` check |
| AC-7: Async controls regression-free | `node --test action-controls.test.cjs` from `frontend` |
| AC-8: Typecheck/build clean | `npx tsc --noEmit --incremental false` + `npm run build` in `shop-portal` |

## 9. Risks & open questions

- **Price edits vs in-flight bookings**: bookings snapshot
  `package_price_inr` at creation, so a price change doesn't alter pending
  bookings. Do shops expect a price edit to re-quote open "requested"
  bookings? (Recommend: no — document in UI copy if needed.)
- **Category change** (`service_type`) moves the variant on the storefront
  immediately; harmless since bookings snapshot `service_type` too, but the
  edit form should still show it as a normal editable field with no extra
  warning.
- **Delete policy**: spec chooses hard-block (409) when bookings exist. If
  admins need forced cleanup later, add `?force=true` restricted to
  `require_role("admin")` — deliberate choice, not shipped in v1.
- **Edit UX**: spec uses the dual-mode inline form (least new UI surface).
  Alternative considered: a modal like `modalTarget` for listings — rejected
  because the add form already occupies a fixed column and edit-in-place
  keeps context. Revisit if the services tab grows.
- **`refreshAll()` cost**: edit/save re-fetches core config (dashboard,
  settings, delivery) — same as existing add/delete; fine.

## 10. Recommendation

Implement in **one PR**: backend PATCH hardening + `service_type` support +
cache invalidation + 409 delete guard, shop-portal Edit affordance with the
prefilled dual-mode form, and the storefront capability-filter fix. No
migration, no breaking changes, deployable in either order (backend first is
safest — new field is optional and the portal ships second).

## 10a. As-built notes

Implemented as specified, with these details:

- Validation lives in `validate_service_package_update(body, existing)`
  (`app/routers/shop.py`) — a pure function raising `HTTPException` so it is
  unit-testable without a DB. `service_type` added to `ServicePackageUpdate`
  and the UPDATE statement.
- `cache.invalidate_prefix("storefront:")` added to all four mutating
  endpoints (`update_service_settings`, `create_service_package`,
  `update_service_package`, `delete_service_package`).
- `DELETE` returns 409 `"This variant has N booking(s). Pause it instead to
  preserve booking history."` — verified before the DELETE runs; ownership
  404 check preserved.
- Storefront `list_services` filters packages through
  `packages_for_enabled_types` (module-level helper backed by
  `SERVICE_TYPE_FLAG_COL`) so packages under disabled `offers_*` flags are
  hidden in the "all" view.
- Shop portal: `editingPkg` state drives the dual-mode form (heading shows
  `Edit Service Variant — {name}`, submit PATCHes all fields, "Cancel"
  resets). Each row gained a `Pencil` Edit button; Delete now asks
  `window.confirm` first and surfaces the backend 409 via the toast path.
- Tests: `backend/test_service_packages.py` — 11 pure validation cases +
  9 mocked-DB handler cases (status codes, cache invalidation, 409 guard) +
  2 flag-filter cases, all runnable without a DB; 5 PostgreSQL integration
  tests behind `SVC_DB_TESTS=1` + `DATABASE_URL` (isolated schema, matching
  the `ADMIN_DB_TESTS` pattern) covering real 409 row-preservation, full
  update persistence, and storefront flag filtering end-to-end.
- Verified: 28 tests pass (5 DB-gated skip without `SVC_DB_TESTS`),
  `tsc --noEmit` clean, `npm run build` clean (shop-portal), 18/18
  `action-controls.test.cjs`.
