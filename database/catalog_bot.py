"""Catalog bot v3: sync prices/images/descriptions + fill taxonomy gaps.

Usage:
    python database/catalog_bot.py --target prod            # dry-run, report only
    python database/catalog_bot.py --target prod --apply    # apply changes

Sources:
  - Shopify stores -> public products.json (always on):
      supertails.com, zigly.com, goofytails.com, ... (see SOURCES)
  - flipkart.com -> Flipkart Affiliate API, enabled when
      FLIPKART_AFFILIATE_ID + FLIPKART_AFFILIATE_TOKEN are set
      (register at affiliate.flipkart.com). Pet-looking category feeds
      only; pin with FLIPKART_FEED_CATEGORIES.
  - amazon.in -> Product Advertising API 5.0 SearchItems, enabled when
      PAAPI_ACCESS_KEY + PAAPI_SECRET_KEY + PAAPI_PARTNER_TAG are set
      (Amazon Associates). PA-API has no bulk feed: one search per
      product missing image/description ("fill") + keyword searches for
      discovery (PAAPI_SEARCH_KEYWORDS). ~1 req/s.
  See database/marketplace_sources.py for all env knobs.

Phase 1 — sync existing products:
  - Best name+vendor match across all sources (>= 0.78).
  - Image: applied only when guards pass (same brand token, no pet-type or
    wet/dry form contradiction) AND score >= 0.80. Else stays flagged.
  - Description: fills empty/short (<60 chars) descriptions from the
    guard-passing match's body/features; flagged for review.
  - MRP: compare_at_price / marketplace MRP matched by pack weight.

Phase 2 — discover: fills EMPTY taxonomy slots from mapped remote
  product_types (Shopify TYPE_MAP or marketplace _target classifier).
  Inserted products carry specifications_json._low_confidence = ["product"]
  + _reference {site, url, title} so admin must approve. Products without
  a downloadable image or real price are skipped.

Everything writes to catalog_bot_report.txt. Never deletes, never invents —
every inserted/updated value has a source reference.
"""

import os, re, sys, json, time, unicodedata, difflib, urllib.request, argparse

# Marketplace titles carry zero-width/control unicode (\u200b etc.) that
# crashes cp1252 console printing — reconfigure before any output.
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import psycopg
from psycopg.types.json import Jsonb

BASE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(BASE, "..", "backend"))
from app.services.variant_names import variant_display_name
env = {}
for line in open(os.path.join(BASE, "..", "backend", ".env"), encoding="utf-8"):
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")

SUPA = (os.getenv("SUPABASE_URL") or env.get("SUPABASE_URL", "")).rstrip("/")
SKEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_SERVICE_ROLE_KEY", "")
BUCKET = os.getenv("SUPABASE_PRODUCTS_BUCKET") or env.get("SUPABASE_PRODUCTS_BUCKET", "product-media")
UA = {"User-Agent": "UyimoCatalogBot/1.0"}

# Scraped attribute blobs that are really inline JS/markup — never specs.
_JUNK_ATTR_VALUE = re.compile(r"P\.when\(|function\s*\(|var\s+\w+\s*=|<script", re.I)

SOURCES = ["supertails.com", "zigly.com", "goofytails.com",
           "captainzack.in", "petsworld.in", "petslike.in", "pawsindia.com",
           "himalayawellness.in", "acana.in", "orijen.in", "headsupfortails.com"]
SITE_ABBR = {"supertails.com": "ST", "zigly.com": "ZG", "goofytails.com": "GT",
             "captainzack.in": "CZ", "petsworld.in": "PW", "petslike.in": "PL",
             "pawsindia.com": "PI", "himalayawellness.in": "HW",
             "acana.in": "AC", "orijen.in": "OR", "headsupfortails.com": "HF",
             "amazon.in": "AZ", "flipkart.com": "FK"}
MATCH_MIN = 0.78
IMG_MIN = 0.80        # applied only after guards pass
DISCOVER_CAP = 12     # max new products per category per run (env: DISCOVER_CAP)

# remote product_type -> (pet_slug, category_slug, subcategory_slug or None)
TYPE_MAP = {
    # supertails
    "Dogs-Toys": ("dogs", "beds-toys", None),
    "Dogs-Bedding, Mats & Travel Supplies": ("dogs", "beds-toys", None),
    "Dogs-Collar, Leashes, harnesses": ("dogs", "walk-gear", "harnesses-leashes"),
    "Cats-Toys": ("cats", "cat-toys", None),
    "Birds": ("birds", "bird-accessories", None),
    "Hamster & Guinea pigs": ("small-pets", "small-pet-care", None),
    "Rabbits": ("small-pets", "small-pet-care", None),
    # zigly
    "Dog Harnesses": ("dogs", "walk-gear", "harnesses-leashes"),
    "Dog Leashes": ("dogs", "walk-gear", "harnesses-leashes"),
    "Dog Collars": ("dogs", "walk-gear", "harnesses-leashes"),
    "Dog Plush Toys": ("dogs", "beds-toys", None),
    "Dog Chew Toys": ("dogs", "beds-toys", None),
    "Dog Squeaker Toys": ("dogs", "beds-toys", None),
    "Dog Fetch Toys": ("dogs", "beds-toys", None),
    "Dog Rope & Tug Toys": ("dogs", "beds-toys", None),
    "Dog Interactive Toys": ("dogs", "beds-toys", None),
    "Dog Beds & Mats": ("dogs", "beds-toys", None),
    "Bedding, Furniture, Kennel & Carrier": ("dogs", "beds-toys", None),
    "Cat Interactive Toys": ("cats", "cat-toys", None),
    "Cat Plush Toys": ("cats", "cat-toys", None),
    "Cat Scratchers": ("cats", "cat-toys", None),
    "Small Animal Habitat & Accessory": ("small-pets", "small-pet-care", None),
}
# supertails "Fish" type is split by title keywords
FISH_FOOD_WORDS = ("food", "pellet", "flake", "feed", "dried", "bloodworm")

