"""Create catalog entries for Kiruba inventory rows that have no matching
product in the catalog, then list them for the shop.

For every unmatched Excel row we first search the Rainforest dumps
(data/rainforest_*.jsonl) for the same product on amazon.in — a hit gives
the real title, image, browse-node taxonomy and ASIN reference; the image
is copied into the prod Supabase bucket. Without a dump hit we create a
minimal product from the Excel fields with taxonomy guessed by
classify_marketplace().

Idempotent: keyed on (slug / sku) — re-running updates nothing it already
created. Dry-run by default; --apply commits in one transaction.

Usage:
  python import_kiruba_missing.py          # dry-run report
  python import_kiruba_missing.py --apply
"""
import glob
import json
import os
import pathlib
import re
import sys
import urllib.request

import psycopg
from psycopg.types.json import Jsonb
from dotenv import dotenv_values

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import marketplace_sources as mkt  # noqa: E402
import import_kiruba_inventory as inv  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
env = dotenv_values(ROOT / "backend" / ".env")
DST = os.getenv("PROD_DATABASE_URL") or env.get("PROD_DATABASE_URL", "")
if not DST:
    sys.exit("Set PROD_DATABASE_URL")
SUPA = (os.getenv("PROD_SUPABASE_URL") or env.get("PROD_SUPABASE_URL", "")).rstrip("/")
SKEY = os.getenv("PROD_SUPABASE_SERVICE_ROLE_KEY") or env.get("PROD_SUPABASE_SERVICE_ROLE_KEY", "")
BUCKET = env.get("SUPABASE_PRODUCTS_BUCKET", "product-media")
SHOP_PATTERN = os.getenv("CLEAR_SHOP_PATTERN") or env.get("CLEAR_SHOP_PATTERN") or "%kiruba%"
APPLY = "--apply" in sys.argv
DEFAULT_IMG = "/images/prod-dog-dry-food.jpg"
DUMP_MIN = 0.50


def slugify(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:180]


def load_dump():
    recs = []
    for fp in sorted(glob.glob(os.path.join(mkt.DATA_DIR, "rainforest_*.jsonl"))):
        for line in open(fp, encoding="utf-8"):
            try:
                recs.append(mkt.rf_product_to_record(json.loads(line)["product"]))
            except Exception:
                continue
    return recs


def upload_image(storage_path, url):
    if not (SUPA and SKEY and url):
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "uyimo kiruba import"})
        data = urllib.request.urlopen(req, timeout=60).read()
        req = urllib.request.Request(
            f"{SUPA}/storage/v1/object/{BUCKET}/{storage_path}", data=data, method="POST",
            headers={"apikey": SKEY, "Authorization": f"Bearer {SKEY}",
                     "Content-Type": "application/octet-stream", "x-upsert": "true"})
        urllib.request.urlopen(req, timeout=60)
        return f"{SUPA}/storage/v1/object/public/{BUCKET}/{storage_path}"
    except Exception as e:
        print(f"    image upload failed: {e}", flush=True)
        return None


