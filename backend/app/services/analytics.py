"""First-party site analytics (spec docs/specs/site-analytics.md).

Every customer-portal page load and key funnel action (add_to_cart,
checkout_started) is recorded as one row in `site_events` — no dedupe, so
"visits" literally means page loads. Unique visitors are computed as
DISTINCT COALESCE(user_id::text, visitor_key) over a window; anonymous
visitors are keyed by the pb_client_key localStorage id shared with guest
location recents. No IP or user-agent is stored.

Writes call record_event() INSIDE the mutation transaction and emit a
transactional `analytics` NOTIFY on the admin topic — the admin portal's
existing /api/admin/events SSE stream fans it out, and the analytics tab
debounces refetches. When no admin is subscribed the NOTIFY is dropped
(publish() finds an empty subscriber set), so tracking costs no extra DB
reads.

The schema is lazily ensured once per process (_schema_ready flag, same
pattern as app/otp.py); restricted DB roles should apply
database/migrations/010_site_analytics.sql ahead of deployment.
"""

import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from app.services import events

ALLOWED_EVENT_TYPES = ("page_view", "add_to_cart", "checkout_started", "contact_click")

# Path -> page bucket. First match wins; detail rules precede list rules.
_PAGE_RULES = [
    (re.compile(r"^/pets/[^/]+/\d+/?$"), "pet_detail"),
    (re.compile(r"^/pets/?$"), "pets"),
    (re.compile(r"^/products/[^/]+/?$"), "product_detail"),
    (re.compile(r"^/products/?$"), "products"),
    (re.compile(r"^/services/?$"), "services"),
    (re.compile(r"^/cart/?$"), "cart"),
    (re.compile(r"^/orders/?$"), "orders"),
    (re.compile(r"^/my-pets/?$"), "my_pets"),
    (re.compile(r"^/?$"), "home"),
]


def normalize_page(path: str) -> str:
    """Bucket a request path into a stable page key for aggregation."""
    path = (path or "/").split("?")[0].split("#")[0]
    for pattern, page in _PAGE_RULES:
        if pattern.match(path):
            return page
    return "other"


_schema_ready = False


