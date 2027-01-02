"""Post-push finish steps for the dev catalog. Idempotent — safe to re-run.

    python finish_dev.py

1. Reclassify every Amazon-sourced product to the Amazon-breadcrumb taxonomy
   (matches dump records via specifications_json._reference.asin).
2. Backfill missing attribute-table keys into specifications_json.
3. Remove _low_confidence from all products (storefront visibility).
4. Seed shop_listings: every variant -> shop 1 (Meenakshi Pet Mart), qty=1.
"""
import glob
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import marketplace_sources as mkt  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import psycopg  # noqa: E402
from psycopg.types.json import Jsonb  # noqa: E402

env = {}
for line in open(os.path.join(BASE, "..", "backend", ".env"), encoding="utf-8"):
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")

# TARGET=prod pushes to the prod DB (same fixups, optional shop seed via
# SEED_SHOP_ID=0 to skip — prod shops list real stock themselves).
TARGET = os.getenv("TARGET", "dev")
if TARGET == "prod":
    db = os.getenv("PROD_DATABASE_URL") or env.get("PROD_DATABASE_URL") or env["DATABASE_URL"]
    if ".pooler." in db and "postgres." not in db.split("@")[0]:
        ref = re.search(r"//([^.:/]+)\.supabase\.co", env.get("PROD_SUPABASE_URL") or env.get("SUPABASE_URL", ""))
        db = db.replace("postgresql://postgres:", f"postgresql://postgres.{ref.group(1) if ref else 'postgres'}:")
else:
    db = os.getenv("DATABASE_URL") or env["DATABASE_URL"]
SHOP_ID = int(os.getenv("SEED_SHOP_ID") or "1")

# ---------- dump index ----------
by_asin = {}
for fp in sorted(glob.glob(os.path.join(mkt.DATA_DIR, "rainforest_*.jsonl"))):
    for line in open(fp, encoding="utf-8"):
        try:
            p = json.loads(line)["product"]
            rec = mkt.rf_product_to_record(p)
            a = rec.get("asin") or p.get("asin")
            if a:
                by_asin[a] = rec
        except Exception:
            continue
print(f"dump index: {len(by_asin)} asins", flush=True)

conn = psycopg.connect(db)
cur = conn.cursor()

pt_ids = {}
cat_ids = {}
sub_ids = {}


def pet_id(slug):
    if slug not in pt_ids:
        cur.execute("SELECT id FROM pet_types WHERE slug=%s", (slug,))
        r = cur.fetchone()
        pt_ids[slug] = r[0] if r else None
    return pt_ids[slug]


def cat_id(slug, pid):
    if slug not in cat_ids:
        cur.execute("SELECT id FROM categories WHERE slug=%s", (slug,))
        r = cur.fetchone()
        if not r:
            cur.execute("INSERT INTO categories (pet_type_id,name,slug,display_order) VALUES (%s,%s,%s,99) RETURNING id",
                        (pid, slug.replace("-", " ").title(), slug))
            r = cur.fetchone()
        cat_ids[slug] = r[0]
    return cat_ids[slug]


def sub_id(slug, cid):
    if slug not in sub_ids:
        cur.execute("SELECT id FROM subcategories WHERE slug=%s", (slug,))
        r = cur.fetchone()
        if not r:
            cur.execute("INSERT INTO subcategories (category_id,name,slug) VALUES (%s,%s,%s) RETURNING id",
                        (cid, slug.replace("-", " ").title(), slug))
            r = cur.fetchone()
        sub_ids[slug] = r[0]
    return sub_ids[slug]


# ---------- reclassify + attr backfill ----------
cur.execute("""SELECT id, category_id, subcategory_id, specifications_json
               FROM master_products
               WHERE specifications_json #>> '{_reference,asin}' IS NOT NULL""")
rows = cur.fetchall()
print(f"amazon-sourced products: {len(rows)}", flush=True)
reclass = attrs = 0
for pid, cid, sid, specs in rows:
    asin = (specs or {}).get("_reference", {}).get("asin")
    rec = by_asin.get(asin)
    if not rec:
        continue
    t = rec.get("_target")
    changed = False
    if t:
        np, nc, ns = t
        new_pid = pet_id(np)
        new_cid = cat_id(nc, new_pid)
        new_sid = sub_id(ns, new_cid) if ns else None
        if (new_cid, new_sid) != (cid, sid):
            cur.execute("UPDATE master_products SET pet_type_id=%s, category_id=%s, subcategory_id=%s WHERE id=%s",
                        (new_pid, new_cid, new_sid, pid))
            reclass += 1
            changed = True
    missing = {k: v for k, v in (rec.get("_attrs") or {}).items() if k not in (specs or {})}
    if missing:
        specs = dict(specs or {})
        specs.update(missing)
        cur.execute("UPDATE master_products SET specifications_json=%s WHERE id=%s",
                    (Jsonb(specs), pid))
        attrs += 1
        changed = True
print(f"reclassified={reclass}  attr-backfilled={attrs}", flush=True)

# ---------- clear _low_confidence ----------
cur.execute("""UPDATE master_products
               SET specifications_json = specifications_json - '_low_confidence'
               WHERE specifications_json ? '_low_confidence'""")
print(f"cleared _low_confidence: {cur.rowcount}", flush=True)

# ---------- seed shop listings ----------
if SHOP_ID:
    cur.execute("""INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty, is_active)
                   SELECT %s, id, COALESCE(mrp_inr, 0), 1, TRUE FROM product_variants
                   ON CONFLICT (shop_id, variant_id) DO NOTHING""", (SHOP_ID,))
    print(f"shop_listings seeded for shop {SHOP_ID}: {cur.rowcount} new rows", flush=True)
else:
    print("shop seeding skipped (SEED_SHOP_ID=0)", flush=True)

conn.commit()
cur.execute("SELECT count(*) FROM master_products"); n_p = cur.fetchone()[0]
cur.execute("SELECT count(*) FROM product_variants"); n_v = cur.fetchone()[0]
cur.execute("SELECT count(*) FROM shop_listings" + (" WHERE shop_id=%s" if SHOP_ID else ""), (SHOP_ID,) if SHOP_ID else ())
n_l = cur.fetchone()[0]
print(f"[{TARGET}] final: products={n_p} variants={n_v} listings={n_l}", flush=True)
conn.close()
print("finish_dev done", flush=True)
