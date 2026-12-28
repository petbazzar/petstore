import os
import unittest
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from fastapi import HTTPException

from app.routers import storefront
from app.services import tables

DATABASE_DIR = Path(__file__).resolve().parents[1] / "database"


def mock_db(fetchone=None):
    conn = MagicMock()
    cur = conn.cursor.return_value.__enter__.return_value
    if isinstance(fetchone, list):
        cur.fetchone.side_effect = fetchone
    else:
        cur.fetchone.side_effect = [fetchone] if fetchone else []
    ctx = MagicMock()
    ctx.return_value.__enter__.return_value = conn
    return ctx, conn, cur


def order_row(**overrides):
    row = {
        "id": 7,
        "order_number": "PB-2026-1234",
        "customer_id": 5,
        "shop_id": 42,
        "status": "placed",
        "subtotal_inr": 600,
        "delivery_charge_inr": 40,
        "total_inr": 640,
        "distance_km": 2.0,
        "delivery_address": "12, 4th Cross St",
        "delivery_locality": "Anna Nagar",
        "delivery_pincode": "625020",
        "delivery_lat": 9.9412,
        "delivery_lng": 78.1345,
        "customer_phone": "919000000001",
        "item_cancellation_version": 0,
    }
    row.update(overrides)
    return row


def delivery_body(**overrides):
    fields = {
        "delivery_address": "45, New Layout",
        "delivery_locality": "SS Colony",
        "delivery_pincode": "625010",
        "lat": 9.9162,
        "lng": 78.1045,
    }
    fields.update(overrides)
    return storefront.OrderDeliveryUpdate(**fields)


class DeliveryUpdateValidationTests(unittest.TestCase):
    """Pure preflight checks — no DB."""

    def test_rejects_past_confirmed_status(self):
        for status in ("packed", "out_for_delivery", "delivered", "cancelled"):
            with self.subTest(status=status), self.assertRaises(HTTPException) as failure:
                storefront.validate_delivery_update(delivery_body(), order_row(status=status))
            self.assertEqual(failure.exception.status_code, 409)

    def test_allows_placed_and_confirmed(self):
        for status in ("placed", "confirmed"):
            cleaned = storefront.validate_delivery_update(delivery_body(), order_row(status=status))
            self.assertEqual(cleaned["address"], "45, New Layout")

    def test_stale_version_rejected(self):
        body = delivery_body(expected_item_cancellation_version=0)
        with self.assertRaises(HTTPException) as failure:
            storefront.validate_delivery_update(body, order_row(item_cancellation_version=2))
        self.assertEqual(failure.exception.status_code, 409)

    def test_matching_version_accepted(self):
        body = delivery_body(expected_item_cancellation_version=3)
        cleaned = storefront.validate_delivery_update(body, order_row(item_cancellation_version=3))
        self.assertEqual(cleaned["locality"], "SS Colony")

    def test_rejects_bad_coordinates_and_blank_fields(self):
        for kwargs in (
            {"lat": 91},
            {"lng": -181},
            {"delivery_address": "   "},
            {"delivery_locality": ""},
            {"customer_phone": "  "},
        ):
            with self.subTest(**kwargs), self.assertRaises(HTTPException) as failure:
                storefront.validate_delivery_update(delivery_body(**kwargs), order_row())
            self.assertEqual(failure.exception.status_code, 400)


