"""Shop branding storefronts (spec docs/specs/shop-branding-storefronts.md):
subdomain validation, shop request flow, admin approve/reject, host resolution.

Pure + mocked-DB tests only — no database or network required.
"""
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.routers import admin, shop, storefront
from app.routers.shop import StorefrontUpdate
from app.services import shop_storefront as ss
from app.services.shop_storefront import (
    BRAND_COLORS, extract_subdomain, normalize_hex_color, normalize_subdomain,
    resolve_brand, storefront_url, validate_subdomain,
)

OWNER = {"id": 1, "role": "shop_owner", "full_name": "Test Owner"}
ADMIN = {"id": 2, "role": "admin", "full_name": "Test Admin"}


def shop_row(**overrides):
    row = {
        "id": 42, "owner_user_id": 1, "name": "Happy Paws", "slug": "happy-paws",
        "status": "approved", "locality": "Anna Nagar", "address": "12 Main Rd",
        "phone": "9876543210", "image_url": None, "description": None,
        "rating": 4.5, "subdomain": None, "subdomain_status": None,
        "subdomain_requested_at": None, "subdomain_reviewed_at": None,
        "subdomain_admin_notes": None, "brand_logo_url": None,
        "brand_color": None, "brand_primary": None, "brand_secondary": None,
        "brand_tagline": None, "brand_hero_headline": None, "brand_hero_text": None,
        "brand_hero_cta": None, "brand_hero_image_url": None,
        "offers_products": True, "offers_grooming": True, "offers_hostel": False,
        "offers_vet": False, "offers_training": False, "offers_mating": False,
    }
    row.update(overrides)
    return row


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


class SubdomainValidationTests(unittest.TestCase):
    def test_valid_names(self):
        for name in ("happypaws", "pet-zone-9", "abc", "a" * 30):
            self.assertIsNone(validate_subdomain(name), name)

    def test_rejects_bad_shapes(self):
        for name, frag in (
            ("", "Choose"),
            ("ab", "at least 3"),
            ("a" * 31, "at most 30"),
            ("-pets", "hyphens"),
            ("pets-", "hyphens"),
            ("pet_shop", "lowercase"),
            ("pet shop", "lowercase"),
            ("pets.in", "lowercase"),
        ):
            self.assertIn(frag, validate_subdomain(name), name)

    def test_rejects_reserved(self):
        for name in ("www", "api", "admin", "mail", "smtp"):
            self.assertEqual(validate_subdomain(name), "This name is reserved — pick another")

    def test_normalize_lowers_and_strips(self):
        self.assertEqual(normalize_subdomain("  HappyPaws "), "happypaws")

    def test_extract_subdomain(self):
        self.assertEqual(extract_subdomain("happypaws.uyimo.in"), "happypaws")
        self.assertEqual(extract_subdomain("HAPPYPAWS.uyimo.in."), "happypaws")
        self.assertEqual(extract_subdomain("happypaws.uyimo.in:443"), "happypaws")
        self.assertIsNone(extract_subdomain("uyimo.in"))
        self.assertIsNone(extract_subdomain("a.b.uyimo.in"))
        self.assertIsNone(extract_subdomain("www.uyimo.in"))
        self.assertIsNone(extract_subdomain("happypaws.example.com"))
        self.assertIsNone(extract_subdomain(""))
        self.assertEqual(extract_subdomain("pets.lvh.me", base_domain="lvh.me"), "pets")

    def test_storefront_url(self):
        self.assertEqual(storefront_url("happypaws"), "https://happypaws.uyimo.in")
        self.assertEqual(storefront_url("pets", "lvh.me"), "https://pets.lvh.me")


