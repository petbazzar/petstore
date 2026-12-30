"""Site analytics (spec docs/specs/site-analytics.md).

- Pure tests for normalize_page — no database or network required.
- Mocked-cursor tests for record_event and the POST /api/analytics/event
  endpoint — no database required.
- Set ANALYTICS_DB_TESTS=1 and point DATABASE_URL at a disposable PostgreSQL
  database for the integration test (inserts real site_events rows; run in a
  schema you can throw away — rolled back where possible).
"""
import os
import unittest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.services import analytics
from app.routers import analytics as analytics_router


class NormalizePageTests(unittest.TestCase):
    def test_core_pages(self):
        self.assertEqual(analytics.normalize_page("/"), "home")
        self.assertEqual(analytics.normalize_page(""), "home")
        self.assertEqual(analytics.normalize_page("/pets"), "pets")
        self.assertEqual(analytics.normalize_page("/pets/"), "pets")
        self.assertEqual(analytics.normalize_page("/products"), "products")
        self.assertEqual(analytics.normalize_page("/services"), "services")
        self.assertEqual(analytics.normalize_page("/cart"), "cart")
        self.assertEqual(analytics.normalize_page("/orders"), "orders")
        self.assertEqual(analytics.normalize_page("/my-pets"), "my_pets")

    def test_detail_pages(self):
        self.assertEqual(analytics.normalize_page("/pets/labrador-puppy/12"), "pet_detail")
        self.assertEqual(analytics.normalize_page("/pets/x/1/"), "pet_detail")
        self.assertEqual(analytics.normalize_page("/products/drools-adult-20kg"), "product_detail")

    def test_query_and_fragment_stripped(self):
        self.assertEqual(analytics.normalize_page("/pets?pet_type_id=1&sort=new"), "pets")
        self.assertEqual(analytics.normalize_page("/products/abc?shop_id=4#x"), "product_detail")

    def test_unknown_paths(self):
        self.assertEqual(analytics.normalize_page("/admin/secret"), "other")
        self.assertEqual(analytics.normalize_page("/pets/notanumber"), "other")  # /pets/<x> without numeric id


class FakeCursor:
    """Minimal cursor double: returns canned rows matched by SQL substring."""

    def __init__(self, rows_by_marker=None):
        self.queries = []
        self.rows_by_marker = rows_by_marker or []
        self._last = []

    def execute(self, sql, params=None):
        self.queries.append((sql, params))
        self._last = []
        for marker, rows in self.rows_by_marker:
            if marker in sql:
                self._last = rows
                return

    def fetchone(self):
        return self._last[0] if self._last else None

    def fetchall(self):
        return self._last


class RecordEventTests(unittest.TestCase):
    def setUp(self):
        analytics._schema_ready = True  # skip DDL; exercised separately below
        self.addCleanup(analytics.reset_schema_cache)

    def test_insert_and_notify(self):
        cur = FakeCursor()
        analytics.record_event(
            cur,
            event_type="page_view",
            path="/pets/lab/9?x=1",
            visitor_key="g_abc",
            user_id=None,
        )
        sqls = [q for q, _ in cur.queries]
        insert = next(s for s in sqls if "INSERT INTO site_events" in s)
        params = next(p for s, p in cur.queries if "INSERT INTO site_events" in s)
        self.assertIn("pet_detail", params)  # normalized page
        self.assertIn("/pets/lab/9?x=1", params)  # raw path preserved
        self.assertIn("g_abc", params)
        self.assertTrue(any("pg_notify" in s for s in sqls))
        notify_params = next(p for s, p in cur.queries if "pg_notify" in s)
        self.assertEqual(notify_params[1], "admin|analytics")
        self.assertIn(insert, sqls)

    def test_ensure_schema_runs_once_per_process(self):
        analytics.reset_schema_cache()
        cur = FakeCursor()
        analytics.ensure_analytics_schema(cur)
        first = len(cur.queries)
        self.assertGreater(first, 0)
        analytics.ensure_analytics_schema(cur)
        self.assertEqual(len(cur.queries), first)  # cached


