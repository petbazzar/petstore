import os
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from fastapi import HTTPException

from app.routers import shop, storefront
from app.routers.shop import (
    ServicePackageIn,
    ServicePackageUpdate,
    ShopServiceSettingsUpdate,
    validate_service_package_update,
)

OWNER = {"id": 1, "role": "shop_owner", "full_name": "Test Owner"}
SHOP_ROW = {"id": 42, "owner_user_id": 1, "name": "Test Pets"}
FOCUSED = {"id": 1, "slug": "dogs", "name": "Dogs"}  # PET_TYPE_FOCUS resolution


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


def package_row(**overrides):
    row = {
        "id": 7,
        "shop_id": 42,
        "service_type": "grooming",
        "variant_name": "Premium Spa",
        "pet_types": ["Dogs", "Cats"],
        "description": "Bath, blow-dry",
        "price_inr": 999,
        "price_on_request": False,
        "duration_label": "90 mins",
        "is_active": True,
    }
    row.update(overrides)
    return row


EXISTING = {
    "service_type": "grooming",
    "variant_name": "Premium Spa",
    "pet_types": ["Dogs", "Cats"],
    "description": "Bath, blow-dry",
    "price_inr": 999,
    "price_on_request": False,
    "duration_label": "90 mins",
    "is_active": True,
}


def expect_400(body: ServicePackageUpdate, existing: dict = EXISTING):
    try:
        validate_service_package_update(body, existing)
    except HTTPException as exc:
        assert exc.status_code == 400, exc.status_code
        return
    raise AssertionError("expected HTTP 400")


class ValidateServicePackageUpdateTests(unittest.TestCase):
    def test_noop_update_passes(self):
        validate_service_package_update(ServicePackageUpdate(), EXISTING)

    def test_full_field_update_passes(self):
        validate_service_package_update(
            ServicePackageUpdate(
                service_type="training",
                variant_name="Puppy Basics",
                pet_types=["Dogs"],
                description="4-week course",
                price_inr=2500,
                price_on_request=False,
                duration_label="Per session",
                is_active=True,
            ),
            EXISTING,
        )

    def test_valid_service_types_accepted(self):
        for st in ("grooming", "hostel", "vet", "training", "mating"):
            validate_service_package_update(ServicePackageUpdate(service_type=st), EXISTING)

    def test_invalid_service_type_rejected(self):
        expect_400(ServicePackageUpdate(service_type="spa"))

    def test_negative_price_rejected(self):
        expect_400(ServicePackageUpdate(price_inr=-50))

    def test_blank_variant_name_rejected(self):
        expect_400(ServicePackageUpdate(variant_name="   "))

    def test_empty_pet_types_rejected(self):
        expect_400(ServicePackageUpdate(pet_types=[]))

    def test_zero_price_without_on_request_rejected(self):
        expect_400(ServicePackageUpdate(price_inr=0, price_on_request=False))

    def test_zero_price_allowed_when_on_request(self):
        validate_service_package_update(
            ServicePackageUpdate(price_inr=0, price_on_request=True), EXISTING
        )

    def test_clearing_on_request_without_price_rejected(self):
        existing = dict(EXISTING, price_inr=0, price_on_request=True)
        expect_400(ServicePackageUpdate(price_on_request=False), existing)

    def test_pause_only_update_passes(self):
        validate_service_package_update(ServicePackageUpdate(is_active=False), EXISTING)


