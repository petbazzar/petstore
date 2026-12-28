"""Event fan-out (`app.services.events`): in-process subscribe/publish plus
the pg_notify() SQL used by mutation sites, and the /metrics endpoints.

Pure unit tests — no database or network required. DB access inside the
endpoints is mocked the same way as the other router tests.
"""
import asyncio
import threading
import unittest
from unittest.mock import MagicMock, patch

from app.services import events


def reset_broker():
    events._loop = None
    events._subscribers.clear()


class BrokerTests(unittest.TestCase):
    def setUp(self):
        reset_broker()

    def tearDown(self):
        reset_broker()

    def test_publish_with_no_subscribers_is_noop(self):
        events.publish(events.shop_topic(1))
        events.publish(events.ADMIN_TOPIC)
        events.publish(events.user_topic(7))

    def test_subscribed_queue_receives_event(self):
        async def run():
            q = events.subscribe(events.shop_topic(42))
            events.publish(events.shop_topic(42))
            self.assertEqual(await asyncio.wait_for(q.get(), 1), "metrics")

        asyncio.run(run())

    def test_publish_from_listen_thread_reaches_queue(self):
        async def run():
            q = events.subscribe(events.shop_topic(5))
            threading.Thread(
                target=lambda: events.publish(events.shop_topic(5)), daemon=True
            ).start()
            self.assertEqual(await asyncio.wait_for(q.get(), 2), "metrics")

        asyncio.run(run())

    def test_dispatch_routes_notify_payload(self):
        async def run():
            q = events.subscribe(events.shop_topic(9))
            events.dispatch("shop:9|metrics")
            self.assertEqual(await asyncio.wait_for(q.get(), 1), "metrics")

        asyncio.run(run())

    def test_dispatch_defaults_event_name(self):
        async def run():
            q = events.subscribe(events.user_topic(3))
            events.dispatch("user:3")
            self.assertEqual(await asyncio.wait_for(q.get(), 1), "metrics")

        asyncio.run(run())

    def test_other_topics_not_notified(self):
        async def run():
            q = events.subscribe(events.shop_topic(1))
            events.publish(events.shop_topic(2))
            events.publish(events.ADMIN_TOPIC)
            with self.assertRaises(asyncio.TimeoutError):
                await asyncio.wait_for(q.get(), 0.05)

        asyncio.run(run())

    def test_unsubscribe_stops_delivery(self):
        async def run():
            topic = events.shop_topic(9)
            q = events.subscribe(topic)
            events.unsubscribe(topic, q)
            events.publish(topic)
            with self.assertRaises(asyncio.TimeoutError):
                await asyncio.wait_for(q.get(), 0.05)
            self.assertNotIn(topic, events._subscribers)

        asyncio.run(run())

    def test_full_queue_coalesces(self):
        async def run():
            q = events.subscribe(events.ADMIN_TOPIC)
            for _ in range(50):  # more than maxsize=16
                events._offer(q, "metrics")
            self.assertEqual(q.qsize(), 16)

        asyncio.run(run())

    def test_custom_event_names_pass_through(self):
        async def run():
            q = events.subscribe(events.user_topic(3))
            events.publish(events.user_topic(3), event="orders")
            self.assertEqual(await asyncio.wait_for(q.get(), 1), "orders")

        asyncio.run(run())


class NotifyTests(unittest.TestCase):
    def test_notify_issues_pg_notify_inside_txn(self):
        cur = MagicMock()
        events.notify(cur, events.shop_topic(42))
        cur.execute.assert_called_once_with(
            "SELECT pg_notify(%s, %s)", (events.CHANNEL, "shop:42|metrics")
        )

    def test_notify_custom_event(self):
        cur = MagicMock()
        events.notify(cur, events.user_topic(7), event="orders")
        cur.execute.assert_called_once_with(
            "SELECT pg_notify(%s, %s)", (events.CHANNEL, "user:7|orders")
        )


OWNER = {"id": 1, "role": "shop_owner", "full_name": "Test Owner"}
ADMIN = {"id": 2, "role": "admin", "full_name": "Test Admin"}
SHOP_ROW = {"id": 42, "owner_user_id": 1, "name": "Test Pets"}


def mock_db(fetchone=None, fetchall=None):
    conn = MagicMock()
    cur = conn.cursor.return_value.__enter__.return_value
    if isinstance(fetchone, list):
        cur.fetchone.side_effect = fetchone
    else:
        cur.fetchone.side_effect = [fetchone] if fetchone else []
    cur.fetchall.return_value = fetchall or []
    ctx = MagicMock()
    ctx.return_value.__enter__.return_value = conn
    return ctx, conn, cur


class ShopMetricsEndpointTests(unittest.TestCase):
    """GET /api/shop/metrics returns the same dict shape as dashboard.metrics."""

    def test_metrics_matches_dashboard_shape(self):
        from app.routers import shop as shop_router

        # fetchone order: _get_owner_shop, then inside _badge_metrics:
        # active_listings, low_stock, order_stats, pending_orders, pending_custom,
        # seen row, new_pet_enquiries, breed_request_updates, pet_review_updates
        fetchone = [
            SHOP_ROW,
            {"cnt": 3},
            {"cnt": 1},
            {"cnt": 10, "revenue": 5000},
            {"cnt": 2},
            {"cnt": 0},
            {"pet_listing_seen_at": None, "breed_request_seen_at": None},
            {"cnt": 4},
            {"cnt": 1},
            {"cnt": 2},
        ]
        ctx, conn, cur = mock_db(fetchone=fetchone)
        with patch.object(shop_router, "get_db", ctx), patch.object(
            shop_router, "ensure_pet_notification_schema", lambda c: None
        ):
            out = shop_router.shop_metrics(user=OWNER)
        self.assertEqual(out["pending_orders"], 2)
        self.assertEqual(out["new_pet_enquiries"], 4)
        self.assertEqual(out["breed_request_updates"], 1)
        self.assertEqual(out["pet_review_updates"], 2)
        self.assertEqual(out["total_revenue_inr"], 5000.0)


class AdminMetricsEndpointTests(unittest.TestCase):
    def test_metrics_shape(self):
        from app.routers import admin as admin_router

        fetchone = [
            {"cnt": 5},
            {"cnt": 9},
            {"cnt": 2},
            {"cnt": 1},
            {"cnt": 20, "gmv": 40000},
            {"cnt": 33},
        ]
        ctx, conn, cur = mock_db(fetchone=fetchone)
        with patch.object(admin_router, "get_db", ctx):
            out = admin_router.admin_metrics(user=ADMIN)
        self.assertEqual(
            out,
            {
                "master_products": 5,
                "product_variants": 9,
                "approved_shops": 2,
                "pending_approvals": 1,
                "total_orders": 20,
                "platform_gmv_inr": 40000.0,
                "total_customers": 33,
            },
        )


if __name__ == "__main__":
    unittest.main()
