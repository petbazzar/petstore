"""Pilot-mode auto-approval: shop "missing product" and "missing breed"
requests resolve instantly when AUTO_APPROVE_SHOP_REQUESTS is on.

Mocked-DB tests only — no database or network required.
"""
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.routers import admin, pet_discovery, shop
from app.routers.pet_discovery import AdminBreedRequestReview, BreedRequestCreate
from app.routers.shop import CustomProductSubmit

OWNER = {"id": 1, "role": "shop_owner", "full_name": "Test Owner"}
ADMIN = {"id": 2, "role": "admin", "full_name": "Test Admin"}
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


def product_submit():
    return CustomProductSubmit(
        product_name="Country Treats Chew Sticks",
        brand_name="CountryTreats",
        pet_type_id=1,
        category_id=2,
        variant_label="500 g",
        proposed_price_inr=450,
        mrp_inr=520,
        initial_stock=8,
    )


def req_row(**overrides):
    row = {
        "id": 9,
        "shop_id": 42,
        "product_name": "Country Treats Chew Sticks",
        "brand_name": "CountryTreats",
        "pet_type_id": 1,
        "category_id": 2,
        "variant_label": "500 g",
        "proposed_price_inr": 450,
        "mrp_inr": 520,
        "initial_stock": 8,
        "description": "",
        "image_url": "/images/prod-dog-dry-food.jpg",
        "status": "pending",
    }
    row.update(overrides)
    return row


class CustomProductAutoApproveTests(unittest.TestCase):
    def setUp(self):
        self.cache = MagicMock()
        patch.object(shop, "cache", self.cache).start()
        patch.object(shop, "AUTO_APPROVE_SHOP_REQUESTS", True).start()
        self.addCleanup(patch.stopall)

    def test_submission_auto_approves_and_publishes_listing(self):
        approved = req_row(status="approved_created", linked_variant_id=30)
        db, conn, cur = mock_db(
            fetchone=[
                SHOP_ROW,          # _get_owner_shop
                FOCUSED,           # focus_pet_type
                req_row(),         # INSERT custom_product_requests RETURNING
                None,              # SELECT brands by slug -> new brand
                {"id": 5},         # INSERT brands RETURNING
                None,              # SELECT master_products slug -> free
                {"id": 20},        # INSERT master_products RETURNING
                {"id": 30},        # INSERT product_variants RETURNING
                {"id": 40},        # INSERT shop_listings RETURNING
                approved,          # UPDATE custom_product_requests RETURNING
            ]
        )
        with patch.object(shop, "get_db", db):
            result = shop.submit_custom_product(product_submit(), OWNER)

        self.assertEqual(result["request"]["status"], "approved_created")
        self.assertEqual(result["message"], "Approved and published to your inventory")
        conn.commit.assert_called_once()
        self.cache.invalidate_prefix.assert_called_once_with("storefront:")
        # Brand created, master product created, listing published, audit written
        sql_calls = [c.args[0] for c in cur.execute.call_args_list]
        self.assertTrue(any("INSERT INTO brands" in s for s in sql_calls))
        self.assertTrue(any("INSERT INTO master_products" in s for s in sql_calls))
        self.assertTrue(any("INSERT INTO shop_listings" in s for s in sql_calls))
        self.assertTrue(any("INSERT INTO audit_logs" in s for s in sql_calls))

    def test_flag_off_keeps_pending(self):
        patch.object(shop, "AUTO_APPROVE_SHOP_REQUESTS", False).start()
        db, conn, cur = mock_db(fetchone=[SHOP_ROW, FOCUSED, req_row()])
        with patch.object(shop, "get_db", db):
            result = shop.submit_custom_product(product_submit(), OWNER)
        self.assertEqual(result["request"]["status"], "pending")
        self.assertEqual(result["message"], "Submitted for Platform Admin approval")
        conn.commit.assert_called_once()
        self.cache.invalidate_prefix.assert_not_called()
        # Only the shop lookup + focus lookup + request insert ran; nothing was
        # created (pg_notify calls are event fan-out, not catalog mutations).
        sql_calls = [c.args[0] for c in cur.execute.call_args_list if "pg_notify" not in c.args[0]]
        self.assertEqual(len(sql_calls), 3)


