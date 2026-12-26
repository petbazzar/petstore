"""Offline preview: match live public catalog against Shopify sources.

Read-only — pulls products from the public storefront API + public
products.json feeds, applies the same match/guard rules as catalog_bot,
and prints what Phase 1 would fill. No DB access, no writes.

    python preview_matches.py
"""

import json, re, time, difflib, unicodedata, urllib.request

UA = {"User-Agent": "UyimoCatalogBot/1.0"}
SOURCES = ["supertails.com", "zigly.com", "goofytails.com",
           "captainzack.in", "petsworld.in", "petslike.in", "pawsindia.com",
           "himalayawellness.in", "acana.in", "orijen.in", "headsupfortails.com"]
API = "https://uyimo.in"
MATCH_MIN, IMG_MIN = 0.78, 0.80

WET_WORDS = ("wet", "gravy", "pouch", "jelly", "canned", "chunks")
FLAVOR_WORDS = ("tuna", "chicken", "salmon", "mackerel", "sardine", "beef", "lamb",
                "ocean fish", "egg", "veg", "catla", "rohu", "mutton", "rice")
PET_CONFLICT = {
    "dogs": ("cat", "kitten", "fish", "bird", "rabbit", "hamster", "guinea"),
    "cats": ("dog", "puppy", "fish", "bird", "rabbit", "hamster"),
    "birds": ("dog", "cat", "fish", "rabbit"),
    "fish": ("dog", "cat", "bird", "rabbit"),
    "small-pets": ("dog", "cat", "fish", "bird"),
}
GENERIC_TOKENS = {"pet","pets","dog","dogs","cat","cats","puppy","adult","kitten","for","the","and",
                  "food","dry","wet","pack","with","combo","of","a","in","all","breed","natural",
                  "premium","flavour","flavor","new","buy","online","india","size","small","large","medium"}
DESCRIPTOR_TOKENS = {"pouch","pouches","pack","months","flakes","stick","sticks",
                     "treat","treats","chunks","gravy","pieces","combo",
                     "real","super","weight","control","dusting",
                     "high","protein","oats","meat","himalayan","drops",
                     "digestion","antiseptic","wound","flea","tick",
                     "anti","fungal","medicated","fish","plus","junior"}


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return re.sub(r"[^a-z0-9 ]", " ", s).strip()


def fetch(url, timeout=30):
    return urllib.request.urlopen(
        urllib.request.Request(url, headers=UA), timeout=timeout).read()


def image_ok(pet_slug, our_name, brand, remote):
    rt = norm(remote["title"])
    rv = norm(remote.get("vendor", ""))
    if brand:
        bt = norm(brand).split()[0]
        if bt not in rt and bt not in rv:
            return False, "brand-mismatch"
    on = norm(our_name)
    our_pet_tok = {"dogs": "dog", "cats": "cat", "birds": "bird", "fish": "fish",
                   "small-pets": None}.get(pet_slug)
    if our_pet_tok and not re.search(rf"\b{our_pet_tok}", rt):
        for bad in PET_CONFLICT.get(pet_slug, ()):
            if re.search(rf"\b{bad}", rt) and bad not in on:
                return False, f"pet-conflict:{bad}"
    if any(w in on for w in WET_WORDS) != any(w in rt for w in WET_WORDS):
        return False, "wet-dry-conflict"
    if "puppy" in on and "puppy" not in rt and "junior" not in rt and "all life" not in rt:
        return False, "lifestage-conflict"
    if "adult" in on and "puppy" in rt and "adult" not in rt:
        return False, "lifestage-conflict"
    if ("kitten" in on) != ("kitten" in rt):
        return False, "kitten-conflict"
    if "large breed" in on and "large breed" not in rt and "all breed" not in rt:
        return False, "breedsize-conflict"
    our_digits = set(re.findall(r"\d+", on))
    rem_digits = set(re.findall(r"\d+", rt))
    if our_digits and rem_digits and not our_digits <= rem_digits:
        return False, "spec-digits"
    of = {f for f in FLAVOR_WORDS if f in on}
    rf = {f for f in FLAVOR_WORDS if f in rt}
    if of and rf and not of & rf:
        return False, "flavor-conflict"
    btoks = set(norm(brand).split()) if brand else set()
    ours_d = {t for t in on.split() if len(t) >= 4 and t not in GENERIC_TOKENS
              and not t.isdigit() and t not in btoks}
    missing = {t for t in ours_d if t not in rt and t.rstrip("s") not in rt}
    missing = {t for t in missing if t not in DESCRIPTOR_TOKENS and t not in FLAVOR_WORDS}
    if missing:
        return False, f"missing-token:{sorted(missing)}"
    return True, ""


