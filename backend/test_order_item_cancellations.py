import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

import psycopg
from fastapi import HTTPException
from psycopg import sql
from psycopg.rows import dict_row
from pydantic import ValidationError

from app.routers import shop, storefront
from app.services import tables


class CancellationRequestTests(unittest.TestCase):
    def test_rejects_invalid_quantities_and_versions(self):
        for quantity, version in ((0, 0), (-1, 0), (1.5, 0), (True, 0), (1, -1), (1, None)):
            with self.subTest(quantity=quantity, version=version), self.assertRaises(ValidationError):
                shop.OrderItemCancellation(quantity=quantity, expected_item_cancellation_version=version)


@unittest.skipUnless(os.getenv("COD_DB_TESTS") == "1", "Set COD_DB_TESTS=1 and DATABASE_URL for isolated PostgreSQL tests")
class OrderItemCancellationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_url = os.environ["DATABASE_URL"]
        schema_name = f"cod_test_{uuid4().hex}"
        cls.schema = sql.Identifier(schema_name)
        cls.shadow_schema = sql.Identifier(f"{schema_name}_shadow")
        for name, value in (("_ensured", False), ("_postgis", None)):
            patcher = patch.object(tables, name, value)
            patcher.start()
            cls.addClassCleanup(patcher.stop)
        database_dir = Path(__file__).resolve().parents[1] / "database"
        with psycopg.connect(cls.database_url) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(cls.schema))
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(cls.shadow_schema))
            conn.execute(sql.SQL("CREATE TABLE {}.shops (geog INT)").format(cls.shadow_schema))
            conn.execute(sql.SQL("CREATE TABLE {}.customer_addresses (geog INT)").format(cls.shadow_schema))
            conn.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(cls.schema))
            conn.execute((database_dir / "schema.sql").read_text(encoding="utf-8"))
            conn.execute("DROP TABLE order_item_cancellations")
            conn.execute("ALTER TABLE orders DROP COLUMN item_cancellation_version")
        cls.addClassCleanup(cls.drop_schema)
        with cls.database() as conn:
            migration = (database_dir / "migrations/004_order_item_cancellations.sql").read_text(encoding="utf-8")
            conn.execute(migration)
            conn.execute(migration)

    @classmethod
    def drop_schema(cls):
        with psycopg.connect(cls.database_url) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {}, {} CASCADE").format(cls.schema, cls.shadow_schema))

    @classmethod
    @contextmanager
    def database(cls):
        with psycopg.connect(cls.database_url, row_factory=dict_row) as conn:
            conn.execute(sql.SQL("SET search_path TO {}, {}, public").format(cls.schema, cls.shadow_schema))
            yield conn

    def setUp(self):
        for router in (shop, storefront):
            patcher = patch.object(router, "get_db", self.database)
            patcher.start()
            self.addCleanup(patcher.stop)
        tag = uuid4().hex
        with self.database() as conn:
            self.customer = self.make_user(conn, tag, "customer")
            self.owner = self.make_user(conn, tag, "shop_owner")
            self.other_owner = self.make_user(conn, tag + "-other", "shop_owner")
            for user in (self.owner, self.other_owner):
                shop_row = conn.execute(
                    """
                    INSERT INTO shops (owner_user_id, name, slug, address, locality, pincode, latitude, longitude)
                    VALUES (%s, 'Test Shop', %s, 'Test Address', 'Madurai', '625020', 9.9252, 78.1490) RETURNING id
                    """,
                    (user["id"], str(user["id"])),
                ).fetchone()
                if user == self.owner:
                    self.shop_id = shop_row["id"]
            conn.execute("INSERT INTO shop_delivery_settings (shop_id, min_order_inr) VALUES (%s, 250)", (self.shop_id,))
            self.listing_ids = []
            for index, price in enumerate(("50.25", "120.00")):
                slug = f"{tag}-{index}"
                product = conn.execute(
                    """
                    INSERT INTO master_products (name, slug, description, image_url)
                    VALUES ('Test Food', %s, '', '/images/default.jpg') RETURNING id
                    """,
                    (slug,),
                ).fetchone()
                variant = conn.execute(
                    "INSERT INTO product_variants (master_product_id, sku, label, mrp_inr) VALUES (%s, %s, 'Pack', 150) RETURNING id",
                    (product["id"], slug),
                ).fetchone()
                listing = conn.execute(
                    "INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty) VALUES (%s, %s, %s, 9) RETURNING id",
                    (self.shop_id, variant["id"], price),
                ).fetchone()
                self.listing_ids.append(listing["id"])
        number = patch.object(storefront.random, "randint", return_value=1000 + self.customer["id"])
        number.start()
        self.addCleanup(number.stop)

    def make_user(self, conn, tag, role):
        return conn.execute(
            "INSERT INTO users (email, full_name, password_hash, role) VALUES (%s, 'Test User', '', %s) RETURNING id, role",
            (f"{role}-{tag}@example.test", role),
        ).fetchone()

    def place(self, entries=None):
        if entries is None:
            entries = list(zip(self.listing_ids, (5, 1)))
        body = storefront.CheckoutRequest(
            items=[storefront.CartItemIn(listing_id=listing_id, quantity=qty) for listing_id, qty in entries],
            delivery_address="Test Address", delivery_locality="Madurai", delivery_pincode="625020", customer_phone="12345",
            lat=9.93, lng=78.12,
        )
        return storefront.create_cod_order(body, self.customer)["orders"][0]

    def customer_order(self):
        return storefront.my_orders(page=1, page_size=8, user=self.customer)["orders"][0]

    def cancel(self, order_id, item_id, quantity, version=0, user=None):
        body = shop.OrderItemCancellation(quantity=quantity, expected_item_cancellation_version=version)
        return shop.cancel_unavailable_order_item(order_id, item_id, body, user or self.owner)["order"]

    def test_checkout_provisions_geography_in_the_order_schema(self):
        self.place()
        with self.database() as conn:
            geog = conn.execute(
                """
                SELECT to_regprocedure('postgis_version()') IS NOT NULL AS postgis,
                       EXISTS (
                           SELECT 1 FROM pg_attribute WHERE attrelid = 'shops'::regclass
                               AND attname = 'geog' AND NOT attisdropped
                       ) AS shop_column,
                       EXISTS (
                           SELECT 1 FROM pg_attribute WHERE attrelid = 'customer_addresses'::regclass
                               AND attname = 'geog' AND NOT attisdropped
                       ) AS address_column,
                       EXISTS (
                           SELECT 1 FROM pg_index JOIN pg_class ON oid = indexrelid
                           WHERE indrelid = 'shops'::regclass AND relname = 'idx_shops_geog'
                       ) AS shop_index
                """
            ).fetchone()
        self.assertEqual(geog["shop_column"], geog["postgis"])
        self.assertEqual(geog["address_column"], geog["postgis"])
        self.assertEqual(geog["shop_index"], geog["postgis"])

    def test_removes_one_full_line_below_minimum_without_changing_delivery_fee(self):
        order = self.place()
        item = self.customer_order()["items"][0]
        revised = self.cancel(order["id"], item["id"], 5)
        self.assertEqual((revised["status"], revised["subtotal_inr"], revised["delivery_charge_inr"], revised["total_inr"]),
                         ("placed", Decimal("120"), Decimal("40"), Decimal("160")))
        customer_items = self.customer_order()["items"]
        shop_items = shop.shop_orders(page=1, page_size=10, user=self.owner)["orders"][0]["items"]
        self.assertEqual(customer_items, shop_items)
        removed, retained = customer_items
        self.assertEqual((removed["quantity"], removed["cancelled_quantity"], removed["remaining_quantity"]), (5, 5, 0))
        self.assertEqual(retained["remaining_quantity"], 1)
        self.assertEqual(removed["cancellations"][0]["reason"], "unavailable_stock")
        self.assertEqual(removed["cancellations"][0]["item_deduction_inr"], 251.25)
        self.assertTrue(removed["cancellations"][0]["created_at"])
        self.assertNotIn("created_by", removed["cancellations"][0])
        with self.database() as conn:
            audit = conn.execute("SELECT created_by FROM order_item_cancellations WHERE order_item_id = %s", (item["id"],)).fetchone()
            movement = conn.execute(
                """
                SELECT change_qty, previous_qty, new_qty, created_by FROM stock_movements
                WHERE shop_listing_id = %s AND reason = 'order_item_unavailable'
                """,
                (self.listing_ids[0],),
            ).fetchone()
            stocks = conn.execute("SELECT stock_qty FROM shop_listings WHERE shop_id = %s ORDER BY id", (self.shop_id,)).fetchall()
        self.assertEqual(audit["created_by"], self.owner["id"])
        self.assertEqual(movement, {"change_qty": -4, "previous_qty": 4, "new_qty": 0, "created_by": self.owner["id"]})
        self.assertEqual(stocks, [{"stock_qty": 0}, {"stock_qty": 8}])

    def test_partial_quantity_preserves_original_and_duplicate_does_not_mutate(self):
        order = self.place()
        item = self.customer_order()["items"][0]
        revised = self.cancel(order["id"], item["id"], 1)
        self.assertEqual(revised["total_inr"], Decimal("361.00"))
        with self.assertRaises(HTTPException) as failure:
            self.cancel(order["id"], item["id"], 1)
        self.assertEqual(failure.exception.status_code, 409)
        with self.assertRaises(HTTPException) as failure:
            self.cancel(order["id"], item["id"], 5, version=1)
        self.assertEqual(failure.exception.status_code, 409)
        current = self.customer_order()["items"][0]
        self.assertEqual((current["quantity"], current["remaining_quantity"], current["remaining_line_total_inr"]), (5, 4, 201))
        self.assertEqual(len(current["cancellations"]), 1)

    def test_all_cancelled_waives_delivery_and_cannot_reopen(self):
        order = self.place()
        first, second = self.customer_order()["items"]
        self.cancel(order["id"], first["id"], 5)
        revised = self.cancel(order["id"], second["id"], 1, version=1)
        self.assertEqual((revised["status"], revised["subtotal_inr"], revised["delivery_charge_inr"], revised["total_inr"]),
                         ("cancelled", Decimal(0), Decimal(0), Decimal(0)))
        self.assertEqual(self.customer_order()["items"][1]["cancellations"][0]["delivery_charge_waived_inr"], 40)
        with self.assertRaises(HTTPException) as failure:
            shop.update_order_status(order["id"], shop.OrderStatusUpdate(status="confirmed"), self.owner)
        self.assertEqual(failure.exception.status_code, 409)

    def test_wrong_shop_or_item_and_post_dispatch_are_rejected(self):
        order = self.place()
        item = self.customer_order()["items"][0]
        with self.assertRaises(HTTPException) as failure:
            self.cancel(order["id"], item["id"], 1, user=self.other_owner)
        self.assertEqual(failure.exception.status_code, 404)
        with self.assertRaises(HTTPException) as failure:
            self.cancel(order["id"], 0, 1)
        self.assertEqual(failure.exception.status_code, 404)
        for status in ("confirmed", "packed", "out_for_delivery", "delivered"):
            shop.update_order_status(order["id"], shop.OrderStatusUpdate(status=status), self.owner)
            if status in ("out_for_delivery", "delivered"):
                with self.assertRaises(HTTPException) as failure:
                    self.cancel(order["id"], item["id"], 1)
                self.assertEqual(failure.exception.status_code, 409)
        with self.assertRaises(HTTPException) as failure:
            shop.update_order_status(order["id"], shop.OrderStatusUpdate(status="packed"), self.owner)
        self.assertEqual(failure.exception.status_code, 409)

    def test_competing_updates_from_same_snapshot_only_apply_once(self):
        order = self.place()
        first, second = self.customer_order()["items"]
        ready = Barrier(2, timeout=10)

        def attempt(item_id):
            ready.wait()
            try:
                self.cancel(order["id"], item_id, 1)
                return 200
            except HTTPException as error:
                return error.status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(sorted(executor.map(attempt, (first["id"], second["id"]))), [200, 409])
        current = self.customer_order()
        self.assertEqual(current["item_cancellation_version"], 1)
        self.assertEqual(sum(it["cancelled_quantity"] for it in current["items"]), 1)
        with self.assertRaises(HTTPException) as failure:
            shop.update_order_status(order["id"], shop.OrderStatusUpdate(status="confirmed", expected_item_cancellation_version=0), self.owner)
        self.assertEqual(failure.exception.status_code, 409)

    def test_duplicate_checkout_lines_cannot_exceed_stock_or_reveal_exact_count(self):
        listing_id = self.listing_ids[0]
        with self.assertRaises(HTTPException) as failure:
            self.place([(listing_id, 5), (listing_id, 5)])
        self.assertEqual(failure.exception.status_code, 400)
        self.assertIn("requested quantity", failure.exception.detail)
        self.assertNotIn("units left", failure.exception.detail)