class ServicePackageHandlerTests(unittest.TestCase):
    """Mocked-DB tests: handler wiring, status codes, cache invalidation."""

    def setUp(self):
        self.cache = MagicMock()
        patch.object(shop, "cache", self.cache).start()
        patch.object(shop, "ensure_service_pricing_schema", MagicMock()).start()
        self.addCleanup(patch.stopall)

    def test_create_invalid_type_400(self):
        with self.assertRaises(HTTPException) as ctx:
            shop.create_service_package(ServicePackageIn(service_type="spa", variant_name="X"), OWNER)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_create_negative_price_400(self):
        with self.assertRaises(HTTPException) as ctx:
            shop.create_service_package(
                ServicePackageIn(service_type="grooming", variant_name="X", price_inr=-5), OWNER
            )
        self.assertEqual(ctx.exception.status_code, 400)

    def test_create_commits_and_invalidates_cache(self):
        db, conn, cur = mock_db(fetchone=[SHOP_ROW, package_row()])
        with patch.object(shop, "get_db", db):
            result = shop.create_service_package(
                ServicePackageIn(service_type="grooming", variant_name="Basic Bath", price_inr=499), OWNER
            )
        self.assertEqual(result["package"]["id"], 7)
        conn.commit.assert_called_once()
        self.cache.invalidate_prefix.assert_called_once_with("storefront:")

    def test_update_missing_package_404(self):
        db, _, _ = mock_db(fetchone=[SHOP_ROW, None])
        with patch.object(shop, "get_db", db), self.assertRaises(HTTPException) as ctx:
            shop.update_service_package(7, ServicePackageUpdate(price_inr=1200), OWNER)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_update_invalid_type_400(self):
        db, _, _ = mock_db(fetchone=[SHOP_ROW, package_row()])
        with patch.object(shop, "get_db", db), self.assertRaises(HTTPException) as ctx:
            shop.update_service_package(7, ServicePackageUpdate(service_type="spa"), OWNER)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_update_commits_and_invalidates_cache(self):
        updated = package_row(service_type="training", price_inr=2500)
        db, conn, cur = mock_db(fetchone=[SHOP_ROW, package_row(), updated])
        with patch.object(shop, "get_db", db):
            result = shop.update_service_package(
                7, ServicePackageUpdate(service_type="training", price_inr=2500), OWNER
            )
        self.assertEqual(result["package"]["service_type"], "training")
        conn.commit.assert_called_once()
        self.cache.invalidate_prefix.assert_called_once_with("storefront:")
        update_sql = next(
            c.args[0] for c in cur.execute.call_args_list if "UPDATE shop_service_packages" in c.args[0]
        )
        self.assertIn("service_type = %s", update_sql)

    def test_settings_patch_invalidates_cache(self):
        db, conn, _ = mock_db(fetchone=[SHOP_ROW, SHOP_ROW])
        with patch.object(shop, "get_db", db):
            shop.update_service_settings(
                ShopServiceSettingsUpdate(offers_grooming=True, grooming_pickup_drop=True), OWNER
            )
        conn.commit.assert_called_once()
        self.cache.invalidate_prefix.assert_called_once_with("storefront:")

    def test_delete_missing_package_404(self):
        db, _, _ = mock_db(fetchone=[SHOP_ROW, None])
        with patch.object(shop, "get_db", db), self.assertRaises(HTTPException) as ctx:
            shop.delete_service_package(7, OWNER)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_delete_with_bookings_409(self):
        db, conn, _ = mock_db(fetchone=[SHOP_ROW, {"id": 7}, {"n": 3}])
        with patch.object(shop, "get_db", db), self.assertRaises(HTTPException) as ctx:
            shop.delete_service_package(7, OWNER)
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("3 booking(s)", ctx.exception.detail)
        conn.commit.assert_not_called()

    def test_delete_without_bookings_succeeds(self):
        db, conn, _ = mock_db(fetchone=[SHOP_ROW, {"id": 7}, {"n": 0}])
        with patch.object(shop, "get_db", db):
            shop.delete_service_package(7, OWNER)
        conn.commit.assert_called_once()
        self.cache.invalidate_prefix.assert_called_once_with("storefront:")


class StorefrontFlagFilterTests(unittest.TestCase):
    """Pure check of packages_for_enabled_types used by list_services."""

    def test_disabled_capability_packages_hidden(self):
        s = {"offers_grooming": True, "offers_vet": False}
        pkgs = [package_row(service_type="vet"), package_row(service_type="grooming")]
        kept = storefront.packages_for_enabled_types(pkgs, s)
        self.assertEqual([p["service_type"] for p in kept], ["grooming"])

    def test_all_flags_on_keeps_everything(self):
        s = {f"offers_{t}": True for t in ("grooming", "hostel", "vet", "training", "mating")}
        pkgs = [package_row(service_type=t) for t in ("vet", "mating")]
        self.assertEqual(len(storefront.packages_for_enabled_types(pkgs, s)), 2)


