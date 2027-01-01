"""Single-species storefront focus (PET_TYPE_FOCUS, e.g. "dogs").

Mocked-DB tests — no database required. Verifies that when the focus slug is
set, every customer-facing species dimension is constrained to it, non-focus
detail/mutation paths are rejected, and unset focus preserves multi-species
behaviour.
"""
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.routers import pet_discovery, storefront, shop as shop_router
from app.routers.pet_discovery import ShopPetListingCreate, BreedRequestCreate
from app.routers.shop import ServicePackageIn, ServicePackageUpdate, CustomProductSubmit
from app.services import pet_focus

OWNER = {"id": 1, "role": "shop_owner", "full_name": "Test Owner"}
SHOP_ROW = {"id": 42, "owner_user_id": 1, "name": "Test Pets", "phone": "919842100001"}
FOCUSED = {"id": 1, "slug": "dogs", "name": "Dogs"}
CAT_TYPE = {"id": 2, "slug": "cats", "name": "Cats"}


def mock_db(fetchone=None, fetchall=None, fetchone_value=None):
    conn = MagicMock()
    cur = conn.cursor.return_value.__enter__.return_value
    if fetchone_value is not None:
        cur.fetchone.return_value = fetchone_value
    elif isinstance(fetchone, list):
        cur.fetchone.side_effect = fetchone
    else:
        cur.fetchone.side_effect = [fetchone] if fetchone else []
    if isinstance(fetchall, list) and fetchall and isinstance(fetchall[0], list):
        cur.fetchall.side_effect = fetchall
    else:
        cur.fetchall.return_value = fetchall or []
    ctx = MagicMock()
    ctx.return_value.__enter__.return_value = conn
    return ctx, conn, cur


def sql_and_params(cur, needle):
    for call in cur.execute.call_args_list:
        if needle in call.args[0]:
            return call.args[0], call.args[1]
    raise AssertionError(f"No execute call containing {needle!r}")


def focus_on(module):
    """Patch PET_TYPE_FOCUS to "dogs" in the router module and the helper."""
    return [
        patch.object(module, "PET_TYPE_FOCUS", "dogs"),
        patch.object(pet_focus, "PET_TYPE_FOCUS", "dogs"),
    ]


def listing_row(**overrides):
    row = {
        "id": 9, "shop_id": 42, "approval_status": "approved",
        "availability_status": "available", "pet_name": "", "age_months": 2,
        "date_of_birth": None, "gender": "Male", "color": "", "description": "",
        "price_inr": 25000, "price_type": "fixed", "species_slug": "dogs",
        "views_count": 0, "breed_id": 5, "pet_type_id": 1,
    }
    row.update(overrides)
    return row


class FocusHelperTests(unittest.TestCase):
    def test_unset_returns_none_without_query(self):
        conn = MagicMock()
        cur = conn.cursor.return_value
        with patch.object(pet_focus, "PET_TYPE_FOCUS", ""):
            self.assertIsNone(pet_focus.focus_pet_type(cur))
            self.assertEqual(pet_focus.focus_slug(), "")
            self.assertEqual(pet_focus.pet_types_scope_sql(), ("", []))
            cur.execute.assert_not_called()

    def test_set_queries_pet_types(self):
        conn = MagicMock()
        cur = conn.cursor.return_value
        cur.fetchone.return_value = FOCUSED
        with patch.object(pet_focus, "PET_TYPE_FOCUS", "dogs"):
            self.assertEqual(pet_focus.focus_pet_type(cur), FOCUSED)
            sql, params = cur.execute.call_args.args
            self.assertIn("WHERE slug = %s", sql)
            self.assertEqual(params, ("dogs",))
            self.assertEqual(pet_focus.pet_types_scope_sql("pt.slug"), (" AND pt.slug = %s", ["dogs"]))


class PetFiltersTests(unittest.TestCase):
    def run_filters(self, module, focus):
        ctx, conn, cur = mock_db(fetchall=[[FOCUSED], [], []])
        patches = focus_on(module) if focus else [
            patch.object(module, "PET_TYPE_FOCUS", ""),
            patch.object(pet_focus, "PET_TYPE_FOCUS", ""),
        ]
        with patch.object(module, "get_db", ctx), \
             patch.object(module.cache, "get", return_value=None), \
             patch.object(module.cache, "set"), \
             patches[0], patches[1]:
            return module.get_pet_discovery_filters(), cur

    def test_focus_scopes_species_and_breeds(self):
        payload, cur = self.run_filters(pet_discovery, True)
        species_sql, species_params = sql_and_params(cur, "FROM pet_types")
        self.assertIn("WHERE pt.slug = ANY(%s)", species_sql)
        self.assertEqual(species_params[0], ["dogs"])
        breeds_sql, breeds_params = sql_and_params(cur, "FROM breeds b")
        self.assertIn("AND pt.slug = ANY(%s)", breeds_sql)
        self.assertEqual(payload["species"], [FOCUSED])

    def test_unset_returns_all_species(self):
        self.run_filters(pet_discovery, False)
        _, cur = self.run_filters(pet_discovery, False)
        species_sql, _ = sql_and_params(cur, "FROM pet_types")
        self.assertNotIn("WHERE slug", species_sql)