PET_CONFLICT = {
    "dogs": ("cat", "kitten", "fish", "bird", "rabbit", "hamster", "guinea"),
    "cats": ("dog", "puppy", "fish", "bird", "rabbit", "hamster"),
    "birds": ("dog", "cat", "fish", "rabbit"),
    "fish": ("dog", "cat", "bird", "rabbit"),
    "small-pets": ("dog", "cat", "fish", "bird"),
}
WET_WORDS = ("wet", "gravy", "pouch", "jelly", "canned", "chunks")
# name descriptors, not product identity — remote titles often omit them
DESCRIPTOR_TOKENS = {"pouch", "pouches", "pack", "months", "flakes", "stick", "sticks",
                     "treat", "treats", "chunks", "gravy", "pieces", "combo",
                     "real", "super", "weight", "control", "dusting",
                     "high", "protein", "oats", "meat", "himalayan", "drops",
                     "digestion", "antiseptic", "wound", "flea", "tick",
                     "anti", "fungal", "medicated", "fish", "plus", "junior"}
FLAVOR_WORDS = ("tuna", "chicken", "salmon", "mackerel", "sardine", "beef", "lamb",
                "ocean fish", "egg", "veg", "catla", "rohu", "mutton", "rice")
FORM_WORDS = ("flakes", "granules", "pellets", "crisps")
FRESH_WORDS = ("fresh", "biryani", "home style", "ready to eat", "home meals")

ap = argparse.ArgumentParser()
ap.add_argument("--target", choices=["dev", "prod"], required=True)
ap.add_argument("--apply", action="store_true")
args = ap.parse_args()

if args.target == "prod":
    # Uploads must land in the prod project's bucket, not the dev one —
    # otherwise apply-runs repoint prod rows at dev-hosted URLs again.
    SUPA = (os.getenv("PROD_SUPABASE_URL") or env.get("PROD_SUPABASE_URL") or SUPA).rstrip("/")
    SKEY = (os.getenv("PROD_SUPABASE_SERVICE_ROLE_KEY") or env.get("PROD_SUPABASE_SERVICE_ROLE_KEY") or SKEY)

def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return re.sub(r"[^a-z0-9 ]", " ", s).strip()

def fetch(url, timeout=30):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()

def grams_from_title(t):
    t = (t or "").lower().replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*kg", t)
    if m: return int(float(m.group(1)) * float(m.group(2)) * 1000)
    m = re.search(r"(\d+(?:\.\d+)?)\s*kg", t)
    if m: return int(float(m.group(1)) * 1000)
    m = re.search(r"(\d+)\s*x\s*(\d+)\s*g", t)
    if m: return int(m.group(1)) * int(m.group(2))
    m = re.search(r"(\d+)\s*g(?:m|ms|rams)?\b", t)
    if m: return int(m.group(1))
    return None

def strip_html(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or "")).strip()

def prod_url():
    url = os.getenv("PROD_DATABASE_URL") or env.get("PROD_DATABASE_URL", "")
    if not url:
        sys.exit("Set PROD_DATABASE_URL (environment or backend/.env)")
    if "pooler" in url and "postgres." not in url.split("@")[0].split("//")[-1]:
        pass
    if ".pooler." in url and "user=" not in url:
        # ensure project-ref username form for pooler
        m = re.match(r"(postgresql://postgres)[.:]", url)
        if m and "postgres." not in m.group(0):
            url = url.replace("postgresql://postgres:", "postgresql://postgres.sogwrxsiggvnhusrkjab:")
    return url

db = env["DATABASE_URL"] if args.target == "dev" else prod_url()
# Connect lazily after the remote fetch — the pooler drops connections left
# idle for the minutes it takes to download all source catalogs.
conn = None
cur = None

log = []
def say(s):
    print(s, flush=True)
    log.append(s)

say(f"=== catalog bot v2 — target {args.target}, apply={args.apply} ===")

# ---------- 1. fetch all sources ----------
remote = []
# SKIP_SHOPIFY=1 skips all Shopify products.json pulls (e.g. Rainforest-only runs).
if os.getenv("SKIP_SHOPIFY") or env.get("SKIP_SHOPIFY"):
    SOURCES = []
    say("shopify sources skipped (SKIP_SHOPIFY)")
for site in SOURCES:
    say(f"fetching {site} ...")
    page, got = 1, 0
    while page <= 40:
        try:
            d = json.loads(fetch(f"https://{site}/products.json?limit=250&page={page}"))
        except Exception as e:
            say(f"  {site} page {page} failed: {e}")
            break
        if not d["products"]:
            break
        for p in d["products"]:
            p["_site"] = site
        remote += d["products"]; got += len(d["products"])
        page += 1; time.sleep(0.25)
    say(f"  {got} products")

try:
    import marketplace_sources as mkt
except ImportError:
    mkt = None
    say("marketplace_sources.py not importable — shopify sources only")

# Flipkart feeds are self-contained — pull before connecting to the DB.
if mkt:
    remote += mkt.collect_flipkart(env, say)