class ShopStorefrontEndpointTests(unittest.TestCase):
    def setUp(self):
        patch.object(ss, "_schema_ready", True).start()
        self.cache = MagicMock()
        patch.object(shop, "cache", self.cache).start()
        self.addCleanup(patch.stopall)

    def test_availability_free(self):
        db, conn, cur = mock_db(fetchone=[shop_row(), None])
        with patch.object(shop, "get_db", db):
            res = shop.storefront_availability(name="happypaws", user=OWNER)
        self.assertTrue(res["available"])
        self.assertIsNone(res["reason"])

    def test_availability_taken(self):
        db, conn, cur = mock_db(fetchone=[shop_row(), {"?column?": 1}])
        with patch.object(shop, "get_db", db):
            res = shop.storefront_availability(name="happypaws", user=OWNER)
        self.assertFalse(res["available"])
        self.assertIn("taken", res["reason"])

    def test_availability_invalid_no_db_hit(self):
        res = shop.storefront_availability(name="!!", user=OWNER)
        self.assertFalse(res["available"])
        self.assertTrue(res["reason"])

    def test_patch_subdomain_goes_pending(self):
        updated = shop_row(subdomain="happypaws", subdomain_status="pending")
        db, conn, cur = mock_db(fetchone=[shop_row(), None, updated])
        with patch.object(shop, "get_db", db):
            res = shop.update_my_storefront(StorefrontUpdate(subdomain="HappyPaws"), OWNER)
        sql = [c.args[0] for c in cur.execute.call_args_list]
        pending = [s for s in sql if "subdomain_status = 'pending'" in s]
        self.assertTrue(pending)
        self.assertEqual(pending[0].count("%s") and pending[0], pending[0])
        self.assertEqual(res["storefront"]["subdomain"], "happypaws")
        self.assertEqual(res["storefront"]["status"], "pending")
        self.assertTrue(any("pg_notify" in s for s in sql))  # admin queue ping
        self.cache.invalidate_prefix.assert_called_once_with("storefront:")

    def test_patch_subdomain_taken_409(self):
        db, conn, cur = mock_db(fetchone=[shop_row(), {"?column?": 1}])
        with patch.object(shop, "get_db", db):
            with self.assertRaises(HTTPException) as ctx:
                shop.update_my_storefront(StorefrontUpdate(subdomain="happypaws"), OWNER)
        self.assertEqual(ctx.exception.status_code, 409)

    def test_patch_same_subdomain_no_repend(self):
        db, conn, cur = mock_db(fetchone=[shop_row(subdomain="happypaws", subdomain_status="approved"), shop_row(subdomain="happypaws", subdomain_status="approved")])
        with patch.object(shop, "get_db", db):
            res = shop.update_my_storefront(StorefrontUpdate(subdomain="happypaws"), OWNER)
        sql = " ".join(c.args[0] for c in cur.execute.call_args_list)
        self.assertNotIn("subdomain_status = 'pending'", sql)

    def test_patch_branding_only(self):
        db, conn, cur = mock_db(fetchone=[shop_row(), shop_row(brand_color="teal", brand_tagline="Woof!")])
        with patch.object(shop, "get_db", db):
            res = shop.update_my_storefront(
                StorefrontUpdate(brand_color="teal", brand_tagline=" Woof! "), OWNER
            )
        sql = [c.args[0] for c in cur.execute.call_args_list]
        self.assertTrue(any("brand_color" in s for s in sql))
        self.assertTrue(any("brand_tagline" in s for s in sql))
        self.assertNotIn("subdomain_status = 'pending'", " ".join(sql))
        self.assertEqual(res["storefront"]["brand_color"], "teal")

    def test_patch_unknown_color_400(self):
        db, conn, cur = mock_db(fetchone=[shop_row()])
        with patch.object(shop, "get_db", db):
            with self.assertRaises(HTTPException) as ctx:
                shop.update_my_storefront(StorefrontUpdate(brand_color="hotpink"), OWNER)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_patch_custom_hex_colors(self):
        db, conn, cur = mock_db(fetchone=[shop_row(), shop_row(brand_primary="#112233", brand_secondary="#a1b2c3")])
        with patch.object(shop, "get_db", db):
            res = shop.update_my_storefront(
                StorefrontUpdate(brand_primary="#112233", brand_secondary="#A1B2C3"), OWNER
            )
        calls = [(c.args[0], c.args[1]) for c in cur.execute.call_args_list]
        self.assertIn(("UPDATE shops SET brand_primary = %s WHERE id = %s", ("#112233", 42)), calls)
        self.assertIn(("UPDATE shops SET brand_secondary = %s WHERE id = %s", ("#a1b2c3", 42)), calls)
        self.assertEqual(res["storefront"]["brand_primary"], "#112233")

    def test_patch_custom_hex_clears_on_empty(self):
        db, conn, cur = mock_db(fetchone=[shop_row(brand_primary="#112233"), shop_row()])
        with patch.object(shop, "get_db", db):
            shop.update_my_storefront(StorefrontUpdate(brand_primary=""), OWNER)
        calls = [(c.args[0], c.args[1]) for c in cur.execute.call_args_list]
        self.assertIn(("UPDATE shops SET brand_primary = %s WHERE id = %s", (None, 42)), calls)

    def test_patch_bad_hex_400(self):
        db, conn, cur = mock_db(fetchone=[shop_row()])
        with patch.object(shop, "get_db", db):
            with self.assertRaises(HTTPException) as ctx:
                shop.update_my_storefront(StorefrontUpdate(brand_primary="teal"), OWNER)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_patch_hero_card_fields(self):
        db, conn, cur = mock_db(fetchone=[shop_row(), shop_row(brand_hero_headline="Hi there")])
        with patch.object(shop, "get_db", db):
            shop.update_my_storefront(
                StorefrontUpdate(
                    brand_hero_headline=" Hi there ",
                    brand_hero_text="Madurai's friendliest pet store",
                    brand_hero_cta="Browse treats",
                ),
                OWNER,
            )
        calls = [(c.args[0], c.args[1]) for c in cur.execute.call_args_list]
        self.assertIn(("UPDATE shops SET brand_hero_headline = %s WHERE id = %s", ("Hi there", 42)), calls)
        self.assertIn(("UPDATE shops SET brand_hero_text = %s WHERE id = %s", ("Madurai's friendliest pet store", 42)), calls)
        self.assertIn(("UPDATE shops SET brand_hero_cta = %s WHERE id = %s", ("Browse treats", 42)), calls)

    def test_patch_hero_blank_clears_to_null(self):
        db, conn, cur = mock_db(fetchone=[shop_row(brand_hero_headline="Hi"), shop_row()])
        with patch.object(shop, "get_db", db):
            shop.update_my_storefront(StorefrontUpdate(brand_hero_headline="   "), OWNER)
        calls = [(c.args[0], c.args[1]) for c in cur.execute.call_args_list]
        self.assertIn(("UPDATE shops SET brand_hero_headline = %s WHERE id = %s", (None, 42)), calls)


