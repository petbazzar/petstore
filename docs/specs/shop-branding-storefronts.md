# Spec: Shop Branding Storefronts (subdomain shop sites)

**Status: Implemented** (see §10 for as-built notes).

## 1. Overview

Partner shops want to promote "their own site" to their customers — an
address with their name and logo that shows only their catalog. Ground
operations stay identical (same marketplace backend, same delivery flow);
this is a branded entry point, not a separate store.

This spec adds admin-approved **subdomain storefronts** —
`happypaws.uyimo.in` — plus the shop-portal branding flow (subdomain +
logo + theme color + tagline) and the resolution seam that lets the
customer frontend serve shop-scoped, shop-branded pages per host.

Full custom domains (`happypaws.in`, Option C in planning) reuse this
entire stack; only DNS verification + on-demand TLS differ.

## 2. Current state (evidence)

- `shops.slug` is unique but auto-derived from the name — not a chosen
  promo address. No subdomain/branding columns exist.
- Storefront endpoints are already shop-aware: `GET /api/storefront/products
  ?shop_id=`, `GET /api/pets?shop_id=`, per-shop service packages; orders
  split per shop at checkout.
- `GET /api/storefront/resolve-site` **does not exist** — nothing maps a
  host to a shop.
- Shop portal (`shop-portal/src/app/page.tsx`) is a tabbed SPA
  (`overview|catalog|inventory|orders|my_pets|services|custom|delivery`).
- Admin portal has an `approvals` tab driven by
  `_admin_metrics()["pending_approvals"]` + the
  `custom_product_requests` approve/reject pattern (`admin_notes`,
  `reviewed_by`, `reviewed_at`, `audit_logs`, `events.notify` inside the
  transaction).
- `app/storage.py` uploads to Supabase Storage buckets
  (`pet-discovery-media`, `product-media`) via
  `upload_to_supabase_storage(bucket=…)`. Buckets are created manually in
  each Supabase project — **not** via migration.
- Frontend (customer) is SSR Next.js on the web (Capacitor export only for
  mobile); no `middleware.ts` exists. `/api/*` rewrites to the backend are
  host-agnostic.

## 3. Data model — `shops` columns (migration `016_shop_storefront.sql`)

| Column | Type | Purpose |
|---|---|---|
| `subdomain` | `TEXT`, partial unique index | shop-chosen address label |
| `subdomain_status` | `VARCHAR(12)` ∈ `pending/approved/rejected` | review state |
| `subdomain_requested_at` / `subdomain_reviewed_at` | `TIMESTAMPTZ` | audit trail |
| `subdomain_admin_notes` | `TEXT` | rejection reason shown to shop |
| `brand_logo_url` | `TEXT` | logo in `shop-media` bucket |
| `brand_color` | `VARCHAR(20)` | preset swatch key |
| `brand_tagline` | `VARCHAR(120)` | optional one-liner |

Lazily ensured by `ensure_shop_storefront_schema()` (in-process memoized),
matching the existing `ensure_*` pattern for restricted DB roles.

Subdomain rules (`app/services/shop_storefront.py`):

- `^[a-z0-9]([a-z0-9-]{1,28}[a-z0-9])?$` — 3–30 chars, lowercase, hyphens
  not at the edges.
