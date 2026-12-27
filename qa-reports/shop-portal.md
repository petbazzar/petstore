# QA Report — Shop-Owner Flows (Uyimo / Doggy)

- **Date:** 2026-12-26 (local run)
- **Backend:** http://127.0.0.1:8000 (FastAPI) · **Shop portal:** http://127.0.0.1:3001 (Next.js, SPA)
- **QA identities created:** shop `qa-pet-store-1798316756` (shop_id=12, owner user_id=37, `qa-shop-1798316756@uyimo.test`), customer via test account `test2@uyimo.test` (user_id=40). All QA rows prefixed `qa-`.
- **Evidence files:** `qa-reports/qa_shop_results*.json`, runner scripts `qa-reports/qa_shop_run*.py`.

## ⚠️ Environment issue affecting results

**The running backend is an older build than repo HEAD (f350a72).** Two symptoms:

1. `POST /api/auth/otp/request` for `role=customer` with a non-test email → `503 "Email login is not configured"`, while `role=shop_owner` → 200. Repo HEAD (`77f072a`) extends the universal-OTP delivery skip to all roles; the running build still gates it to `shop_owner` (`universal = bool(OTP_TEST_UNIVERSAL_CODE) and role == "shop_owner"`). SMTP is not configured locally, so real email delivery cannot work anyway. **Workaround used:** test destination `test2@uyimo.test` + fixed OTP `482619`.
2. `GET /api/shop/dashboard` `metrics` does **not** include `new_pet_enquiries`, `breed_request_updates`, `pet_review_updates` — added in `f350a72` (code present at `backend/app/routers/shop.py:93-95`).

**Action required: restart/redeploy the backend at HEAD and re-run checks 8.**

## Results by flow

### 1. Auth → onboard → dashboard — PASS
| Step | Result |
|---|---|
| `GET /api/auth/otp/config` | 200 `{"channel":"email"}` |
| `POST /api/auth/otp/request` (shop_owner) | 200, challenge issued (universal code 091295, delivery skipped) |
| `POST /api/auth/otp/verify` | 200, Bearer token (len 275), user role `shop_owner` |
| `POST /api/shop/onboard` | 200, shop_id=12, status `approved` |
| `GET /api/shop/dashboard` | 200, metrics `{active_listings, low_stock_count, total_orders, total_revenue_inr, pending_orders, pending_custom_requests}` — sane; shop object incl. geo, slabs seeded |

### 2. Listings / inventory — PASS
| Step | Result |
|---|---|
| `GET /api/shop/master-catalog` | 200, `variants[]` w/ sku, mrp, product/brand/pet_type, `existing_listing_id` |
| `GET /api/shop/catalog-filters` | 200, pet_types + categories + brands |
| `POST /api/shop/listings` ×2 | 200, listing ids 1550 (variant 798), 1551 |
| `PATCH /api/shop/listings/1550` `{price_inr:149.5, stock_qty:15}` | 200; recorded as stock movement `manual_edit` (20→15) |
| `POST .../1550/adjust-stock` `{change_qty:-2}` | 200; movement `manual_adjustment` 15→13, note persisted |
| `GET /api/shop/stock-movements` | 200, movements incl. previous/new qty, reason, note, created_by |
| `GET /api/shop/listings` | 200, enriched rows (product_name, sku, image_url) |

### 3. Orders — PASS
| Step | Result |
|---|---|
| `GET /api/shop/orders` | 200 `{orders, total, counts, page}` |
| `POST /api/orders` (customer, COD, 2 items) | 200 → `PB-2026-8606` id=10 ₹1897; stock decremented (1556 → 0) |
| Status machine `placed→confirmed→packed→out_for_delivery→delivered` | all 200 |
| `PATCH status="accepted"` | 400 `Invalid order status` (not a valid state) |
| `PATCH status="placed"` after delivered | 409 `Order cannot move to that status` ✓ |
| `POST .../items/{id}/cancel-unavailable` `{quantity:1, expected_item_cancellation_version:0}` on order 11 (`PB-2026-6043`) | 200 — subtotal 747.5→598, cancellation `{reason:"unavailable_stock", quantity:1}` recorded, `item_cancellation_version` 0→1 |
| Retry cancel with stale version | 409 `This order has changed. Review the latest quantities and COD amount.` ✓ optimistic concurrency |
| Missing required fields → 422 listing `quantity`, `expected_item_cancellation_version` (documented in OpenAPI) | ✓ |
| Checkout with insufficient stock | 400 `The requested quantity ... is unavailable` ✓ |

