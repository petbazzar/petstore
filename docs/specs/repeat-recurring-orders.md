# Spec: Repeat Order & Recurring Orders (Customer Portal)

## 1. Overview

Two related features in the customer portal (`frontend/`):

1. **Repeat order** — a "Reorder" action on a past order that rebuilds the cart
   from that order's items at today's prices/stock.
2. **Recurring order** — a saved schedule ("every 2 weeks", "monthly") that
   auto-generates a COD order from a chosen past order, with pause/cancel.

Both reuse the existing COD checkout pipeline (`POST /api/orders` in
`backend/app/routers/storefront.py`) and must never bypass the existing
stock check (`FOR UPDATE` on `shop_listings`) or the server-side
serviceability re-validation (`serviceability_by_id`).

## 2. Goals / Non-goals

**Goals**

- One-click "Order Again" from `/orders` page and from the order-confirmation
  screen.
- Handle partial availability gracefully (some items OOS or delisted).
- Create/edit/pause/resume/cancel recurring order plans.
- Notify the customer in-app when a recurring order is generated or skipped.

**Non-goals (v1)**

- No online payment / auto-charge — COD only, matching current platform.
- No subscription discounts or coupons.
- No recurring *service* bookings (grooming/vet) — products only.
- No SMS/push reminders (existing `health_records` reminder machinery is for
  pets, not orders; out of scope).

## 3. Repeat Order

### 3.1 Backend

`order_items.shop_listing_id` is already stored (nullable FK), so a past order
can be mapped back to current listings.

New endpoint:

```
POST /api/orders/{order_id}/reorder
```

Auth: `get_current_user`; the order must belong to `user["id"]`, else 404.

Behavior:

1. Load order + items.
2. For each `order_item`, resolve the listing via `shop_listing_id`:
   - listing missing / `is_active = false` → report `unavailable`, `reason: "delisted"`.
   - shop not `approved` → `unavailable`, `reason: "shop_unavailable"`.
   - `stock_qty <= 0` → `unavailable`, `reason: "out_of_stock"`.
   - `0 < stock_qty < ordered qty` → include with `available_qty`, flag `quantity_reduced`.
3. Run `serviceability_by_id(cur, shop_id, lat, lng, pincode)` using the
   delivery address passed in the request body (fall back to the order's
   stored locality/pincode, not its lat/lng — orders don't store lat/lng
   today; see §6.1).
4. Return a preview, **do not** create an order:

```json
{
  "order_id": 12,
  "items": [
    {"listing_id": 41, "variant_id": 9, "product_name": "...", "product_slug": "...",
     "variant_label": "3 kg", "image_url": "...",
     "shop_id": 3, "shop_name": "...", "shop_locality": "...",
     "price_inr": 1450.0, "requested_qty": 2, "available_qty": 2,
     "max_stock": 15, "status": "ok"},
    {"listing_id": 55, "status": "unavailable", "reason": "out_of_stock",
     "product_name": "...", "variant_label": "..."}
  ],
  "delivery": {"deliverable": true, "delivery_charge_inr": 40, "reason": null},
  "warnings": ["1 item is out of stock and was skipped"]
}
```

Prices/stock in the response are **current** values, not the order's
historical `unit_price_inr`. The frontend then feeds `ok` items into
`addToCart` and routes the user to `/cart` for normal checkout — this keeps a
single order-creation path and lets the customer review the updated total
before paying COD.

Alternative (rejected): a direct `reorder_and_place` endpoint that creates
the order server-side. Rejected because it hides price changes from the
customer and duplicates checkout logic.

### 3.2 Frontend

- **`/orders` page** (`frontend/src/app/orders/page.tsx`): add an
  "Order Again" button on each order card (enabled for `delivered` and
  `cancelled`; also fine on active orders). On click:
  1. `POST /api/orders/{id}/reorder` with the current `locality`.
  2. `addToCart(...)` for each `ok` item (clamped to `available_qty`).
  3. `showToast` summarizing skipped/reduced items.
  4. `router.push("/cart")`.
- **Cart merge rule**: reorder adds to the existing cart; `addToCart` already
  merges by `listing_id`. If the cart contains items from a *different* shop
  than expected, that's fine — checkout already groups by shop.
- Confirmation screen in `/cart` also gets an "Order these again" affordance
  later; not required for v1.

## 4. Recurring Orders

### 4.1 Data model

New table `recurring_orders`, provisioned idempotently via the existing
lazy-DDL convention (`app/services/tables.py` `ensure_*` pattern, plus a
`database/migrations/002_recurring_orders.sql` mirror for restricted
deployments):

```sql
CREATE TABLE IF NOT EXISTS recurring_orders (
    id SERIAL PRIMARY KEY,
    customer_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    source_order_id INT NOT NULL REFERENCES orders(id),
    shop_id INT NOT NULL REFERENCES shops(id),          -- denormalized from source order
    interval_days INT NOT NULL CHECK (interval_days IN (7, 14, 30)),
    next_run_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'paused', 'cancelled')),
    delivery_address TEXT NOT NULL,
    delivery_locality VARCHAR(120) NOT NULL,
    delivery_pincode VARCHAR(10) NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    customer_phone VARCHAR(30) NOT NULL,
    notes TEXT,
    last_run_at TIMESTAMPTZ,
    last_generated_order_id INT REFERENCES orders(id),
    last_skip_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_recurring_orders_due
    ON recurring_orders(next_run_date) WHERE status = 'active';
```