class BrandColorHelpersTests(unittest.TestCase):
    def test_normalize_hex_color(self):
        self.assertEqual(normalize_hex_color("#ABC"), "#aabbcc")
        self.assertEqual(normalize_hex_color("  #0F766E "), "#0f766e")
        self.assertIsNone(normalize_hex_color(""))
        self.assertIsNone(normalize_hex_color(None))
        for bad in ("teal", "#12345", "123456", "#gggggg"):
            with self.assertRaises(ValueError, msg=bad):
                normalize_hex_color(bad)

    def test_resolve_brand_preset(self):
        b = resolve_brand(shop_row(brand_color="rose"))
        self.assertEqual(b, {"primary": "#be123c", "secondary": "#fb7185"})

    def test_resolve_brand_custom_wins(self):
        b = resolve_brand(shop_row(brand_color="rose", brand_primary="#111111", brand_secondary="#222222"))
        self.assertEqual(b, {"primary": "#111111", "secondary": "#222222"})

    def test_resolve_brand_partial_custom(self):
        b = resolve_brand(shop_row(brand_color="rose", brand_primary="#111111"))
        self.assertEqual(b["primary"], "#111111")
        self.assertEqual(b["secondary"], "#fb7185")

    def test_resolve_brand_none(self):
        self.assertEqual(resolve_brand(shop_row()), {"primary": None, "secondary": None})

    def test_replace_approved_subdomain_releases_vercel_domain(self):
        updated = shop_row(subdomain="newname", subdomain_status="pending")
        db, conn, cur = mock_db(fetchone=[
            shop_row(subdomain="happypaws", subdomain_status="approved"),
            None,
            updated,
        ])
        with patch.object(shop, "get_db", db), patch(
            "app.services.vercel_domains.remove_project_domain",
            return_value={"ok": True},
        ) as remove_domain:
            res = shop.update_my_storefront(StorefrontUpdate(subdomain="newname"), OWNER)
        remove_domain.assert_called_once_with("happypaws.uyimo.in")
        self.assertEqual(res["storefront"]["status"], "pending")

    def test_cancel_pending(self):
        db, conn, cur = mock_db(fetchone=[shop_row(subdomain="happypaws", subdomain_status="pending")])
        with patch.object(shop, "get_db", db):
            res = shop.update_my_storefront(StorefrontUpdate(action="cancel"), OWNER)
        sql = [c.args[0] for c in cur.execute.call_args_list]
        self.assertTrue(any("subdomain = NULL" in s for s in sql))
        self.assertIn("cancelled", res["message"])

    def test_cancel_nothing_pending_409(self):
        db, conn, cur = mock_db(fetchone=[shop_row()])
        with patch.object(shop, "get_db", db):
            with self.assertRaises(HTTPException) as ctx:
                shop.update_my_storefront(StorefrontUpdate(action="cancel"), OWNER)
        self.assertEqual(ctx.exception.status_code, 409)

    def test_unapproved_shop_403(self):
        db, conn, cur = mock_db(fetchone=[shop_row(status="pending")])
        with patch.object(shop, "get_db", db):
            with self.assertRaises(HTTPException) as ctx:
                shop.update_my_storefront(StorefrontUpdate(subdomain="happypaws"), OWNER)
        self.assertEqual(ctx.exception.status_code, 403)


