# Mobile app polish — native-feel pass

Scope: `frontend/src/app/m/**`, `frontend/src/components/mobile/**`, `frontend/src/features/**`.
Goal: the `/m` app should behave like a standard native shopping app — no phantom snap pages, no manual "load more" buttons, skeleton-first loading, sheet animations.

## 1. Pets Shorts feed — rebuild the pagination + media model

Current bugs:
- A `h-24 snap-start` sentinel div sits inside the `snap-mandatory` scroll container → user swipes past the last pet into a dead blank snap page, and infinite load only fires when that phantom page is reached.
- Every slide mounts a `<video>` (even off-screen) → memory/decoder pressure, stray audio, layout jank.
- Nested scroll: `main` (overflow-y-auto) + inner feed scroller compete on touch.

Fixes:
- Track the **active slide index** via `IntersectionObserver` (threshold 0.6, root = feed scroller). Prefetch next page when `activeIndex >= pets.length - 2`. No sentinel element at all.
- Mount `<video>` only for slides within ±1 of the active index; other slides render `thumbnail_url` posters. Rebuilds cheaply on swipe.
- Feed scroller: `h-full`, `snap-y snap-mandatory`, `overscroll-none`, `scrollbar-hide`, `touch-pan-y`. Each slide exactly `h-full snap-start`.
- Slide HUD: index counter ("3 of 24"), one-time "swipe up" hint on the first slide, mute toggle only when video exists.
- Feed page owns `h-full` inside `main`; `main` must not scroll on `/m/pets` (page renders `h-full`, no outer overflow).

## 2. Auto-load everywhere (no buttons)

- Products grid: bottom sentinel (plain div, not in a snap container) + `IntersectionObserver` rootMargin 400px → `loadMore()`; spinner row while `loadingMore`; "Load more" button removed (keep as hidden fallback only when IO unsupported — not needed on modern WebView).
- Feed: index-based prefetch per §1.
- Orders page: keep manual pagination (8/page is a paged API, not a feed) — acceptable.

## 3. Loading & empty polish

- `Skeleton` + `SkeletonCard` primitives (pulse, token-colored). Products grid, home sections, services list, my-pets list show skeletons on first load instead of bare spinners.
- Feed: black shimmer placeholder per slide while the first page loads.

## 4. Sheet + motion polish

- `Sheet`: slide-up entrance (translate-y keyframe) + backdrop fade-in; drag handle already present.
- All `/m` pages get consistent content top padding under the shell header; no layout jump when tab bar present.

## 5. Filters sheet — native pattern (products page)

- Sticky footer inside the sheet: "Clear all" (secondary) + "Show results" (primary, disabled while unchanged? — keep simple, just applies/closes).
- Larger row targets (≥44px), section labels uppercase-muted, selected state = filled chip + check.
- Active filter count badge on the Filters chip (already present — keep).

## 6. Scrollbar hygiene

- `.no-scrollbar` utility (Tailwind v4 `@utility`): `scrollbar-width: none` + `::-webkit-scrollbar { display: none }`. Apply to every horizontal chip row and the feed scroller.

## Non-goals

- No pull-to-refresh (gesture conflicts with nested scrollers; revisit after Capacitor haptics).
- No changes to web routes or shared components beyond additive primitives.