def ensure_analytics_schema(cur) -> None:
    """Create site_events (and the lazily-created pet_* tables the admin
    summary joins) once per process. pet_views / pet_favorites share the
    exact DDL used by app/routers/pet_discovery.py, so CREATE IF NOT EXISTS
    is a no-op when that router already ensured them."""
    global _schema_ready
    if _schema_ready:
        return
    cur.execute("SET LOCAL lock_timeout = '2500'")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS site_events (
            id BIGSERIAL PRIMARY KEY,
            event_type VARCHAR(40) NOT NULL
              CHECK (event_type IN ('page_view', 'add_to_cart', 'checkout_started', 'contact_click')),
            portal VARCHAR(20) NOT NULL DEFAULT 'customer',
            page VARCHAR(60) NOT NULL,
            path TEXT NOT NULL,
            user_id INT REFERENCES users(id) ON DELETE SET NULL,
            visitor_key TEXT,
            meta JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_site_events_created ON site_events(created_at)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_site_events_type_created ON site_events(event_type, created_at)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_site_events_page_created ON site_events(page, created_at)")
    # Tables created before migration 013 carry the narrower CHECK — widen it.
    cur.execute("ALTER TABLE site_events DROP CONSTRAINT IF EXISTS site_events_event_type_check")
    cur.execute(
        """
        ALTER TABLE site_events ADD CONSTRAINT site_events_event_type_check
            CHECK (event_type IN ('page_view', 'add_to_cart', 'checkout_started', 'contact_click'))
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pet_views (
            id SERIAL PRIMARY KEY,
            listing_id INT NOT NULL REFERENCES pet_listings(id) ON DELETE CASCADE,
            viewer_key TEXT NOT NULL,
            user_id INT REFERENCES users(id) ON DELETE CASCADE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (listing_id, viewer_key)
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS pet_views_listing ON pet_views (listing_id)")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pet_favorites (
            id SERIAL PRIMARY KEY,
            user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            listing_id INT NOT NULL REFERENCES pet_listings(id) ON DELETE CASCADE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (user_id, listing_id)
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS pet_favorites_listing ON pet_favorites (listing_id)")
    _schema_ready = True


def reset_schema_cache() -> None:
    """Test hook: force the next call to re-run the DDL."""
    global _schema_ready
    _schema_ready = False


def record_event(
    cur,
    *,
    event_type: str,
    path: str,
    visitor_key: Optional[str] = None,
    user_id: Optional[int] = None,
    portal: str = "customer",
    meta: Optional[dict] = None,
) -> None:
    """Insert one analytics row and enqueue a transactional `analytics`
    NOTIFY on the admin topic (delivered iff this transaction commits)."""
    ensure_analytics_schema(cur)
    cur.execute(
        """
        INSERT INTO site_events (event_type, portal, page, path, user_id, visitor_key, meta)
        VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)
        """,
        (
            event_type,
            portal,
            normalize_page(path),
            path,
            user_id,
            visitor_key,
            json.dumps(meta or {}),
        ),
    )
    events.notify(cur, events.ADMIN_TOPIC, "analytics")


def _window_totals(cur, days: int) -> dict:
    """KPI numbers for today / 7d / the requested window."""
    cur.execute(
        """
        SELECT
            COUNT(*) FILTER (WHERE created_at >= CURRENT_DATE) AS views_today,
            COUNT(*) AS views_window,
            COUNT(*) FILTER (WHERE event_type = 'add_to_cart') AS cart_adds_window,
            COUNT(*) FILTER (WHERE event_type = 'checkout_started') AS checkouts_window,
            COUNT(*) FILTER (WHERE event_type = 'contact_click' AND created_at >= CURRENT_DATE) AS clicks_today,
            COUNT(*) FILTER (WHERE event_type = 'contact_click') AS clicks_window
        FROM site_events
        WHERE created_at >= CURRENT_DATE - (%s::int - 1)
        """,
        (days,),
    )
    ev = cur.fetchone()
    cur.execute(
        """
        SELECT
            COUNT(DISTINCT v) FILTER (WHERE created_at >= CURRENT_DATE) AS today,
            COUNT(DISTINCT v) FILTER (WHERE created_at >= CURRENT_DATE - 6) AS d7,
            COUNT(DISTINCT v) AS window
        FROM (
            SELECT COALESCE(user_id::text, visitor_key) AS v, created_at
            FROM site_events
            WHERE event_type = 'page_view' AND created_at >= CURRENT_DATE - (%s::int - 1)
        ) e
        """,
        (days,),
    )
    uniques = cur.fetchone()
    cur.execute(
        """
        SELECT
            COUNT(*) FILTER (WHERE created_at >= CURRENT_DATE) AS orders_today,
            COALESCE(SUM(total_inr) FILTER (WHERE created_at >= CURRENT_DATE), 0) AS gmv_today,
            COUNT(*) AS orders_window,
            COALESCE(SUM(total_inr), 0) AS gmv_window
        FROM orders
        WHERE status != 'cancelled' AND created_at >= CURRENT_DATE - (%s::int - 1)
        """,
        (days,),
    )
    od = cur.fetchone()
    cur.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM pet_views
             WHERE created_at >= CURRENT_DATE) AS pet_views_today,
            (SELECT COUNT(*) FROM pet_views
             WHERE created_at >= CURRENT_DATE - (%s::int - 1)) AS pet_views_window,
            (SELECT COUNT(*) FROM pet_enquiries
             WHERE created_at >= CURRENT_DATE) AS enquiries_today,
            (SELECT COUNT(*) FROM pet_enquiries
             WHERE created_at >= CURRENT_DATE - (%s::int - 1)) AS enquiries_window,
            (SELECT COUNT(*) FROM pet_enquiries
             WHERE status = 'new') AS enquiries_pending_now
        """,
        (days, days),
    )
    pets = cur.fetchone()
    return {
        "page_views": {
            "today": int(ev["views_today"]),
            "d7": None,  # filled from daily series (sum of last 7 day buckets)
            "window": int(ev["views_window"]),
        },
        "unique_visitors": {
            "today": int(uniques["today"]),
            "d7": int(uniques["d7"]),
            "window": int(uniques["window"]),
        },
        "orders": {"today": int(od["orders_today"]), "window": int(od["orders_window"])},
        "gmv_inr": {"today": float(od["gmv_today"]), "window": float(od["gmv_window"])},
        "pet_views": {"today": int(pets["pet_views_today"]), "window": int(pets["pet_views_window"])},
        "enquiries": {
            "today": int(pets["enquiries_today"]),
            "window": int(pets["enquiries_window"]),
            "pending": int(pets["enquiries_pending_now"]),
        },
        "contact_clicks": {"today": int(ev["clicks_today"]), "window": int(ev["clicks_window"])},
        "add_to_cart": {"window": int(ev["cart_adds_window"])},
        "checkout_started": {"window": int(ev["checkouts_window"])},
    }