class UpdateOrderDeliveryTests(unittest.TestCase):
    """Mocked-DB handler tests."""

    def _run(self, body=None, order=None, svc=None):
        updated = {**(order or order_row()), "delivery_address": "45, New Layout"}
        db, conn, cur = mock_db(fetchone=[order if order is not None else order_row(), updated])
        svc = svc or MagicMock(
            return_value={"deliverable": True, "distance_km": 4.5, "delivery_fee_inr": 60}
        )
        with (
            patch.object(storefront, "get_db", db),
            patch.object(storefront, "ensure_location_tables"),
            patch.object(storefront, "serviceability_by_id", svc),
        ):
            result = storefront.update_order_delivery(
                7, body or delivery_body(), user={"id": 5, "role": "customer"}
            )
        return result, cur, svc

    def test_not_found_for_other_customers_order(self):
        db, conn, cur = mock_db(fetchone=[None])
        with (
            patch.object(storefront, "get_db", db),
            patch.object(storefront, "ensure_location_tables"),
            self.assertRaises(HTTPException) as failure,
        ):
            storefront.update_order_delivery(7, delivery_body(), user={"id": 9, "role": "customer"})
        self.assertEqual(failure.exception.status_code, 404)

    def test_undeliverable_pin_rejected_without_update(self):
        svc = MagicMock(return_value={"deliverable": False, "reason": "Outside delivery radius"})
        db, conn, cur = mock_db(fetchone=order_row())
        with (
            patch.object(storefront, "get_db", db),
            patch.object(storefront, "ensure_location_tables"),
            patch.object(storefront, "serviceability_by_id", svc),
            self.assertRaises(HTTPException) as failure,
        ):
            storefront.update_order_delivery(7, delivery_body(), user={"id": 5, "role": "customer"})
        self.assertEqual(failure.exception.status_code, 400)
        updates = [c for c in cur.execute.call_args_list if "UPDATE orders" in c.args[0]]
        self.assertEqual(updates, [])

    def test_recomputes_fee_total_distance_and_audits(self):
        result, cur, svc = self._run()
        svc.assert_called_once()
        args = svc.call_args.args
        self.assertEqual((args[1], args[2], args[3], args[4]), (42, 9.9162, 78.1045, "625010"))
        update_calls = [c for c in cur.execute.call_args_list if "UPDATE orders" in c.args[0]]
        self.assertEqual(len(update_calls), 1)
        sql, params = update_calls[0].args
        self.assertIn("delivery_change_count = delivery_change_count + 1", sql)
        self.assertIn("delivery_updated_at = NOW()", sql)
        self.assertIn("delivery_change_log = delivery_change_log || %s::jsonb", sql)
        self.assertIn("item_cancellation_version = item_cancellation_version + 1", sql)
        self.assertIn(4.5, params)   # distance_km
        self.assertIn(60.0, params)  # new fee
        self.assertIn(660.0, params) # subtotal 600 + fee 60
        self.assertEqual(result["fee_change_inr"], 20.0)
        self.assertEqual(result["previous_delivery"]["delivery_charge_inr"], 40.0)

    def test_phone_kept_when_omitted(self):
        result, cur, _ = self._run()
        update_calls = [c for c in cur.execute.call_args_list if "UPDATE orders" in c.args[0]]
        self.assertIn("customer_phone = COALESCE(%s, customer_phone)", update_calls[0].args[0])
        self.assertIn(None, update_calls[0].args[1])


class DeliveryChangeSchemaTests(unittest.TestCase):
    def test_migration_and_lazy_ddl_cover_audit_columns(self):
        migration = (DATABASE_DIR / "migrations/009_order_delivery_change_log.sql").read_text(encoding="utf-8")
        ddl = "\n".join(tables._CORE_DDL)
        for column in ("delivery_change_count", "delivery_updated_at", "delivery_change_log"):
            self.assertIn(f"ADD COLUMN IF NOT EXISTS {column}", migration)
            self.assertIn(f"ADD COLUMN IF NOT EXISTS {column}", ddl)


