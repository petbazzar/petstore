import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.routers import storefront

DATABASE_DIR = Path(__file__).resolve().parents[1] / "database"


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


def listing_row(**overrides):
    row = {
        "id": 11,
        "shop_id": 42,
        "variant_id": 21,
        "variant_label": "1 kg",
        "product_name": "Test Kibble",
        "image_url": None,
        "shop_name": "Test Pets",
        "latitude": 9.93,
        "longitude": 78.12,
        "max_delivery_km": 12.0,
        "free_delivery_above_inr": 1500,
        "price_inr": 499,
        "stock_qty": 10,
        "is_active": True,
    }
    row.update(overrides)
    return row


class OrderDeliveryLocationTests(unittest.TestCase):
    """The pinned/GPS coordinates captured at checkout must be persisted on the
    order so the shop can share an exact delivery pin with their team."""

    def _place_order(self):
        order_row = {"id": 7, "order_number": "PB-2026-1234"}
        db, conn, cur = mock_db(fetchone=[listing_row(), order_row])
        body = storefront.CheckoutRequest(
            items=[storefront.CartItemIn(listing_id=11, quantity=2)],
            delivery_address="12, 4th Cross St",
            delivery_locality="Anna Nagar",
            delivery_pincode="625020",
            customer_phone="+919876543210",
            lat=9.9412,
            lng=78.1345,
            notes="",
        )
        svc = MagicMock(return_value={"deliverable": True, "distance_km": 2.0, "delivery_fee_inr": 0})
        with (
            patch.object(storefront, "get_db", db),
            patch.object(storefront, "ensure_location_tables"),
            patch.object(storefront, "serviceability_by_id", svc),
        ):
            result = storefront.create_cod_order(body, user={"id": 5, "role": "customer"})
        return result, cur, svc

    def test_checkout_persists_delivery_coordinates(self):
        result, cur, _ = self._place_order()
        self.assertEqual(len(result["orders"]), 1)
        insert_calls = [
            c for c in cur.execute.call_args_list if "INSERT INTO orders" in c.args[0]
        ]
        self.assertEqual(len(insert_calls), 1)
        sql, params = insert_calls[0].args
        self.assertIn("delivery_lat", sql)
        self.assertIn("delivery_lng", sql)
        self.assertIn(9.9412, params)
        self.assertIn(78.1345, params)

    def test_checkout_passes_coordinates_to_serviceability(self):
        _, _, svc = self._place_order()
        svc.assert_called_once()
        args = svc.call_args.args
        self.assertEqual(args[2], 9.9412)  # lat
        self.assertEqual(args[3], 78.1345)  # lng
        self.assertEqual(args[4], "625020")  # pincode

    def test_schema_and_migration_declare_columns(self):
        schema = (DATABASE_DIR / "schema.sql").read_text(encoding="utf-8")
        self.assertIn("delivery_lat DOUBLE PRECISION", schema)
        self.assertIn("delivery_lng DOUBLE PRECISION", schema)
        migration = (DATABASE_DIR / "migrations/008_order_delivery_location.sql").read_text(encoding="utf-8")
        self.assertIn("ADD COLUMN IF NOT EXISTS delivery_lat", migration)
        self.assertIn("ADD COLUMN IF NOT EXISTS delivery_lng", migration)

    def test_lazy_ensure_covers_order_columns(self):
        from app.services import tables

        ddl = "\n".join(tables._CORE_DDL)
        self.assertIn("ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_lat", ddl)
        self.assertIn("ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_lng", ddl)


if __name__ == "__main__":
    unittest.main()
