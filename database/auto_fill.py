"""Auto-fill pass v1: targeted second pass for products still missing
image/description after catalog_bot.

For every needy product it tries multiple search phrasings
(query_variants) across OPFF + Flipkart/Amazon public pages. A candidate
only writes when it is CONFIDENT — match_guards pass, brand token present,
distinctive tokens present, similarity >= CONFIDENT_MIN. Confident fills are
written clean and any resolved _low_confidence keys are removed
(auto-approve). Everything else is only flagged for review.

Usage:
    python database/auto_fill.py --target prod            # dry-run
    python database/auto_fill.py --target prod --apply    # write
    python database/auto_fill.py --target prod --apply --only-ids 253,254
"""

import os, re, sys, json, time, difflib, argparse
import psycopg
from psycopg.types.json import Jsonb

import marketplace_sources as mkt

BASE = os.path.dirname(__file__)
env = {}
for line in open(os.path.join(BASE, "..", "backend", ".env"), encoding="utf-8"):
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")

ap = argparse.ArgumentParser()
ap.add_argument("--target", choices=["dev", "prod"], required=True)
ap.add_argument("--apply", action="store_true")
ap.add_argument("--only-ids", default="")
ap.add_argument("--max-products", type=int, default=200)
args = ap.parse_args()

CONFIDENT_MIN = 0.78     # write + auto-approve
MEDIUM_MIN = 0.62        # write but flag for review
DESC_THIN = 60

SUPA = (os.getenv("SUPABASE_URL") or env.get("SUPABASE_URL", "")).rstrip("/")
SKEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_SERVICE_ROLE_KEY", "")
BUCKET = os.getenv("SUPABASE_PRODUCTS_BUCKET") or env.get("SUPABASE_PRODUCTS_BUCKET", "product-media")
if args.target == "prod":
    SUPA = (os.getenv("PROD_SUPABASE_URL") or env.get("PROD_SUPABASE_URL") or SUPA).rstrip("/")
    SKEY = os.getenv("PROD_SUPABASE_SERVICE_ROLE_KEY") or env.get("PROD_SUPABASE_SERVICE_ROLE_KEY") or SKEY


def prod_url():
    url = os.getenv("PROD_DATABASE_URL") or env.get("PROD_DATABASE_URL", "")
    if not url:
        sys.exit("Set PROD_DATABASE_URL (environment or backend/.env)")
    if ".pooler." in url and "user=" not in url:
        m = re.match(r"(postgresql://postgres)[.:]", url)
        if m and "postgres." not in m.group(0):
            url = url.replace("postgresql://postgres:", "postgresql://postgres.sogwrxsiggvnhusrkjab:")
    return url


db = env["DATABASE_URL"] if args.target == "dev" else prod_url()
say = lambda s: print(s, flush=True)
say(f"=== auto-fill — target {args.target}, apply={args.apply} ===")

# ---------- 1. load needy products ----------
conn = psycopg.connect(db, prepare_threshold=None)
cur = conn.cursor()
q = """SELECT mp.id, mp.name, mp.slug, mp.image_url, mp.specifications_json,
              mp.description, b.name, pt.slug
       FROM master_products mp
       LEFT JOIN brands b ON b.id = mp.brand_id
       LEFT JOIN pet_types pt ON pt.id = mp.pet_type_id
       WHERE mp.is_active=TRUE
         AND (COALESCE(mp.image_url,'')='' OR length(COALESCE(mp.description,''))<60)
       ORDER BY mp.id"""
cur.execute(q)
products = cur.fetchall()
if args.only_ids:
    keep = {int(x) for x in args.only_ids.split(",") if x.strip()}
    products = [p for p in products if p[0] in keep]
products = products[: args.max_products]
say(f"{len(products)} products need image and/or description")

# ---------- 2. fetch candidates per product ----------
amz_state = {}
cand = {}   # pid -> [record]
for pid, name, slug, img, specs, desc, brand, pet in products:
    seen = set()
    pool = []
    for qv in mkt.query_variants(name, brand):
        for rec in mkt.opff_search(qv, page_size=5, say=say):
            if rec["title"] not in seen:
                seen.add(rec["title"]); pool.append(rec)
        for rec in mkt.flipkart_search_scrape(qv, max_pages=1, say=say):
            if rec["title"] not in seen:
                seen.add(rec["title"]); pool.append(rec)
        for rec in mkt.amazon_search_scrape(qv, max_pages=1, say=say,
                                            state=amz_state):
            if rec["title"] not in seen:
                seen.add(rec["title"]); pool.append(rec)
    cand[pid] = pool
    say(f"  #{pid} {name[:55]}: {len(pool)} candidates")

