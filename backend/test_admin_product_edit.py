import os
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import psycopg
from fastapi import HTTPException
from psycopg import sql
from psycopg.rows import dict_row

from app.routers import admin


ADMIN = {"id": 1, "role": "admin", "full_name": "Test Admin", "email": "admin@test.local"}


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


def existing_product(**overrides):
    row = {field: None for field in admin._EDITABLE_PRODUCT_FIELDS}
    row.update(
        {
            "id": 10,
            "name": "Old Name",
            "slug": "old-name",
            "brand_id": 1,
            "pet_type_id": 1,
            "category_id": 1,
            "subcategory_id": None,
            "description": "old",
            "image_url": "/img.jpg",
            "tags": [],
            "specifications_json": {},
            "is_featured": False,
            "is_active": True,
        }
    )
    row.update(overrides)
    return row


class ProductWhereTests(unittest.TestCase):
    def test_exclude_drops_own_dimension(self):
        where, params = admin._product_where("royal", 1, 2, 3, 4, "active", exclude="cat")
        self.assertNotIn("mp.category_id = %s", where)
        for fragment in ("mp.pet_type_id = %s", "mp.subcategory_id = %s", "mp.brand_id = %s", "mp.is_active = TRUE"):
            self.assertIn(fragment, where)
        self.assertEqual(len(params), 4 + 3)  # 4 search likes + pet + sub + brand

    def test_status_exclude(self):
        where, _ = admin._product_where(None, None, None, None, None, "active", exclude="status")
        self.assertNotIn("is_active", where)

    def test_needs_review_clause(self):
        where, params = admin._product_where(None, None, None, None, None, None, needs_review=True)
        self.assertIn("_low_confidence", where)
        self.assertIn("mp.image_url", where)
        self.assertEqual(params, [])

    def test_no_filters(self):
        where, params = admin._product_where(None, None, None, None, None, None)
        self.assertEqual(where, "TRUE")
        self.assertEqual(params, [])


class UpdateProductValidationTests(unittest.TestCase):
    def test_empty_body_rejected_before_db(self):
        with self.assertRaises(HTTPException) as ctx:
            admin.update_master_product(10, admin.UpdateMasterProductRequest(), ADMIN)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_missing_product_404(self):
        db, _, _ = mock_db(fetchone=[None])
        with patch.object(admin, "get_db", db), self.assertRaises(HTTPException) as ctx:
            admin.update_master_product(10, admin.UpdateMasterProductRequest(name="New"), ADMIN)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_blank_name_400(self):
        db, _, _ = mock_db(fetchone=[existing_product()])
        with patch.object(admin, "get_db", db), self.assertRaises(HTTPException) as ctx:
            admin.update_master_product(10, admin.UpdateMasterProductRequest(name="   "), ADMIN)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_category_pet_mismatch_400(self):
        db, _, _ = mock_db(fetchone=[existing_product(), {"pet_type_id": 2}])
        with patch.object(admin, "get_db", db), self.assertRaises(HTTPException) as ctx:
            admin.update_master_product(10, admin.UpdateMasterProductRequest(category_id=20), ADMIN)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_subcategory_category_mismatch_400(self):
        db, _, _ = mock_db(
            fetchone=[existing_product(), {"pet_type_id": 1}, {"category_id": 5}]
        )
        with patch.object(admin, "get_db", db), self.assertRaises(HTTPException) as ctx:
            admin.update_master_product(10, admin.UpdateMasterProductRequest(subcategory_id=30), ADMIN)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_description_update_commits_and_audits(self):
        updated = existing_product(description="new desc")
        db, conn, cur = mock_db(fetchone=[existing_product(), {"pet_type_id": 1}, updated])
        with patch.object(admin, "get_db", db):
            result = admin.update_master_product(
                10, admin.UpdateMasterProductRequest(description="new desc"), ADMIN
            )
        self.assertEqual(result["product"]["description"], "new desc")
        conn.commit.assert_called_once()
        update_sql = next(
            c.args[0] for c in cur.execute.call_args_list if "UPDATE master_products" in c.args[0]
        )
        self.assertIn("description = %s", update_sql)
        audit = next(
            c for c in cur.execute.call_args_list if "INSERT INTO audit_logs" in c.args[0]
        )
        self.assertIn("master_product_updated", audit.args[1])