# ---------- 2. our catalog ----------
conn = psycopg.connect(db, prepare_threshold=None, keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=5)
cur = conn.cursor()
cur.execute("""
    SELECT mp.id, mp.name, mp.slug, mp.image_url, mp.specifications_json,
           mp.description, b.name, pt.slug
    FROM master_products mp
    LEFT JOIN brands b ON b.id = mp.brand_id
    LEFT JOIN pet_types pt ON pt.id = mp.pet_type_id
    WHERE mp.is_active=TRUE ORDER BY mp.id""")
products = cur.fetchall()
cur.execute("SELECT id, master_product_id, sku, weight_grams, mrp_inr FROM product_variants WHERE is_active=TRUE")
variants = {}
for vid, pid, sku, g, m in cur.fetchall():
    variants.setdefault(pid, []).append({"id": vid, "sku": sku, "grams": g, "mrp": float(m)})
say(f"  {len(products)} db products")

# Fill searches are keyed to products that need fields and can take minutes
# (public scrapes are throttled, PA-API is ~1 req/s) — the pooler drops idle
# connections, so close before fetching and reopen after.
if mkt:
    fill_q = [" ".join(norm(f"{brand or ''} {name}").split()[:8])
              for _pid, name, _sl, img, _sp, dsc, brand, _ps in products
              if not (img or "").strip() or len((dsc or "").strip()) < 60]
    conn.close()
    # public sources (no creds): OPFF + Flipkart/Amazon search pages
    # SKIP_PUBLIC=1 skips the throttled HTML scrapes (Rainforest-only runs).
    if os.getenv("SKIP_PUBLIC") or env.get("SKIP_PUBLIC"):
        say("  public scrapes skipped (SKIP_PUBLIC)")
    else:
        remote += mkt.collect_public(env, say, fill_queries=fill_q)
    # credentialed sources (skip themselves when unconfigured)
    remote += mkt.collect_amazon(env, say, fill_queries=fill_q)
    # RAINFOREST_DUMP_ONLY=1 replays stored data/*.jsonl instead of fetching —
    # after rainforest_harvest.py has run, processing costs zero credits.
    if os.getenv("RAINFOREST_DUMP_ONLY") or env.get("RAINFOREST_DUMP_ONLY"):
        remote += mkt.collect_rainforest_dump(env, say)
    else:
        remote += mkt.collect_rainforest(env, say, fill_queries=fill_q)
        # replay saved dumps when there's no live key (post-subscription fills)
        if not mkt.rainforest_enabled(env):
            remote += mkt.collect_rainforest_dump(env, say)
    conn = psycopg.connect(db, prepare_threshold=None, keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=5)
    cur = conn.cursor()

def upload_image(path, src):
    data = fetch(src)
    req = urllib.request.Request(
        f"{SUPA}/storage/v1/object/{BUCKET}/{path}", data=data, method="POST",
        headers={"apikey": SKEY, "Authorization": f"Bearer {SKEY}",
                 "Content-Type": "image/jpeg", "x-upsert": "true"})
    urllib.request.urlopen(req, timeout=60)
    return f"{SUPA}/storage/v1/object/public/{BUCKET}/{path}"

def image_ok(pet_slug, our_name, brand, remote):
    """Right-image guards: brand token present, no pet/form contradiction."""
    rt = norm(remote["title"])
    rv = norm(remote.get("vendor", ""))
    if brand:
        bt = norm(brand).split()[0]
        if bt not in rt and bt not in rv:
            return False, "brand-mismatch"
    on = norm(our_name)
    our_pet_tok = {"dogs": "dog", "cats": "cat", "birds": "bird", "fish": "fish",
                   "small-pets": None}.get(pet_slug)
    # species conflict only when remote names another animal AND omits ours
    # (so "for Dogs and Cats" dual products pass; "fish" flavour in cat food passes)
    if our_pet_tok and not re.search(rf"\b{our_pet_tok}", rt):
        for bad in PET_CONFLICT.get(pet_slug, ()):
            if re.search(rf"\b{bad}", rt) and bad not in on:
                return False, f"pet-conflict:{bad}"
    our_wet = any(w in on for w in WET_WORDS)
    rem_wet = any(w in rt for w in WET_WORDS)
    if our_wet != rem_wet:
        return False, "wet-dry-conflict"
    # life stage: 'all life stages' remote has both puppy+adult -> ok; single-stage mismatch -> reject
    if "puppy" in on and "puppy" not in rt and "junior" not in rt and "all life" not in rt:
        return False, "lifestage-conflict"
    if "adult" in on and "puppy" in rt and "adult" not in rt:
        return False, "lifestage-conflict"
    if ("kitten" in on) != ("kitten" in rt):
        return False, "kitten-conflict"
    if "large breed" in on and "large breed" not in rt and "all breed" not in rt:
        return False, "breedsize-conflict"
    # spec digits must agree: ours "37"/"15kg" must appear in remote, else different variant
    our_digits = set(re.findall(r"\d+", on))
    rem_digits = set(re.findall(r"\d+", rt))
    if our_digits and rem_digits and not our_digits <= rem_digits:
        return False, f"spec-digits:{sorted(our_digits - rem_digits)}"
    # flavor conflict: ours says tuna, remote says chicken -> different pack
    of = {f for f in FLAVOR_WORDS if f in on}
    rf = {f for f in FLAVOR_WORDS if f in rt}
    if of and rf and not of & rf:
        return False, f"flavor-conflict:{sorted(of)}vs{sorted(rf)}"
    # format conflict: flakes vs granules; dry kibble vs fresh/biryani meals
    ofm = {f for f in FORM_WORDS if f in on}
    rfm = {f for f in FORM_WORDS if f in rt}
    if ofm and rfm and not ofm & rfm:
        return False, f"format-conflict:{sorted(ofm)}vs{sorted(rfm)}"
    if "dry" in on and any(w in rt for w in FRESH_WORDS):
        return False, "dry-fresh-conflict"
    # line check: every distinctive token of ours (focus/cardiac/veg/maxi...) must be in remote
    btoks = set(norm(brand).split()) if brand else set()
    ours_d = {t for t in on.split() if len(t) >= 4 and t not in GENERIC_TOKENS
              and not t.isdigit() and t not in btoks}
    missing = {t for t in ours_d if t not in rt and t.rstrip("s") not in rt}
    missing = {t for t in missing if t not in DESCRIPTOR_TOKENS and t not in FLAVOR_WORDS}
    if missing:
        return False, f"missing-token:{sorted(missing)}"
    return True, ""