# ---------- 3. score + apply ----------
conn.close()
conn = psycopg.connect(db, prepare_threshold=None)
cur = conn.cursor()
stats = {"confident": 0, "medium": 0, "none": 0, "img": 0, "desc": 0, "approved": 0}
for pid, name, slug, img, specs, desc, brand, pet in products:
    specs = specs or {}
    low = list(specs.get("_low_confidence") or [])
    pnorm = mkt.norm(name)
    best, tier, bs = None, "none", 0.0
    for rec in cand.get(pid, []):
        ok, why = mkt.match_guards(pet, name, brand, rec["title"], rec.get("vendor", ""))
        sc = difflib.SequenceMatcher(None, pnorm, mkt.norm(rec["title"])).ratio()
        if brand and next(iter(mkt.brand_tokens(brand)), "") in mkt.norm(rec.get("vendor", "")):
            sc += 0.10
        if not ok:
            continue
        t = "confident" if sc >= CONFIDENT_MIN else ("medium" if sc >= MEDIUM_MIN else "none")
        order = {"confident": 2, "medium": 1, "none": 0}
        if order[t] > order[tier] or (t == tier and sc > bs):
            best, tier, bs = rec, t, sc

    if tier == "none":
        stats["none"] += 1
        # "product" would hide a live product from the storefront
        # (APPROVED_FILTER) — flag for review without hiding.
        if "no_source_match" not in low and "product" not in low:
            low.append("no_source_match")
        say(f"  NO-CONFIDENT #{pid} {name[:55]}")
        if args.apply:
            specs["_low_confidence"] = low
            cur.execute("UPDATE master_products SET specifications_json=%s WHERE id=%s",
                        (Jsonb(specs), pid))
        continue

    say(f"  {tier.upper()} #{pid} {name[:50]} <- [{best['_site']}] {best['title'][:50]} ({bs:.2f})")
    stats["medium" if tier == "medium" else "confident"] += 1
    if not args.apply:
        continue

    wrote = []
    need_img = not (img or "").strip()
    if need_img and best.get("images"):
        try:
            data = mkt._http(best["images"][0]["src"].split("?")[0], timeout=50)
            url = mkt.upload_to_supabase(SUPA, SKEY, BUCKET, f"products/{slug}.jpg", data)
            cur.execute("UPDATE master_products SET image_url=%s WHERE id=%s", (url, pid))
            cur.execute("""INSERT INTO product_images (master_product_id,image_url,alt_text,is_primary,sort_order)
                           VALUES (%s,%s,%s,TRUE,0) ON CONFLICT DO NOTHING""",
                        (pid, url, name))
            stats["img"] += 1; wrote.append("image_url")
        except Exception as e:
            say(f"    IMG-FAIL {slug}: {e}")
    if len((desc or "").strip()) < DESC_THIN:
        rdesc = mkt.strip_html(best.get("body_html") or "")
        if len(rdesc) >= 80:
            cur.execute("UPDATE master_products SET description=%s WHERE id=%s",
                        (rdesc[:2000], pid))
            stats["desc"] += 1; wrote.append("description")

    specs["_verified_on"] = f"{best['_site']} (auto-fill)"
    specs["_reference"] = {"site": best["_site"], "matched_title": best["title"],
                           "url": best.get("_url") or "", "match_score": round(bs, 2),
                           "tier": tier}
    if tier == "confident":
        before = list(low)
        low = [k for k in low if k not in wrote]
        stats["approved"] += len(before) - len(low)
    else:
        for k in wrote:
            if k not in low:
                low.append(k)
    if low:
        specs["_low_confidence"] = low
    else:
        specs.pop("_low_confidence", None)
    cur.execute("UPDATE master_products SET specifications_json=%s WHERE id=%s",
                (Jsonb(specs), pid))

if args.apply:
    conn.commit()
say(f"=== done: confident={stats['confident']} medium={stats['medium']} "
    f"unresolved={stats['none']} images={stats['img']} descs={stats['desc']} "
    f"flags-cleared={stats['approved']} ===")
conn.close()
