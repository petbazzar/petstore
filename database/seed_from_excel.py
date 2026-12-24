"""Seed master_products + product_variants from a catalog xlsx.

Usage:
    python database/seed_from_excel.py <file.xlsx> --target dev|prod [--dry-run]

- Upserts brands by slug (creates missing), categories & subcategories by slug
  (creates missing under the product's pet_type).
- Upserts master_products by slug; variants by sku.
- specifications_json gets _verified_on and _low_confidence keys for the admin
  review UI.
- image_url column value (Supabase public URL) is written to
  master_products.image_url + a primary product_images row.
"""

import os, re, sys, json, argparse
import openpyxl
import psycopg
from psycopg.types.json import Jsonb

BASE = os.path.dirname(__file__)
env = {}
for line in open(os.path.join(BASE, "..", "backend", ".env"), encoding="utf-8"):
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")

def prod_url():
    dst = re.search(r'DST = "([^"]+)"', open(os.path.join(BASE, "sync_to_prod.py")).read()).group(1)
    pw = re.search(r"postgres:([^@]+)@", dst).group(1)
    return f"postgresql://postgres.sogwrxsiggvnhusrkjab:{pw}@aws-1-ap-south-1.pooler.supabase.com:6543/postgres?sslmode=require"

ap = argparse.ArgumentParser()
ap.add_argument("file")
ap.add_argument("--target", choices=["dev", "prod"], required=True)
ap.add_argument("--dry-run", action="store_true")
args = ap.parse_args()

wb = openpyxl.load_workbook(os.path.join(BASE, args.file))
ws = wb.active
rows = list(ws.iter_rows(values_only=True))
hdr = rows[0]
idx = {h: i for i, h in enumerate(hdr)}

records = {}
for r in rows[1:]:
    g = lambda c: r[idx[c]]
    slug = g("slug")
    rec = records.setdefault(slug, {
        "name": g("name"), "slug": slug, "brand": g("brand_name"),
        "pet": g("pet_type_slug"), "cat": g("category_slug"),
        "sub": g("subcategory_slug") or None, "desc": g("description"),
        "specs": g("specifications_json") or "{}",
        "tags": [t.strip() for t in (g("tags") or "").split(",") if t.strip()],
        "featured": str(g("is_featured")).upper() == "TRUE",
        "image": g("image_url") if "image_url" in idx else "",
        "verified_on": g("verified_on") or "",
        "low": json.loads(g("low_confidence_fields") or "[]"),
        "variants": []})
    rec["variants"].append({"sku": g("sku"), "label": g("variant_label"),
                            "grams": int(g("weight_grams") or 0),
                            "mrp": float(g("mrp_inr") or 0)})

# ---------- DRY-RUN VALIDATION ----------
errs, warns = [], []
skus = [v["sku"] for r in records.values() for v in r["variants"]]
if len(skus) != len(set(skus)):
    dup = {s for s in skus if skus.count(s) > 1}
    errs.append(f"duplicate SKUs: {dup}")
for slug, r in records.items():
    if not re.fullmatch(r"[a-z0-9-]+", slug):
        errs.append(f"bad slug {slug}")
    if not r["desc"] or len(r["desc"]) < 30:
        warns.append(f"thin description: {slug}")
    if not r["variants"]:
        errs.append(f"no variants: {slug}")
    for v in r["variants"]:
        if v["mrp"] and not (10 <= v["mrp"] <= 25000):
            warns.append(f"odd mrp {v['mrp']} on {v['sku']}")
        if not re.fullmatch(r"[A-Z0-9-]+", v["sku"]):
            errs.append(f"bad sku {v['sku']}")

db = env["DATABASE_URL"] if args.target == "dev" else prod_url()
conn = psycopg.connect(db, prepare_threshold=None)  # pooler-safe
cur = conn.cursor()
cur.execute("SELECT slug FROM pet_types"); pets = {x[0] for x in cur.fetchall()}
cur.execute("SELECT slug FROM categories"); cats = {x[0] for x in cur.fetchall()}
cur.execute("SELECT slug FROM subcategories"); subs = {x[0] for x in cur.fetchall()}
for r in records.values():
    if r["pet"] not in pets: errs.append(f"missing pet_type {r['pet']} ({r['slug']})")
    if r["cat"] not in cats: warns.append(f"category to create: {r['cat']}")
    if r["sub"] and r["sub"] not in subs: warns.append(f"subcategory to create: {r['sub']}")

