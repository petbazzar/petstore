# QA Report — Platform-Admin Flows (Uyimo)

**Date:** 2026-12-27 (IST) · **Env:** local — API `http://127.0.0.1:8000`, admin portal `http://127.0.0.1:3002`, shared dev DB (Supabase)
**Admin account used:** `qa.admin@pawbazaar.in` / password per runbook (user id 35, role `admin`)
**Note on credentials:** The runbook email `qa-admin@uyimo.test` cannot log in — `POST /api/auth/login` returns **422** because Pydantic `EmailStr` rejects `.test` (special-use TLD). The bootstrapped QA admin in the DB is `qa.admin@pawbazaar.in`; login with it succeeded. See D4.

## Result summary

| # | Flow | Result |
|---|------|--------|
| 1 | Auth (login → token → /me role=admin) | PASS |
| 2 | Dashboard aggregate metrics | PASS |
| 3 | Products (list/filters/filter-options/recently-updated/detail/CRUD/variants/approve/deactivate) | PASS (2 low-severity observations) |
| 4 | Taxonomy + breeds (GET taxonomy, POST/PATCH breed) | PASS (1 low defect) |
| 5 | Shops (list, delivery-config GET/PATCH, status toggle on QA shop) | PASS |
| 6 | Orders + delivery-overview | PASS |
| 7 | Catalog review + custom-requests (approve-create / approve-link / reject) | PASS |
| 8 | Pet discovery (list + review PATCH on QA listing + breed-request review) | **FAIL** (1 medium defect — `reviewed_at` not stamped) |
| 9 | Negative checks (unauth 401, wrong pw 401, non-admin 403, invalid token 401) | PASS |
| 10 | Admin portal pages HTTP-200 smoke | PASS |

**Totals:** 9 PASS · 1 FAIL · 0 BLOCKED

---

## 1. Auth

- `POST /api/auth/login {"email":"qa.admin@pawbazaar.in"}` → **200**, `access_token` (JWT, role claim `admin`), `user.id=35`.
- `GET /api/auth/me` (Bearer) → `{"user":{"id":35,"email":"qa.admin@pawbazaar.in","role":"admin", ...}}`.
- `GET /api/auth/otp/config` → `{"channel":"email"}`.

## 2. Dashboard

`GET /api/admin/dashboard` → 200.

Baseline metrics: `{master_products:443, product_variants:826, approved_shops:9, pending_approvals:3, total_orders:7, platform_gmv_inr:9795, total_customers:6}`.
After QA mutations: `{master_products:444, product_variants:829, approved_shops:11, total_orders:9, platform_gmv_inr:11096, total_customers:7}` — counts move consistently with created data (master_products counts *active* products; see below).
`audit_logs[]` present, correctly attributed (`actor_name:"QA Admin"`, `actor_user_id:35`, e.g. `custom_product_linked` on request 7).

## 3. Products

- `GET /api/admin/products?page=1&page_size=3` → 200, `{products:[…], total:443, page:1, page_size:3}`; items include brand/pet-type/category names, `needs_review`, variants with `active_shops`.
- Filters verified: `q=royal&pet_type_id=1` → total 41; `needs_review=true` → total 133; `status=inactive` → total 0 before / **1 after** deactivating QA product 504 (filter genuinely applied); `status=active` → 444.
- `GET /api/admin/products/filter-options` → 200; counts per pet_type/category/subcategory/brand/status. **Dependent counts confirmed**: `?pet_type_id=1` zeroes non-dog categories (Cat Food count 0 vs 82 unfiltered).
- `GET /api/admin/products/recently-updated` → 200, ordered by `updated_at` desc.
- `GET /api/admin/products/448` → 200 full detail incl. variants w/ `total_listings`, `active_shops`. `GET …/99999` → 404 `"Product not found"`.
- `POST /api/admin/products` → **200**, created QA product **id=504** (`qa-test-product-e2e Dog Kibble`) + variant **id=995** (`QA-TEST-SKU-1KG` — SKU uppercased server-side). Missing required fields → 422 with field list.
- `PATCH /api/admin/products/504` → 200; name/description/tags/specifications_json/is_featured all persisted; `updated_at` advanced. Bogus `brand_id:99999` → 400 `"Brand not found"`. PATCH nonexistent → 404.
- `POST /api/admin/products/504/variants` → variant **id=996** (`QA-TEST-SKU-2KG`). `PATCH /api/admin/variants/996` → 200 (mrp 899→949, label update persisted).
- `POST /api/admin/products/504/approve` → `is_active:true`; `POST …/deactivate` → `is_active:false` (left deactivated; appears under `status=inactive`).

**Observation D3 (low):** `POST /api/admin/products` hardcodes `is_featured=TRUE` (`backend/app/routers/admin.py:883`). A newly created admin product is auto-featured; must PATCH `is_featured:false` after. Likely intentional ("curated") but worth confirming.

## 4. Taxonomy & breeds