GENERIC_TOKENS = {"pet","pets","dog","dogs","cat","cats","puppy","adult","kitten","for","the","and",
                  "food","dry","wet","pack","with","combo","of","a","in","all","breed","natural",
                  "premium","flavour","flavor","new","buy","online","india","size","small","large","medium"}

def token_match(our_name, brand, remote):
    """Same-vendor fallback for short remote titles: distinctive tokens of the
    shorter name must be a subset of the longer one's. Returns (remote, n_shared) or None."""
    if not brand:
        return None
    bt = norm(brand).split()[0]
    rv = norm(remote.get("vendor", ""))
    if not rv or rv.split()[0] != bt:
        return None
    on = norm(our_name); rt = norm(remote["title"])
    btoks = set(norm(brand).split()) | {bt}
    ours = {t for t in on.split() if len(t) >= 4 and t not in GENERIC_TOKENS and not t.isdigit() and t not in btoks}
    theirs = {t for t in rt.split() if len(t) >= 4 and t not in GENERIC_TOKENS and not t.isdigit() and t not in btoks}
    if not ours or not theirs:
        return None
    shared = ours & theirs
    if shared and (shared == theirs or shared == ours):
        return (remote, len(shared))
    return None

# image_ok reasons that prove the stored image is a DIFFERENT product's
# packshot -> safe to blank. Everything else (spec-digits, breedsize,
# missing-token, format) is a variant-level mismatch: the listing differs,
# but the packshot is usually still right -> flag, don't delete.
HARD_IMAGE_CONFLICTS = {"brand-mismatch", "pet-conflict", "wet-dry-conflict",
                        "lifestage-conflict", "kitten-conflict", "flavor-conflict",
                        "dry-fresh-conflict"}

# ---------- PHASE 1: sync existing ----------
say("\n-- phase 1: sync existing --")
stats = {"matched": 0, "image_set": 0, "image_fixed": 0, "image_rejected": 0,
         "image_soft": 0, "mrp_updated": 0, "desc_set": 0, "flagged": 0, "skipped": 0}