class CreateBrandTests(unittest.TestCase):
    def test_blank_name_400(self):
        with self.assertRaises(HTTPException) as ctx:
            admin.create_brand(admin.CreateBrandRequest(name="   "), ADMIN)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_unslugifiable_name_400(self):
        with self.assertRaises(HTTPException) as ctx:
            admin.create_brand(admin.CreateBrandRequest(name="!!!"), ADMIN)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_existing_name_returns_brand_without_insert(self):
        row = {"id": 7, "name": "Acme", "slug": "acme"}
        db, conn, cur = mock_db(fetchone=[row])
        with patch.object(admin, "get_db", db):
            result = admin.create_brand(admin.CreateBrandRequest(name="acme"), ADMIN)
        self.assertFalse(result["created"])
        self.assertEqual(result["brand"]["id"], 7)
        self.assertFalse(
            any("INSERT INTO brands" in c.args[0] for c in cur.execute.call_args_list)
        )
        conn.commit.assert_not_called()

    def test_new_brand_inserts_audits_commits(self):
        brand = {"id": 9, "name": "Acme", "slug": "acme"}
        db, conn, cur = mock_db(fetchone=[None, brand], fetchall=[])
        with patch.object(admin, "get_db", db):
            result = admin.create_brand(admin.CreateBrandRequest(name="Acme"), ADMIN)
        self.assertTrue(result["created"])
        self.assertEqual(result["brand"], brand)
        insert = next(
            c for c in cur.execute.call_args_list if "INSERT INTO brands" in c.args[0]
        )
        self.assertEqual(insert.args[1], ("Acme", "acme"))
        audit = next(
            c for c in cur.execute.call_args_list if "INSERT INTO audit_logs" in c.args[0]
        )
        self.assertIn("brand_created", audit.args[1])
        conn.commit.assert_called_once()

    def test_slug_collision_gets_suffix(self):
        brand = {"id": 10, "name": "Acme!", "slug": "acme-3"}
        db, _, cur = mock_db(
            fetchone=[None, brand],
            fetchall=[{"slug": "acme"}, {"slug": "acme-2"}],
        )
        with patch.object(admin, "get_db", db):
            result = admin.create_brand(admin.CreateBrandRequest(name="Acme!"), ADMIN)
        self.assertTrue(result["created"])
        insert = next(
            c for c in cur.execute.call_args_list if "INSERT INTO brands" in c.args[0]
        )
        self.assertEqual(insert.args[1], ("Acme!", "acme-3"))


class UpdateVariantValidationTests(unittest.TestCase):
    def variant_row(self, **overrides):
        row = {
            "id": 5,
            "master_product_id": 10,
            "sku": "OLD-SKU",
            "label": "1 kg",
            "weight_grams": 1000,
            "mrp_inr": 100,
            "is_active": True,
        }
        row.update(overrides)
        return row

    def test_empty_body_rejected_before_db(self):
        with self.assertRaises(HTTPException) as ctx:
            admin.update_product_variant(5, admin.UpdateVariantRequest(), ADMIN)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_sku_conflict_409(self):
        db, _, _ = mock_db(fetchone=[self.variant_row(), {"id": 9}])
        with patch.object(admin, "get_db", db), self.assertRaises(HTTPException) as ctx:
            admin.update_product_variant(5, admin.UpdateVariantRequest(sku="taken-sku"), ADMIN)
        self.assertEqual(ctx.exception.status_code, 409)

    def test_nonpositive_mrp_400(self):
        db, _, _ = mock_db(fetchone=[self.variant_row()])
        with patch.object(admin, "get_db", db), self.assertRaises(HTTPException) as ctx:
            admin.update_product_variant(5, admin.UpdateVariantRequest(mrp_inr=0), ADMIN)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_deactivate_reports_active_listings(self):
        db, _, _ = mock_db(
            fetchone=[self.variant_row(), {"cnt": 3}, self.variant_row(is_active=False)]
        )
        with patch.object(admin, "get_db", db):
            result = admin.update_product_variant(5, admin.UpdateVariantRequest(is_active=False), ADMIN)
        self.assertEqual(result["active_listings"], 3)
        self.assertFalse(result["variant"]["is_active"])