Rationale for columns: the delivery snapshot (address + lat/lng + phone) is
copied at plan creation because `orders` doesn't persist lat/lng and the plan
must remain valid even if the customer's selected locality changes later.

### 4.2 Backend endpoints

```
POST   /api/recurring-orders            {source_order_id, interval_days,
                                         delivery_*, lat, lng, customer_phone, notes}
GET    /api/recurring-orders/my         → list with computed next_run_in_days
PATCH  /api/recurring-orders/{id}       {interval_days?, status?}  (pause/resume/cancel/edit address)
```

- `POST` validates: source order belongs to user, order has ≥1 item whose
  listing is still active, interval ∈ {7,14,30}, `next_run_date = today + interval`.
- One active plan per `source_order_id` (409 if a duplicate active/paused plan
  exists — prevents accidental double-subscribing).
- `PATCH` with `status: "cancelled"` is terminal; paused→active recomputes
  `next_run_date` from today (never schedules in the past).

### 4.3 Scheduler (order generation)

A runner invoked on a schedule (see §6.3 deployment options). For each
`recurring_orders` row where `status='active' AND next_run_date <= today`
(`FOR UPDATE SKIP LOCKED`):

1. Load source order items → resolve live listings (same resolution as §3.1).
2. Drop unavailable items; clamp quantities to stock.
3. If **zero** items remain → `last_skip_reason = "all_items_unavailable"`,
   `next_run_date += interval` (don't hammer daily), continue.
4. Re-validate `serviceability_by_id` against stored lat/lng/pincode and the
   computed subtotal. If undeliverable/below-min → skip same as above.
5. Create `orders` + `order_items` + decrement stock + `stock_movements`
   rows — extract the shared body of `create_cod_order` into a helper
   (`_place_shop_order(cur, user_id, shop_id, items, delivery, …)`) so the
   scheduler and the HTTP endpoint use identical logic. Generated orders get
   `notes` prefixed with `"Recurring order #<plan_id> — "` and
   `payment_method='COD'`, `status='placed'` (shop still confirms manually).
6. Update plan: `last_run_at`, `last_generated_order_id`, `next_run_date += interval`.

Race safety: multi-instance deployments must rely on `SKIP LOCKED`; order
number generation should move from `random.randint` to a sequence or
`ON CONFLICT` retry — out of scope to fully fix here, but the scheduler must
retry once on unique-violation.

### 4.4 Frontend

- **`/orders` card**: secondary button "Repeat every…" opens a small modal:
  choose interval (Weekly / Every 2 weeks / Monthly), confirm address +
  phone (prefill from current `locality` + order), submit → toast.
- **New section** on `/orders` (top) or a `/orders/recurring` tab: list plans
  with next run date, items summary, and Pause / Resume / Cancel controls.
- Optional v1.1: banner on the cart page when a plan generated an order in
  the last 48h ("Your recurring order PB-2026-XXXX was placed").

## 5. Edge cases

| Case | Repeat | Recurring |
|---|---|---|
| Item delisted/OOS | skip + warn | skip; skip whole run if all gone |
| Stock < ordered qty | add `available_qty` | clamp |
| Price changed | show current price in cart | order created at current price |
| Shop not delivering to address | error on reorder | run skipped with reason |
| Below min-order after skips | checkout blocks (existing) | run skipped |
| Order number collision | n/a | retry once |
| Plan created, user deletes address | n/a | plan keeps its own address snapshot |

## 6. Implementation notes

### 6.1 Schema gap

`orders` does not store `lat`/`lng` — serviceability on repeat uses the
customer's *current* selected locality. Recurring plans store their own
coordinates (§4.1). Consider adding `lat`/`lng` columns to `orders` in the
same migration for consistency.

### 6.2 Code reuse

Extract from `create_cod_order` (storefront.py ~line 663):
- `resolve_listing(cur, listing_id)` → listing row with `FOR UPDATE`.
- `_place_shop_order(...)` → insert order + items + stock movements.

Used by: HTTP checkout, reorder preview (resolution only), and the scheduler.

### 6.3 Running the scheduler

Options, in order of preference:
1. **Cron / Render scheduled job** calling `python -m app.jobs.run_recurring`
   (new module) — simplest, matches `render.yaml` deployments.
2. A `POST /api/admin/jobs/run-recurring` endpoint protected by the platform
   admin role, triggered by an external cron — piggybacks on existing auth.
3. In-process `asyncio` loop in FastAPI — avoid; breaks with multiple workers.

### 6.4 Tests

- Extend `backend/test_otp.py` conventions: unit tests for listing-resolution
  mapping (mocked cursor), and a `OTP_DB_TESTS=1`-style integration test for
  the scheduler's skip/clamp paths (rollback per AGENTS.md).
- Frontend: `npx tsc --noEmit --incremental false` in `frontend`.

## 7. UX copy (draft)

- Button: **Order Again**
- Modal title: **Repeat this order automatically**
- Intervals: Weekly / Every 2 weeks / Monthly
- Plan card: "Every 2 weeks · Next order Mar 3 · 4 items from <shop>"
- Toast on partial reorder: "2 items added — 1 item is currently out of stock"
