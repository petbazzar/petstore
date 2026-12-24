"""Match Excel catalog products to Supertails images -> upload to Supabase Storage.

Reads dog_food_master_catalog_v2.xlsx, fetches supertails.com/products.json
pages, fuzzy-matches by name+brand, downloads the first image, uploads it to
the `product-media` Supabase bucket under products/<slug>.jpg, and writes
dog_food_master_catalog_v3.xlsx with the public image_url column.

Env needed in backend/.env: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
Optional: SUPABASE_PRODUCTS_BUCKET (default: product-media)

Usage: python database/fetch_excel_images.py
"""

import os, re, json, time, unicodedata, difflib, urllib.request, urllib.error
import openpyxl

BASE = os.path.dirname(__file__)
import sys
XLSX_IN = os.path.join(BASE, sys.argv[1] if len(sys.argv) > 1 else "dog_food_master_catalog_v2.xlsx")
XLSX_OUT = os.path.join(BASE, sys.argv[2] if len(sys.argv) > 2 else "dog_food_master_catalog_v3.xlsx")
UA = {"User-Agent": "Mozilla/5.0 (catalog image sync)"}

env = {}
for line in open(os.path.join(BASE, "..", "backend", ".env"), encoding="utf-8"):
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")

SUPA = (os.getenv("SUPABASE_URL") or env.get("SUPABASE_URL", "")).rstrip("/")
SKEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_SERVICE_ROLE_KEY", "")
BUCKET = os.getenv("SUPABASE_PRODUCTS_BUCKET") or env.get("SUPABASE_PRODUCTS_BUCKET", "product-media")
if not SUPA or not SKEY:
    raise SystemExit("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY missing in backend/.env")

def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return re.sub(r"[^a-z0-9 ]", " ", s).strip()

def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=timeout).read()

def ensure_bucket():
    req = urllib.request.Request(
        f"{SUPA}/storage/v1/bucket",
        data=json.dumps({"id": BUCKET, "name": BUCKET, "public": True}).encode(),
        method="POST",
        headers={"apikey": SKEY, "Authorization": f"Bearer {SKEY}",
                 "Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as e:
        if e.code not in (400, 409):  # 400/409 = bucket already exists
            raise

def upload(path, data, ctype):
    req = urllib.request.Request(
        f"{SUPA}/storage/v1/object/{BUCKET}/{path}",
        data=data, method="POST",
        headers={"apikey": SKEY, "Authorization": f"Bearer {SKEY}",
                 "Content-Type": ctype, "x-upsert": "true"})
    urllib.request.urlopen(req, timeout=60)
    return f"{SUPA}/storage/v1/object/public/{BUCKET}/{path}"

# 1. Supertails catalog
print("fetching supertails catalog...", flush=True)
allp, page = [], 1
while page <= 30:
    d = json.loads(fetch(f"https://supertails.com/products.json?limit=250&page={page}"))
    if not d["products"]:
        break
    allp += d["products"]
    print(f"  page {page}: +{len(d['products'])} (total {len(allp)})", flush=True)
    page += 1
    time.sleep(0.3)

# 2. Products from excel
wb = openpyxl.load_workbook(XLSX_IN)
ws = wb.active
rows = list(ws.iter_rows(values_only=True))
seen = {}
for r in rows[1:]:
    seen.setdefault(r[1], r)
products = [{"slug": s, "name": r[0], "brand": r[2]} for s, r in seen.items()]
print(f"{len(products)} catalog products", flush=True)

# 3. Match
img_for = {}
for p in products:
    pnorm = norm(p["name"])
    best, bs = None, 0.0
    for sp in allp:
        score = difflib.SequenceMatcher(None, pnorm, norm(sp["title"])).ratio()
        if p["brand"] and norm(p["brand"]).split()[0] in norm(sp.get("vendor", "")):
            score += 0.12
        if score > bs:
            best, bs = sp, score
    if best and bs >= 0.55 and best.get("images"):
        img_for[p["slug"]] = (best["images"][0]["src"].split("?")[0], best["title"], round(bs, 2))
print(f"matched {len(img_for)}", flush=True)

# 4. Upload to Supabase + write v3
ensure_bucket()
url_for = {}
for slug, (src, title, sc) in img_for.items():
    try:
        data = fetch(src)
        url_for[slug] = upload(f"products/{slug}.jpg", data, "image/jpeg")
        print(f"  uploaded {slug} (score {sc})", flush=True)
    except Exception as e:
        print(f"  FAIL {slug}: {e}", flush=True)
    time.sleep(0.15)

hdr = list(rows[0]) + ["image_url"]
wb2 = openpyxl.Workbook(); ws2 = wb2.active; ws2.title = ws.title
ws2.append(hdr)
for r in rows[1:]:
    r = list(r) + [url_for.get(r[1], "")]
    ws2.append(r)
for col, w in zip("ABCDEFGHIJKLMNOPQ", [55,45,16,10,18,16,60,45,30,10,18,26,12,10,30,30,80]):
    ws2.column_dimensions[col].width = w
ws2.freeze_panes = "A2"
wb2.save(XLSX_OUT)

missed = [p for p in products if p["slug"] not in url_for]
with open(os.path.join(BASE, "image_match_report.txt"), "w", encoding="utf-8") as f:
    for s,(u,t,sc) in sorted(img_for.items()):
        f.write(f"MATCH {sc} {s} -> {t}\n")
    f.write("\nUNMATCHED\n")
    for p in missed:
        f.write(f"{p['slug']} | {p['name']}\n")
print(f"done: {len(url_for)} images uploaded, {len(missed)} unmatched -> {XLSX_OUT}")
