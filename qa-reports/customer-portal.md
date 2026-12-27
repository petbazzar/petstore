# Customer Portal — End-to-End QA Report

- **Date:** 2026-12-26
- **Environment:** Backend `http://127.0.0.1:8000` (FastAPI), Customer portal `http://127.0.0.1:3000` (Next.js), shared dev DB
- **QA identity:** All created data uses `qa-` prefix. Login performed via test account `test1@uyimo.test` (user id 36) because email OTP delivery is not configured for arbitrary addresses (see OBS-1).
- **Scope:** Customer-facing flows only. No source modified; no migrations run; no pre-existing data touched.

## Result summary

| # | Flow | Result |
|---|------|--------|
| 1 | OTP request → verify → `/api/auth/me` | **PASS*** |
| 2 | Storefront (home, localities, products+filters, detail, services, serviceability) | **PASS** |
| 3 | Addresses CRUD lifecycle | **PASS** |
| 4 | COD order → `/api/orders/my` | **PASS** |
| 5 | My pets lifecycle (CRUD, records, toggle, schedule) | **PASS** |
| 6 | Pet discovery (list, filters, detail/views, favorites, enquiry) | **PASS** |
| 7 | Service bookings create + my list | **PASS** |
| 8 | Locations recent GET/POST | **PASS** |
| 9 | Negative checks (401s, bad OTP, 404s) | **PASS** |
| 10 | Portal page smoke (HTTP 200) | **PASS** |

\* OTP verify with the documented universal code `091295` was **rejected**; the fixed test-account code `482619` worked (see OBS-2). Non-test emails are **BLOCKED** (503 — no SMTP configured).

---

## Flow 1 — OTP auth — PASS (with notes)

```
GET /api/auth/otp/config            → {"channel":"email"}
GET /api/auth/otp/test-accounts     → {"enabled":true,"otp":"482619","universal_otp":"091295",
                                      "accounts":[test1..3@uyimo.test]}
POST /api/auth/otp/request {email:"qa-customer1@uyimo.test", phone:"+919876543210"}
                                    → 503 {"detail":"Email login is not configured"}   (env limitation)
POST /api/auth/otp/request {email:"test1@uyimo.test", phone:"+910000000001"}
                                    → 200 {"challenge_id":"VuRzB-…","expires_in":300,"resend_after":60,
                                           "channel":"email","destination":"test1@uyimo.test"}
POST /api/auth/otp/verify {challenge_id, otp:"091295"}  → {"detail":"Invalid OTP"}   ← universal code rejected
POST /api/auth/otp/verify {challenge_id, otp:"482619"}  → 200 {"access_token":"eyJ…", "user":{"id":36,…}}
GET  /api/auth/me (Bearer)          → {"user":{"id":36,"full_name":"Customer","phone":"+910000000001",
                                      "role":"customer","default_locality":"Anna Nagar, Madurai",
                                      "default_pincode":"625020","default_lat":9.9252,"default_lng":78.149}}
```

Notes: verify response `user.email` is a hashed pseudo-address (`<hash>.customer@email.invalid`); real address is in `verified_email`. Resend cooldown (60 s) is enforced: immediate re-request returned `{"detail":"Please wait 60 seconds before requesting another OTP"}`.

## Flow 2 — Storefront — PASS

```
GET /api/storefront/home        → 200; 5 pet_types, categories array populated
GET /api/storefront/localities  → 200; 8 Madurai localities with pincode/lat/lng
GET /api/storefront/serviceability?shop_id=5&lat=9.9252&lng=78.149&pincode=625020
   → {"deliverable":true,"distance_km":0.0,"delivery_fee_inr":25.0,"estimated_time":"1–2 hrs",…}
GET /api/storefront/serviceability?shop_id=5&lat=10.5&lng=78.5   (far location)
   → {"deliverable":false,"distance_km":90.97,"reason":"90.97 km away — delivers within 10.0 km only"}
GET /api/storefront/shops/discover?lat=9.9252&lng=78.149&pincode=625020
   → shops with embedded serviceability + delivery blocks, sorted by distance
```

`GET /api/storefront/products` filter matrix (each verified for sane totals/results):

| Query | total | Top result |
|---|---|---|
| `subcategory=dry-dog-food` | 28 | Royal Canin Maxi Adult Dry Dog Food ₹785 |
| `tags=Best Seller` | 1 | Royal Canin Maxi Adult |
| `life_stage=puppy` | 63 | Royal Canin Mini Puppy ₹765 |
| `sort=price_asc` | 434 | Ninja Gravy Kitten ₹45 |
| `sort=discount` | 434 | highest-discount items first |
| `sort=popular` / `newest` / `featured` | 434 | distinct orderings |
| `deliverable_only=true&lat/lng/pincode` | 329 | only in-range listings |
| `min_discount=20` | 5 | all ≥20% off |

