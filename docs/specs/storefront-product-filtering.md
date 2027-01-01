# Spec: Storefront Product Filtering & Discovery

**Status: Phases 1 + 2 implemented** (see §11 for as-built notes and deviations).

## 1. Overview

Research-driven redesign of the customer-portal product filters
(`frontend/src/app/products/page.tsx` + `GET /api/storefront/products` in
`backend/app/routers/storefront.py`), benchmarked against Supertails, Chewy,
and Heads Up For Tails (HUFT).

The goal: give a pet parent the **easiest possible path to "the product for
my pet"** — which the research shows is driven by three mental models:

1. **"Tell me about my pet"** → species, life stage, breed size (HUFT's
   *Dog Food Finder*, Chewy's lifestage/breed-size facets).
2. **"My pet has a problem"** → shop-by-concern (Supertails' signature UX:
   Tick & Flea, Dewormer, Skin & Itch, Digestion, Wound/First Aid).
3. **"I know what I want"** → brand multi-select, price, availability,
   discount, search (all three sites).

## 2. Competitor findings

| Dimension | Supertails | Chewy | HUFT | Doggy today |
|---|---|---|---|---|
| Species scoping | Dog/Cat tabs first | 11 animal "doors" | Dog/Cat | ✅ pet pills |
| Category → subcategory | Nested collections | Full taxonomy tree | Nested menus | ⚠️ `subcategories` table seeded but **not filterable** |
| Shop by concern | ✅ headline feature (8+ concerns) | "Health feature" facet | ✅ "Shop by Concern" | ❌ |
| Life stage | Via collections | Facet | Facet (4 stages) | ⚠️ buried in free-form tags |
| Breed size | Weight band (meds) | Facet | Facet (mini→giant) | ⚠️ buried in free-form tags |
| Diet / food form | Product form (tablet/spot-on) | Food form, special diet, flavor, ingredient | Food type, special needs | ⚠️ buried in free-form tags |
| Multi-select within facet | ✅ | ✅ (AND across facets) | ✅ | ⚠️ brands only; tag/category single-select |
| Facet counts | ✅ | ✅ **recomputed after every selection** | ✅ | ⚠️ scoped to pet+category only — counts ignore brand/tag/price/q → dead-end zero-result combos |
| Price | Filter + bands | Price band facet | Filter + discount sections | ✅ presets + min/max inputs |
| Discount / deals | ✅ | Autoship price | "Up to 60% off" | ❌ `min_mrp_inr` returned but no discount %, filter, or sort |
| Ratings facet | ✅ | Rating + rating-count sort | ✅ | ❌ no product review model at all |
| Availability | In stock | In stock + delivery speed | In stock | ⚠️ `in_stock` = stock at *any* shop — not deliverability-aware |
| Sort | Relevance/price/etc. | relevance, newest, popularity, price, rating | price, popularity, discount | featured, price asc/desc, newest only |
| Shareable filter URLs | ✅ | ✅ (`/f/` URLs) | ✅ | ⚠️ only `pet`/`q`/`brand`/`tag`/`shop_id` round-trip; price, in_stock, sort, page lost on reload |

## 2a. UX validation (Baymard Institute benchmark)

The plan was validated against Baymard's large-scale product-list usability
research — not just feature parity:

| Baymard finding | Plan verdict |
|---|---|
| Category-specific filters (42% of sites lack) | ✅ P1.2 subcategories + P2.1 typed facets |
| **Thematic filters** — "for an occasion/problem"; >50% utilization where offered, 20% of sites lack them | ✅ concern facet — **the single highest-impact item; pulled into Phase 1** (see P1.8) |
| Filters must exist for all info shown on list items (38% lack) | ✅ discount badge on cards ⇒ `min_discount` filter (P1.4) |
| 5 essential filter types: price, rating, color, size, brand | ✅ price/brand exist; size ⇒ pack band (P2.3); rating ⇒ P3.1 (no review model) |
| OR within a facet, AND across facets | ✅ P1.1 |
| Never offer a filter combination that yields zero results | ✅ P1.3 disjunctive counts |
| Applied filters must be visible & individually removable | ✅ chips exist; gaps (in_stock) covered by P1.7 |
| Empty-result state with recovery CTA | ✅ already implemented (`products/page.tsx` reset card) — no work |
| Mobile filter UX | ✅ drawer + "Show N results" already implemented; new sections inherit it |

Mobile-first note: most Indian e-commerce traffic is mobile, where the
sidebar collapses into a hidden drawer — so the top of the page (pet pills,
concern chips) carries the discovery load. This reinforces shipping concern
chips early rather than waiting for typed facets.

Honest caveat: this validation is desk research + code review, not user
testing or analytics on this app. Phase 1 should land behind normal
verification; Phase 2+ priorities may shift once real usage data exists.

## 3. Current state (evidence)

- API params: `pet, category, brand(CSV), tag(single), min_price, max_price,
  in_stock, q, shop_id, sort, page, page_size` —
  `backend/app/routers/storefront.py:117-351`.
- Facets returned: `pet_types`, `categories`, `brands`, `tags` (top 12) —
  counts scoped only to `effective_pet` + `category`.
- Schema already supports `subcategories` and `category_attributes`
  (`database/schema.sql:45-58`); seeds populate `subcat` (e.g. `puppy-food`)
  but the storefront never exposes them.
- `master_products.tags` is a free-form `TEXT[]` mixing vocabularies:
  `"Best Seller"`, `"Large Breed"`, `"Vet Recommended"`, `"Grain-Free"`,
  `"Puppy Essential"` — no way to render clean facet groups.
- `product_variants.weight_grams` exists — pack-size banding is feasible.
- `min_mrp_inr` + `min_price_inr` are already aggregated — discount % is
  computable today with zero schema change.
- Frontend bugs: `inStockOnly`/`sort`/`page`/prices not synced to
  `searchParams`; category/brand/tag/price changes never `router.replace` —
  filtered views can't be shared or bookmarked
  (`frontend/src/app/products/page.tsx:39-103`).

## 4. Proposed design (phased)

### Phase 1 — filter correctness & UX (no schema change)

- **P1.1 Multi-select tags**: `tag` → `tags` (CSV, OR within the facet, AND
  across facets — matching `brand`'s existing CSV contract).
- **P1.2 Subcategory facet**: add `subcategory` param + facet list scoped to
  selected category, with product counts.
- **P1.3 Disjunctive facet counts**: each facet's counts computed with all
  *other* filters applied but its own excluded (Chewy behavior). Prevents
  zero-result dead ends. Brands facet already partially does this; extend to
  tags, categories, subcategories.
- **P1.4 Discount**: return `discount_pct = (min_mrp_inr − min_price_inr) /
  min_mrp_inr` per product; add `sort=discount` and `min_discount` param.
- **P1.5 Full URL state**: every filter (price, in_stock, sort, page) must
  round-trip through `searchParams`; all setters `router.replace`. Filtered
  views become shareable — also fixes the "clear all" inconsistency.
- **P1.6 Sort additions**: `discount`, `popular` (order volume from
  `order_items` count, or `is_featured` until orders exist).
- **P1.7 Active-filter chips completeness**: price range, in-stock, sort
  already partially rendered — ensure every active filter has a removable
  chip (research: all three competitors do this).
- **P1.8 Shop by concern (v1)** — pulled forward from Phase 2. Thematic
  filters are the highest-utilization filter type (Baymard, >50%). Seed data
  already carries usable tags (`"Tick & Flea"`, `"Skin & Coat"`, …), so v1
  is a curated `concern → tag(s)` map rendered as chips/cards above the
  grid; each chip deep-links to `?tags=…`. No schema change. Phase 2's typed
  `concern` facet upgrades the same UI.

### Phase 2 — structured attributes & shop-by-concern (light schema)

- **P2.1 Typed facets.** Free-form tags can't produce clean groups.
  Introduce a curated mapping — either (a) a `product_facets`
  table (`product_id, facet_type, facet_value`) backfilled from tags +
  catalog data, or (b) typed JSONB keys in
  `master_products.specifications_json` (`life_stage`, `breed_size`,
  `diet`, `concern`, `food_form`). Option (a) is preferred: indexable,
  facetable with counts, and doesn't mutate the catalog schema used by
  `specifications_json` consumers.
- Facet groups to expose: **Life Stage** (puppy/kitten, adult, senior),
  **Breed Size** (mini/small, medium, large/giant), **Special Diet**
  (grain-free, hypoallergenic, weight-mgmt…), **Health Concern**
  (tick-flea, dewormer, skin-coat, digestion, joint, dental…).
- **P2.2 Shop by concern** entry point: concern chips/cards above the grid
  (Supertails pattern) that deep-link to `?concern=tick-flea` — reuse the
  P2.1 concern facet, no separate collection machinery needed.
- **P2.3 Pack-size band** facet from `product_variants.weight_grams`
  (`<1kg`, `1–3kg`, `3–10kg`, `10kg+` for food; Supertails' weight bands for
  pharmacy).
- **P2.4 Deliverability-aware availability**: `in_stock` should mean "stocked
  at an approved shop that delivers to my locality" — join
  `check_serviceability` semantics, or add explicit `deliverable_only` param
  alongside the current any-shop `in_stock`.
- **P2.5 "Shop for my pet"** — unique differentiator no competitor offers as
  a filter. `user_pets` already stores `pet_type_id`, `breed`, `age_months`,
  `weight_kg`; a logged-in customer gets a "Shop for Bruno" toggle that
  auto-sets `pet` + `life_stage` (derived from age) + `breed_size` (from
  weight/breed) via the P2.1 facets. HUFT approximates this with a static
  finder quiz; our version uses the real profile.

### Phase 3 — ratings & search depth (deferred)

- **P3.1 Product ratings/reviews** — no review model exists; prerequisite
  for rating facet / sort-by-rating. Separate spec needed (who can review,
  moderation, per-product vs per-listing).
- **P3.2 Search relevance** — partially shipped: `q` is now tokenized
  (per-term AND, space-insensitive ILIKE across name/brand/description/
  category/subcategory/pet-type/tags/variant label+SKU) and blended with
  semantic near-matches from `product_embeddings` (pgvector, bge-small via
  fastembed — no API key; `database/migrations/015_product_embeddings.sql`,
  rebuild via `python -m app.services.product_search`). Semantic items
  fill in after keyword hits on the default sort only, flagged
  `semantic: true`; `semantic_count` is returned in the payload. Still
  open: `pg_trgm` + synonyms, autosuggest endpoint.

## 5. API contract changes

`GET /api/storefront/products` additions (all optional, backward compatible):

```
subcategory: slug (single)
tags: CSV of tag names (replaces single `tag`; keep `tag` as deprecated alias)
min_discount: 0–100 int
sort: + "discount", "popular"
deliverable_only: bool (requires lat/lng/pincode)
```

Response additions:

```json
"products[]": { ..., "discount_pct": 23 },
"filters": {
  "pet_types": [...], "categories": [...], "subcategories": [...],
  "brands": [...], "tags": [...],
  "facet_groups": {          // Phase 2
    "life_stage": [{"value": "puppy", "count": 14}, ...],
    "breed_size": [...], "special_diet": [...], "concern": [...]
  },
  "price_range": {"min": 74, "max": 4200}
}
```

Facet-count rule (P1.3): for facet `F`, counts are computed over the result
set narrowed by every filter **except** `F`.

## 6. Schema & compatibility

- **Phase 1**: none. `subcategory_id`, `tags`, `min_mrp_inr`,
  `weight_grams` already exist. Deployable with no migration.
- **Phase 2**: new `product_facets` table + backfill job (idempotent,
  runnable like `ensure_otp_schema` or as `005_product_facets.sql`
  migration). Indexes on `(facet_type, facet_value)` and `product_id`.
- Cache keys must include new params (the endpoint caches on the full param
  tuple — extend the key string).
- No breaking changes: `tag` kept working as alias; all new params optional.

## 7. Authorization / data handling

Read-only public endpoint, unchanged auth surface. No PII involved.
`deliverable_only` uses the same non-persistent lat/lng/pincode inputs as
existing endpoints.

## 8. Acceptance criteria → verification

| AC | Check |
|---|---|
| AC-1: multi-tag filter returns union within facet | unit test on `list_products` param parsing; manual `?tags=Grain-Free,Puppy` |
| AC-2: facet counts never show an option that yields 0 results when combined with current filters | API test asserting brand counts respond to `tags`/price filters |
| AC-3: discount % and `sort=discount` correct | SQL-level test with known MRP/price fixture |
| AC-4: all filters survive reload/share | `node --test action-controls.test.cjs` + manual URL round-trip |
| AC-5: `in_stock` (or `deliverable_only`) reflects serviceability | integration test with two shops, one out of delivery range |
| AC-6: subcategory facet scoped & counted | API test `?category=dog-food` returns `subcategories` list |
| AC-7: typecheck/build clean | `npx tsc --noEmit --incremental false` in `frontend`; `npm run build` |
| AC-8: no perf regression | endpoint stays < ~300 ms p95 on seeded catalog; verify cache key coverage |

## 9. Risks & open questions

- **Facet-count cost (P1.3)**: disjunctive counts add one grouped query per
  facet (~5 extra queries/response). Mitigate via the existing 120 s cache;
  consider one `GROUP BY`-per-facet query or a single aggregated pass.
- **Tag vocabulary cleanup**: typed facets need a data-quality pass on
  `master_products.tags` (dedupe "Grain-Free"/"grain free"). Decide:
  normalize in backfill script vs. admin tooling.
- **Product ratings (P3.1)** are absent entirely — flag whether the
  marketplace wants per-product or per-shop-listing reviews before
  committing to a rating facet.
- **`in_stock` semantics change** could surprise the shop portal if it
  reuses this endpoint — verify no other consumer depends on
  any-shop semantics before flipping the default; safest is a separate
  `deliverable_only` param.
- **Mobile UX**: concern chips + more facet groups will lengthen the drawer;
  consider collapsible facet sections (Chewy pattern) — minor frontend
  work, no API change.

## 10a. As-built notes (Phases 1 + 2)

Implemented together, with these deviations from the phased plan:

- **P1.8 folded into P2.2**: since the typed `product_facets` table landed in
  the same change, the concern chip strip reads `facet_groups.concern`
  directly — the interim curated tag map was never needed.
- **`product_facets`** created/backfilled lazily by
  `ensure_product_facet_schema()` on first request per process (own committed
  connection, mirroring `ensure_otp_schema`); `005_product_facets.sql`
  exists for restricted deployments. Rebuild after catalog changes:
  `python -m app.services.product_facets`.
- **Facet derivation** lives in `app/services/product_facets.py
  (derive_facets)` — regex rules over tags + `specifications_json` + name +
  category slug. Canonical values: life_stage `{puppy, kitten, adult,
  senior, all-stages}`, breed_size `{small, medium, large, giant}`,
  special_diet `{grain-free, gluten-free, vegetarian, hypoallergenic,
  weight-management, vet-diet, high-protein, low-glycemic, sterilised,
  indoor}`, concern `{tick-flea, deworming, skin-coat, digestion, hairball,
  dental, joint, immunity, urinary, ear-eye, wound, liver, training}`.
  (sterilised / indoor / hairball added for cat-catalog coverage — requires a
  `python -m app.services.product_facets` rebuild to take effect on an
  existing `product_facets` table.)
- **`deliverable_only`** implemented as a separate param alongside `in_stock`
  (safer than flipping `in_stock` semantics); UI shows both toggles.
- **`sort=popular`** counts distinct orders across *all* historical
  listings (`sl_hist` join), not just in-stock ones.
- **"Shop for my pet"** is client-side: `/api/my-pets` → chips that set
  `pet` + `life_stage` (age-derived) + `breed_size` (weight-derived,
  dogs only) + display param `for_pet`.
- **Facet counts** are disjunctive per dimension for pet, category,
  subcategory, brand, tags, each typed group, and pack size; aggregate
  filters (price/discount/stock) apply in every count query via HAVING.
- Legacy `tag` param still honored (merged into `tags`); frontend writes
  `tags` and clears `tag` on first interaction.
- Tests: `backend/test_product_facets.py` — 16 pure-function cases, no DB.

Deferred per plan: product ratings (P3.1); P3.2 search partially shipped
(tokenized multi-term keyword + semantic fill; synonyms/autosuggest open).

## 10. Recommendation

Implement **Phase 1 in one PR** (backend param/facet changes + frontend
filter panel + concern-chip strip — no migration, no catalog edits). Per
the UX validation it now contains the highest-impact items: dead-end facet
counts, single-select tags, hidden subcategories, missing discount sort,
non-shareable URLs, **and** the thematic "shop by concern" entry point.

Phase 2 upgrades concern chips to a typed facet, adds the remaining
pet-identity facets (life stage, breed size, diet, pack size), and ships the
"Shop for my pet" personalization that no competitor matches. It requires a
catalog tagging pass, so plan it as a follow-up with a data backfill script.
