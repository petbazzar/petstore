import os
import unittest
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

from app.services import serviceability, delivery_config, discovery
from app.services.serviceability import check_serviceability, serviceability_by_id
from app.services import addresses as address_svc


SHOP = {
    "id": 7, "name": "Paws & Claws", "status": "approved",
    "latitude": 9.9252, "longitude": 78.1490,
    "max_delivery_km": 5.0, "free_delivery_above_inr": 0.0,
}

SLABS = [
    {"min_km": 0, "max_km": 3, "charge_inr": 30, "estimated_time_label": "Today"},
    {"min_km": 3, "max_km": 10, "charge_inr": 60, "estimated_time_label": "Tomorrow"},
]


def cursor(settings=None, pincodes=(), slabs=SLABS, extra_fetchone=None):
    """Mock cursor for check_serviceability: fetchone = settings row, fetchall =
    [pincode rows, slab rows]."""
    cur = MagicMock()
    cur.fetchone.side_effect = [settings] + list(extra_fetchone or [])
    cur.fetchall.side_effect = [list(pincodes), list(slabs)]
    return cur


def settings_row(enabled=True, mode="radius", min_order=0.0, eta="Same Day"):
    return {
        "delivery_enabled": enabled, "delivery_mode": mode,
        "min_order_inr": min_order, "default_eta_label": eta,
    }


NEAR = (9.9253, 78.1491)   # ~0 km
FAR = (10.2000, 78.3000)   # ~35+ km


@patch.object(serviceability, "ensure_location_tables", lambda conn: None)
class ServiceabilityTests(unittest.TestCase):
    def test_radius_mode_deliverable_within_range(self):
        res = check_serviceability(cursor(settings_row()), SHOP, *NEAR)
        self.assertTrue(res["deliverable"])
        self.assertEqual(res["delivery_fee_inr"], 30)
        self.assertEqual(res["estimated_time"], "Today")
        self.assertIsNone(res["reason"])

    def test_radius_mode_rejects_beyond_range(self):
        res = check_serviceability(cursor(settings_row()), SHOP, *FAR)
        self.assertFalse(res["deliverable"])
        self.assertIn("km", res["reason"])
        self.assertIsNone(res["delivery_fee_inr"])

    def test_delivery_disabled(self):
        res = check_serviceability(cursor(settings_row(enabled=False)), SHOP, *NEAR)
        self.assertFalse(res["deliverable"])
        self.assertIn("disabled", res["reason"])

    def test_suspended_shop_rejected(self):
        res = check_serviceability(cursor(settings_row()), {**SHOP, "status": "suspended"}, *NEAR)
        self.assertFalse(res["deliverable"])

    def test_pincode_mode(self):
        pins = [{"pincode": "625020", "is_excluded": False}]
        res = check_serviceability(cursor(settings_row(mode="pincode"), pins), SHOP, *FAR, pincode="625020")
        self.assertTrue(res["deliverable"])
        res = check_serviceability(cursor(settings_row(mode="pincode"), pins), SHOP, *NEAR, pincode="625001")
        self.assertFalse(res["deliverable"])
        self.assertIn("625001", res["reason"])

    def test_pincode_mode_requires_pincode_and_config(self):
        res = check_serviceability(cursor(settings_row(mode="pincode"), [{"pincode": "625020", "is_excluded": False}]), SHOP, *NEAR)
        self.assertFalse(res["deliverable"])
        res = check_serviceability(cursor(settings_row(mode="pincode"), []), SHOP, *NEAR, pincode="625020")
        self.assertFalse(res["deliverable"])

    def test_excluded_pincode_wins_over_radius_and_inclusion(self):
        pins = [
            {"pincode": "625020", "is_excluded": False},
            {"pincode": "625001", "is_excluded": True},
        ]
        res = check_serviceability(cursor(settings_row(mode="both"), pins), SHOP, *NEAR, pincode="625001")
        self.assertFalse(res["deliverable"])
        self.assertIn("excluded", res["reason"])

    def test_both_mode_pincode_match_beyond_radius(self):
        pins = [{"pincode": "625706", "is_excluded": False}]
        res = check_serviceability(cursor(settings_row(mode="both"), pins), SHOP, *FAR, pincode="625706")
        self.assertTrue(res["deliverable"])
        # Beyond slab coverage: falls back to top slab fee + default ETA
        self.assertEqual(res["delivery_fee_inr"], 60)
        self.assertEqual(res["estimated_time"], "Same Day")

    def test_min_order_flag(self):
        res = check_serviceability(
            cursor(settings_row(min_order=500.0)), SHOP, *NEAR, order_subtotal=200.0
        )
        self.assertTrue(res["deliverable"])
        self.assertTrue(res["below_min_order"])
        self.assertIn("500", res["reason"])

    def test_shop_not_found(self):
        cur = cursor()
        cur.fetchone.side_effect = [None]
        res = serviceability_by_id(cur, 999, *NEAR)
        self.assertFalse(res["deliverable"])
        self.assertEqual(res["reason"], "Shop not found")

    def test_free_delivery_threshold_applies(self):
        shop = {**SHOP, "free_delivery_above_inr": 500.0}
        res = check_serviceability(cursor(settings_row()), shop, *NEAR, order_subtotal=600.0)
        self.assertEqual(res["delivery_fee_inr"], 0.0)