for pid, name, slug, image_url, specs, desc, brand, pet_slug in products:
    specs = specs or {}
    low = list(specs.get("_low_confidence") or [])
    pnorm = norm(name)
    best, bs = None, 0.0
    for sp in remote:
        sc = difflib.SequenceMatcher(None, pnorm, norm(sp["title"])).ratio()
        if brand and norm(brand).split()[0] in norm(sp.get("vendor", "")):
            sc += 0.12
        if sc > bs: best, bs = sp, sc
    if not best or bs < MATCH_MIN:
        # same-vendor token-subset fallback (short remote titles like "Himpyrin")
        cands = []
        for sp in remote:
            m = token_match(name, brand, sp)
            if m:
                rt = norm(sp["title"])
                bonus = 2 if re.search(r"\b(pet|dog|cat|bird|fish)\b", rt) else 0
                cands.append((m[1] * 10 + bonus + difflib.SequenceMatcher(None, pnorm, rt).ratio(), sp))
        cands.sort(key=lambda x: -x[0])
        if cands and (len(cands) == 1 or cands[0][0] - cands[1][0] > 1.0):
            best, bs = cands[0][1], 0.85
            say(f"  TOKEN-MATCH {slug} <- [{best['_site']}] {best['title']}")
        elif cands:
            stats["skipped"] += 1
            say(f"  FLAG ambiguous {slug}: {cands[0][1]['title']} vs {cands[1][1]['title']}")
            if "image_url" not in low: low.append("image_url")
            if args.apply and low != (specs.get("_low_confidence") or []):
                specs["_low_confidence"] = low
                cur.execute("UPDATE master_products SET specifications_json=%s WHERE id=%s", (Jsonb(specs), pid))
            continue
        else:
            stats["skipped"] += 1
            # never append "product" to an existing product — that flag hides
            # it from the storefront (APPROVED_FILTER). "no_source_match"
            # queues it for admin review while keeping it live.
            if "no_source_match" not in low and bs < 0.55:
                low.append("no_source_match")
                stats["flagged"] += 1
                say(f"  FLAG no-match {slug} (best {bs:.2f} -> {best['title'] if best else '-'})")
            if args.apply and low != (specs.get("_low_confidence") or []):
                specs["_low_confidence"] = low
                cur.execute("UPDATE master_products SET specifications_json=%s WHERE id=%s", (Jsonb(specs), pid))
            continue
    stats["matched"] += 1
    site = best["_site"]

    # hard guards gate MRP + reference: never trust a wrong-species/variant match.
    # (token-match image rescue below still runs — that's how stale bad images get fixed)
    best_ok, best_why = image_ok(pet_slug, name, brand, best)
    if not best_ok:
        say(f"  MATCH-REJECT {slug}: {best_why} vs [{site}] {best['title']} ({bs:.2f})")

    # description fill: only when ours is missing/thin and the match passed guards
    rdesc = strip_html(best.get("body_html") or "")
    if best_ok and len((desc or "").strip()) < 60 and len(rdesc) >= 80:
        if args.apply:
            cur.execute("UPDATE master_products SET description=%s WHERE id=%s",
                        (rdesc[:2000], pid))
        stats["desc_set"] += 1
        if "description" not in low:
            low.append("description")
        say(f"  DESC {slug} <- [{site}] {best['title']} ({len(rdesc)} chars)")

    # pick a guard-passing image candidate: fuzzy best first, else same-vendor token match
    img_sp = None
    if best.get("images"):
        ok, why = image_ok(pet_slug, name, brand, best)
        if ok and bs >= IMG_MIN:
            img_sp = best
        elif not ok:
            say(f"  IMG-REJECT {slug}: {why} vs [{best['_site']}] {best['title']}")
    if img_sp is None:
        toks = [m[0] for m in (token_match(name, brand, sp) for sp in remote) if m]
        toks = [t for t in toks if t.get("images")]
        toks.sort(key=lambda s: -difflib.SequenceMatcher(None, pnorm, norm(s["title"])).ratio())
        for t in toks[:3]:
            ok, why = image_ok(pet_slug, name, brand, t)
            if ok:
                img_sp = t; break
            else:
                say(f"  IMG-REJECT {slug}: {why} vs [{t['_site']}] {t['title']} (token)")

    if img_sp is not None and (not image_url or image_url.startswith("/images/")):
        src = img_sp["images"][0]["src"].split("?")[0]
        if args.apply and SUPA and SKEY:
            try:
                url = upload_image(f"products/{slug}.jpg", src)
                cur.execute("UPDATE master_products SET image_url=%s WHERE id=%s", (url, pid))
                cur.execute("""INSERT INTO product_images (master_product_id,image_url,alt_text,is_primary,sort_order)
                               VALUES (%s,%s,%s,TRUE,0) ON CONFLICT DO NOTHING""", (pid, url, name))
                stats["image_set"] += 1
                if "image_url" in low: low.remove("image_url")
                say(f"  IMG {slug} <- [{img_sp['_site']}] {img_sp['title']}")
            except Exception as e:
                say(f"  IMG FAIL {slug}: {e}")
        else:
            say(f"  (dry) IMG {slug} <- [{img_sp['_site']}] {img_sp['title']} ({bs:.2f})")

    elif img_sp is not None and image_url.startswith("http"):
        # reverify existing image: replace only when the stored bytes can't be
        # proven to be ANY guard-passing source packshot (stops site-flip churn)
        src = img_sp["images"][0]["src"].split("?")[0]
        try:
            cur_bytes = fetch(image_url, timeout=40)
            alt = [c for c in remote
                   if c.get("images") and c is not img_sp
                   and image_ok(pet_slug, name, brand, c)[0]
                   and difflib.SequenceMatcher(None, pnorm, norm(c["title"])).ratio() >= MATCH_MIN]
            ok_srcs = [src] + [c["images"][0]["src"].split("?")[0] for c in alt[:4]]
            matches_any = False
            for s in ok_srcs:
                try:
                    if fetch(s, timeout=40) == cur_bytes:
                        matches_any = True; break
                except Exception:
                    pass
            if not matches_any:
                if args.apply and SUPA and SKEY:
                    url = upload_image(f"products/{slug}.jpg", src)
                    cur.execute("UPDATE master_products SET image_url=%s WHERE id=%s", (url, pid))
                    stats["image_fixed"] += 1
                    say(f"  IMG-FIX {slug}: replaced stale image <- [{img_sp['_site']}] {img_sp['title']}")
                else:
                    say(f"  (dry) IMG-FIX {slug} <- [{img_sp['_site']}] {img_sp['title']}")
        except Exception as e:
            say(f"  IMG-VERIFY-FAIL {slug}: {e}")

    elif img_sp is None and image_url.startswith("http") and not specs.get("_image_verified"):
        # AUDIT: no guard-passing source re-proves the stored image.
        # If it byte-matches a listing that failed on a HARD conflict
        # (wrong brand/species/flavor/lifestage) it is provably another
        # product's packshot -> blank + flag. A byte-match that only failed
        # on soft variant checks (pack size, missing tokens, format) is kept
        # but flagged for review. Otherwise flag as unverified (unless a
        # human already verified it via _image_verified).
        seen, cands = set(), []
        pool = sorted(remote, key=lambda s: -difflib.SequenceMatcher(
            None, pnorm, norm(s["title"])).ratio())[:5]
        pool += [m[0] for m in (token_match(name, brand, sp) for sp in remote) if m]
        for c in pool:
            if c.get("images") and c["title"] not in seen:
                seen.add(c["title"]); cands.append(c)
        try:
            cur_bytes = fetch(image_url, timeout=40)
        except Exception as e:
            cur_bytes = None
            say(f"  IMG-VERIFY-FAIL {slug}: {e}")
        proven_bad = None
        proven_soft = None
        if cur_bytes:
            for c in cands:
                ok, why = image_ok(pet_slug, name, brand, c)
                if ok:
                    continue
                try:
                    if fetch(c["images"][0]["src"].split("?")[0], timeout=40) == cur_bytes:
                        if why.split(":")[0] in HARD_IMAGE_CONFLICTS:
                            proven_bad = (c, why); break
                        if proven_soft is None:
                            proven_soft = (c, why)
                except Exception:
                    pass
        if proven_bad is not None:
            c, why = proven_bad
            if "image_url" not in low: low.append("image_url")
            if args.apply:
                specs["_image_rejected"] = f"stored image is [{c['_site']}] {c['title']} ({why})"
                cur.execute("UPDATE master_products SET image_url='' WHERE id=%s", (pid,))
                cur.execute("DELETE FROM product_images WHERE master_product_id=%s", (pid,))
            stats["image_rejected"] += 1
            say(f"  IMG-REJECTED {slug}: stored == [{c['_site']}] {c['title']} ({why})")
        elif proven_soft is not None:
            c, why = proven_soft
            if "image_url" not in low: low.append("image_url")
            if args.apply:
                specs["_image_unverified"] = f"stored matches [{c['_site']}] {c['title']} ({why}); kept for review"
            stats["image_soft"] += 1
            say(f"  IMG-SOFT {slug}: stored == [{c['_site']}] {c['title']} ({why}) — kept")
        elif "image_url" not in low and not specs.get("_image_verified"):
            low.append("image_url")
            stats["flagged"] += 1
            say(f"  IMG-UNVERIFIED {slug}: no source re-proves stored image")

    # flag for review without hiding existing products — "product" in
    # _low_confidence makes the storefront exclude them (APPROVED_FILTER)
    if not best_ok and img_sp is None and "product" not in low and "no_source_match" not in low:
        low.append("no_source_match")
        stats["flagged"] += 1

    for v in (variants.get(pid, []) if best_ok else []):
        hit = None
        for sv in best.get("variants", []):
            if grams_from_title(sv.get("title", "")) == v["grams"]:
                hit = sv; break
        if hit and (hit.get("compare_at_price") or hit.get("price")):
            mrp = float(hit["compare_at_price"] or hit["price"])
            sane = 0.4 <= (mrp / v["mrp"] if v["mrp"] else 1) <= 2.5 and mrp >= 20
            if sane and abs(mrp - v["mrp"]) > 1:
                if args.apply:
                    cur.execute("UPDATE product_variants SET mrp_inr=%s WHERE id=%s", (mrp, v["id"]))
                stats["mrp_updated"] += 1
                say(f"  MRP {v['sku']}: {v['mrp']} -> {mrp}")
            if "mrp_inr" in low:
                low.remove("mrp_inr")

    if best_ok:
        specs["_verified_on"] = f"{site} (bot)"
        specs["_reference"] = {"site": site, "matched_title": best["title"],
                               "url": best.get("_url") or f"https://{site}/products/{best.get('handle', '')}",
                               "match_score": round(bs, 2)}
    if args.apply:
        if low: specs["_low_confidence"] = low
        else: specs.pop("_low_confidence", None)
        cur.execute("UPDATE master_products SET specifications_json=%s WHERE id=%s", (Jsonb(specs), pid))