class AdminStorefrontTests(unittest.TestCase):
    def setUp(self):
        patch.object(ss, "_schema_ready", True).start()
        self.cache = MagicMock()
        patch.object(admin, "cache", self.cache).start()
        self.addCleanup(patch.stopall)

    def test_list_requests(self):
        db, conn, cur = mock_db(fetchall=[shop_row(subdomain="happypaws", subdomain_status="pending")])
        with patch.object(admin, "get_db", db):
            res = admin.admin_storefront_requests(ADMIN)
        self.assertEqual(len(res["requests"]), 1)

    def test_approve(self):
        db, conn, cur = mock_db(fetchone=[shop_row(subdomain="happypaws", subdomain_status="pending"), None])
        with patch.object(admin, "get_db", db), patch(
            "app.services.vercel_domains.add_project_domain",
            return_value={"ok": True, "domain": "happypaws.uyimo.in"},
        ) as add_domain:
            res = admin.approve_storefront_request(42, ADMIN)
        sql = [c.args[0] for c in cur.execute.call_args_list]
        self.assertTrue(any("subdomain_status = 'approved'" in s for s in sql))
        self.assertTrue(any("INSERT INTO audit_logs" in s for s in sql))
        self.assertTrue(any("pg_notify" in s for s in sql))
        self.assertIn("happypaws", res["message"])
        add_domain.assert_called_once_with("happypaws.uyimo.in")
        self.assertTrue(res["vercel"]["ok"])
        self.cache.invalidate_prefix.assert_called_once_with("storefront:")

    def test_approve_vercel_failure_still_approves(self):
        db, conn, cur = mock_db(fetchone=[shop_row(subdomain="happypaws", subdomain_status="pending"), None])
        with patch.object(admin, "get_db", db), patch(
            "app.services.vercel_domains.add_project_domain",
            return_value={"ok": False, "status": 403, "error": "forbidden"},
        ):
            res = admin.approve_storefront_request(42, ADMIN)
        self.assertFalse(res["vercel"]["ok"])
        self.assertIn("manually", res["message"])

    def test_approve_conflict_409(self):
        db, conn, cur = mock_db(fetchone=[shop_row(subdomain="happypaws", subdomain_status="pending"), {"?column?": 1}])
        with patch.object(admin, "get_db", db):
            with self.assertRaises(HTTPException) as ctx:
                admin.approve_storefront_request(42, ADMIN)
        self.assertEqual(ctx.exception.status_code, 409)

    def test_approve_missing_404(self):
        db, conn, cur = mock_db(fetchone=[None])
        with patch.object(admin, "get_db", db):
            with self.assertRaises(HTTPException) as ctx:
                admin.approve_storefront_request(42, ADMIN)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_reject(self):
        from app.routers.admin import RejectRequest
        db, conn, cur = mock_db(fetchone=[{"id": 42}])
        with patch.object(admin, "get_db", db):
            res = admin.reject_storefront_request(42, RejectRequest(admin_notes="Name conflicts with another shop"), ADMIN)
        sql = [c.args[0] for c in cur.execute.call_args_list]
        self.assertTrue(any("subdomain_status = 'rejected'" in s for s in sql))
        self.assertTrue(any("INSERT INTO audit_logs" in s for s in sql))
        self.assertEqual(res["request"]["admin_notes"], "Name conflicts with another shop")


