"""Per-variant product images (migration 014 / spec: variant image per pack
option — e.g. "with container" vs "refill").

- PATCH /api/admin/variants/{id} accepts image_url; explicit null/blank clears.
- POST /api/admin/variants/{id}/image-upload stores a file in Supabase and sets
  the column, deleting the replaced object after commit.
- GET /api/storefront/products/{slug} returns variant image_url plus a
  product_images gallery.
- Checkout snapshots COALESCE(pv.image_url, mp.image_url) into order_items.

Mocked DB everywhere — no database required.
"""
import asyncio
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

from app.routers import admin, shop, storefront
from app.services import variant_images

DATABASE_DIR = Path(__file__).resolve().parents[1] / "database"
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


def variant_row(**overrides):
    row = {
        "id": 5,
        "master_product_id": 10,
        "sku": "OLD-SKU",
        "label": "1 kg",
        "weight_grams": 1000,
        "mrp_inr": 100,
        "image_url": None,
        "is_active": True,
    }
    row.update(overrides)
    return row


class FakeUpload:
    def __init__(self, filename="v.jpg", content_type="image/jpeg", data=b"img"):
        self.filename = filename
        self.content_type = content_type
        self._data = data

    async def read(self):
        return self._data


class EnsureSchemaTests(unittest.TestCase):
    def test_alter_runs_on_caller_connection(self):
        variant_images._reset_variant_image_schema()
        conn = MagicMock()
        variant_images.ensure_variant_image_schema(conn)
        cur = conn.cursor.return_value.__enter__.return_value
        self.assertTrue(
            any("ADD COLUMN IF NOT EXISTS image_url" in c.args[0] for c in cur.execute.call_args_list)
        )
        conn.commit.assert_called()

    def test_second_call_is_noop(self):
        variant_images._reset_variant_image_schema()
        conn = MagicMock()
        variant_images.ensure_variant_image_schema(conn)
        conn.reset_mock()
        variant_images.ensure_variant_image_schema(conn)
        conn.cursor.assert_not_called()
        variant_images._reset_variant_image_schema()

    def test_schema_and_migration_declare_column(self):
        schema = (DATABASE_DIR / "schema.sql").read_text(encoding="utf-8")
        self.assertIn("image_url TEXT", schema)
        migration = (DATABASE_DIR / "migrations/014_variant_image.sql").read_text(encoding="utf-8")
        self.assertIn("ADD COLUMN IF NOT EXISTS image_url", migration)


class VariantImagePatchTests(unittest.TestCase):
    def _patch(self, body, fetchone):
        db, conn, cur = mock_db(fetchone=fetchone)
        with patch.object(admin, "get_db", db):
            result = admin.update_product_variant(5, body, ADMIN)
        return result, cur

    def test_set_image_url_updates_column(self):
        result, cur = self._patch(
            admin.UpdateVariantRequest(image_url=" https://x/v.jpg "),
            [variant_row(), {"cnt": 0}, variant_row(image_url="https://x/v.jpg")],
        )
        update = next(c for c in cur.execute.call_args_list if "UPDATE product_variants" in c.args[0])
        self.assertIn("image_url = %s", update.args[0])
        self.assertIn("https://x/v.jpg", update.args[1])
        self.assertEqual(result["variant"]["image_url"], "https://x/v.jpg")

    def test_explicit_null_clears(self):
        _, cur = self._patch(
            admin.UpdateVariantRequest(image_url=None),
            [variant_row(image_url="https://x/old.jpg"), {"cnt": 0}, variant_row()],
        )
        update = next(c for c in cur.execute.call_args_list if "UPDATE product_variants" in c.args[0])
        self.assertIn("image_url = %s", update.args[0])
        self.assertIn(None, update.args[1])

    def test_blank_string_clears(self):
        _, cur = self._patch(
            admin.UpdateVariantRequest(image_url="   "),
            [variant_row(image_url="https://x/old.jpg"), {"cnt": 0}, variant_row()],
        )
        update = next(c for c in cur.execute.call_args_list if "UPDATE product_variants" in c.args[0])
        self.assertIn("image_url = %s", update.args[0])
        self.assertIn(None, update.args[1])

    def test_omitted_image_url_not_touched(self):
        _, cur = self._patch(
            admin.UpdateVariantRequest(label="2 kg"),
            [variant_row(image_url="https://x/keep.jpg"), {"cnt": 0}, variant_row(label="2 kg")],
        )
        update = next(c for c in cur.execute.call_args_list if "UPDATE product_variants" in c.args[0])
        self.assertNotIn("image_url", update.args[0])