### 4. Services — PASS
| Step | Result |
|---|---|
| `POST /api/shop/service-packages` | 200, pkg id=53 (`qa-full-groom-*`) |
| `PATCH /api/shop/service-packages/53` | 200 (price 499→599, description updated) |
| `DELETE /api/shop/service-packages/53` | 200 (no bookings → deleted; the 409-with-bookings path not exercised — no bookings existed) |
| `GET /api/shop/service-settings` | 200 |
| `PATCH /api/shop/service-settings` `offers_grooming+grooming_pickup_drop+pickup_drop_per_km_inr` | 200, persisted (verified in later dashboard: pickup_drop_per_km_inr=25) |

### 5. Delivery config — PASS
| Step | Result |
|---|---|
| `GET /api/shop/delivery-config` | 200 (initially `configured:false` defaults) |
| `PUT` with `delivery_mode:"own"` | 400 `delivery_mode must be one of ('radius','pincode','both')` ✓ validation |
| `PUT` with `delivery_mode:"radius"` + pincodes | 200 |
| `PUT /api/shop/delivery-slabs` (2 slabs) | 200 — replaced seeded 3 slabs (GET config shows only the 2 new ones) |
| `GET` after | 200 — merged config: `configured:true, radius_km:10, free_delivery_above_inr:499, slabs[2]` |

### 6. Breed requests & custom requests — PASS
| Step | Result |
|---|---|
| `POST /api/shop/breed-requests` (pet_type_id=1) | 200, id=1, status `pending` |
| `GET /api/shop/custom-requests` | 200 `{requests[], pet_types[], categories[]}` |
| `POST /api/shop/custom-requests` | 200 — `qa-product-1798316756`; later visible as shop listing id 1555 and on storefront |

### 7. Pet listings — PASS
| Step | Result |
|---|---|
| `POST /api/shop/pets` (pet_type_id=1, breed_id=1) | 200, listing id=11, `approval_status:"approved"` (intentional — `pet_discovery.py:670` "Listings go live immediately") |
| `PATCH /api/shop/pets/11` | 200 (price 12000→11500, description) |
| `POST /api/shop/pets/11/media` (jpeg) | 200 — uploaded to Supabase (`pet-discovery-media/shop-12/listing-11/...`) |
| `GET /api/shop/pets` | 200 — listing + stats + breed_requests; pet visible publicly in `GET /api/pets` |

### 8. Dashboard badge metrics — BLOCKED (environment)
`new_pet_enquiries`, `breed_request_updates`, `pet_review_updates` absent from `metrics`. Code exists at HEAD (`shop.py:93-95`); running build predates it. Re-test after backend restart.

### 9. Negative checks — PASS
| Check | Result |
|---|---|
| customer token → `GET /api/shop/dashboard` | 403 `Requires role: shop_owner, admin` |
| customer token → `GET /api/shop/orders` | 403 |
| customer token → `GET /api/shop/listings` | 403 |
| no token → `GET /api/shop/dashboard`, `/api/shop/orders` | 401 `Authentication required` |

### Shop-portal HTTP smoke — PASS
`GET /` → 200 (valid HTML/Next.js bundle). `/orders`, `/listings`, `/pets` → 404 — **expected**: the portal is a single-page app; all navigation is client-side tab state (`ShopTab` in `src/app/page.tsx:42`), no server routes exist.

## Defects / observations

| # | Severity | Item |
|---|---|---|
| D1 | **High (environment)** | Backend running stale build (pre-`77f072a`/`f350a72`): customer universal-OTP 503s; dashboard badge metrics absent. Restart backend at HEAD. |
| D2 | Low / UX-contract | `POST /api/shop/pets`: `submit_for_approval:false` is ignored — listing created `approved` immediately (intentional per code comment, but the flag is misleading on create; PATCH still honors it for draft/pending states). |
| D3 | Info | OTP rate limits confirmed working: 60s resend per destination and 20 req/hr per IP → 429. QA runs must budget requests. |
| D4 | Info | Order status vocabulary: `placed, confirmed, packed, out_for_delivery, delivered, cancelled` — `accepted` is rejected (400). Portal/API consumers should use `confirmed`. |
| D5 | Info | Storefront `?shop_id=12` shows 2 product cards from 4 listings — correct: out-of-stock listing (1556) excluded; variants grouped under their product card. |
| D6 | Info | Shared-dev-DB noise: other QA rows exist on shop 12 (e.g. custom-request id 7 `qa-customreq-link-test`, listing 1556 `qa-test-product-e2e`, reviewed_by user 35) — created by a parallel QA/admin session, not this run. |

## QA data left behind (all `qa-` prefixed / identifiable)
- Shop 12 `qa-pet-store-1798316756`; listings 1550/1551/1555; orders `PB-2026-8606` (delivered), `PB-2026-6043` (placed, 1 item partially cancelled); breed-request id 1; pet listing 11 `qa-pup-1798316756` (+1 media file in Supabase); custom product `qa-product-1798316756`; service package deleted; delivery config set (radius mode, 2 slabs).