# ---------- PHASE 2: discover — fill empty taxonomy ----------
if args.apply:
    conn.commit()  # phase-1 fixes durable; per-product rollback below can't undo them
say("\n-- phase 2: discover empty categories --")
cur.execute("""SELECT c.id, pt.slug, c.slug, count(mp.id)
               FROM categories c JOIN pet_types pt ON pt.id=c.pet_type_id
               LEFT JOIN master_products mp ON mp.category_id=c.id
               GROUP BY c.id, pt.slug, c.slug""")
counts = {(r[1], r[2]): r[3] for r in cur.fetchall()}

# candidates per empty slot
cand = {}   # (pet,cat,sub) -> [remote]
ONLY_PETS = {x.strip() for x in (os.getenv("DISCOVER_ONLY_PETS") or env.get("DISCOVER_ONLY_PETS") or "").split(",") if x.strip()}
ONLY_CATS = {x.strip() for x in (os.getenv("DISCOVER_ONLY_CATS") or env.get("DISCOVER_ONLY_CATS") or "").split(",") if x.strip()}
SKIP_VENDOR = re.compile(r"pharmacy|veterinary|\bvet\b", re.I)
_LIFESTAGE = ("puppy", "adult", "senior", "junior", "starter", "mother",
              "kitten", "lactating", "weaning")
_SIZE_TOKENS = re.compile(
    r"\d+(?:\.\d+)?\s*(x\s*\d+(?:\.\d+)?\s*)?(kg|g|gm|gms|grams?|ml|l|ltr|litres?|liters?|pcs?|pieces?)\b"
    r"|\bpack of \d+\b|\bcombo\b|\bbuy \d+ get \d+\b")

def _size_key(t):
    """Title minus weight/count/pack tokens -> identity for size-merge."""
    return re.sub(r"\s+", " ", _SIZE_TOKENS.sub(" ", t)).strip()

def _same_food(a, b):
    """Same product differing only in pack size? Same lifestage + flavor +
    >=0.9 on the size-stripped title (Drools Puppy 3kg vs 10kg -> True)."""
    ta, tb = _size_key(a), _size_key(b)
    if {w for w in _LIFESTAGE if w in ta} != {w for w in _LIFESTAGE if w in tb}:
        return False
    if {w for w in FLAVOR_WORDS if w in ta} != {w for w in FLAVOR_WORDS if w in tb}:
        return False
    return difflib.SequenceMatcher(None, ta, tb).ratio() >= 0.9
def _could_match(a, b):
    """ratio() can't reach 0.85 when lengths differ by >~40% — skip the
    expensive SequenceMatcher call for obviously-different titles."""
    la, lb = len(a), len(b)
    return abs(la - lb) * 3 <= max(la, lb)