def _summary_rows():
    today = date.today()
    yesterday = today - timedelta(days=1)
    return [
        # _window_totals: site_events counts
        ("AS views_today", [{
            "views_today": 5, "views_window": 40,
            "cart_adds_window": 6, "checkouts_window": 3,
            "clicks_today": 2, "clicks_window": 11,
        }]),
        # _window_totals: unique visitors
        ("visitor_key) AS v", [{
            "today": 3, "d7": 12, "window": 20,
        }]),
        # _window_totals: orders
        ("AS gmv_today", [{
            "orders_today": 2, "gmv_today": 1500, "orders_window": 9, "gmv_window": 12000,
        }]),
        # _window_totals: pets block
        ("AS pet_views_today", [{
            "pet_views_today": 4, "pet_views_window": 30,
            "enquiries_today": 1, "enquiries_window": 7,
            "enquiries_pending_now": 2,
        }]),
        # _daily_series: site_events grouped
        ("GROUP BY 1, 2", [
            {"day": today, "event_type": "page_view", "cnt": 5, "uniques": 3},
            {"day": today, "event_type": "add_to_cart", "cnt": 2, "uniques": 2},
            {"day": today, "event_type": "contact_click", "cnt": 2, "uniques": 2},
            {"day": yesterday, "event_type": "page_view", "cnt": 8, "uniques": 6},
        ]),
        # _daily_series: orders
        ("AS gmv\n        FROM orders", [
            {"day": today, "cnt": 2, "gmv": 1500},
        ]),
        # _daily_series: pet_views
        ("AS cnt FROM pet_views", [
            {"day": today, "cnt": 4},
        ]),
        # _enquiry_block: status split (marker must precede the generic
        # pet_enquiries marker — the status query also contains it)
        ("GROUP BY status", [
            {"status": "new", "cnt": 3},
            {"status": "contacted", "cnt": 2},
            {"status": "closed", "cnt": 2},
        ]),
        # _enquiry_block: by shop (GROUP BY marker — "JOIN shops s ON" also
        # appears in the recent-feed query, so it can't be the marker)
        ("GROUP BY s.id, s.name, s.locality", [
            {"id": 5, "shop_name": "Test Pets", "locality": "Anna Nagar", "enquiries": 4, "pending": 2},
        ]),
        # _enquiry_block: recent feed
        ("ORDER BY e.created_at DESC", [
            {"id": 31, "customer_name": "Asha", "status": "new",
             "created_at": None, "pet_name": "Bruno", "breed": "Labrador", "shop_name": "Test Pets"},
        ]),
        # _enquiry_block: click channels
        ("meta->>'channel'", [
            {"channel": "whatsapp", "cnt": 6},
            {"channel": "call", "cnt": 4},
            {"channel": "share_whatsapp", "cnt": 1},
        ]),
        # _daily_series: pet_enquiries
        ("AS cnt FROM pet_enquiries", [
            {"day": today, "cnt": 1},
        ]),
        # _top_pages
        ("GROUP BY page", [
            {"page": "pets", "views": 20, "unique_visitors": 10},
            {"page": "pet_detail", "views": 12, "unique_visitors": 8},
            {"page": "product_detail", "views": 6, "unique_visitors": 4},
            {"page": "home", "views": 2, "unique_visitors": 2},
        ]),
        # _top_pets
        ("FROM pet_listings", [
            {"id": 9, "pet_name": "Bruno", "breed": "Labrador", "species": "Dog",
             "views_count": 12, "enquiries": 3, "favorites": 2},
        ]),
        # _top_products
        ("FROM order_items", [
            {"product_name": "Drools Adult 20kg", "qty": 5, "revenue_inr": 9000},
        ]),
    ]