class DiscoverPetsTests(unittest.TestCase):
    def run_discover(self, focus, species=None):
        ctx, conn, cur = mock_db(fetchall=[])
        patches = focus_on(pet_discovery) if focus else [
            patch.object(pet_discovery, "PET_TYPE_FOCUS", ""),
            patch.object(pet_focus, "PET_TYPE_FOCUS", ""),
        ]
        with patch.object(pet_discovery, "get_db", ctx), \
             patch.object(pet_discovery.cache, "get", return_value=None), \
             patch.object(pet_discovery.cache, "set"), \
             patches[0], patches[1]:
            pet_discovery.discover_pets(
                species=species, breed_id=None, gender=None, min_age=None,
                max_age=None, location=None, min_price=None, max_price=None,
                shop_id=None, availability=None, q=None, sort="newest",
                mode="browse", limit=10, offset=0,
            )
        return cur

    def test_focus_overrides_cat_species_param(self):
        cur = self.run_discover(True, species="cats")
        _, params = sql_and_params(cur, "pt.slug = %s")
        self.assertIn("dogs", params)
        self.assertNotIn("cats", params)

    def test_unset_honours_species_param(self):
        cur = self.run_discover(False, species="cats")
        _, params = sql_and_params(cur, "pt.slug = %s")
        self.assertIn("cats", params)


class PetDetailFocusTests(unittest.TestCase):
    def run_detail(self, focus, species_slug):
        ctx, conn, cur = mock_db(fetchone=[listing_row(species_slug=species_slug)])
        patches = focus_on(pet_discovery) if focus else [
            patch.object(pet_discovery, "PET_TYPE_FOCUS", ""),
            patch.object(pet_focus, "PET_TYPE_FOCUS", ""),
        ]
        with patch.object(pet_discovery, "get_db", ctx), \
             patch.object(pet_discovery, "_ensure_views_table"), \
             patches[0], patches[1]:
            return pet_discovery.get_pet_detail("any", 9, None, None)

    def test_focus_hides_other_species_listing(self):
        with self.assertRaises(HTTPException) as cm:
            self.run_detail(True, "cats")
        self.assertEqual(cm.exception.status_code, 404)

    def test_focus_allows_focused_species(self):
        result = self.run_detail(True, "dogs")
        self.assertEqual(result["pet"]["id"], 9)

    def test_unset_allows_other_species(self):
        result = self.run_detail(False, "cats")
        self.assertEqual(result["pet"]["id"], 9)


class ShopWriteFocusTests(unittest.TestCase):
    def test_create_listing_rejects_non_focus_species(self):
        cat_breed = {"id": 5, "name": "Persian", "pet_type_id": 2}
        body = ShopPetListingCreate(pet_type_id=2, breed_id=5, pet_name="Kitty")
        ctx, conn, cur = mock_db(fetchone=[SHOP_ROW, cat_breed, FOCUSED])
        patches = focus_on(pet_discovery)
        with patch.object(pet_discovery, "get_db", ctx), \
             patch.object(pet_discovery, "_ensure_pair_price_columns"), \
             patches[0], patches[1]:
            with self.assertRaises(HTTPException) as cm:
                pet_discovery.shop_create_pet(body, OWNER)
        self.assertEqual(cm.exception.status_code, 422)
        self.assertEqual(cm.exception.detail["code"], "pet_type_not_allowed")

    def test_create_listing_allows_focus_species(self):
        breed = {"id": 5, "name": "Shih Tzu", "pet_type_id": 1}
        body = ShopPetListingCreate(pet_type_id=1, breed_id=5, pet_name="Bruno")
        ctx, conn, cur = mock_db(fetchone=[SHOP_ROW, breed, FOCUSED, listing_row()])
        patches = focus_on(pet_discovery)
        with patch.object(pet_discovery, "get_db", ctx), \
             patch.object(pet_discovery, "_ensure_pair_price_columns"), \
             patches[0], patches[1]:
            pet_discovery.shop_create_pet(body, OWNER)
        sql_and_params(cur, "INSERT INTO pet_listings")

    def test_breed_request_rejects_non_focus_species(self):
        body = BreedRequestCreate(pet_type_id=2, proposed_name="Maine Coon")
        ctx, conn, cur = mock_db(fetchone=[SHOP_ROW, FOCUSED])
        patches = focus_on(pet_discovery)
        with patch.object(pet_discovery, "get_db", ctx), patches[0], patches[1]:
            with self.assertRaises(HTTPException) as cm:
                pet_discovery.shop_request_breed(body, OWNER)
        self.assertEqual(cm.exception.status_code, 422)