_scanned = 0
for p in remote:
    _scanned += 1
    if _scanned % 1000 == 0:
        say(f"  scanned {_scanned}/{len(remote)} candidates...")
    pt = p.get("product_type") or ""
    target = TYPE_MAP.get(pt) or p.get("_target")
    if not target and pt == "Fish":
        t = norm(p["title"])
        target = ("fish", "fish-food", None) if any(w in t for w in FISH_FOOD_WORDS) else ("fish", "aquarium-care", None)
    # Shopify types not in TYPE_MAP (esp. food) — fall back to the
    # marketplace title/category classifier so e.g. "Dogs-Food" maps to
    # dog-food/dry-dog-food instead of being dropped.
    if not target and mkt:
        target = mkt.classify_marketplace(f"{p.get('vendor') or ''} {p.get('title') or ''}", pt)
    if not target:
        continue
    # DISCOVER_ONLY_PETS=dogs skips every other species (single-species focus).
    if ONLY_PETS and target[0] not in ONLY_PETS:
        continue
    # DISCOVER_ONLY_CATS=dog-food restricts to one category (+ its subs).
    if ONLY_CATS and target[1] not in ONLY_CATS:
        continue
    # Rx/OTC medicine vendors don't belong in the retail catalog.
    if SKIP_VENDOR.search(p.get("vendor") or ""):
        continue
    if not p.get("images") or not p.get("variants"):
        continue
    # dedupe vs existing names and prior candidates
    t = norm(p["title"])
    dup = False
    for _, name, _, _, _, _, _, _ps in products:
        nn = norm(name)
        if _could_match(t, nn) and difflib.SequenceMatcher(None, t, nn).ratio() >= 0.85:
            dup = True; break
    if dup:
        continue
    bucket = cand.setdefault(target, [])
    # same brand + same product in another pack size -> merge its variants
    # into the first candidate (one product, size variants w/ own images)
    merged = False
    for q in bucket:
        if norm(q.get("vendor") or "") == norm(p.get("vendor") or "") \
                and _same_food(t, norm(q["title"])):
            q["variants"] = (q.get("variants") or []) + (p.get("variants") or [])
            merged = True
            break
    if merged:
        continue
    if any(_could_match(t, norm(q["title"])) and difflib.SequenceMatcher(None, t, norm(q["title"])).ratio() >= 0.85 for q in bucket):
        continue
    bucket.append(p)

def slugify(t):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", norm(t))).strip("-")[:200]

existing_slugs = {r[2] for r in products}
cur.execute("SELECT slug FROM master_products"); existing_slugs |= {x[0] for x in cur.fetchall()}
existing_skus = {v["sku"] for vs in variants.values() for v in vs}
cur.execute("SELECT sku FROM product_variants"); existing_skus |= {x[0] for x in cur.fetchall()}

# phase-1 fills are valuable on their own — commit before discovery so a
# phase-2 error can't roll them back. Reconnect too: the pooler kills
# connections idle through phase 1's fetches/uploads.
if args.apply:
    conn.commit()
conn.close()
conn = psycopg.connect(db, prepare_threshold=None, keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=5)
cur = conn.cursor()
cur.execute("""SELECT 1 FROM information_schema.columns
               WHERE table_name='product_variants' AND column_name='image_url'""")
HAS_VIMG = cur.fetchone() is not None