@unittest.skipUnless(
    os.getenv("SVC_DB_TESTS") == "1",
    "Set SVC_DB_TESTS=1 and DATABASE_URL for isolated PostgreSQL tests",
)
class ServicePackageDbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_url = os.environ["DATABASE_URL"]
        import psycopg
        from psycopg import sql

        cls._sql = sql
        cls._psycopg = psycopg
        cls.schema = sql.Identifier(f"svc_test_{uuid4().hex}")
        database_dir = Path(__file__).resolve().parents[1] / "database"
        with psycopg.connect(cls.database_url) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(cls.schema))
            conn.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(cls.schema))
            conn.execute((database_dir / "schema.sql").read_text(encoding="utf-8"))
        cls.addClassCleanup(cls.drop_schema)

    @classmethod
    def drop_schema(cls):
        with cls._psycopg.connect(cls.database_url) as conn:
            conn.execute(cls._sql.SQL("DROP SCHEMA {} CASCADE").format(cls.schema))

    @classmethod
    @contextmanager
    def database(cls):
        from psycopg.rows import dict_row

        with cls._psycopg.connect(cls.database_url, row_factory=dict_row) as conn:
            conn.execute(cls._sql.SQL("SET search_path TO {}, public").format(cls.schema))
            yield conn

    def setUp(self):
        patch.object(shop, "get_db", self.database).start()
        patch.object(shop, "cache", MagicMock()).start()
        patch.object(storefront, "get_db", self.database).start()
        sf_cache = MagicMock()
        sf_cache.get.return_value = None
        patch.object(storefront, "cache", sf_cache).start()
        self.addCleanup(patch.stopall)
        tag = uuid4().hex[:8]
        with self.database() as conn:
            owner = conn.execute(
                "INSERT INTO users (email, password_hash, full_name, role) VALUES (%s, 'x', 'Owner', 'shop_owner') RETURNING *",
                (f"owner-{tag}@test.local",),
            ).fetchone()
            self.owner = {"id": owner["id"], "role": "shop_owner"}
            self.customer = conn.execute(
                "INSERT INTO users (email, password_hash, full_name, role) VALUES (%s, 'x', 'Cust', 'customer') RETURNING *",
                (f"cust-{tag}@test.local",),
            ).fetchone()
            self.shop_row = conn.execute(
                """
                INSERT INTO shops (owner_user_id, name, slug, address, locality, pincode,
                                   latitude, longitude, status, offers_grooming, offers_vet)
                VALUES (%s, %s, %s, 'Addr', 'Madurai', '625020', 9.93, 78.15, 'approved', TRUE, FALSE)
                RETURNING *
                """,
                (owner["id"], f"Test Pets {tag}", f"test-pets-{tag}"),
            ).fetchone()

    def _add_package(self, service_type="grooming", price=500):
        with self.database() as conn:
            return conn.execute(
                "INSERT INTO shop_service_packages (shop_id, service_type, variant_name, price_inr) VALUES (%s, %s, %s, %s) RETURNING *",
                (self.shop_row["id"], service_type, f"{service_type} pkg", price),
            ).fetchone()

    def _add_booking(self, pkg):
        with self.database() as conn:
            return conn.execute(
                """
                INSERT INTO service_bookings (booking_number, customer_user_id, shop_id, package_id,
                    service_type, variant_name, pet_type, booking_date, time_slot,
                    package_price_inr, total_inr, customer_phone)
                VALUES (%s, %s, %s, %s, %s, %s, 'Dogs', '2026-01-05', '10 AM', %s, %s, '9000000000')
                RETURNING *
                """,
                (
                    f"PBS-T-{uuid4().hex[:8]}", self.customer["id"], self.shop_row["id"], pkg["id"],
                    pkg["service_type"], pkg["variant_name"], pkg["price_inr"], pkg["price_inr"],
                ),
            ).fetchone()

    def test_delete_with_bookings_409_preserves_rows(self):
        pkg = self._add_package()
        self._add_booking(pkg)
        with self.assertRaises(HTTPException) as ctx:
            shop.delete_service_package(pkg["id"], self.owner)
        self.assertEqual(ctx.exception.status_code, 409)
        with self.database() as conn:
            self.assertIsNotNone(
                conn.execute("SELECT id FROM shop_service_packages WHERE id = %s", (pkg["id"],)).fetchone()
            )
            self.assertIsNotNone(
                conn.execute("SELECT id FROM service_bookings WHERE package_id = %s", (pkg["id"],)).fetchone()
            )

    def test_delete_without_bookings_removes_row(self):
        pkg = self._add_package()
        shop.delete_service_package(pkg["id"], self.owner)
        with self.database() as conn:
            self.assertIsNone(
                conn.execute("SELECT id FROM shop_service_packages WHERE id = %s", (pkg["id"],)).fetchone()
            )

    def test_update_persists_all_fields(self):
        pkg = self._add_package()
        result = shop.update_service_package(
            pkg["id"],
            ServicePackageUpdate(
                service_type="training",
                variant_name="Puppy Basics",
                pet_types=["Dogs"],
                description="4-week course",
                price_inr=2500,
                price_on_request=False,
                duration_label="Per session",
                is_active=False,
            ),
            self.owner,
        )
        self.assertEqual(result["package"]["service_type"], "training")
        self.assertFalse(result["package"]["is_active"])

    def test_update_invalid_service_type_400(self):
        pkg = self._add_package()
        with self.assertRaises(HTTPException) as ctx:
            shop.update_service_package(pkg["id"], ServicePackageUpdate(service_type="spa"), self.owner)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_storefront_hides_disabled_capability_packages(self):
        self._add_package("grooming")
        vet_pkg = self._add_package("vet")  # offers_vet is FALSE on the shop
        res = storefront.list_services(pet=None, service_type=None, q=None, lat=9.9252, lng=78.1490)
        shop_entry = next(s for s in res["services"] if s["shop_id"] == self.shop_row["id"])
        pkg_ids = [p["id"] for p in shop_entry["packages"]]
        self.assertNotIn(vet_pkg["id"], pkg_ids)
        self.assertEqual(shop_entry["service_types"], ["grooming"])


if __name__ == "__main__":
    unittest.main()