class ShopRouterFocusTests(unittest.TestCase):
    def test_catalog_filters_scoped(self):
        ctx, conn, cur = mock_db(fetchone=[SHOP_ROW, FOCUSED], fetchall=[])
        patches = focus_on(shop_router)
        with patch.object(shop_router, "get_db", ctx), patches[0], patches[1]:
            shop_router.catalog_filters(OWNER)
        pt_sql, pt_params = sql_and_params(cur, "SELECT * FROM pet_types")
        self.assertIn("WHERE id = ANY(%s)", pt_sql)
        self.assertEqual(pt_params[0], [1])
        cat_sql, cat_params = sql_and_params(cur, "FROM categories")
        self.assertIn("pet_type_id = ANY(%s) OR pet_type_id IS NULL", cat_sql)

    def test_custom_request_rejects_non_focus_species(self):
        body = CustomProductSubmit(
            product_name="Cat Kibble", brand_name="Felidae", pet_type_id=2,
            category_id=7, variant_label="1 kg", proposed_price_inr=500, mrp_inr=600,
        )
        ctx, conn, cur = mock_db(fetchone=[SHOP_ROW, FOCUSED])
        patches = focus_on(shop_router)
        with patch.object(shop_router, "get_db", ctx), patches[0], patches[1]:
            with self.assertRaises(HTTPException) as cm:
                shop_router.submit_custom_product(body, OWNER)
        self.assertEqual(cm.exception.status_code, 422)

    def test_master_catalog_forces_focus_pet_type(self):
        ctx, conn, cur = mock_db(fetchone=[SHOP_ROW, FOCUSED, {"cnt": 0}], fetchall=[])
        patches = focus_on(shop_router)
        with patch.object(shop_router, "get_db", ctx), patches[0], patches[1]:
            shop_router.search_master_catalog(
                q=None, pet_type_id=2, category_id=None, brand_id=None,
                listed=None, page=1, page_size=20, user=OWNER,
            )
        _, params = sql_and_params(cur, "mp.pet_type_id = %s")
        self.assertIn(1, params)  # focused id wins over requested cats id=2

    def test_service_package_create_keeps_allowed_species(self):
        # Services serve Dogs + Cats — submitted species intersect the allowed set.
        body = ServicePackageIn(
            service_type="grooming", variant_name="Full Groom",
            pet_types=["Cats", "Dogs", "Birds"], price_inr=500,
        )
        pkg = {"id": 3, "pet_types": ["Cats", "Dogs"]}
        ctx, conn, cur = mock_db(fetchone=[SHOP_ROW, pkg], fetchall=[[FOCUSED, CAT_TYPE]])
        patches = focus_on(shop_router)
        with patch.object(shop_router, "get_db", ctx), \
             patch.object(shop_router.cache, "invalidate_prefix"), \
             patches[0], patches[1]:
            shop_router.create_service_package(body, OWNER)
        _, params = sql_and_params(cur, "INSERT INTO shop_service_packages")
        self.assertEqual(params[3], ["Cats", "Dogs"])

    def test_service_package_update_keeps_allowed_species(self):
        existing = {
            "id": 3, "service_type": "grooming", "variant_name": "Full Groom",
            "pet_types": ["Dogs"], "description": "", "price_inr": 500,
            "price_on_request": False, "duration_label": "", "is_active": True,
        }
        updated = dict(existing, pet_types=["Cats"])
        ctx, conn, cur = mock_db(fetchone=[SHOP_ROW, existing, updated], fetchall=[[FOCUSED, CAT_TYPE]])
        patches = focus_on(shop_router)
        with patch.object(shop_router, "get_db", ctx), \
             patch.object(shop_router.cache, "invalidate_prefix"), \
             patches[0], patches[1]:
            shop_router.update_service_package(3, ServicePackageUpdate(pet_types=["Cats"]), OWNER)
        _, params = sql_and_params(cur, "UPDATE shop_service_packages")
        self.assertEqual(params[2], ["Cats"])