class AdminApproveCreateTests(unittest.TestCase):
    """Admin endpoint now shares the same resolution logic."""

    def setUp(self):
        self.cache = MagicMock()
        patch.object(admin, "cache", self.cache).start()
        self.addCleanup(patch.stopall)

    def test_missing_pending_request_404(self):
        db, _, _ = mock_db(fetchone=[None])
        with patch.object(admin, "get_db", db), self.assertRaises(HTTPException) as ctx:
            admin.approve_create_custom_request(9, admin.ApproveCreateRequest(), ADMIN)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_approve_create_uses_shared_helper(self):
        approved = req_row(status="approved_created", linked_variant_id=30)
        db, conn, cur = mock_db(
            fetchone=[
                req_row(),   # SELECT pending request
                {"id": 5},   # SELECT brands by slug -> existing brand
                None,        # SELECT master_products slug -> free
                {"id": 20},  # INSERT master_products RETURNING
                {"id": 30},  # INSERT product_variants RETURNING
                {"id": 40},  # INSERT shop_listings RETURNING
                approved,    # UPDATE custom_product_requests RETURNING
            ]
        )
        with patch.object(admin, "get_db", db):
            result = admin.approve_create_custom_request(9, admin.ApproveCreateRequest(sku="CT-500"), ADMIN)
        self.assertEqual(result["product_id"], 20)
        self.assertEqual(result["variant_id"], 30)
        self.assertEqual(result["listing_id"], 40)
        conn.commit.assert_called_once()
        self.cache.invalidate_prefix.assert_called_once_with("storefront:")


def breed_req_row(**overrides):
    row = {
        "id": 7,
        "shop_id": 42,
        "pet_type_id": 1,
        "proposed_name": "Kanni",
        "normalized_name": "kanni",
        "description": "Local sighthound",
        "reference_image_url": "",
        "reason": "local breed",
        "status": "pending",
        "species_slug": "dogs",
    }
    row.update(overrides)
    return row


class BreedRequestAutoApproveTests(unittest.TestCase):
    def setUp(self):
        self.cache = MagicMock()
        patch.object(pet_discovery, "cache", self.cache).start()
        patch.object(pet_discovery, "AUTO_APPROVE_SHOP_REQUESTS", True).start()
        self.addCleanup(patch.stopall)

    def test_submission_auto_approves_and_creates_breed(self):
        approved = breed_req_row(status="approved", created_breed_id=55)
        db, conn, cur = mock_db(
            fetchone=[
                SHOP_ROW,        # _get_owner_shop
                FOCUSED,         # focus_pet_type
                None,            # SELECT breeds duplicate check
                None,            # SELECT breed_requests pending duplicate
                {"id": 7},       # INSERT breed_requests RETURNING
                breed_req_row(), # _approve_breed_request: SELECT br + species slug
                {"id": 55},      # INSERT breeds RETURNING
                approved,        # UPDATE breed_requests RETURNING
            ]
        )
        with patch.object(pet_discovery, "get_db", db):
            result = pet_discovery.shop_request_breed(
                BreedRequestCreate(pet_type_id=1, proposed_name="Kanni", reason="local breed"), OWNER
            )
        self.assertEqual(result["breed_request"]["status"], "approved")
        self.assertEqual(result["breed_request"]["created_breed_id"], 55)
        conn.commit.assert_called_once()
        self.cache.invalidate_prefix.assert_called_once_with("pet_discovery:")
        sql_calls = [c.args[0] for c in cur.execute.call_args_list]
        self.assertTrue(any("INSERT INTO breeds" in s for s in sql_calls))

    def test_flag_off_keeps_pending(self):
        patch.object(pet_discovery, "AUTO_APPROVE_SHOP_REQUESTS", False).start()
        db, conn, _ = mock_db(fetchone=[SHOP_ROW, FOCUSED, None, None, {"id": 7, "status": "pending"}])
        with patch.object(pet_discovery, "get_db", db):
            result = pet_discovery.shop_request_breed(
                BreedRequestCreate(pet_type_id=1, proposed_name="Kanni"), OWNER
            )
        self.assertEqual(result["breed_request"]["status"], "pending")
        conn.commit.assert_called_once()
        self.cache.invalidate_prefix.assert_not_called()

    def test_admin_approve_uses_same_helper(self):
        approved = breed_req_row(status="approved", created_breed_id=55)
        db, conn, _ = mock_db(
            fetchone=[
                breed_req_row(),  # SELECT br + species_slug (endpoint)
                breed_req_row(),  # SELECT br + species_slug (helper)
                {"id": 55},       # INSERT breeds RETURNING
                approved,         # UPDATE breed_requests RETURNING
            ]
        )
        with patch.object(pet_discovery, "get_db", db):
            result = pet_discovery.admin_review_breed_request(
                7, AdminBreedRequestReview(action="approve", admin_notes="ok"), ADMIN
            )
        self.assertEqual(result["breed_request"]["status"], "approved")
        conn.commit.assert_called_once()
        self.cache.invalidate_prefix.assert_called_once_with("pet_discovery:")

    def test_admin_reject_still_works(self):
        rejected = breed_req_row(status="rejected")
        db, conn, _ = mock_db(fetchone=[breed_req_row(), rejected])
        with patch.object(pet_discovery, "get_db", db):
            result = pet_discovery.admin_review_breed_request(
                7, AdminBreedRequestReview(action="reject", admin_notes="duplicate"), ADMIN
            )
        self.assertEqual(result["breed_request"]["status"], "rejected")
        conn.commit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