class ImageEndpointValidationTests(unittest.TestCase):
    def test_update_image_empty_body_400(self):
        with self.assertRaises(HTTPException) as ctx:
            admin.update_product_image(1, admin.UpdateProductImageRequest(), ADMIN)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_add_image_missing_product_404(self):
        db, _, _ = mock_db(fetchone=[None])
        with patch.object(admin, "get_db", db), self.assertRaises(HTTPException) as ctx:
            admin.add_product_image(10, admin.AddProductImageRequest(image_url="/a.jpg"), ADMIN)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_upload_rejects_non_image(self):
        import asyncio
        import io

        class FakeUpload:
            filename = "doc.pdf"
            content_type = "application/pdf"

            async def read(self):
                return b"pdf-bytes"

        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(admin.upload_product_image(10, FakeUpload(), False, ADMIN))
        self.assertEqual(ctx.exception.status_code, 400)

    def test_upload_rejects_empty_file(self):
        import asyncio

        class FakeUpload:
            filename = "a.jpg"
            content_type = "image/jpeg"

            async def read(self):
                return b""

        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(admin.upload_product_image(10, FakeUpload(), False, ADMIN))
        self.assertEqual(ctx.exception.status_code, 400)


@unittest.skipUnless(
    os.getenv("ADMIN_DB_TESTS") == "1",
    "Set ADMIN_DB_TESTS=1 and DATABASE_URL for isolated PostgreSQL tests",
)
class AdminProductEditDbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_url = os.environ["DATABASE_URL"]
        schema_name = f"admin_test_{uuid4().hex}"
        cls.schema = sql.Identifier(schema_name)
        database_dir = Path(__file__).resolve().parents[1] / "database"
        with psycopg.connect(cls.database_url) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(cls.schema))
            conn.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(cls.schema))
            conn.execute((database_dir / "schema.sql").read_text(encoding="utf-8"))
        cls.addClassCleanup(cls.drop_schema)
        with cls.database() as conn:
            for mig in ("005_product_facets.sql", "006_product_updated_at.sql"):
                conn.execute((database_dir / "migrations" / mig).read_text(encoding="utf-8"))

    @classmethod
    def drop_schema(cls):
        with psycopg.connect(cls.database_url) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(cls.schema))

    @classmethod
    @contextmanager
    def database(cls):
        with psycopg.connect(cls.database_url, row_factory=dict_row) as conn:
            conn.execute(sql.SQL("SET search_path TO {}, public").format(cls.schema))
            yield conn

    def setUp(self):
        patch.object(admin, "get_db", self.database).start()
        patch.object(admin, "ensure_product_facet_schema", lambda: None).start()
        patch.object(admin, "ensure_catalog_audit_schema", lambda: None).start()
        self.addCleanup(patch.stopall)
        tag = uuid4().hex[:8]
        with self.database() as conn:
            self.admin_user = conn.execute(
                "INSERT INTO users (email, password_hash, full_name, role) VALUES (%s, 'x', 'Admin', 'admin') RETURNING *",
                (f"admin-{tag}@test.local",),
            ).fetchone()
            self.user = {"id": self.admin_user["id"], "role": "admin"}
            self.pet = conn.execute(
                "INSERT INTO pet_types (name, slug) VALUES (%s, %s) RETURNING *",
                (f"Dogs-{tag}", f"dogs-{tag}"),
            ).fetchone()
            self.cat = conn.execute(
                "INSERT INTO categories (pet_type_id, name, slug) VALUES (%s, %s, %s) RETURNING *",
                (self.pet["id"], f"Food-{tag}", f"food-{tag}"),
            ).fetchone()
            self.sub = conn.execute(
                "INSERT INTO subcategories (category_id, name, slug) VALUES (%s, %s, %s) RETURNING *",
                (self.cat["id"], f"Dry-{tag}", f"dry-{tag}"),
            ).fetchone()
            self.brand = conn.execute(
                "INSERT INTO brands (name, slug) VALUES (%s, %s) RETURNING *",
                (f"Brand-{tag}", f"brand-{tag}"),
            ).fetchone()
            self.brand2 = conn.execute(
                "INSERT INTO brands (name, slug) VALUES (%s, %s) RETURNING *",
                (f"BrandB-{tag}", f"brandb-{tag}"),
            ).fetchone()

    def make_product(self, conn, tag, **overrides):
        row = {
            "name": f"Product {tag}",
            "slug": f"product-{tag}",
            "brand_id": self.brand["id"],
            "pet_type_id": self.pet["id"],
            "category_id": self.cat["id"],
            "subcategory_id": None,
            "description": "desc",
            "image_url": "/img.jpg",
            "tags": ["Puppy Essential"],
            "is_active": True,
        }
        row.update(overrides)
        return conn.execute(
            """
            INSERT INTO master_products (name, slug, brand_id, pet_type_id, category_id, subcategory_id, description, image_url, tags, is_active)
            VALUES (%(name)s, %(slug)s, %(brand_id)s, %(pet_type_id)s, %(category_id)s, %(subcategory_id)s, %(description)s, %(image_url)s, %(tags)s, %(is_active)s)
            RETURNING *
            """,
            row,
        ).fetchone()

    def make_variant(self, conn, product_id, sku, **overrides):
        row = {"sku": sku, "label": "1 kg", "weight_grams": 1000, "mrp_inr": 500}
        row.update(overrides)
        return conn.execute(
            "INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr) VALUES (%(pid)s, %(sku)s, %(label)s, %(weight_grams)s, %(mrp_inr)s) RETURNING *",
            {"pid": product_id, **row},
        ).fetchone()

    def test_patch_updates_fields_audits_and_refreshes_facets(self):
        tag = uuid4().hex[:8]
        with self.database() as conn:
            product = self.make_product(conn, tag)
        result = admin.update_master_product(
            product["id"],
            admin.UpdateMasterProductRequest(
                name="Renamed Puppy Food", subcategory_id=self.sub["id"], tags=["Grain-Free"]
            ),
            self.user,
        )
        self.assertEqual(result["product"]["name"], "Renamed Puppy Food")
        self.assertEqual(result["product"]["subcategory_id"], self.sub["id"])
        with self.database() as conn:
            audit = conn.execute(
                "SELECT * FROM audit_logs WHERE entity_id = %s AND action = 'master_product_updated'",
                (product["id"],),
            ).fetchone()
            self.assertIsNotNone(audit)
            facets = conn.execute(
                "SELECT facet_type, facet_value FROM product_facets WHERE master_product_id = %s",
                (product["id"],),
            ).fetchall()
            self.assertIn(("life_stage", "puppy"), [(f["facet_type"], f["facet_value"]) for f in facets])
            self.assertIn(("special_diet", "grain-free"), [(f["facet_type"], f["facet_value"]) for f in facets])
            updated = conn.execute(
                "SELECT updated_at, created_at FROM master_products WHERE id = %s", (product["id"],)
            ).fetchone()
            self.assertGreaterEqual(updated["updated_at"], updated["created_at"])

    def test_wrong_subcategory_rejected(self):
        tag = uuid4().hex[:8]
        with self.database() as conn:
            other_cat = conn.execute(
                "INSERT INTO categories (pet_type_id, name, slug) VALUES (%s, %s, %s) RETURNING *",
                (self.pet["id"], f"Other-{tag}", f"other-{tag}"),
            ).fetchone()
            other_sub = conn.execute(
                "INSERT INTO subcategories (category_id, name, slug) VALUES (%s, %s, %s) RETURNING *",
                (other_cat["id"], f"Sub-{tag}", f"sub-{tag}"),
            ).fetchone()
            product = self.make_product(conn, tag)
        with self.assertRaises(HTTPException) as ctx:
            admin.update_master_product(
                product["id"], admin.UpdateMasterProductRequest(subcategory_id=other_sub["id"]), self.user
            )
        self.assertEqual(ctx.exception.status_code, 400)

    def test_variant_edit_feeds_recently_updated(self):
        tag = uuid4().hex[:8]
        with self.database() as conn:
            product = self.make_product(conn, tag)
            variant = self.make_variant(conn, product["id"], f"SKU-{tag}")
        result = admin.update_product_variant(
            variant["id"], admin.UpdateVariantRequest(mrp_inr=650), self.user
        )
        self.assertEqual(float(result["variant"]["mrp_inr"]), 650)
        feed = admin.admin_recently_updated_products(limit=10, user=self.user)
        entry = next((p for p in feed["products"] if p["id"] == product["id"]), None)
        self.assertIsNotNone(entry)
        self.assertIsNotNone(entry["updated_by"])
        self.assertEqual(entry["updated_by"]["action"], "variant_updated")

    def test_recently_updated_skips_untouched_products(self):
        tag = uuid4().hex[:8]
        with self.database() as conn:
            self.make_product(conn, tag)
        feed = admin.admin_recently_updated_products(limit=100, user=self.user)
        self.assertNotIn(f"product-{tag}", [p["slug"] for p in feed["products"]])

    def test_filter_options_are_disjunctive(self):
        tag = uuid4().hex[:8]
        with self.database() as conn:
            self.make_product(conn, f"a-{tag}")
            self.make_product(conn, f"b-{tag}", brand_id=self.brand2["id"], is_active=False)
        # Pet filter applied: both brands count their products under this pet
        options = admin.admin_product_filter_options(pet_type_id=self.pet["id"], user=self.user)
        counts = {b["id"]: b["count"] for b in options["brands"]}
        self.assertEqual(counts[self.brand["id"]], 1)
        self.assertEqual(counts[self.brand2["id"]], 1)
        # Brand filter applied: pet counts collapse to products of that brand
        options = admin.admin_product_filter_options(brand_id=self.brand["id"], user=self.user)
        pet = next(p for p in options["pet_types"] if p["id"] == self.pet["id"])
        self.assertEqual(pet["count"], 1)
        statuses = {s["value"]: s["count"] for s in options["statuses"]}
        self.assertEqual(statuses["active"], 1)
        self.assertEqual(statuses["inactive"], 0)
        # Inactive product lives under brand2
        options = admin.admin_product_filter_options(brand_id=self.brand2["id"], user=self.user)
        statuses = {s["value"]: s["count"] for s in options["statuses"]}
        self.assertEqual(statuses["active"], 0)
        self.assertEqual(statuses["inactive"], 1)

    def test_create_brand_inserts_and_dedupes(self):
        tag = uuid4().hex[:8]
        result = admin.create_brand(admin.CreateBrandRequest(name=f"New Brand {tag}"), self.user)
        self.assertTrue(result["created"])
        self.assertEqual(result["brand"]["slug"], f"new-brand-{tag}")
        again = admin.create_brand(admin.CreateBrandRequest(name=f"new brand {tag}"), self.user)
        self.assertFalse(again["created"])
        self.assertEqual(again["brand"]["id"], result["brand"]["id"])
        with self.database() as conn:
            audit = conn.execute(
                "SELECT * FROM audit_logs WHERE entity_id = %s AND action = 'brand_created'",
                (result["brand"]["id"],),
            ).fetchone()
            self.assertIsNotNone(audit)

    def test_image_primary_syncs_master_image(self):
        tag = uuid4().hex[:8]
        with self.database() as conn:
            product = self.make_product(conn, tag)
        img = admin.add_product_image(
            product["id"],
            admin.AddProductImageRequest(image_url="/new-main.jpg", is_primary=True),
            self.user,
        )["image"]
        with self.database() as conn:
            mp = conn.execute("SELECT image_url FROM master_products WHERE id = %s", (product["id"],)).fetchone()
            self.assertEqual(mp["image_url"], "/new-main.jpg")
        admin.delete_product_image(img["id"], self.user)
        with self.database() as conn:
            remaining = conn.execute(
                "SELECT COUNT(*) AS c FROM product_images WHERE master_product_id = %s", (product["id"],)
            ).fetchone()
            self.assertEqual(remaining["c"], 0)


if __name__ == "__main__":
    unittest.main()