class DeliveryConfigTests(unittest.TestCase):
    def test_set_pincodes_rejects_bad_and_overlap(self):
        cur = MagicMock()
        with self.assertRaises(ValueError):
            delivery_config.set_pincodes(cur, 1, ["6250"], [])
        with self.assertRaises(ValueError):
            delivery_config.set_pincodes(cur, 1, ["625020"], ["625020"])
        cur.execute.assert_not_called()

    def test_set_pincodes_writes_included_and_excluded(self):
        cur = MagicMock()
        delivery_config.set_pincodes(cur, 1, ["625020", "625001"], ["625999"])
        deletes = [c for c in cur.execute.call_args_list if "DELETE" in c.args[0]]
        self.assertEqual(len(deletes), 1)
        inserts = [c for c in cur.execute.call_args_list if "INSERT" in c.args[0]]
        self.assertEqual(len(inserts), 3)
        self.assertEqual(sum("TRUE" in c.args[0] for c in inserts), 1)  # one excluded
        self.assertEqual(sum("FALSE" in c.args[0] for c in inserts), 2)

    def test_update_delivery_config_validates_mode(self):
        cur = MagicMock()
        with self.assertRaises(ValueError):
            delivery_config.update_delivery_config(cur, 1, delivery_mode="city")
        with self.assertRaises(ValueError):
            delivery_config.update_delivery_config(cur, 1, min_order_inr=-5)


@patch.object(discovery, "ensure_location_tables", lambda conn: None)
@patch.object(discovery, "postgis_enabled", lambda conn: False)
class DiscoveryTests(unittest.TestCase):
    def test_deliverable_shops_sorted_first(self):
        cur = MagicMock()
        near_shop = {**SHOP, "id": 1, "name": "NearShop", "pg_dist": None}
        far_shop = {**SHOP, "id": 2, "name": "FarShop", "pg_dist": None}
        cur.fetchall.side_effect = [[near_shop, far_shop]]

        def fake_check(c, shop, lat, lng, pincode):
            near = shop["id"] == 1
            return {
                "shop_id": shop["id"], "shop_name": shop["name"],
                "deliverable": near, "distance_km": 1.0 if near else 50.0,
                "delivery_fee_inr": 30 if near else None,
                "estimated_time": "Today" if near else None,
                "reason": None if near else "Too far",
                "delivery_mode": "radius", "min_order_inr": 0,
            }

        with patch.object(discovery, "check_serviceability", fake_check):
            # far_shop listed first by the query; result must reorder
            cur2 = MagicMock()
            cur2.fetchall.side_effect = [[far_shop, near_shop]]
            shops = discovery.discover_shops(cur2, *NEAR)
        self.assertEqual(shops[0]["name"], "NearShop")
        self.assertTrue(shops[0]["deliverable"])
        self.assertFalse(shops[1]["deliverable"])


@patch.object(address_svc, "ensure_location_tables", lambda conn: None)
class AddressTests(unittest.TestCase):
    def test_first_address_becomes_default(self):
        cur = MagicMock()
        cur.fetchall.return_value = []  # no existing addresses
        cur.fetchone.return_value = {"id": 1, "is_default": True}
        address_svc.create_address(cur, 5, {"lat": 9.9, "lng": 78.1})
        insert = next(c for c in cur.execute.call_args_list if "INSERT" in c.args[0])
        self.assertTrue(insert.args[1][-1])  # is_default param

    def test_new_default_unsets_others(self):
        cur = MagicMock()
        cur.fetchall.return_value = [{"id": 1}]
        cur.fetchone.return_value = {"id": 2}
        address_svc.create_address(cur, 5, {"lat": 9.9, "lng": 78.1, "is_default": True})
        unset = next(c for c in cur.execute.call_args_list if "is_default = FALSE" in c.args[0])
        self.assertEqual(unset.args[1], (5,))

    def test_recent_locations_require_identity(self):
        cur = MagicMock()
        address_svc.record_recent_location(cur, None, None, "X", "", 1.0, 2.0)
        cur.execute.assert_not_called()


@unittest.skipUnless(os.getenv("OTP_DB_TESTS") == "1", "Set OTP_DB_TESTS=1 for rollback-only PostgreSQL integration test")
class ServiceabilityDatabaseTests(unittest.TestCase):
    def test_tables_provision_and_recent_location_roundtrip(self):
        from app.db import get_db
        from app.services.tables import ensure_location_tables, postgis_enabled
        with get_db() as conn:
            try:
                ensure_location_tables(conn)
                postgis_enabled(conn)  # exercises extension detection; fallback OK
                with conn.cursor() as cur:
                    address_svc.record_recent_location(
                        cur, None, "svc-test-client", "Test Area, Madurai", "625020", 9.92, 78.14, True
                    )
                    recents = address_svc.list_recent_locations(cur, None, "svc-test-client")
                    self.assertEqual(recents[0]["name"], "Test Area, Madurai")
                    cfg = delivery_config.admin_delivery_overview(cur)
                    self.assertIsInstance(cfg, list)
            finally:
                conn.rollback()


if __name__ == "__main__":
    unittest.main()