@unittest.skipUnless(os.getenv("DELIVERY_DB_TESTS") == "1", "Set DELIVERY_DB_TESTS=1 and DATABASE_URL for isolated PostgreSQL tests")
class OrderDeliveryChangeDbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import psycopg
        from psycopg import sql
        from psycopg.rows import dict_row

        cls._sql = sql
        cls.database_url = os.environ["DATABASE_URL"]
        schema_name = f"delivery_test_{uuid4().hex}"
        cls.schema = sql.Identifier(schema_name)
        cls.shadow_schema = sql.Identifier(f"{schema_name}_shadow")
        for name, value in (("_ensured", False), ("_postgis", None)):
            patcher = patch.object(tables, name, value)
            patcher.start()
            cls.addClassCleanup(patcher.stop)
        database_dir = DATABASE_DIR
        with psycopg.connect(cls.database_url) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(cls.schema))
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(cls.shadow_schema))
            conn.execute(sql.SQL("CREATE TABLE {}.shops (geog INT)").format(cls.shadow_schema))
            conn.execute(sql.SQL("CREATE TABLE {}.customer_addresses (geog INT)").format(cls.shadow_schema))
            conn.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(cls.schema))
            conn.execute((database_dir / "schema.sql").read_text(encoding="utf-8"))
            for col in ("delivery_change_count", "delivery_updated_at", "delivery_change_log"):
                conn.execute(f"ALTER TABLE orders DROP COLUMN IF EXISTS {col}")
        cls.addClassCleanup(cls.drop_schema)
        with cls.database() as conn:
            migration = (database_dir / "migrations/009_order_delivery_change_log.sql").read_text(encoding="utf-8")
            conn.execute(migration)
            conn.execute(migration)

    @classmethod
    def drop_schema(cls):
        import psycopg

        with psycopg.connect(cls.database_url) as conn:
            conn.execute(cls._sql.SQL("DROP SCHEMA {}, {} CASCADE").format(cls.schema, cls.shadow_schema))

    @classmethod
    @contextmanager
    def database(cls):
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(cls.database_url, row_factory=dict_row) as conn:
            conn.execute(cls._sql.SQL("SET search_path TO {}, {}, public").format(cls.schema, cls.shadow_schema))
            yield conn

    def setUp(self):
        for router in (storefront,):
            patcher = patch.object(router, "get_db", self.database)
            patcher.start()
            self.addCleanup(patcher.stop)
        tag = uuid4().hex
        with self.database() as conn:
            self.customer = conn.execute(
                "INSERT INTO users (email, full_name, password_hash, role) VALUES (%s, 'Cust', '', 'customer') RETURNING id, role",
                (f"cust-{tag}@example.test",),
            ).fetchone()
            owner = conn.execute(
                "INSERT INTO users (email, full_name, password_hash, role) VALUES (%s, 'Owner', '', 'shop_owner') RETURNING id",
                (f"owner-{tag}@example.test",),
            ).fetchone()
            self.shop_id = conn.execute(
                """
                INSERT INTO shops (owner_user_id, name, slug, address, locality, pincode, latitude, longitude)
                VALUES (%s, 'Test Shop', %s, 'Addr', 'Madurai', '625020', 9.9252, 78.1490) RETURNING id
                """,
                (owner["id"], f"shop-{tag}"),
            ).fetchone()["id"]
            conn.execute("INSERT INTO shop_delivery_settings (shop_id) VALUES (%s)", (self.shop_id,))
            self.order = conn.execute(
                """
                INSERT INTO orders
                    (order_number, customer_id, shop_id, status, payment_method, subtotal_inr,
                     delivery_charge_inr, total_inr, distance_km, delivery_address, delivery_locality,
                     delivery_pincode, delivery_lat, delivery_lng, customer_phone)
                VALUES (%s, %s, %s, 'placed', 'COD', 500, 40, 540, 2.0,
                        'Old Addr', 'Anna Nagar', '625020', 9.9412, 78.1345, '919000000001')
                RETURNING *
                """,
                (f"PB-T-{tag[:8]}", self.customer["id"], self.shop_id),
            ).fetchone()

    def test_updates_delivery_fields_and_writes_audit(self):
        res = storefront.update_order_delivery(
            self.order["id"],
            delivery_body(customer_phone="919111222333"),
            user=self.customer,
        )
        updated = res["order"]
        self.assertEqual(updated["delivery_address"], "45, New Layout")
        self.assertEqual(updated["delivery_locality"], "SS Colony")
        self.assertEqual((updated["delivery_lat"], updated["delivery_lng"]), (9.9162, 78.1045))
        self.assertEqual(updated["customer_phone"], "919111222333")
        self.assertEqual(updated["delivery_change_count"], 1)
        self.assertIsNotNone(updated["delivery_updated_at"])
        self.assertEqual(updated["item_cancellation_version"], self.order["item_cancellation_version"] + 1)
        self.assertEqual(len(updated["delivery_change_log"]), 1)
        self.assertEqual(updated["delivery_change_log"][0]["old"]["delivery_address"], "Old Addr")
        # Fee recomputed by the real serviceability engine for this shop.
        self.assertEqual(updated["total_inr"], updated["subtotal_inr"] + updated["delivery_charge_inr"])

    def test_locked_after_packing_and_scoped_to_owner(self):
        with self.database() as conn:
            conn.execute("UPDATE orders SET status = 'packed' WHERE id = %s", (self.order["id"],))
        with self.assertRaises(HTTPException) as failure:
            storefront.update_order_delivery(self.order["id"], delivery_body(), user=self.customer)
        self.assertEqual(failure.exception.status_code, 409)
        with self.assertRaises(HTTPException) as failure:
            storefront.update_order_delivery(self.order["id"], delivery_body(), user={"id": 999999, "role": "customer"})
        self.assertEqual(failure.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
