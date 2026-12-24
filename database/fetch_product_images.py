"""Download real product images from Open Pet Food Facts for master_products.

For each dog master_product, searches OPF by brand+name, downloads the
best-matching product photo into frontend/public/images/products/<slug>.jpg,
and updates master_products.image_url + product_images.

Usage:
    python database/fetch_product_images.py          # dry run, report only
    python database/fetch_product_images.py --apply  # download + update DB
"""

import os
import re
import sys
import time
import unicodedata
import difflib
import urllib.request
import urllib.parse
import json

APPLY = "--apply" in sys.argv
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend", "public", "images", "products")
OPF_SEARCH = "https://world.openpetfoodfacts.org/cgi/search.pl?search_terms={q}&search_simple=1&action=process&json=1&page_size=5"
UA = {"User-Agent": "UyimoCatalogImageSync/1.0 (dev seed tool)"}

db = None
for line in open(os.path.join(os.path.dirname(__file__), "..", "backend", ".env"), encoding="utf-8"):
    if line.startswith("DATABASE_URL="):
        db = line.split("=", 1)[1].strip().strip('"').strip("'")

import psycopg
conn = psycopg.connect(db)
cur = conn.cursor()
cur.execute("""
    SELECT mp.id, mp.name, mp.slug, b.name AS brand
    FROM master_products mp
    LEFT JOIN brands b ON b.id = mp.brand_id
    JOIN pet_types pt ON pt.id = mp.pet_type_id AND pt.slug = 'dogs'
    ORDER BY mp.id
""")
products = cur.fetchall()

def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return re.sub(r"[^a-z0-9 ]", "", s).strip()

def fetch_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))

matched, unmatched, errors = [], [], []
os.makedirs(OUT_DIR, exist_ok=True)

def queries_for(name, brand):
    # OPF search ANDs all terms — keep queries short.
    name_norm = norm(name)
    brand_norm = norm(brand or "")
    words = [w for w in name_norm.split() if w not in brand_norm.split()]
    qs = []
    if brand_norm:
        qs.append(f"{brand_norm} {' '.join(words[:2])}".strip())
    qs.append(" ".join(words[:4]))
    qs.append(" ".join(words[:2]))
    return [q for q in qs if q]

for pid, name, slug, brand in products:
    data = {"products": []}
    for query in queries_for(name, brand):
        try:
            data = fetch_json(OPF_SEARCH.format(q=urllib.parse.quote(query)))
        except Exception as e:
            errors.append(f"#{pid} {name}: search failed {e}")
            break
        if data.get("products"):
            break
    best, best_score = None, 0.0
    for prod in data.get("products", []):
        pname = prod.get("product_name") or prod.get("generic_name") or ""
        img = prod.get("image_front_url") or prod.get("image_url")
        if not pname or not img:
            continue
        score = difflib.SequenceMatcher(None, norm(name), norm(pname)).ratio()
        if brand and norm(brand).split()[0] in norm(prod.get("brands") or ""):
            score += 0.15
        if score > best_score:
            best, best_score = (prod, img, pname), score
    if not best or best_score < 0.45:
        unmatched.append(f"#{pid} {name} (best={best[2] if best else '-'} score={best_score:.2f})")
        continue
    prod, img_url, pname = best
    local_rel = f"/images/products/{slug}.jpg"
    local_abs = os.path.join(OUT_DIR, f"{slug}.jpg")
    matched.append((pid, name, pname, best_score, img_url, local_rel))
    if APPLY:
        try:
            req = urllib.request.Request(img_url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r, open(local_abs, "wb") as f:
                f.write(r.read())
            cur.execute("UPDATE master_products SET image_url=%s WHERE id=%s", (local_rel, pid))
            cur.execute("""
                UPDATE product_images SET is_primary=FALSE WHERE master_product_id=%s;
            """, (pid,))
            cur.execute("""
                INSERT INTO product_images (master_product_id, image_url, alt_text, is_primary, sort_order)
                VALUES (%s, %s, %s, TRUE, 0)
            """, (pid, local_rel, name))
        except Exception as e:
            errors.append(f"#{pid} {name}: download failed {e}")
    time.sleep(0.4)  # be polite to OPF

if APPLY:
    conn.commit()
conn.close()

print(f"=== MATCHED {len(matched)}/{len(products)} ===")
for pid, name, pname, sc, url, rel in matched:
    print(f"#{pid} [{sc:.2f}] {name}\n    -> {pname}\n    -> {rel}")
print(f"\n=== UNMATCHED ({len(unmatched)}) ===")
print("\n".join(unmatched))
if errors:
    print(f"\n=== ERRORS ({len(errors)}) ===")
    print("\n".join(errors))
print("\nAPPLIED" if APPLY else "DRY RUN — rerun with --apply to download + update DB")