def main():
    items = inv.load_rows(inv.XLSX)
    dumps = load_dump()
    print(f"{len(items)} inventory rows, {len(dumps)} dump records", flush=True)

    with psycopg.connect(DST, prepare_threshold=None) as dst:
        shops = dst.execute(
            "SELECT id, name FROM shops WHERE name ILIKE %s OR slug ILIKE %s",
            (SHOP_PATTERN, SHOP_PATTERN)).fetchall()
        if len(shops) != 1:
            sys.exit(f"expected 1 prod shop matching {SHOP_PATTERN!r}, got {shops}")
        shop_id, shop_name = shops[0]
        print(f"target shop: {shop_id} ({shop_name})", flush=True)

        variants = dst.execute(
            """SELECT pv.id, pv.label, pv.weight_grams, pv.mrp_inr, b.name
               FROM product_variants pv
               JOIN master_products mp ON mp.id = pv.master_product_id AND mp.is_active
               LEFT JOIN brands b ON b.id = mp.brand_id WHERE pv.is_active""").fetchall()
        variants = [(v, l, w, m, b, inv.norm(f"{b or ''} {l}")) for v, l, w, m, b in variants]

        def brand_id(name):
            r = dst.execute("SELECT id FROM brands WHERE lower(name) = lower(%s) OR slug = %s",
                            (name, slugify(name))).fetchone()
            if r:
                return r[0]
            return dst.execute(
                "INSERT INTO brands (name, slug, country, is_featured) VALUES (%s, %s, 'India', FALSE) RETURNING id",
                (name, slugify(name))).fetchone()[0]

        def pet_id(slug):
            return dst.execute("SELECT id FROM pet_types WHERE slug = %s", (slug,)).fetchone()[0]

        def cat_id(slug, pid):
            r = dst.execute("SELECT id FROM categories WHERE slug = %s", (slug,)).fetchone()
            if r:
                return r[0]
            return dst.execute(
                "INSERT INTO categories (pet_type_id, name, slug, display_order) VALUES (%s,%s,%s,99) RETURNING id",
                (pid, slug.replace("-", " ").title(), slug)).fetchone()[0]

        def sub_id(slug, cid):
            r = dst.execute("SELECT id FROM subcategories WHERE slug = %s", (slug,)).fetchone()
            if r:
                return r[0]
            return dst.execute(
                "INSERT INTO subcategories (category_id, name, slug) VALUES (%s,%s,%s) RETURNING id",
                (cid, slug.replace("-", " ").title(), slug)).fetchone()[0]

        def misses():
            out = []
            for it in items:
                want_g = inv.size_grams(it["product"])
                bt = inv.tokens(it["company"], drop_stop=False)
                cands = [v for v in variants
                         if bt and all(t in v[5].split() or t in v[5] for t in bt)]
                if len(cands) < 3:
                    cands = variants
                best = max(
                    ((inv.score(it["product"], it["company"], l, b)
                      - (0.5 if want_g and (w or inv.size_grams(l)) and (w or inv.size_grams(l)) != want_g else 0),
                      v, l, w, m, b) for v, l, w, m, b, _ in cands),
                    key=lambda x: x[0])
                s, vid, label, wg, mrp, bname = best
                eff = wg or inv.size_grams(label)
                if s < inv.MIN_SCORE or (want_g and eff is not None and eff != want_g):
                    out.append((it, want_g))
            return out

        todo = misses()
        print(f"{len(todo)} rows to create", flush=True)

        def ensure_listing(prod_id, it, want_g):
            vid = dst.execute(
                "SELECT id FROM product_variants WHERE master_product_id = %s ORDER BY id LIMIT 1",
                (prod_id,)).fetchone()
            vid = vid[0] if vid else dst.execute(
                """INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr, is_active)
                   VALUES (%s,%s,%s,%s,%s,TRUE) RETURNING id""",
                (prod_id, f"KIR-{int(it['sl'] or 0):04d}", it["product"][:100],
                 want_g or 0, it["mrp"])).fetchone()[0]
            dst.execute(
                """INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty, is_active)
                   VALUES (%s,%s,%s,%s,TRUE)
                   ON CONFLICT (shop_id, variant_id) DO UPDATE
                   SET price_inr = EXCLUDED.price_inr, stock_qty = EXCLUDED.stock_qty, updated_at = NOW()""",
                (shop_id, vid, it["mrp"], it["qty"]))

        created = relisted = 0
        used_asins = set()
        for it, want_g in todo:
            prior = dst.execute(
                """SELECT id FROM master_products
                   WHERE specifications_json #>> '{_reference,inv_sl}' = %s""",
                (str(it["sl"]),)).fetchone()
            if prior:
                ensure_listing(prior[0], it, want_g)
                relisted += 1
                print(f"  [exists] {it['product']} -> product {prior[0]} relisted", flush=True)
                continue
            # best dump record
            hit = None
            for rec in dumps:
                s = inv.score(it["product"], it["company"], rec["title"], rec["vendor"])
                dg = inv.size_grams(rec["title"])
                if want_g and dg and dg != want_g:
                    s -= 0.4
                if hit is None or s > hit[0]:
                    hit = (s, rec)
            rec = hit[1] if hit and hit[0] >= DUMP_MIN else None
            if rec and rec.get("asin") in used_asins:
                rec = None  # same ASIN already consumed by another row
            if rec and rec.get("asin"):
                used_asins.add(rec["asin"])

            name = (rec["title"] if rec else it["product"]).strip()
            target = (rec or {}).get("_target") or \
                mkt.classify_marketplace(f"{it['company']} {it['product']}")
            pid = pet_id(target[0]) if target else pet_id("dogs")
            cid = cat_id(target[1], pid) if target else cat_id("dog-food", pid)
            sid = sub_id(target[2], cid) if target and target[2] else None
            bid = brand_id(it["company"] or (rec or {}).get("vendor") or "Generic")

            slug = slugify(name)
            n = 2
            while dst.execute("SELECT 1 FROM master_products WHERE slug = %s", (slug,)).fetchone():
                slug = f"{slugify(name)}-{n}"
                n += 1

            img = DEFAULT_IMG
            imgs = (rec or {}).get("images") or []
            if imgs:
                up = upload_image(f"products/inv-{slugify((rec.get('asin') or slug)[:80])}.jpg", imgs[0]["src"])
                if up:
                    img = up

            desc = mkt.strip_html((rec or {}).get("body_html") or "")[:2000] or \
                f"{it['product']} — stocked by {shop_name}."
            specs = {"_reference": {
                "site": "amazon.in" if rec else "kiruba-inventory",
                "url": (rec or {}).get("_url", ""),
                "asin": (rec or {}).get("asin", ""),
                "matched_title": (rec or {}).get("title", ""),
                "source": "kiruba-inventory-import",
                "inv_sl": str(it["sl"])}}
            if rec and rec.get("_rating"):
                specs["rating"], specs["ratings_total"] = rec["_rating"], rec.get("_ratings_total")

            prod_id = dst.execute(
                """INSERT INTO master_products
                   (name, slug, brand_id, pet_type_id, category_id, subcategory_id,
                    description, specifications_json, image_url, tags, is_featured, is_active)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,FALSE,TRUE) RETURNING id""",
                (name, slug, bid, pid, cid, sid, desc, Jsonb(specs), img,
                 ["Kiruba Inventory"])).fetchone()[0]

            sku = f"AZ-{rec['asin']}" if rec and rec.get("asin") else f"KIR-{int(it['sl'] or 0):04d}"
            n = 2
            base = sku
            while dst.execute("SELECT 1 FROM product_variants WHERE sku = %s", (sku,)).fetchone():
                sku = f"{base}-{n}"
                n += 1
            label = name[:100]
            vid = dst.execute(
                """INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr, is_active)
                   VALUES (%s,%s,%s,%s,%s,TRUE) RETURNING id""",
                (prod_id, sku, label, want_g or 0, it["mrp"])).fetchone()[0]
            if img != DEFAULT_IMG:
                dst.execute(
                    "INSERT INTO product_images (master_product_id, image_url, alt_text, is_primary, sort_order) VALUES (%s,%s,%s,TRUE,0)",
                    (prod_id, img, name[:200]))
            dst.execute(
                """INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty, is_active)
                   VALUES (%s,%s,%s,%s,TRUE)
                   ON CONFLICT (shop_id, variant_id) DO UPDATE
                   SET price_inr = EXCLUDED.price_inr, stock_qty = EXCLUDED.stock_qty, updated_at = NOW()""",
                (shop_id, vid, it["mrp"], it["qty"]))
            created += 1
            tag = "amazon" if rec else "excel-only"
            print(f"  [{tag}] {it['product']} -> {name[:80]} (sku {sku})", flush=True)

        print(f"created {created} products + listings ({relisted} already existed)", flush=True)
        if APPLY:
            dst.commit()
            print("committed to prod.", flush=True)
        else:
            dst.rollback()
            print("dry-run — rolled back. Pass --apply to commit.", flush=True)


if __name__ == "__main__":
    main()