- Reserved blocklist: `www api admin shop app m mail support assets cdn
  status docs noreply` (anything we'd ever point at real infra).
- `pending` and `approved` both claim the name — second identical request
  gets a clear "taken" error; at approve time uniqueness is re-checked
  (two pending requests for the same name → first approval wins, second
  approve returns 409).
- Only `status='approved'` shops may request/keep a site; the resolver
  also filters on shop status so suspending a shop unpublishes it.

## 4. Shop portal UX

- New sidebar tab **"My Brand"** (`Palette` icon) + a promotional banner
  on the Overview tab shown while `shop.subdomain_status != 'approved'`.
- **Wizard (3 steps)** — address → look → preview:
  1. `[ name ].uyimo.in` input with debounced availability check.
  2. Logo upload (`POST /api/shop/storefront/logo`, multipart →
     `shop-media` bucket `branding/shop-{id}/`), preset color swatches,
     optional tagline.
  3. Live phone-frame preview (their logo/name/color + "Powered by
     UYIMO") → `PATCH /api/shop/storefront` submits as `pending`.
- **Live card** once approved: URL, copy link, WhatsApp share, QR code
  (`qrcode` npm lib), downloadable PNG poster (canvas: QR + name + tagline
  + "in partnership with UYIMO") for counter/bag printing.
- Edit branding (logo/color/tagline) applies instantly without re-review;
  changing `subdomain` re-pends the request.
- `pending`: shows requested name + cancel; `rejected`: shows
  `subdomain_admin_notes` + resubmit.

## 5. Backend endpoints

| Endpoint | Role | Behavior |
|---|---|---|
| `GET /api/shop/storefront` | shop_owner | `{subdomain, status, url, brand_*, requested_at, reviewed_at, admin_notes}` |
| `GET /api/shop/storefront/availability?name=` | shop_owner | `{available, reason}` |
| `PATCH /api/shop/storefront` | shop_owner | set `subdomain`→pending; branding fields apply immediately; `action:"cancel"` withdraws a pending request |
| `POST /api/shop/storefront/logo` | shop_owner | multipart ≤5 MB image → `SHOPS_BUCKET` `branding/`; updates `brand_logo_url` |
| `GET /api/storefront/resolve-site?host=` | public | `host` → strip port/suffix → shop where `subdomain_status='approved' AND status='approved'`; cached `storefront:resolve:{host}`; 404 otherwise |
| `GET /api/admin/storefront-requests` | admin | pending list + shop name/phone/logo |
| `POST /api/admin/storefront-requests/{shop_id}/approve` | admin | uniqueness recheck → `approved` + audit + SSE notify + `storefront:` cache invalidate |
| `POST /api/admin/storefront-requests/{shop_id}/reject` | admin | `rejected` + `admin_notes` + audit + SSE notify |

`_admin_metrics()` gains `pending_storefront_requests`; the admin
`approvals` badge counts it. `GET /api/shop/dashboard` returns the new
columns via the existing `SELECT *` on shops.

Config: `STOREFRONT_BASE_DOMAIN` (default `uyimo.in`) in `app/config.py`.
Storage: `SUPABASE_SHOPS_BUCKET` (default `shop-media`) in `app/storage.py`.

## 6. Frontend resolution seam

`frontend/src/middleware.ts` — runs on every page request:

1. `Host` → strip port; if it ends with `.{STOREFRONT_BASE_DOMAIN}` and the
   leading label is non-empty, single-level, not reserved → set request
   header `x-shop-subdomain`.
2. Root `layout.tsx` (server component) reads the header; when present it
   fetches `GET /api/storefront/resolve-site?host=` (60 s `revalidate`) and
   emits `<meta name="uyimo-shop" content="…">` / `uyimo-shop-name` /
   `uyimo-shop-color` tags — the observable seam for the future shop-mode
   rendering, and how the host→shop path is verified end-to-end.

The customer-facing shop-mode UI (scoped catalog + branded shell) is **out
of scope** here — this spec delivers the plumbing it will consume.

## 7. Co-branding

Shop sites keep an unremovable `Powered by UYIMO — in partnership`
attribution (footer + header badge) and link back to `uyimo.in`. Uyimo
remains the operator on order/delivery touchpoints.

## 8. Storage — `shop-media` bucket (dev + prod)

Manual one-time step in **each** Supabase project (dev and prod):

```sql
insert into storage.buckets (id, name, public)
values ('shop-media', 'shop-media', true)
on conflict (id) do nothing;
```

## 9. DNS / TLS / proxy (Vercel + GoDaddy, uyimo.in)

Frontend is Vercel-hosted (three projects: customer `uyimo.in`, shop
`shop.uyimo.in`, admin `admin.uyimo.in`; DNS records live at GoDaddy —
NS is **not** delegated).

- GoDaddy DNS: `CNAME` record, Name `*`, value `cname.vercel-dns.com`
  (explicit records `www/shop/admin/m` keep precedence).
- On admin approve, the backend calls `POST
  /v10/projects/{UYIMO_CUSTOMER_PORTAL_PROJECT_ID}/domains` with the FQDN
  (`app/services/vercel_domains.py`) — Vercel verifies via the wildcard
  CNAME and auto-issues TLS. Unset `UYIMO_CUSTOMER_PORTAL_TOKEN`/
  `UYIMO_CUSTOMER_PORTAL_PROJECT_ID`
  → approval still succeeds; the response tells the admin to add the
  domain manually. `UYIMO_VERCEL_TEAM_ID` is optional (team projects).
  Replacing an approved subdomain frees the old domain via
  `DELETE /v9/.../domains/{name}`.
- No self-hosted TLS layer needed — Vercel terminates everything. If the
  frontend ever leaves Vercel, the self-hosted equivalent is Caddy with
  the GoDaddy DNS plugin (`*.` wildcard via DNS-01) in front of the app.

## 10. Rollout & validation

1. Apply `016_shop_storefront.sql` (also lazily ensured on first call).
2. Create `shop-media` public bucket in dev + prod Supabase.
3. Tests: `backend` → `python -m unittest test_shop_storefront -v`
   (pure validation + mocked-DB endpoints; no DB needed).
4. Typecheck: `npx tsc --noEmit --incremental false` in `frontend`,
   `shop-portal`, `admin-portal`.
5. Dev e2e: seed shop_owner + shop → request → admin approve →
   `resolve-site` returns branding → `next dev` curl with
   `Host: <sub>.uyimo.in` shows `uyimo-shop*` meta tags.
6. Prod: `*` DNS record → wildcard cert → proxy `server_name` — only then
   enable for pilot shops.

## 11. As-built additions (post-implementation)

- **Custom hex colors** (`017_shop_brand_custom_colors.sql`): `brand_primary`
  / `brand_secondary` override the preset palette via `resolve_brand()` —
  `resolve-site` SELECTs them so they reach the portal's `--pb-*` CSS vars.
- **Home hero card** (`020_shop_hero_card.sql`): `brand_hero_headline`,
  `brand_hero_text`, `brand_hero_cta`, `brand_hero_image_url` customize the
  shop site's home banner (defaults: "Welcome to {name}", tagline →
  description, "Shop {name}", shop photo → default hero image). PATCH accepts
  the three text fields (blank clears to NULL); `POST
  /api/shop/storefront/logo?kind=hero` uploads the banner image to the same
  `branding/shop-{id}/` folder.
