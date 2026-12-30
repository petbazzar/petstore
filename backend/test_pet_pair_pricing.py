"""Pair listings carry a bundle price plus optional per-sex prices.

Pure-derivation tests for _resolve_pair_prices plus mocked-DB tests for the
create/update endpoints — no database or network required.
"""
import unittest
from unittest.mock import MagicMock, patch

from app.routers import pet_discovery
from app.routers.pet_discovery import (
    ShopPetListingCreate,
    ShopPetListingUpdate,
    _resolve_pair_prices,
)

OWNER = {"id": 1, "role": "shop_owner", "full_name": "Test Owner"}
SHOP_ROW = {"id": 42, "owner_user_id": 1, "name": "Test Pets", "phone": "919842100001"}
BREED_ROW = {"id": 5, "name": "Shih Tzu", "pet_type_id": 1}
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


def listing_row(**overrides):
    row = {
        "id": 9,
        "shop_id": 42,
        "approval_status": "approved",
        "availability_status": "available",
        "pet_name": "",
        "age_months": 2,
        "date_of_birth": None,
        "gender": "Pair",
        "color": "",
        "description": "",
        "price_inr": 25000,
        "male_price_inr": 15000,
        "female_price_inr": 12000,
        "price_type": "fixed",
        "vaccination_details": "",
        "deworming_details": "",
        "vet_exam_details": "",
        "mother_name": "",
        "mother_description": "",
        "father_name": "",
        "father_description": "",
        "show_shop_phone": True,
        "whatsapp_number": "919842100001",
    }
    row.update(overrides)
    return row


def sql_and_params(cur, needle):
    for call in cur.execute.call_args_list:
        if needle in call.args[0]:
            return call.args[0], call.args[1]
    raise AssertionError(f"No execute call containing {needle!r}")


class ResolvePairPricesTests(unittest.TestCase):
    def test_pair_keeps_both_prices(self):
        self.assertEqual(
            _resolve_pair_prices("Pair", "fixed", 15000, 12000), (15000, 12000)
        )

    def test_partial_prices_preserved(self):
        self.assertEqual(_resolve_pair_prices("Pair", "fixed", 15000, None), (15000, None))
        self.assertEqual(_resolve_pair_prices("Pair", "negotiable", None, 12000), (None, 12000))

    def test_contact_for_price_clears(self):
        self.assertEqual(_resolve_pair_prices("Pair", "contact_for_price", 15000, 12000), (None, None))

    def test_non_pair_gender_clears(self):
        for gender in ("Male", "Female", "Unknown"):
            self.assertEqual(_resolve_pair_prices(gender, "fixed", 15000, 12000), (None, None))


class UpdatePairPriceTests(unittest.TestCase):
    def run_patch(self, body):
        existing = listing_row()
        ctx, conn, cur = mock_db(fetchone=[SHOP_ROW, existing, listing_row()])
        with patch.object(pet_discovery, "get_db", ctx):
            pet_discovery.shop_update_pet(9, body, OWNER)
        return cur

    def test_explicit_null_clears_stored_price(self):
        cur = self.run_patch(ShopPetListingUpdate(male_price_inr=None))
        _, params = sql_and_params(cur, "UPDATE pet_listings")
        self.assertIsNone(params[7])  # male_price_inr
        self.assertEqual(params[8], 12000)  # female kept

    def test_omitted_keys_keep_stored_prices(self):
        cur = self.run_patch(ShopPetListingUpdate(availability_status="reserved"))
        _, params = sql_and_params(cur, "UPDATE pet_listings")
        self.assertEqual((params[7], params[8]), (15000, 12000))

    def test_gender_change_away_from_pair_clears(self):
        cur = self.run_patch(ShopPetListingUpdate(gender="Male"))
        _, params = sql_and_params(cur, "UPDATE pet_listings")
        self.assertEqual((params[7], params[8]), (None, None))

    def test_contact_for_price_clears(self):
        cur = self.run_patch(ShopPetListingUpdate(price_type="contact_for_price"))
        _, params = sql_and_params(cur, "UPDATE pet_listings")
        self.assertEqual((params[7], params[8]), (None, None))


class CreatePairPriceTests(unittest.TestCase):
    def create(self, **overrides):
        payload = dict(pet_type_id=1, breed_id=5, gender="Pair", price_type="fixed",
                       price_inr=25000, male_price_inr=15000, female_price_inr=12000)
        payload.update(overrides)
        body = ShopPetListingCreate(**payload)
        ctx, conn, cur = mock_db(fetchone=[SHOP_ROW, BREED_ROW, FOCUSED, listing_row()])
        with patch.object(pet_discovery, "get_db", ctx):
            pet_discovery.shop_create_pet(body, OWNER)
        return sql_and_params(cur, "INSERT INTO pet_listings")[1]

    def test_pair_prices_inserted(self):
        params = self.create()
        self.assertEqual((params[11], params[12]), (15000, 12000))

    def test_non_pair_prices_ignored(self):
        params = self.create(gender="Male")
        self.assertEqual((params[11], params[12]), (None, None))

    def test_contact_for_price_ignored(self):
        params = self.create(price_type="contact_for_price", price_inr=None)
        self.assertEqual((params[11], params[12]), (None, None))


if __name__ == "__main__":
    unittest.main()