`GET /api/storefront/products/royal-canin-maxi-adult-dry-dog-food` → product + variants with per-shop offers incl. `delivery` object and `stock_status`. Response also carries a `filters` block with disjunctive facet counts (`pet_types`, `categories`, … with `product_count`).

`GET /api/storefront/services?lat&lng` → shops with `service_type`, packages array (variant_name, price_inr, duration_label), `distance_km`, pickup/drop pricing.

## Flow 3 — Addresses — PASS

```
POST /api/addresses {label:"qa-home",…,is_default:true}   → 201-style {"address":{"id":1,…}}
GET  /api/addresses                                       → [qa-home]
PATCH /api/addresses/1 {address_line:"qa-456 Updated Street",label:"qa-home-updated"}
                                                          → updated fields echoed
POST /api/addresses {label:"qa-work",…,is_default:false}  → {"address":{"id":2,…}}
DELETE /api/addresses/2                                   → {"deleted":true}; GET shows only qa-home-updated
```

## Flow 4 — COD order — PASS

Deliverable listing used: `listing_id=1` (Royal Canin Maxi 1 kg @ Meenakshi Pet Mart, ₹800, deliverable to 9.9252,78.149).

```
POST /api/orders {items:[{listing_id:1,quantity:1}], delivery_address:"qa-456 Updated Street",
                  delivery_locality:"Anna Nagar, Madurai", delivery_pincode:"625020",
                  customer_phone:"+910000000001", lat/lng, notes:"qa-order test"}
 → {"orders":[{"id":8,"order_number":"PB-2026-5143","status":"placed","payment_method":"COD",
               "subtotal_inr":800.0,"delivery_charge_inr":0.0,"total_inr":800.0,
               "distance_km":0.38,"shop_name":"Meenakshi Pet Mart"}],
    "message":"Cash on Delivery order placed successfully"}

GET /api/orders/my → order 8 present; items[] shows variant "1 kg Pack",
                     unit_price_inr 800, line_total 800, remaining_quantity 1 — totals consistent.
```

## Flow 5 — My pets — PASS

```
POST /api/my-pets {name:"qa-Bruno",pet_type_id:1,breed:"Labrador",date_of_birth:"2023-01-15",
                   weight_kg:28.5,auto_generate_schedule:false}
   → pet id 5; computed_age_months 47 (DOB-derived, overrides age_months input 36 — correct),
     life_stage "Adult", age_label "3 yrs 11 mos"
PATCH /api/my-pets/5 {weight_kg:30.0,notes:"qa updated"}   → applied
POST /api/my-pets/5/records {record_type:"vaccination",title:"qa-Rabies booster",
                             due_date:"2027-01-15",recurrence_days:365}
   → record id 27, reminder_status "upcoming", days_until_due 19
PATCH /api/my-pets/records/27/toggle   → completed:true, completed_at set
PATCH toggle again                     → completed:false
POST /api/my-pets/5/generate-schedule  → {"added_count":6}
DELETE /api/my-pets/records/27         → {"deleted":true}
DELETE /api/my-pets/5                  → {"deleted":true}; GET /api/my-pets → {"pets":[]}
```

## Flow 6 — Pet discovery — PASS

```
GET /api/pets            → 6 published listings (Mochi the Holland Lop, id 6, views_count 8,…)
GET /api/pets/filters    → species + breeds facets with slugs/origin/size_category
GET /api/pets/holland-lop-bunny-pair/6?viewer=qa-anon-001 (authed) → views_count 8
  same call again                                              → views_count 9
  ?viewer=qa-anon-002 (anonymous)                              → views_count 10
```

Unique-viewer dedup works (repeat by same user did not double-count). The returned count is read **before** the current view is recorded, so the number displayed lags by one — cosmetic only (OBS-3).

```
POST /api/pets/6/favorite (auth)  → {"favorited":true,"favorites_count":1}
GET  /api/pets/favorites          → listing 6 present
POST /api/pets/6/favorite         → {"favorited":false,"favorites_count":0}  (clean toggle)
POST /api/pets/6/enquiries {customer_name:"qa-customer",…,message:"qa-enquiry: …"}
   → {"enquiry":{"id":1,"status":"new",…,"customer_user_id":null}}   ← see OBS-4
```

## Flow 7 — Service bookings — PASS