class StorefrontFocusTests(unittest.TestCase):
    def test_home_scopes_pet_types_and_featured(self):
        ctx, conn, cur = mock_db(fetchall=[])
        patches = focus_on(storefront)
        with patch.object(storefront, "get_db", ctx), \
             patch.object(storefront.cache, "get", return_value=None), \
             patch.object(storefront.cache, "set"), \
             patches[0], patches[1]:
            storefront.storefront_home(lat=9.9, lng=78.1, pincode="")
        pt_sql, pt_params = sql_and_params(cur, "FROM pet_types")
        self.assertIn("WHERE slug = ANY(%s)", pt_sql)
        self.assertEqual(pt_params[0], ["dogs"])
        feat_sql, _ = sql_and_params(cur, "FROM master_products mp")
        self.assertIn("AND pt.slug = ANY(%s)", feat_sql)

    def test_products_forces_effective_pet(self):
        ctx, conn, cur = mock_db(fetchone_value={"c": 1, "cnt": 0, "min_price": None, "max_price": None}, fetchall=[])
        patches = focus_on(storefront)
        with patch.object(storefront, "get_db", ctx), \
             patch.object(storefront.cache, "get", return_value=None), \
             patch.object(storefront.cache, "set"), \
             patch.object(storefront, "ensure_product_facet_schema"), \
             patches[0], patches[1]:
            storefront.list_products(
                pet="cats", category=None, subcategory=None, brand=None,
                tag=None, tags=None, life_stage=None, breed_size=None,
                diet=None, concern=None, pack_size=None, min_price=None,
                max_price=None, min_discount=None, in_stock=False,
                deliverable_only=False, q=None, shop_id=None,
                lat=9.9, lng=78.1, pincode="", sort="featured", page=1, page_size=24,
            )
        _, params = sql_and_params(cur, "pt.slug = %s")
        self.assertIn("dogs", params)
        self.assertNotIn("cats", params)

    def test_services_allow_dogs_and_cats(self):
        shop_row = {
            "id": 42, "name": "Pet Care", "locality": "Anna Nagar", "status": "approved",
            "offers_grooming": True, "offers_hostel": False, "offers_vet": False,
            "offers_training": False, "offers_mating": False, "latitude": 9.93, "longitude": 78.15,
            "rating": 4.5, "review_count": 10, "phone": "919842100001", "image_url": "",
            "address": "addr", "slug": "pet-care", "pincode": "625020",
            "grooming_pickup_drop": False, "hostel_pickup_drop": False,
            "pickup_drop_per_km_inr": 0, "vet_specialization": "",
            "max_delivery_km": 12.0, "free_delivery_above_inr": 1500.0,
        }
        pkg_row = {
            "id": 8, "shop_id": 42, "service_type": "grooming", "variant_name": "Cat Groom",
            "pet_types": ["Cats"], "price_inr": 800, "price_on_request": False,
            "duration_label": "", "description": "", "is_active": True,
        }
        # service_pet_types lookup -> shops -> packages -> payload pet_types
        ctx, conn, cur = mock_db(
            fetchall=[[FOCUSED, CAT_TYPE], [shop_row], [pkg_row], [FOCUSED, CAT_TYPE]],
        )
        patches = focus_on(storefront)
        with patch.object(storefront, "get_db", ctx), \
             patch.object(storefront.cache, "get", return_value=None), \
             patch.object(storefront.cache, "set"), \
             patches[0], patches[1]:
            result = storefront.list_services(pet="cats", service_type=None, q=None, lat=9.9, lng=78.1)
        svc_sql, svc_params = sql_and_params(cur, "WHERE slug = ANY(%s)")
        self.assertEqual(svc_params[0], ["dogs", "cats"])
        _, pkg_params = sql_and_params(cur, "ANY(pet_types)")
        self.assertIn("Cats", pkg_params)
        self.assertEqual(len(result["pet_types"]), 2)
        self.assertEqual(result["services"][0]["packages"][0]["variant_name"], "Cat Groom")


class MyPetsFocusTests(unittest.TestCase):
    def test_get_my_pets_scopes_pet_types_list(self):
        ctx, conn, cur = mock_db(fetchall=[], fetchone_value=None)
        patches = focus_on(storefront)
        with patch.object(storefront, "get_db", ctx), \
             patch.object(storefront, "ensure_location_tables"), \
             patches[0], patches[1]:
            storefront.get_my_pets({"id": 7})
        pt_sql, pt_params = sql_and_params(cur, "FROM pet_types")
        self.assertIn("WHERE slug = ANY(%s)", pt_sql)
        self.assertEqual(pt_params[0], ["dogs"])


if __name__ == "__main__":
    unittest.main()