class SummaryTests(unittest.TestCase):
    def setUp(self):
        analytics._schema_ready = True
        self.addCleanup(analytics.reset_schema_cache)

    def test_summary_shape_and_math(self):
        cur = FakeCursor(_summary_rows())
        out = analytics.summary(cur, days=30)

        self.assertEqual(out["window_days"], 30)
        t = out["totals"]
        self.assertEqual(t["page_views"], {"today": 5, "d7": 13, "window": 40})
        self.assertEqual(t["unique_visitors"], {"today": 3, "d7": 12, "window": 20})
        self.assertEqual(t["orders"], {"today": 2, "window": 9})
        self.assertEqual(t["gmv_inr"], {"today": 1500.0, "window": 12000.0})
        self.assertEqual(t["pet_views"], {"today": 4, "window": 30})
        self.assertEqual(t["enquiries"], {"today": 1, "window": 7, "pending": 2})
        self.assertEqual(t["contact_clicks"], {"today": 2, "window": 11})
        self.assertEqual(t["add_to_cart"], {"window": 6})
        self.assertEqual(t["checkout_started"], {"window": 3})

        self.assertEqual(len(out["daily"]), 30)
        today_row = out["daily"][-1]
        self.assertEqual(today_row["page_views"], 5)
        self.assertEqual(today_row["unique_visitors"], 3)
        self.assertEqual(today_row["orders"], 2)
        self.assertEqual(today_row["gmv_inr"], 1500.0)
        self.assertEqual(today_row["pet_views"], 4)
        self.assertEqual(today_row["enquiries"], 1)
        self.assertEqual(today_row["add_to_cart"], 2)
        self.assertEqual(today_row["contact_clicks"], 2)
        yesterday_row = out["daily"][-2]
        self.assertEqual(yesterday_row["page_views"], 8)
        self.assertEqual(yesterday_row["orders"], 0)

        self.assertEqual(len(out["pages"]), 4)
        self.assertEqual(out["top_pets"][0]["pet_name"], "Bruno")
        self.assertEqual(out["top_products"][0]["qty"], 5)

        f = out["funnel"]
        self.assertEqual(f["unique_visitors"], 20)
        self.assertEqual(f["detail_views"], 18)  # pet_detail 12 + product_detail 6
        self.assertEqual(f["add_to_cart"], 6)
        self.assertEqual(f["checkout_started"], 3)
        self.assertEqual(f["orders"], 9)

        pf = out["pet_funnel"]
        self.assertEqual(pf["pet_detail_views"], 12)
        self.assertEqual(pf["contact_clicks"], 11)
        self.assertEqual(pf["enquiries"], 7)

        ed = out["enquiry_detail"]
        self.assertEqual(ed["by_status"], {"new": 3, "contacted": 2, "closed": 2})
        self.assertEqual(ed["by_shop"][0]["shop_name"], "Test Pets")
        self.assertEqual(ed["by_shop"][0]["pending"], 2)
        self.assertEqual(ed["recent"][0]["pet_name"], "Bruno")
        self.assertEqual(ed["click_channels"], {"whatsapp": 6, "call": 4, "share_whatsapp": 1})

    def test_days_clamped(self):
        cur = FakeCursor(_summary_rows())
        out = analytics.summary(cur, days=9999)
        self.assertEqual(out["window_days"], 365)
        out = analytics.summary(cur, days=0)
        self.assertEqual(out["window_days"], 1)


def _mock_db_ctx(cur):
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cur
    ctx = MagicMock()
    ctx.return_value.__enter__.return_value = conn
    return ctx, conn