print(f"=== DRY RUN ({args.target}) {args.file} ===")
print(f"products: {len(records)}, variant rows: {len(skus)}")
print(f"ERRORS ({len(errs)}):"); [print("  ", e) for e in errs]
print(f"WARNINGS ({len(set(warns))}):"); [print("  ", w) for w in sorted(set(warns))]
if errs or args.dry_run:
    conn.close(); sys.exit(1 if errs else 0)

# ---------- APPLY ----------
def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")

created = {"brands": 0, "categories": 0, "subcategories": 0, "products": 0, "variants": 0}
with conn:
    for slug, r in records.items():
        cur.execute("SELECT id FROM pet_types WHERE slug=%s", (r["pet"],))
        pet_id = cur.fetchone()[0]
        bslug = slugify(r["brand"])
        cur.execute("SELECT id FROM brands WHERE name=%s OR slug=%s", (r["brand"], bslug))
        row = cur.fetchone()
        if row:
            brand_id = row[0]
        else:
            cur.execute("INSERT INTO brands (name, slug) VALUES (%s,%s) ON CONFLICT (slug) DO NOTHING",
                        (r["brand"], bslug))
            cur.execute("SELECT id FROM brands WHERE name=%s OR slug=%s", (r["brand"], bslug))
            brand_id = cur.fetchone()[0]; created["brands"] += 1
        cur.execute("SELECT id FROM categories WHERE slug=%s", (r["cat"],))
        row = cur.fetchone()
        if row: cat_id = row[0]
        else:
            cur.execute("INSERT INTO categories (pet_type_id,name,slug) VALUES (%s,%s,%s) RETURNING id",
                        (pet_id, r["cat"].replace("-", " ").title(), r["cat"]))
            cat_id = cur.fetchone()[0]; created["categories"] += 1
        sub_id = None
        if r["sub"]:
            cur.execute("SELECT id FROM subcategories WHERE slug=%s", (r["sub"],))
            row = cur.fetchone()
            if row: sub_id = row[0]
            else:
                cur.execute("INSERT INTO subcategories (category_id,name,slug) VALUES (%s,%s,%s) RETURNING id",
                            (cat_id, r["sub"].replace("-", " ").title(), r["sub"]))
                sub_id = cur.fetchone()[0]; created["subcategories"] += 1
        specs = json.loads(r["specs"]) if isinstance(r["specs"], str) else r["specs"]
        if r["verified_on"]: specs["_verified_on"] = r["verified_on"]
        if r["low"]: specs["_low_confidence"] = r["low"]
        cur.execute("""INSERT INTO master_products
            (name,slug,brand_id,pet_type_id,category_id,subcategory_id,description,
             specifications_json,image_url,tags,is_featured)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (slug) DO UPDATE SET
             name=EXCLUDED.name, brand_id=EXCLUDED.brand_id, pet_type_id=EXCLUDED.pet_type_id,
             category_id=EXCLUDED.category_id, subcategory_id=EXCLUDED.subcategory_id,
             description=EXCLUDED.description, specifications_json=EXCLUDED.specifications_json,
             image_url=EXCLUDED.image_url, tags=EXCLUDED.tags, is_featured=EXCLUDED.is_featured
            RETURNING id""",
            (r["name"], slug, brand_id, pet_id, cat_id, sub_id, r["desc"],
             Jsonb(specs), r["image"] or f"/images/prod-{r['cat']}.jpg",
             r["tags"], r["featured"]))
        pid = cur.fetchone()[0]; created["products"] += 1
        if r["image"]:
            cur.execute("""INSERT INTO product_images (master_product_id,image_url,alt_text,is_primary,sort_order)
                VALUES (%s,%s,%s,TRUE,0) ON CONFLICT DO NOTHING""", (pid, r["image"], r["name"]))
        for v in r["variants"]:
            cur.execute("""INSERT INTO product_variants (master_product_id,sku,label,weight_grams,mrp_inr)
                VALUES (%s,%s,%s,%s,%s)
                ON CONFLICT (sku) DO UPDATE SET label=EXCLUDED.label,
                 weight_grams=EXCLUDED.weight_grams, mrp_inr=EXCLUDED.mrp_inr""",
                (pid, v["sku"], v["label"], v["grams"], v["mrp"]))
            created["variants"] += 1

print("APPLIED:", created)
conn.close()