class VercelDomainsTests(unittest.TestCase):
    def test_unconfigured_skips(self):
        from app.services import vercel_domains as vd
        with patch.dict("os.environ", {"UYIMO_CUSTOMER_PORTAL_TOKEN": "", "UYIMO_CUSTOMER_PORTAL_PROJECT_ID": ""}):
            res = vd.add_project_domain("happypaws.uyimo.in")
        self.assertFalse(res["ok"])
        self.assertTrue(res["skipped"])

    def test_add_calls_vercel_api(self):
        import urllib.error
        from app.services import vercel_domains as vd
        resp = MagicMock()
        resp.status = 200
        resp.read.return_value = b'{"name": "happypaws.uyimo.in", "verified": true}'
        cm = MagicMock()
        cm.__enter__.return_value = resp
        env = {"UYIMO_CUSTOMER_PORTAL_TOKEN": "t", "UYIMO_CUSTOMER_PORTAL_PROJECT_ID": "prj_x", "UYIMO_VERCEL_TEAM_ID": ""}
        with patch.dict("os.environ", env), patch("urllib.request.urlopen", return_value=cm):
            res = vd.add_project_domain("happypaws.uyimo.in")
        self.assertTrue(res["ok"])
        self.assertEqual(res["domain"], "happypaws.uyimo.in")

    def test_add_already_exists_counts_ok(self):
        import urllib.error
        from app.services import vercel_domains as vd
        err = urllib.error.HTTPError("u", 400, "Bad Request", {}, MagicMock(read=lambda: b'{"error":{"message":"domain already exists"}}'))
        env = {"UYIMO_CUSTOMER_PORTAL_TOKEN": "t", "UYIMO_CUSTOMER_PORTAL_PROJECT_ID": "prj_x", "UYIMO_VERCEL_TEAM_ID": ""}
        with patch.dict("os.environ", env), patch("urllib.request.urlopen", side_effect=err):
            res = vd.add_project_domain("happypaws.uyimo.in")
        self.assertTrue(res["ok"])
        self.assertTrue(res["existing"])


class ResolveSiteTests(unittest.TestCase):
    def setUp(self):
        patch.object(ss, "_schema_ready", True).start()
        self.cache = MagicMock()
        self.cache.get.return_value = None
        patch.object(storefront, "cache", self.cache).start()
        self.addCleanup(patch.stopall)

    def test_not_shop_host_404(self):
        with self.assertRaises(HTTPException) as ctx:
            storefront.resolve_site(host="uyimo.in")
        self.assertEqual(ctx.exception.status_code, 404)

    def test_unknown_subdomain_404(self):
        db, conn, cur = mock_db(fetchone=[None])
        with patch.object(storefront, "get_db", db):
            with self.assertRaises(HTTPException) as ctx:
                storefront.resolve_site(host="ghost.uyimo.in")
        self.assertEqual(ctx.exception.status_code, 404)

    def test_resolves_approved_shop(self):
        row = shop_row(subdomain="happypaws", subdomain_status="approved",
                       brand_logo_url="https://x/logo.png", brand_color="teal")
        db, conn, cur = mock_db(fetchone=[row])
        with patch.object(storefront, "get_db", db):
            res = storefront.resolve_site(host="happypaws.uyimo.in:443")
        self.assertEqual(res["shop_id"], 42)
        self.assertEqual(res["subdomain"], "happypaws")
        self.assertEqual(res["brand_color"], "teal")
        self.assertEqual(res["brand_primary"], "#0f766e")
        self.assertEqual(res["brand_secondary"], "#14b8a6")
        self.assertTrue(res["offers"]["products"])
        self.cache.set.assert_called_once()

    def test_resolves_custom_colors_and_hero(self):
        row = shop_row(
            subdomain="furtails", subdomain_status="approved",
            brand_color="teal", brand_primary="#123456", brand_secondary="#654321",
            brand_hero_headline="Pets first", brand_hero_cta="Order now",
            brand_hero_image_url="https://x/hero.png",
        )
        db, conn, cur = mock_db(fetchone=[row])
        with patch.object(storefront, "get_db", db):
            res = storefront.resolve_site(host="furtails.uyimo.in")
        self.assertEqual(res["brand_primary"], "#123456")
        self.assertEqual(res["brand_secondary"], "#654321")
        self.assertEqual(res["brand_hero_headline"], "Pets first")
        self.assertEqual(res["brand_hero_cta"], "Order now")
        self.assertEqual(res["brand_hero_image_url"], "https://x/hero.png")

    def test_cache_hit_skips_db(self):
        self.cache.get.return_value = {"shop_id": 42, "subdomain": "happypaws"}
        res = storefront.resolve_site(host="happypaws.uyimo.in")
        self.assertEqual(res["shop_id"], 42)


if __name__ == "__main__":
    unittest.main()