def _daily_series(cur, days: int) -> list[dict]:
    """Per-UTC-day activity rows, gap-filled in Python."""
    cur.execute(
        """
        SELECT created_at::date AS day, event_type,
               COUNT(*) AS cnt,
               COUNT(DISTINCT COALESCE(user_id::text, visitor_key)) AS uniques
        FROM site_events
        WHERE created_at >= CURRENT_DATE - (%s::int - 1)
        GROUP BY 1, 2
        """,
        (days,),
    )
    ev_rows = cur.fetchall()
    cur.execute(
        """
        SELECT created_at::date AS day, COUNT(*) AS cnt, COALESCE(SUM(total_inr), 0) AS gmv
        FROM orders
        WHERE status != 'cancelled' AND created_at >= CURRENT_DATE - (%s::int - 1)
        GROUP BY 1
        """,
        (days,),
    )
    order_rows = {r["day"].isoformat(): r for r in cur.fetchall()}
    cur.execute(
        """
        SELECT created_at::date AS day, COUNT(*) AS cnt FROM pet_views
        WHERE created_at >= CURRENT_DATE - (%s::int - 1) GROUP BY 1
        """,
        (days,),
    )
    pet_rows = {r["day"].isoformat(): r["cnt"] for r in cur.fetchall()}
    cur.execute(
        """
        SELECT created_at::date AS day, COUNT(*) AS cnt FROM pet_enquiries
        WHERE created_at >= CURRENT_DATE - (%s::int - 1) GROUP BY 1
        """,
        (days,),
    )
    enq_rows = {r["day"].isoformat(): r["cnt"] for r in cur.fetchall()}

    per_day: dict[str, dict] = {}
    for r in ev_rows:
        d = r["day"].isoformat()
        slot = per_day.setdefault(
            d, {"page_views": 0, "unique_visitors": 0, "add_to_cart": 0, "checkout_started": 0, "contact_clicks": 0}
        )
        if r["event_type"] == "page_view":
            slot["page_views"] += int(r["cnt"])
            slot["unique_visitors"] += int(r["uniques"])
        elif r["event_type"] == "add_to_cart":
            slot["add_to_cart"] += int(r["cnt"])
        elif r["event_type"] == "checkout_started":
            slot["checkout_started"] += int(r["cnt"])
        elif r["event_type"] == "contact_click":
            slot["contact_clicks"] += int(r["cnt"])

    today = date.today()
    out = []
    for i in range(days - 1, -1, -1):
        d = (today - timedelta(days=i)).isoformat()
        slot = per_day.get(d, {})
        o = order_rows.get(d)
        out.append(
            {
                "date": d,
                "page_views": slot.get("page_views", 0),
                "unique_visitors": slot.get("unique_visitors", 0),
                "orders": int(o["cnt"]) if o else 0,
                "gmv_inr": float(o["gmv"]) if o else 0.0,
                "pet_views": int(pet_rows.get(d, 0)),
                "enquiries": int(enq_rows.get(d, 0)),
                "add_to_cart": slot.get("add_to_cart", 0),
                "checkout_started": slot.get("checkout_started", 0),
                "contact_clicks": slot.get("contact_clicks", 0),
            }
        )
    return out


def _top_pages(cur, days: int) -> list[dict]:
    cur.execute(
        """
        SELECT page, COUNT(*) AS views,
               COUNT(DISTINCT COALESCE(user_id::text, visitor_key)) AS unique_visitors
        FROM site_events
        WHERE event_type = 'page_view' AND created_at >= CURRENT_DATE - (%s::int - 1)
        GROUP BY page ORDER BY views DESC, page
        """,
        (days,),
    )
    return [dict(r) for r in cur.fetchall()]


def _top_pets(cur, limit: int = 10) -> list[dict]:
    cur.execute(
        """
        SELECT pl.id, COALESCE(NULLIF(pl.pet_name, ''), b.name) AS pet_name,
               b.name AS breed, pt.name AS species, pl.views_count,
               (SELECT COUNT(*) FROM pet_enquiries e WHERE e.listing_id = pl.id) AS enquiries,
               (SELECT COUNT(*) FROM pet_favorites f WHERE f.listing_id = pl.id) AS favorites
        FROM pet_listings pl
        JOIN breeds b ON b.id = pl.breed_id
        JOIN pet_types pt ON pt.id = pl.pet_type_id
        ORDER BY pl.views_count DESC, enquiries DESC, pl.id DESC
        LIMIT %s
        """,
        (limit,),
    )
    return [dict(r) for r in cur.fetchall()]


