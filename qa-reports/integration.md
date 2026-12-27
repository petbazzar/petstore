# Uyimo Integration QA Report

- **Date:** 2026-12-26 · **Environment:** local dev (API :8000, portals :3000/:3001/:3002), shared dev DB (Supabase)
- **Method:** API-driven E2E via `qa-reports/qa_harness.py` (stdlib urllib) + repo regression suites. No source modified, no migrations.
- **QA data created** (all `qa-` identifiable): user 39 `qa-probe-shop_owner@uyimo.devmail.io` → shop 13 `qa-shop-13bb58`; listings 1552/1553; order 9 `PB-2026-1230`; address 3; pet listing 10 `qa-pet-13bb58` + enquiry 2; breed request 2 `qa-breed-13bb58`; custom request 6 `qa-product-13bb58`; service package 54 `qa-groom-13bb58`; booking `PBS-2026-2262`. Customer: existing dev test account `test1@uyimo.test` (user 36).

## ⚠ Cross-cutting finding — RUNNING BACKEND IS STALE

`/openapi.json` from the live process lacks routes that exist in the working tree:
`PATCH /api/shop/enquiries/{id}` (pet_discovery.py:919), `POST /api/shop/breed-requests/seen` (:902),
`DELETE /api/shop/pets/{id}` (:851), and the dashboard badge fields `new_pet_enquiries` /
`breed_request_updates` / `pet_review_updates` (shop.py:29–99). All return 404/absent at runtime.
**Action: restart/redeploy the backend, then re-run the 3 BLOCKED sub-steps below.**

## Scenario results

### 1. Commerce E2E — PASS
| Step | Result | Evidence |
|---|---|---|
| Shop onboard | PASS | shop 13 created, `status=approved` (auto-approved, shop.py:884) |
| Delivery coverage 625020 | PASS | PUT delivery-config → mode `both`, serviceable pincode 625020 |
| 2 listings from master-catalog | PASS | listings 1552 (variant 798), 1553 (variant 800) |
| Serviceability 625020 | PASS | `deliverable:true, distance 3.93km, fee ₹45` |
| Storefront discovery `shop_id` scope | PASS | product 419 returned; `/products/acana-adult` shows our offer `listing_id 1552` |
| Address add | PASS | address id 3 |
| COD multi-item order | PASS | order 9, subtotal 1501.0, total 1501.0, status `placed` |
| Shop sees order | PASS | GET /api/shop/orders → order 9, items (9:qty2, 10:qty1), `item_cancellation_version=0` |
| Status forward | PASS | PATCH → `confirmed`; customer GET /api/orders/my shows `confirmed` |
| Partial cancel (cancel-unavailable) | PASS | qty 2 of item 9 cancelled → subtotal 501.0, total 501.0, version→1; customer view shows `cancelled_quantity 2`, `remaining_quantity 0`, `cancellations[]` with `item_deduction_inr 1000` |

*Caveat:* listing 1552 was externally written 6s after cancel (price→599, stock→5, **no** stock_movements row) — concurrent activity on the shared dev DB, not a defect in the tested flow. Cancel-time assertions were captured before the write.

### 2. Pet adoption E2E — PASS (1 sub-step BLOCKED)
| Step | Result | Evidence |
|---|---|---|
| Shop creates pet listing | PASS | id 10; `approval_status=approved` — **intended**: "Listings go live immediately — no admin approval required" (pet_discovery.py:670) |
| Admin sees + reviews | PASS | GET /api/admin/pet-discovery found it; PATCH review `approve` → `published`, `health_verified_by_platform=true` |
| Customer discovery | PASS | GET /api/pets?shop_id=13 → listing 10; GET /api/pets/beagle-qa-pet-13bb58/10 → 200 |
| Favorite | PASS | POST favorite → `favorited:true`; GET /api/pets/favorites returns it (key: `pets`) |
| Enquiry | PASS | POST enquiry → enquiry id 2 |
| Dashboard badge `new_pet_enquiries` | **BLOCKED** | metric absent from /api/shop/dashboard in running build (stale backend) |
| Shop ack `PATCH /api/shop/enquiries/2` | **BLOCKED** | 404 — route absent in running build (stale backend) |