def strip_html(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or "")).strip()


# 1. live catalog (public API)
products = []
page = 1
while True:
    d = json.loads(fetch(f"{API}/api/storefront/products?page={page}&page_size=60"))
    products += d["products"]
    if page * 60 >= d["total"]:
        break
    page += 1
print(f"{len(products)} live products")

# 2. remote sources
remote = []
for site in SOURCES:
    page, got = 1, 0
    while page <= 40:
        try:
            d = json.loads(fetch(f"https://{site}/products.json?limit=250&page={page}"))
        except Exception as e:
            print(f"  {site} p{page}: {e}")
            break
        if not d["products"]:
            break
        for p in d["products"]:
            p["_site"] = site
        remote += d["products"]; got += len(d["products"])
        page += 1; time.sleep(0.25)
    print(f"  {site}: {got}")
print(f"{len(remote)} remote products\n")

# 3. match products needing image or description
need = [p for p in products
        if not (p["image_url"] or "").strip() or len((p["description"] or "").strip()) < 60]
print(f"{len(need)} products need image and/or description\n")

# 3b. public marketplace sources (OPFF + flipkart/amazon search pages)
import marketplace_sources as mkt
fill_q = [" ".join(norm(f"{p.get('brand_name') or ''} {p['name']}").split()[:8])
          for p in need]
remote += mkt.collect_public({}, print, fill_queries=fill_q, discover=False)
print(f"{len(remote)} remote products total\n")

fill_img, fill_desc, nomatch, rejected = [], [], [], []
for p in need:
    pnorm = norm(p["name"])
    brand = p.get("brand_name")
    best, bs = None, 0.0
    for sp in remote:
        sc = difflib.SequenceMatcher(None, pnorm, norm(sp["title"])).ratio()
        if brand and norm(brand).split()[0] in norm(sp.get("vendor", "")):
            sc += 0.12
        if sc > bs:
            best, bs = sp, sc
    if not best or bs < MATCH_MIN:
        nomatch.append((p, bs, best["title"] if best else "-"))
        continue
    ok, why = image_ok(p["pet_type_slug"], p["name"], brand, best)
    img = best["images"][0]["src"].split("?")[0] if best.get("images") else None
    desc = strip_html(best.get("body_html") or "")
    if not ok:
        rejected.append((p, why, best["_site"], best["title"], bs))
        continue
    if not (p["image_url"] or "").strip() and img and bs >= IMG_MIN:
        fill_img.append((p, best, img, bs))
    if len((p["description"] or "").strip()) < 60 and len(desc) >= 80:
        fill_desc.append((p, best, desc, bs))

print(f"== IMAGE fills possible: {len(fill_img)} ==")
for p, sp, img, bs in fill_img:
    print(f"  #{p['id']} {p['name'][:55]} <- [{sp['_site']}] {sp['title'][:55]} ({bs:.2f})")
print(f"\n== DESC fills possible: {len(fill_desc)} ==")
for p, sp, desc, bs in fill_desc:
    print(f"  #{p['id']} {p['name'][:55]} <- [{sp['_site']}] ({bs:.2f}) {desc[:80]}")
print(f"\n== GUARD-REJECTED matches: {len(rejected)} ==")
for p, why, site, title, bs in rejected:
    print(f"  #{p['id']} {p['name'][:50]} X {why} vs [{site}] {title[:50]} ({bs:.2f})")
print(f"\n== NO match above {MATCH_MIN}: {len(nomatch)} ==")
for p, bs, t in nomatch:
    print(f"  #{p['id']} {p['name'][:50]} (best {bs:.2f}: {t[:50]})")