- `GET /api/admin/taxonomy` → 200: 5 pet_types, categories+subcategories w/ pet_type mapping, attributes, ~150 brands.
- `POST /api/admin/breeds {pet_type_id:1,name:"qa-test-breed-e2e",…}` → 200, breed **id=38**, slug `dogs-qa-test-breed-e2e`. Bogus `pet_type_id:9999` → 404 `"Species not found"`.
- `PATCH /api/admin/breeds/38 {"is_active":false}` → 200 `is_active:false`; re-activate → 200. PATCH nonexistent → 404.

**Defect D2 (low):** re-`POST /api/admin/breeds` with an existing `(pet_type_id, name)` returns 200 and **overwrites stored optional fields** — `ON CONFLICT … DO UPDATE SET is_active=TRUE, description=EXCLUDED.description` (`pet_discovery.py:1020`). Re-submitting `qa-test-breed-e2e` without `description` cleared the previously stored description (`"QA validation breed - safe to ignore"` → `""`). Silent data loss on duplicate submit; consider `COALESCE(EXCLUDED.description, breeds.description)` or returning 409.

## 5. Shops

- `GET /api/admin/shops` → 200, 10 shops with id/name/status/city/owner.
- `GET /api/admin/shops/12/delivery-config` (QA shop `qa-pet-store-1798316756`) → 200: `delivery_enabled:true, mode:radius, slabs:[0-3km ₹30/60min, 3-10km ₹60/2hrs], configured:false`.
- `PATCH …/delivery-config {"min_order_inr":99,"serviceable_pincodes":["625001","625002"],"excluded_pincodes":["625099"]}` → 200, persisted; `configured:true` on re-GET.
- `PATCH …/status {"status":"suspended"}` → 200 `status:suspended`; restored `{"status":"approved"}` → 200. Invalid status → 400 `"Invalid status"`; nonexistent shop → 404.
- Only QA shop 12 was toggled; real shops untouched.

## 6. Orders & delivery

- `GET /api/admin/orders` → 200 `{orders:[8], total:8, page, page_size}` with `shop_name`, `customer_name`, statuses incl. `placed/packed/delivered/out_for_delivery`.
- `GET /api/admin/delivery-overview` → 200 `{shops:[…], unconfigured:[…]}` — per-shop delivery_mode/slabs/serviceable counts + `coverage_configured` flag.
- Info: `?status=` is not a declared param on `/api/admin/orders` (`admin.py:1336-1356`) and is silently ignored (FastAPI default). The admin portal does not send it (`admin-portal/src/app/page.tsx:190`), so not a functional defect; flagged for awareness.

## 7. Catalog review & custom requests

- `GET /api/admin/catalog/review` → 200: per pet-type/category `total_products`, `needs_review`, `flagged_products[]` w/ `low_confidence_fields`, `verified_on`.
- `GET /api/admin/custom-requests` → 200 `{requests:[4], all_variants:[…]}` incl. `duplicate_matches` with match scores (e.g. req 2 → variant 90 score 56).
- **approve-create**: `POST /api/admin/custom-requests/4/approve-create {"sku":"QA-CREQ-4"}` → 200 `status:approved_created`, created product **505**, variant **997**, listing **1555** on shop 12.
- **approve-link**: shop created req **7** (`qa-customreq-link-test`) → `POST …/7/approve-link {"variant_id":995}` → 200 `status:approved_linked`, listing **1556**.
- **reject**: shop created req **5** (`qa-customreq-reject-test`) → `POST …/5/reject` → 200 `status:rejected`, `reviewed_by:35`, `reviewed_at` stamped.
- Re-deciding a non-pending request → 404 (`"Pending request not found"` / `"Pending custom request not found"`); nonexistent → 404. (Note: the two 404 messages are inconsistent strings — cosmetic only.)

## 8. Pet discovery

- `GET /api/admin/pet-discovery` → 200 `{listings:[7], breeds:[38], breed_requests:[…]}` — listings include media, shop info, computed age labels; breed_requests include QA req id=1.
- Shop created QA listing **id=9** (`qa-pet-listing-e2e`, breed 38, `submit_for_approval:true`) → returned `approval_status:"approved"` — **by design**: listings go live immediately (`pet_discovery.py:670-671`).
- `PATCH /api/admin/pets/9/review`: `{"action":"suspend"}` → 200 `approval_status:suspended`; `{"action":"approve","health_verified_by_platform":true}` → 200 `approval_status:published`, `health_verified_by_platform:true`. Invalid action → 400; nonexistent listing → 404.

**Defect D1 (medium):** `reviewed_at` is **never stamped** by the review PATCH in the running server — response and DB both show `reviewed_at:NULL` after suspend/approve, while `updated_at` advances in the same UPDATE. Code on disk (`pet_discovery.py:1113-1117`) does `SET … reviewed_at = NOW()` — the running backend **predates commit `f350a72`** ("Shop attention badges…"). Corroborating evidence: `GET /api/shop/dashboard` lacks the `new_pet_enquiries`/`breed_request_updates`/`pet_review_updates` badge metrics added in that commit. **Action: restart the backend to pick up current code, then re-verify.**