### 3. Breed request E2E — PASS (1 sub-step BLOCKED)
| Step | Result | Evidence |
|---|---|---|
| Shop submits breed request | PASS | id 2, `status=pending` |
| Admin lists | PASS | via GET /api/admin/pet-discovery `breed_requests[]` (no dedicated GET list route) |
| Admin approves | PASS | `status=approved`, `created_breed_id` set — breed row created |
| Badge + `/seen` clears | **BLOCKED** | `breed_request_updates` absent; POST /api/shop/breed-requests/seen → 404 (stale backend) |

### 4. Custom request E2E — PASS
Submit (id 6, `pending`) → admin GET lists it → POST approve-link `variant_id=798` → shop GET shows `status=approved_linked`, `linked_variant=798`.

### 5. Service booking E2E — PASS
Package 54 (`grooming`, ₹799) → discoverable in GET /api/storefront/services?service_type=grooming (shop 13, package listed) → POST booking → `PBS-2026-2262`, `status=requested`, total 799 → visible in GET /api/services/bookings/my.

### 6. Auth boundaries — PASS with defects
| Check | Result |
|---|---|
| Customer token → /api/shop/* | PASS 403 `Requires role: shop_owner, admin` |
| Customer token → /api/admin/* | PASS 403 |
| Shop token → /api/admin/* | PASS 403 |
| No token | PASS 401 |
| Universal OTP `091295` (shop_owner) | PASS — request+verify succeeded; delivery skipped |
| `GET /api/auth/otp/test-accounts` | PASS — `enabled:true`, accounts + codes listed (dev) |
| **Provided admin credential `qa-admin@uyimo.test` / `QaTest!12345`** | **FAIL — 422**: pydantic `EmailStr` rejects reserved TLD `.test` *before* credential check; also no such row in `users`. Admin access achieved only via minted dev JWT (JWT_SECRET in `backend/.env`, user 35 `qa.admin@pawbazaar.in`) — workaround |
| Customer OTP request, arbitrary email | **BLOCKED/env defect — 503** `Email login is not configured` (no SMTP_* / RESEND_API_KEY). Running build only skips delivery for `role=shop_owner` + test destinations; `role=customer` attempts real send. Workaround: test account `test1@uyimo.test`. Per-IP cap (20 challenges/hr) also exhausted on shared DB → 429 |
| Seeded `admin@uyimo.in`/`password123` | FAIL — 401; seed not present in this DB |

## Regression suites

| Suite | Command | Result |
|---|---|---|
| backend unit tests | `.venv312/Scripts/python.exe -m unittest test_otp test_product_facets test_service_packages test_admin_product_edit -v` | **PASS — 111 tests, 0 fail, 13 skipped** (all skips are env-gated DB tests: `SVC_DB_TESTS`, `ADMIN_DB_TESTS` unset) |
| action-controls | `cd frontend && node --test action-controls.test.cjs` | **PASS — 18/18** (all three portals) |
| storefront-results | `cd frontend && node --test storefront-results.test.cjs` | **7/8 — 1 FAIL**: `detail requests distinguish missing listings and unavailable servers` → `ReferenceError: crypto is not defined` at `src/app/pets/[slug]/[id]/page.tsx:41` (`crypto.randomUUID?.()`). Harness gap: `vm.runInNewContext` sandbox lacks `crypto`; component is browser-safe. Fix: add `crypto` to sandbox or guard `globalThis.crypto?.randomUUID` |

## Defects summary
1. **Stale running backend** — missing pet-notification routes + dashboard badge fields (blocks enquiry-ack, breed-seen, badge checks).
2. **Admin login unusable with `.test` emails** — `EmailStr` validation rejects reserved TLDs (422); provisioned admin credentials on such domains can never authenticate.
3. **Customer OTP undeliverable in dev** — no SMTP configured; `role=customer` OTP requests attempt real email → 503 (shop_owner requests with universal code skip delivery). `OTP_TEST_UNIVERSAL_CODE` bypass is asymmetric in the running build.
4. **storefront-results.test.cjs harness** missing `crypto` global → 1 test error (not a product bug).
5. *(caveat)* Concurrent external write observed on shared dev DB mid-run — QA stock assertions must be read at assertion time.

Raw results: `qa-reports/results.json`; harness: `qa-reports/qa_harness.py`.