class TrackEventEndpointTests(unittest.TestCase):
    def setUp(self):
        analytics._schema_ready = True
        self.addCleanup(analytics.reset_schema_cache)

    def test_rejects_unknown_event_type(self):
        cur = FakeCursor()
        ctx, conn = _mock_db_ctx(cur)
        with patch.object(analytics_router, "get_db", ctx):
            with self.assertRaises(HTTPException) as cm:
                analytics_router.track_event(
                    analytics_router.TrackEventBody(event_type="hack", path="/"), user=None
                )
        self.assertEqual(cm.exception.status_code, 422)

    def test_rejects_oversized_meta(self):
        cur = FakeCursor()
        ctx, conn = _mock_db_ctx(cur)
        with patch.object(analytics_router, "get_db", ctx):
            with self.assertRaises(HTTPException) as cm:
                analytics_router.track_event(
                    analytics_router.TrackEventBody(
                        event_type="page_view", path="/", meta={"blob": "x" * 5000}
                    ),
                    user=None,
                )
        self.assertEqual(cm.exception.status_code, 422)

    def test_guest_insert_uses_visitor_key(self):
        cur = FakeCursor()
        ctx, conn = _mock_db_ctx(cur)
        with patch.object(analytics_router, "get_db", ctx):
            res = analytics_router.track_event(
                analytics_router.TrackEventBody(
                    event_type="page_view", path="/pets", visitor_key="g_xyz"
                ),
                user=None,
            )
        self.assertEqual(res, {"ok": True})
        insert_params = next(p for s, p in cur.queries if "INSERT INTO site_events" in s)
        self.assertIsNone(insert_params[4])  # user_id
        self.assertEqual(insert_params[5], "g_xyz")  # visitor_key
        conn.commit.assert_called_once()

    def test_logged_in_user_drops_visitor_key(self):
        cur = FakeCursor()
        ctx, conn = _mock_db_ctx(cur)
        with patch.object(analytics_router, "get_db", ctx):
            analytics_router.track_event(
                analytics_router.TrackEventBody(
                    event_type="add_to_cart", path="/products/x", visitor_key="g_xyz"
                ),
                user={"id": 7, "role": "customer"},
            )
        insert_params = next(p for s, p in cur.queries if "INSERT INTO site_events" in s)
        self.assertEqual(insert_params[4], 7)  # user_id
        self.assertIsNone(insert_params[5])  # visitor_key ignored when authed

    def test_contact_click_accepted(self):
        cur = FakeCursor()
        ctx, conn = _mock_db_ctx(cur)
        with patch.object(analytics_router, "get_db", ctx):
            res = analytics_router.track_event(
                analytics_router.TrackEventBody(
                    event_type="contact_click",
                    path="/pets/lab/9",
                    meta={"listing_id": 9, "channel": "whatsapp"},
                ),
                user=None,
            )
        self.assertEqual(res, {"ok": True})
        insert_params = next(p for s, p in cur.queries if "INSERT INTO site_events" in s)
        self.assertEqual(insert_params[0], "contact_click")
        self.assertEqual(insert_params[2], "pet_detail")

    def test_non_root_path_normalized(self):
        cur = FakeCursor()
        ctx, conn = _mock_db_ctx(cur)
        with patch.object(analytics_router, "get_db", ctx):
            analytics_router.track_event(
                analytics_router.TrackEventBody(event_type="page_view", path="https://evil.example/x"),
                user=None,
            )
        insert_params = next(p for s, p in cur.queries if "INSERT INTO site_events" in s)
        self.assertEqual(insert_params[3], "/")


@unittest.skipUnless(
    os.getenv("ANALYTICS_DB_TESTS") == "1",
    "Set ANALYTICS_DB_TESTS=1 and DATABASE_URL (disposable DB) for integration tests",
)
class PostgresIntegrationTests(unittest.TestCase):
    def test_record_and_read_back(self):
        import psycopg
        from app.config import DATABASE_URL

        analytics.reset_schema_cache()
        with psycopg.connect(DATABASE_URL) as conn:
            try:
                with conn.cursor() as cur:
                    analytics.record_event(
                        cur,
                        event_type="page_view",
                        path="/pets/test/1",
                        visitor_key="g_itest",
                    )
                    analytics.record_event(
                        cur,
                        event_type="page_view",
                        path="/products",
                        visitor_key="g_itest",
                    )
                    cur.execute(
                        "SELECT page, COUNT(*) AS c FROM site_events "
                        "WHERE visitor_key = 'g_itest' GROUP BY page"
                    )
                    rows = {r["page"] if isinstance(r, dict) else r[0]: (r["c"] if isinstance(r, dict) else r[1]) for r in cur.fetchall()}
                    self.assertEqual(rows.get("pet_detail"), 1)
                    self.assertEqual(rows.get("products"), 1)
                conn.rollback()  # leave the disposable DB clean
            finally:
                analytics.reset_schema_cache()


if __name__ == "__main__":
    unittest.main()