class VariantImageUploadTests(unittest.TestCase):
    def test_rejects_non_image(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(admin.upload_variant_image(5, FakeUpload(content_type="application/pdf"), ADMIN))
        self.assertEqual(ctx.exception.status_code, 400)

    def test_rejects_empty_file(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(admin.upload_variant_image(5, FakeUpload(data=b""), ADMIN))
        self.assertEqual(ctx.exception.status_code, 400)

    def test_missing_variant_404(self):
        db, _, _ = mock_db(fetchone=[None])
        with patch.object(admin, "get_db", db), self.assertRaises(HTTPException) as ctx:
            asyncio.run(admin.upload_variant_image(5, FakeUpload(), ADMIN))
        self.assertEqual(ctx.exception.status_code, 404)

    def test_upload_sets_column_and_deletes_old(self):
        db, conn, cur = mock_db(
            fetchone=[
                {"id": 5, "image_url": "https://old/x.jpg", "master_product_id": 10, "name": "P"},
                variant_row(image_url="https://new/v.jpg"),
            ]
        )
        uploader = MagicMock(return_value={"url": "https://new/v.jpg"})
        with (
            patch.object(admin, "get_db", db),
            patch.object(admin, "upload_to_supabase_storage", uploader),
            patch.object(admin, "delete_from_supabase_storage") as deleter,
        ):
            result = asyncio.run(admin.upload_variant_image(5, FakeUpload(), ADMIN))
        self.assertEqual(result["url"], "https://new/v.jpg")
        self.assertEqual(uploader.call_args.kwargs["folder"], "products/10")
        update = next(c for c in cur.execute.call_args_list if "UPDATE product_variants SET image_url" in c.args[0])
        self.assertEqual(update.args[1], ("https://new/v.jpg", 5))
        deleter.assert_called_once_with("https://old/x.jpg")
        conn.commit.assert_called()


class StorefrontProductDetailTests(unittest.TestCase):
    def test_detail_returns_variant_images_and_gallery(self):
        slug = f"vimg-{uuid4().hex[:6]}"
        product = {
            "id": 10, "name": "Petrosa", "slug": slug, "pet_type_slug": "dogs",
            "image_url": "https://x/main.jpg",
        }
        variant = variant_row(image_url="https://x/container.jpg")
        gallery = [{"image_url": "https://x/g1.jpg", "alt_text": "", "is_primary": True, "sort_order": 0}]

        db, _, cur = mock_db(fetchone=[product])
        cur.fetchall.side_effect = [[variant], gallery, []]  # variants, images, offers
        with (
            patch.object(storefront, "get_db", db),
            patch.object(storefront, "ensure_variant_image_schema"),
        ):
            result = storefront.product_detail(slug, 9.92, 78.11, "")
        self.assertEqual(result["variants"][0]["image_url"], "https://x/container.jpg")
        self.assertEqual(result["images"], gallery)


class CheckoutSnapshotTests(unittest.TestCase):
    def test_order_items_snapshot_variant_image(self):
        order_row = {"id": 7, "order_number": "PB-2026-1234"}
        listing = {
            "id": 11, "shop_id": 42, "variant_id": 21, "variant_label": "1 kg + Container",
            "product_name": "Petrosa", "image_url": "https://x/container.jpg",
            "shop_name": "Test Pets", "latitude": 9.93, "longitude": 78.12,
            "max_delivery_km": 12.0, "free_delivery_above_inr": 1500,
            "price_inr": 499, "stock_qty": 10, "is_active": True,
        }
        db, _, cur = mock_db(fetchone=[listing, order_row])
        body = storefront.CheckoutRequest(
            items=[storefront.CartItemIn(listing_id=11, quantity=1)],
            delivery_address="12, 4th Cross St", delivery_locality="Anna Nagar",
            delivery_pincode="625020", customer_phone="+919876543210",
            lat=9.9412, lng=78.1345, notes="",
        )
        svc = MagicMock(return_value={"deliverable": True, "distance_km": 2.0, "delivery_fee_inr": 0})
        with (
            patch.object(storefront, "get_db", db),
            patch.object(storefront, "ensure_location_tables"),
            patch.object(storefront, "ensure_variant_image_schema"),
            patch.object(storefront, "serviceability_by_id", svc),
        ):
            storefront.create_cod_order(body, user={"id": 5, "role": "customer"})

        select = next(c for c in cur.execute.call_args_list if "FROM shop_listings" in c.args[0])
        self.assertIn("COALESCE(pv.image_url, mp.image_url)", select.args[0])
        item_insert = next(c for c in cur.execute.call_args_list if "INSERT INTO order_items" in c.args[0])
        self.assertIn("https://x/container.jpg", item_insert.args[1])


class ShopMasterProductDetailTests(unittest.TestCase):
    """GET /api/shop/master-products/{id} — the detail modal data for shops:
    product info + every variant (with COALESCE'd image) + this shop's
    listing state per variant."""

    def test_returns_product_variants_images(self):
        product = {"id": 10, "name": "Petrosa", "image_url": "https://x/main.jpg"}
        variant = {
            "variant_id": 5, "variant_label": "1 kg + Container", "sku": "V1",
            "image_url": "https://x/container.jpg", "existing_listing_id": None,
        }
        gallery = [{"image_url": "https://x/g1.jpg"}]
        db, _, cur = mock_db(fetchone=[{"id": 42}, product])
        cur.fetchall.side_effect = [[variant], gallery]
        with patch.object(shop, "get_db", db):
            result = shop.shop_master_product_detail(10, ADMIN)
        self.assertEqual(result["product"]["name"], "Petrosa")
        self.assertEqual(result["variants"], [variant])
        self.assertEqual(result["images"], gallery)
        variant_q = next(c for c in cur.execute.call_args_list if "FROM product_variants pv" in c.args[0])
        self.assertIn("COALESCE(pv.image_url, mp.image_url)", variant_q.args[0])
        self.assertEqual(variant_q.args[1][0], 42)  # listings scoped to caller's shop

    def test_missing_product_404(self):
        db, _, _ = mock_db(fetchone=[{"id": 42}, None])
        with patch.object(shop, "get_db", db), self.assertRaises(HTTPException) as ctx:
            shop.shop_master_product_detail(999, ADMIN)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_listings_query_exposes_product_id(self):
        db, _, cur = mock_db(fetchone=[{"id": 42}, {"cnt": 0}])
        with patch.object(shop, "get_db", db):
            shop.get_shop_listings(None, None, None, None, None, None, None, 1, 15, ADMIN)
        select = next(c for c in cur.execute.call_args_list if "SELECT sl.*," in c.args[0])
        self.assertIn("mp.id AS product_id", select.args[0])
        self.assertIn("COALESCE(pv.image_url, mp.image_url)", select.args[0])


@unittest.skipUnless(
    os.getenv("ADMIN_DB_TESTS") == "1",
    "Set ADMIN_DB_TESTS=1 and DATABASE_URL for isolated PostgreSQL tests",
)
class VariantImageDbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_url = os.environ["DATABASE_URL"]
        schema_name = f"vimg_test_{uuid4().hex}"
        cls.schema = sql.Identifier(schema_name)
        with psycopg.connect(cls.database_url) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(cls.schema))
            conn.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(cls.schema))
            conn.execute((DATABASE_DIR / "schema.sql").read_text(encoding="utf-8"))
        cls.addClassCleanup(cls.drop_schema)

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
        self.addCleanup(patch.stopall)
        tag = uuid4().hex[:8]
        with self.database() as conn:
            self.user = {"id": 1, "role": "admin"}
            product = conn.execute(
                """
                INSERT INTO master_products (name, slug, description, image_url)
                VALUES (%s, %s, 'd', '/img.jpg') RETURNING *
                """,
                (f"P{tag}", f"p-{tag}"),
            ).fetchone()
            self.variant = conn.execute(
                """
                INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr)
                VALUES (%s, %s, '1 kg', 1000, 500) RETURNING *
                """,
                (product["id"], f"SKU-{tag}"),
            ).fetchone()

    def test_patch_image_url_roundtrip_and_clear(self):
        admin.update_product_variant(
            self.variant["id"], admin.UpdateVariantRequest(image_url="https://x/v.jpg"), self.user
        )
        with self.database() as conn:
            row = conn.execute(
                "SELECT image_url FROM product_variants WHERE id = %s", (self.variant["id"],)
            ).fetchone()
            self.assertEqual(row["image_url"], "https://x/v.jpg")
        admin.update_product_variant(
            self.variant["id"], admin.UpdateVariantRequest(image_url=None), self.user
        )
        with self.database() as conn:
            row = conn.execute(
                "SELECT image_url FROM product_variants WHERE id = %s", (self.variant["id"],)
            ).fetchone()
            self.assertIsNone(row["image_url"])


if __name__ == "__main__":
    unittest.main()