def _enquiry_block(cur, days: int) -> dict:
    """Pet-enquiry detail: status split, per-shop load, latest feed, and the
    contact-click channels (call / WhatsApp / share taps) that precede them."""
    cur.execute(
        """
        SELECT status, COUNT(*) AS cnt FROM pet_enquiries
        WHERE created_at >= CURRENT_DATE - (%s::int - 1)
        GROUP BY status
        """,
        (days,),
    )
    by_status = {r["status"]: int(r["cnt"]) for r in cur.fetchall()}
    cur.execute(
        """
        SELECT s.id, s.name AS shop_name, s.locality,
               COUNT(*) AS enquiries,
               COUNT(*) FILTER (WHERE e.status = 'new') AS pending
        FROM pet_enquiries e
        JOIN shops s ON s.id = e.shop_id
        WHERE e.created_at >= CURRENT_DATE - (%s::int - 1)
        GROUP BY s.id, s.name, s.locality
        ORDER BY enquiries DESC, pending DESC, s.id
        LIMIT 10
        """,
        (days,),
    )
    by_shop = [dict(r) for r in cur.fetchall()]
    cur.execute(
        """
        SELECT e.id, e.customer_name, e.status, e.created_at,
               COALESCE(NULLIF(pl.pet_name, ''), b.name) AS pet_name,
               b.name AS breed, s.name AS shop_name
        FROM pet_enquiries e
        JOIN pet_listings pl ON pl.id = e.listing_id
        JOIN breeds b ON b.id = pl.breed_id
        JOIN shops s ON s.id = e.shop_id
        ORDER BY e.created_at DESC
        LIMIT 10
        """,
    )
    recent = [dict(r) for r in cur.fetchall()]
    cur.execute(
        """
        SELECT meta->>'channel' AS channel, COUNT(*) AS cnt
        FROM site_events
        WHERE event_type = 'contact_click' AND created_at >= CURRENT_DATE - (%s::int - 1)
        GROUP BY 1 ORDER BY cnt DESC
        """,
        (days,),
    )
    click_channels = {r["channel"] or "unknown": int(r["cnt"]) for r in cur.fetchall()}
    return {
        "by_status": by_status,
        "by_shop": by_shop,
        "recent": recent,
        "click_channels": click_channels,
    }


def _top_products(cur, days: int, limit: int = 10) -> list[dict]:
    cur.execute(
        """
        SELECT oi.product_name, SUM(oi.quantity) AS qty,
               COALESCE(SUM(oi.line_total_inr), 0) AS revenue_inr
        FROM order_items oi
        JOIN orders o ON o.id = oi.order_id
        WHERE o.status != 'cancelled' AND o.created_at >= CURRENT_DATE - (%s::int - 1)
        GROUP BY oi.product_name
        ORDER BY qty DESC, revenue_inr DESC
        LIMIT %s
        """,
        (days, limit),
    )
    return [
        {"product_name": r["product_name"], "qty": int(r["qty"]), "revenue_inr": float(r["revenue_inr"])}
        for r in cur.fetchall()
    ]


def summary(cur, days: int = 30) -> dict:
    """Full admin analytics payload. Runs ~8 read queries; called only when an
    admin opens/refreshes the analytics tab (SSE-debounced)."""
    days = min(max(int(days) if days is not None else 30, 1), 365)
    ensure_analytics_schema(cur)
    totals = _window_totals(cur, days)
    daily = _daily_series(cur, days)
    # d7 visits can't be derived by summing uniques, but page_views CAN be
    # summed across day buckets — fill it from the series we already built.
    totals["page_views"]["d7"] = sum(r["page_views"] for r in daily[-7:])
    pages = _top_pages(cur, days)
    return {
        "window_days": days,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "totals": totals,
        "daily": daily,
        "pages": pages,
        "top_pets": _top_pets(cur),
        "top_products": _top_products(cur, days),
        "funnel": {
            "unique_visitors": totals["unique_visitors"]["window"],
            "detail_views": sum(p["views"] for p in pages if p["page"] in ("pet_detail", "product_detail")),
            "add_to_cart": totals["add_to_cart"]["window"],
            "checkout_started": totals["checkout_started"]["window"],
            "orders": totals["orders"]["window"],
        },
        "pet_funnel": {
            "pet_detail_views": sum(p["views"] for p in pages if p["page"] == "pet_detail"),
            "contact_clicks": totals["contact_clicks"]["window"],
            "enquiries": totals["enquiries"]["window"],
        },
        "enquiry_detail": _enquiry_block(cur, days),
    }