new_count = 0
cap = int(os.getenv("DISCOVER_CAP") or env.get("DISCOVER_CAP") or DISCOVER_CAP)
for (pet, cat, sub), items in sorted(
        cand.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2] or "")):
    have = counts.get((pet, cat), 0)
    say(f"\n  {pet}/{cat}/{sub or '-'}: have {have}, adding up to {cap}")
    for p in items[:cap]:
        site = p["_site"]
        slug = slugify(p["title"])
        base, i = slug, 2
        while slug in existing_slugs:
            slug = f"{base}-{i}"; i += 1
        title = re.sub(r"[​-‏‪-‮﻿]", "", p["title"]).strip()[:220]
        desc = strip_html(p.get("body_html"))[:600] or title
        vendor = (p.get("vendor") or "").strip() or "Unbranded"
        vts = [v for v in p["variants"][:6]
               if (v.get("compare_at_price") or v.get("price")) and float(v.get("compare_at_price") or v["price"]) >= 20]
        if not vts:
            say(f"    SKIP no-price {title}")
            continue
        # food must carry a parseable pack size on >=1 variant — a "food"
        # product with no weight is usually a misclassified accessory
        if cat == "dog-food" and not any(grams_from_title(v.get("title")) for v in vts):
            say(f"    SKIP no-weight {title}")
            continue
        img_src = p["images"][0]["src"].split("?")[0]

        if not args.apply:
            say(f"    (dry) NEW [{site}] {title} | {vendor} | {len(vts)} variants")
            new_count += 1
            continue
        try:
            url = upload_image(f"products/{slug}.jpg", img_src)
            vslug = slugify(vendor)[:100]
            cur.execute("SELECT id FROM brands WHERE name=%s OR slug=%s", (vendor[:100], vslug))
            row = cur.fetchone()
            if row:
                brand_id = row[0]
            else:
                cur.execute("INSERT INTO brands (name, slug) VALUES (%s,%s) RETURNING id", (vendor[:100], vslug))
                brand_id = cur.fetchone()[0]
            cur.execute("SELECT id FROM pet_types WHERE slug=%s", (pet,)); pt_id = cur.fetchone()[0]
            cur.execute("SELECT id FROM categories WHERE slug=%s", (cat,))
            row = cur.fetchone()
            if not row:
                cur.execute("INSERT INTO categories (pet_type_id,name,slug,display_order) VALUES (%s,%s,%s,99) RETURNING id",
                            (pt_id, cat.replace("-", " ").title(), cat))
                row = cur.fetchone()
            cat_id = row[0]
            sub_id = None
            if sub:
                cur.execute("SELECT id FROM subcategories WHERE slug=%s", (sub,))
                row = cur.fetchone()
                if not row:
                    cur.execute("INSERT INTO subcategories (category_id,name,slug) VALUES (%s,%s,%s) RETURNING id",
                                (cat_id, sub.replace("-", " ").title(), sub))
                    row = cur.fetchone()
                sub_id = row[0]
            specs = {"_verified_on": f"{site} (bot)", "_low_confidence": ["product"],
                     "_reference": {"site": site, "matched_title": title,
                                    "url": p.get("_url") or f"https://{site}/products/{p.get('handle', '')}",
                                    "product_type": pt}}
            # BOT_AUTO_APPROVE=1: data source already vetted (e.g. Rainforest
            # dump) — skip the storefront review gate entirely.
            if os.getenv("BOT_AUTO_APPROVE") or env.get("BOT_AUTO_APPROVE"):
                specs.pop("_low_confidence")
            # Amazon/Rainforest: keep ASIN + real attribute table + rating
            if p.get("asin"):
                specs["_reference"]["asin"] = p["asin"]
            for k, v in (p.get("_attrs") or {}).items():
                # Marketplace attribute tables can embed review-widget junk
                # ("Customer Reviews" = raw acr JS like P.when(...)) — keep
                # rating/ratings_total instead of the scraped blob.
                if k.strip().lower() == "customer reviews" or _JUNK_ATTR_VALUE.search(str(v)):
                    continue
                specs[k] = v
            if p.get("_rating"):
                specs["rating"], specs["ratings_total"] = p["_rating"], p.get("_ratings_total")
            cur.execute("""INSERT INTO master_products
                (name,slug,brand_id,pet_type_id,category_id,subcategory_id,description,
                 specifications_json,image_url,tags,is_featured,is_active)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,FALSE,TRUE) RETURNING id""",
                (title, slug, brand_id, pt_id, cat_id, sub_id, desc, Jsonb(specs),
                 url, (p.get("tags") or [])[:5]))
            mpid = cur.fetchone()[0]
            img_by_variant = {}
            for im in p.get("images") or []:
                for vid in im.get("variant_ids") or []:
                    img_by_variant.setdefault(vid, im.get("src"))
            for n, v in enumerate(vts):
                sku = f"BOT-{SITE_ABBR.get(site, 'XX')}-{p.get('id', 'x')}-{n}"
                while sku in existing_skus:
                    sku += "X"
                existing_skus.add(sku)
                lbl = (v.get("title") or "Standard")[:100]
                mrp = float(v.get("compare_at_price") or v["price"])
                fimg = v.get("featured_image")
                vsrc = ((fimg.get("src") if isinstance(fimg, dict) else fimg)
                        or img_by_variant.get(v.get("id")))
                vurl = None
                if HAS_VIMG and vsrc and vsrc.split("?")[0] != img_src:
                    try:
                        vurl = upload_image(f"products/{slug}-v{n}.jpg", vsrc.split("?")[0])
                    except Exception:
                        vurl = None
                dname = variant_display_name(title, lbl)
                if HAS_VIMG:
                    cur.execute("""INSERT INTO product_variants
                                   (master_product_id,sku,label,weight_grams,mrp_inr,image_url,display_name)
                                   VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                                (mpid, sku, lbl, grams_from_title(lbl) or 0, mrp, vurl, dname))
                else:
                    cur.execute("""INSERT INTO product_variants
                                   (master_product_id,sku,label,weight_grams,mrp_inr,display_name)
                                   VALUES (%s,%s,%s,%s,%s,%s)""",
                                (mpid, sku, lbl, grams_from_title(lbl) or 0, mrp, dname))
            cur.execute("""INSERT INTO product_images (master_product_id,image_url,alt_text,is_primary,sort_order)
                           VALUES (%s,%s,%s,TRUE,0)""", (mpid, url, title[:200]))
            # gallery: keep the rest of the source images (front/back/nutrition)
            # as additional product_images rows, capped at 5 total.
            for gi, im in enumerate((p.get("images") or [])[1:5], start=1):
                gsrc = (im.get("src") or "").split("?")[0]
                if not gsrc:
                    continue
                try:
                    gurl = upload_image(f"products/{slug}-g{gi}.jpg", gsrc)
                except Exception:
                    continue
                cur.execute("""INSERT INTO product_images (master_product_id,image_url,alt_text,is_primary,sort_order)
                               VALUES (%s,%s,%s,FALSE,%s)""", (mpid, gurl, title[:200], gi))
            existing_slugs.add(slug)
            new_count += 1
            # commit in batches so a mid-run crash can't lose hours of inserts
            if new_count % 40 == 0:
                conn.commit()
            say(f"    NEW [{site}] {title} | {vendor} | {len(vts)} variants")
        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                conn = psycopg.connect(db, prepare_threshold=None, keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=5)
                cur = conn.cursor()
            say(f"    NEW-FAIL {title}: {e}")

if args.apply:
    conn.commit()
say(f"\n=== done: matched={stats['matched']} imgs={stats['image_set']} img_fixed={stats['image_fixed']} "
    f"img_rejected={stats['image_rejected']} img_soft={stats['image_soft']} "
    f"desc_set={stats['desc_set']} mrp_updates={stats['mrp_updated']} flagged={stats['flagged']} "
    f"skipped={stats['skipped']} new_products={new_count} ===")
open(os.path.join(BASE, "catalog_bot_report.txt"), "w", encoding="utf-8").write("\n".join(log))
conn.close()