```
POST /api/services/bookings {shop_id:9,package_id:40 ("Standard spa", grooming, ₹999),
     pet_name:"qa-Bruno",booking_date:"2026-12-28",time_slot:"10:00-11:00",
     customer_phone:"+910000000001",customer_address:"qa-456 Updated Street, Anna Nagar"}
 → {"booking":{"id":2,"booking_number":"PBS-2026-3919","status":"requested",
               "package_price_inr":999.0,"pickup_drop_fee_inr":0.0,"total_inr":999.0,
               "shop_name":"Test shop"}}
GET /api/services/bookings/my → [PBS-2026-3919 qa-Bruno requested ₹999]
```

## Flow 8 — Recent locations — PASS

```
POST /api/locations/recent {name:"qa-Tallakulam",pincode:"625002",lat:9.9391,lng:78.1332,
                            client_key:"qa-loc-1"} → {"ok":true}
GET  /api/locations/recent → recent[0] = qa-Tallakulam with last_used_at
```

Guest access is intentional (`get_optional_user` + `client_key` in `backend/app/routers/locations.py:151-179`), so unauthenticated 200s here are not a defect.

## Flow 9 — Negative checks — PASS

| Check | Expected | Got |
|---|---|---|
| GET /api/orders/my, /api/addresses, /api/my-pets, /api/pets/favorites, /api/services/bookings/my, /api/auth/me — no token | 401 | **401** all |
| POST /api/orders, /api/addresses, /api/services/bookings, /api/pets/6/favorite, /api/my-pets — no token | 401 | **401** all |
| GET /api/locations/recent — no token | guest mode | 200 (by design) |
| OTP verify with `otp:"000000"` | reject | `{"detail":"Invalid OTP"}` |
| OTP verify with `challenge_id:"bogus"` | reject | 422 `string_too_short` |
| Bearer `invalidtoken123` → /api/auth/me | 401 | 401 |
| GET /api/storefront/products/no-such-product-qa | 404 | 404 |
| GET /api/pets/no-such-slug/99999 | 404 | 404 |

## Flow 10 — Portal page smoke — PASS

All routes on `http://127.0.0.1:3000` returned **200** with substantive HTML (title "Uyimo — Madurai Multi-Vendor Pet Care Marketplace"):

`/` 27.5 KB · `/products` 37.4 KB · `/products/royal-canin-maxi-adult-dry-dog-food` 29.9 KB · `/services` 28.6 KB · `/pets` 34.0 KB · `/pets/holland-lop-bunny-pair/6` 29.7 KB · `/cart` 28.1 KB · `/orders` 28.2 KB · `/my-pets` 28.2 KB

---

## Defects & observations

| ID | Severity | Item |
|---|---|---|
| OBS-1 | Medium (env/config) | `POST /api/auth/otp/request` for any non-test email → **503 "Email login is not configured"**. SMTP/Resend is not configured in this environment, so real-email OTP login is untestable here. Not a code bug, but the login flow is effectively dead for non-test users in this env. |
| OBS-2 | Medium | Universal dev OTP `091295` was **rejected** for the `test1@uyimo.test` challenge even though `/api/auth/otp/test-accounts` advertises `universal_otp:"091295"`. Only the fixed per-account code `482619` worked. Either the universal code doesn't apply to test-account challenges or the env var isn't actually set — behavior contradicts the config endpoint's advertisement. |
| OBS-3 | Low (cosmetic) | Pet detail `views_count` is read before the current view is recorded, so a viewer always sees the count lagging by one. Deduplication across repeat views is correct. |
| OBS-4 | Low (by design, verify intent) | `POST /api/pets/{id}/enquiries` has **no auth dependency** (`pet_discovery.py:347-366`) and never populates `customer_user_id` — enquiries from logged-in customers are not attributable to their account, and customers have no "my enquiries" view. If account-linked enquiries are intended, this is a gap. |
| OBS-5 | Info | Data quality (pre-existing, not QA-created): catalog contains duplicate-name products (e.g. two "Royal Canin Maxi Adult Dry Dog Food" rows priced ₹785 vs ₹7,850) — likely catalog-enrichment duplicates for admin review. |
| OBS-6 | Info | JWT/`/api/auth/me` exposes `email` as a hashed pseudo-address (`<sha256>.customer@email.invalid`); the real login email only appears as `verified_email` in the verify response. Consistent with the email-channel design; frontend should not display `user.email` as the contact address. |

## QA data left behind (all `qa-` prefixed or test-account owned)

- user 36 (`test1@uyimo.test`): address "qa-home-updated" (id 1), order PB-2026-5143 (id 8, COD ₹800), service booking PBS-2026-3919 (id 2), recent location "qa-Tallakulam", pet enquiry id 1 on listing 6.
- Deleted during testing: addresses id 2, pet id 5, health record id 27, favorite on listing 6.
- Pet views recorded for listing 6 (user:36, anon:qa-anon-001, anon:qa-anon-002) — by design, cannot be removed via API.
