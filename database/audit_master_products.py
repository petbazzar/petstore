"""Audit master_products catalog quality against the dev DB.

Usage (from repo root):
    backend/.venv312/Scripts/python.exe database/audit_master_products.py

Read-only. Reports:
  - catalog summary (counts by pet_type/category/brand)
  - products missing variants, specs, images, descriptions
  - name/slug anomalies (name doesn't contain brand, generic slugs)
  - near-duplicate names
  - MRP sanity outliers per category
  - duplicate SKUs / implausible weights
"""

import os
import re
import sys
import difflib
from collections import defaultdict

try:
    import psycopg
except ImportError:
    sys.exit("psycopg not installed; run with backend venv python")

# Load DATABASE_URL from backend/.env without printing it
env_path = os.path.join(os.path.dirname(__file__), "..", "backend", ".env")
db_url = os.getenv("DATABASE_URL")
if not db_url and os.path.exists(env_path):
    for line in open(env_path, encoding="utf-8"):
        if line.startswith("DATABASE_URL="):
            db_url = line.split("=", 1)[1].strip().strip('"').strip("'")
if not db_url:
    sys.exit("DATABASE_URL not found")

# Rough plausible MRP bands per category slug (min, max) INR
MRP_BANDS = {
    "dog-food": (80, 15000),
    "dog-treats": (40, 3000),
    "walk-gear": (80, 6000),
    "grooming-bath": (60, 4000),
    "beds-toys": (50, 8000),
    "health-supplements": (80, 5000),
}

conn = psycopg.connect(db_url)
cur = conn.cursor()

cur.execute("""
    SELECT mp.id, mp.name, mp.slug, b.name AS brand, b.slug AS brand_slug,
           c.slug AS cat_slug, pt.slug AS pet_slug,
           mp.description, mp.specifications_json, mp.image_url, mp.tags,
           mp.is_active, mp.is_featured
    FROM master_products mp
    LEFT JOIN brands b ON b.id = mp.brand_id
    LEFT JOIN categories c ON c.id = mp.category_id
    LEFT JOIN pet_types pt ON pt.id = mp.pet_type_id
    ORDER BY mp.id
""")
products = cur.fetchall()
cols = [d[0] for d in cur.description]
products = [dict(zip(cols, r)) for r in products]

cur.execute("""
    SELECT master_product_id, sku, label, weight_grams, mrp_inr, is_active
    FROM product_variants ORDER BY master_product_id
""")
variants = defaultdict(list)
for pid, sku, label, wg, mrp, active in cur.fetchall():
    variants[pid].append({"sku": sku, "label": label, "weight": wg,
                          "mrp": float(mrp), "active": active})

dogs = [p for p in products if p["pet_slug"] == "dogs"]
print(f"=== SUMMARY ===\nTotal master_products: {len(products)}  (dogs: {len(dogs)})")

by_cat = defaultdict(int)
by_brand = defaultdict(int)
for p in dogs:
    by_cat[p["cat_slug"]] += 1
    by_brand[p["brand"]] += 1
print("Dogs by category:", dict(by_cat))
print("Dogs by brand:", dict(sorted(by_brand.items(), key=lambda x: -x[1])))

issues = []

# 1. Missing data
for p in dogs:
    pid = p["id"]
    if not variants[pid]:
        issues.append(f"NO VARIANTS: #{pid} {p['name']}")
    if not p["description"] or len(p["description"]) < 40:
        issues.append(f"THIN DESC: #{pid} {p['name']}")
    if not p["specifications_json"]:
        issues.append(f"NO SPECS: #{pid} {p['name']}")
    if not p["image_url"]:
        issues.append(f"NO IMAGE: #{pid} {p['name']}")

# 2. Brand not in product name
brand_mismatch = [p for p in dogs if p["brand"]
                  and p["brand"].lower().split()[0] not in p["name"].lower()]

# 3. Near-duplicate names
names = [(p["id"], p["name"]) for p in dogs]
dupes = []
for i, (id1, n1) in enumerate(names):
    for id2, n2 in names[i + 1:]:
        if difflib.SequenceMatcher(None, n1.lower(), n2.lower()).ratio() > 0.85:
            dupes.append(f"NEAR-DUP: #{id1} '{n1}' ~= #{id2} '{n2}'")

# 4. MRP outliers
mrp_issues = []
for p in dogs:
    lo, hi = MRP_BANDS.get(p["cat_slug"], (20, 20000))
    for v in variants[p["id"]]:
        if v["mrp"] < lo or v["mrp"] > hi:
            mrp_issues.append(
                f"MRP OUTLIER: #{p['id']} {p['name']} [{p['cat_slug']}] "
                f"{v['label']} = Rs{v['mrp']}")
        if p["cat_slug"] in ("dog-food", "dog-treats") and v["weight"]:
            per_kg = v["mrp"] / (v["weight"] / 1000)
            if v["weight"] >= 500 and (per_kg < 60 or per_kg > 4000):
                mrp_issues.append(
                    f"PRICE/KG SUSPECT: #{p['id']} {p['name']} {v['label']} "
                    f"Rs{per_kg:.0f}/kg")

# 5. Duplicate SKUs / slug oddities
sku_seen = {}
for p in dogs:
    for v in variants[p["id"]]:
        if v["sku"] in sku_seen:
            issues.append(f"DUP SKU: {v['sku']} on #{p['id']} and #{sku_seen[v['sku']]}")
        sku_seen[v["sku"]] = p["id"]
    if not re.fullmatch(r"[a-z0-9-]+", p["slug"] or ""):
        issues.append(f"BAD SLUG: #{p['id']} '{p['slug']}'")

print(f"\n=== MISSING DATA / STRUCTURAL ({len(issues)}) ===")
print("\n".join(issues) or "none")
print(f"\n=== BRAND NOT IN NAME ({len(brand_mismatch)}) ===")
for p in brand_mismatch:
    print(f"#{p['id']} {p['name']}  (brand={p['brand']})")
print(f"\n=== NEAR-DUPLICATE NAMES ({len(dupes)}) ===")
print("\n".join(dupes) or "none")
print(f"\n=== MRP / PRICE SANITY ({len(mrp_issues)}) ===")
print("\n".join(mrp_issues) or "none")

conn.close()