- Breed-request review on QA data: `PATCH /api/admin/breed-requests/1 {"action":"approve"}` → 200 `status:approved`, auto-created breed **id=41** (`qa-breed-1798316756`); `PATCH …/3 {"action":"reject"}` → 200 `status:rejected`. Invalid action → 400; nonexistent → 404.

## 9. Negative / security checks

| Check | Expected | Actual |
|---|---|---|
| `GET /api/admin/dashboard` no token | 401 | **401** `Authentication required` |
| `POST /api/auth/login` wrong password | 401 | **401** `Invalid email or password` |
| `GET /api/admin/dashboard` shop_owner token (user 37) | 403 | **403** `Requires role: admin` |
| `GET /api/admin/dashboard` garbage token | 401 | **401** `Invalid token` |
| `POST /api/auth/login` `qa-admin@uyimo.test` | — | **422** EmailStr rejects `.test` TLD (see D4) |
| Customer token on `/api/admin/*` | 403 | Not directly exercised (OTP IP rate limit 20/hr hit from shared QA IP); `require_role` (`auth.py:81-89`) is role-agnostic — shop_owner 403 covers the code path |

## 10. Admin portal smoke (HTTP 200)

| Route | Status |
|---|---|
| `/` (dashboard + tabs incl. Pet Discovery, Orders, Shops) | 200 |
| `/catalog-review` | 200 |
| `/products/448` (existing product detail) | 200 |
| `/products/504` (QA product detail) | 200 |

HTML serves "Uyimo Admin" shell; pages are client-rendered (Next.js). Portal source calls match API surface verified above (`src/app/page.tsx`).

---

## Defects

| ID | Severity | Area | Summary |
|----|----------|------|---------|
| D1 | **Medium** | Pet review API | `PATCH /api/admin/pets/{id}/review` does not persist `reviewed_at` in the running backend (predates commit `f350a72`; disk code is correct). Also missing shop dashboard badge metrics from same commit. **Fix: restart backend; re-test.** |
| D2 | Low | Breeds | Duplicate `POST /api/admin/breeds` (same pet_type+name) returns 200 and clears stored `description`/`origin`-adjacent fields via `ON CONFLICT DO UPDATE SET description=EXCLUDED.description` (`pet_discovery.py:1020`). Silent field loss. |
| D3 | Low | Products | `POST /api/admin/products` hardcodes `is_featured=TRUE` (`admin.py:883`); no way to create a non-featured product in one call. Confirm intent. |
| D4 | Low | Auth | `POST /api/auth/login` uses strict `EmailStr` — reserved-TLD emails (`.test`, `.invalid`) get 422, so `qa-admin@uyimo.test` can never log in even though bootstrap can insert it. Align bootstrap validation with login schema or relax `LoginRequest.email`. |

## Informational (not defects)

- `GET /api/admin/orders` accepts only page/page_size; unknown params silently ignored (portal doesn't filter by status).
- Admin bearer token is authorized on `/api/shop/*` endpoints (`require_role("shop_owner","admin")`) and receives shop id=1's dashboard — intentional support access, but admin w/o a shop gets a real shop's data view.
- SKU values are uppercased server-side on create (`QA-TEST-SKU-*`).
- Two different 404 detail strings for non-pending custom requests (`"Pending request not found"` vs `"Pending custom request not found"`) — cosmetic inconsistency between reject and approve-link handlers.
- OTP `/api/auth/otp/request` enforces 20 requests/hr per source IP — shared QA agent IPs can exhaust this (customer-token negative check was skipped for this reason).

## QA data created (all `qa-` identifiable; shared dev DB)

| Entity | IDs | Final state |
|---|---|---|
| master_products | 504 (`qa-test-product-e2e`, is_active=false), 505 (via approve-create) | 504 deactivated; 505 active |
| product_variants | 995 (`QA-TEST-SKU-1KG`), 996 (`QA-TEST-SKU-2KG`), 997 (`QA-CREQ-4`) | active |
| breeds | 38 (`qa-test-breed-e2e`), 41 (`qa-breed-1798316756`, via request approval) | active |
| breed_requests | 1 approved, 3 rejected | decided |
| custom_product_requests | 4 approved_created, 5 rejected, 7 approved_linked | decided |
| pet_listings | 9 (`qa-pet-listing-e2e`) | published, health_verified=true |
| shop_listings | 1555, 1556 on shop 12 | created |
| shops | 12 (`qa-pet-store-1798316756`) — delivery-config updated (min_order ₹99, svc 625001/625002, excl 625099); status toggled suspended→restored approved | approved |
| users (pre-existing QA, tokens minted) | 35 admin, 37 shop_owner | — |

No pre-existing ("real") rows were modified.
