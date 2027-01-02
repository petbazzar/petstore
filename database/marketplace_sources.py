"""Marketplace product sources for catalog_bot: Flipkart Affiliate API + Amazon PA-API 5.0.

Both fetchers emit Shopify products.json-shaped dicts (title, vendor,
product_type, body_html, handle, tags, images[{src}], variants[{title,price,
compare_at_price}]) plus marketplace extras:

    _site   source label used in logs/SKU prefixes ("amazon.in" / "flipkart.com")
    _url    canonical product page URL (Shopify uses site+handle instead)
    _target pre-classified (pet_slug, category_slug, subcategory_slug|None)
    id      ASIN (amazon) / itemId (flipkart) for BOT- SKU generation

Env (process env or backend/.env):
    FLIPKART_AFFILIATE_ID / FLIPKART_AFFILIATE_TOKEN   from affiliate.flipkart.com
    FLIPKART_FEED_CATEGORIES  CSV of feed resource names to pull; unset = auto
                              pick every listing whose name looks pet-related
    FLIPKART_MAX_PAGES        per-feed nextUrl page cap (default 25)

    PAAPI_ACCESS_KEY / PAAPI_SECRET_KEY / PAAPI_PARTNER_TAG  Amazon Associates
    PAAPI_HOST       default webservices.amazon.in
    PAAPI_REGION     default eu-west-1
    PAAPI_SEARCH_KEYWORDS    CSV discovery keywords (default pet staples)
    PAAPI_PAGES_PER_SEARCH   ItemPage cap per search, max 10 (default 3)
    PAAPI_MAX_FILL_SEARCHES  per-product fill searches cap (default 60)
    PAAPI_EXTRA_RESOURCES    CSV of extra PA-API resources to request

    RAINFOREST_API_KEY       rainforestapi.com key (paid Amazon data, no
                             affiliate requirement)
    RAINFOREST_DOMAIN        default amazon.in
    RAINFOREST_POSTCODE      optional delivery pincode (price/availability)
    RAINFOREST_SEARCH_KEYWORDS   CSV discovery keywords
    RAINFOREST_PAGES_PER_SEARCH  search pages per keyword (default 2)
    RAINFOREST_MAX_PRODUCT_FETCHES   product-detail credit cap/run (default 200)

PA-API has no "list everything" endpoint: fill-mode runs one SearchItems per
product needing fields; discovery runs SearchItems per keyword (<= 100 items
per search). Rate limit ~1 req/s for new associates; we sleep between calls
and back off on 429.
"""

import csv
import glob
import gzip
import hashlib
import hmac
import json
import os
import re
import time
import unicodedata
import urllib.request
import urllib.error
import urllib.parse

UA = {"User-Agent": "UyimoCatalogBot/1.0"}
BROWSER_UA = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/120.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return re.sub(r"[^a-z0-9 ]", " ", s).strip()


def strip_html(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or "")).strip()


def _env(env, key, default=""):
    return (os.getenv(key) or env.get(key, default) or default).strip()


def _http(url, headers=None, method="GET", data=None, timeout=40):
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={**UA, **(headers or {})})
    resp = urllib.request.urlopen(req, timeout=timeout)
    raw = resp.read()
    if resp.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return raw


# ---------------------------------------------------------------- taxonomy --

_DOG_WORDS = r"(dog|dogs|puppy|puppies|pup|canine|pedigree|dentastix|drools)"
_CAT_WORDS = r"(cat|cats|kitten|kittens|feline|whiskas|sheba|me-o|catnip)"
_BIRD_WORDS = r"(bird|birds|budgie|budgerigar|cockatiel|parrot|parakeet|finch|lovebird|canary|pigeon|avian)"
_FISH_WORDS = r"(fish|fishes|aquarium|betta|guppy|goldfish|koi|tetra|aquatic|aqua\b)"
_SMALL_WORDS = r"(hamster|rabbit|rabbits|guinea\s*pig|gerbil|chinchilla|mice|mouse\s|turtle|tortoise)"

_SPECIES = [
    ("dogs", _DOG_WORDS),
    ("cats", _CAT_WORDS),
    ("birds", _BIRD_WORDS),
    ("small-pets", _SMALL_WORDS),
    ("fish", _FISH_WORDS),
]

# two-pass species detection: real animal words beat brand-name hints, so
# "Drools Ocean Fish Cat Food" -> cats, not dogs via the "drools" keyword.
_SPECIES_ANIMAL = [
    ("dogs", r"(dog|dogs|puppy|puppies|pup|canine)"),
    ("cats", r"(cat|cats|kitten|kittens|feline|catnip)"),
    ("birds", _BIRD_WORDS),
    ("small-pets", _SMALL_WORDS),
    ("fish", _FISH_WORDS),
]
_SPECIES_BRAND = [
    ("dogs", r"(pedigree|dentastix|drools|chappi)"),
    ("cats", r"(whiskas|sheba|me-?o|kitekat)"),
]

# (pet) -> ordered [(regex, category_slug, sub_slug|None)]
_CATEGORY_RULES = {
    "dogs": [
        (r"dental|dentastix|ora-?care|\boral\b", "dog-treats", "dental-chews"),
        (r"treat|jerky|chew|biscuit|stick|bone\b|snack|reward", "dog-treats", None),
        (r"harness|leash|collar|belt|muzzle|walk", "walk-gear", "harnesses-leashes"),
        (r"shampoo|conditioner|soap|groom|tick|flea|bath|coat", "grooming-bath", "shampoos"),
        (r"bed|mat\b|cushion|toy|rope|ball|squeak|plush|kennel|carrier", "beds-toys", None),
        (r"supplement|vitamin|omega|calcium|joint|multivit|syrup|tablet|deworm", "health-supplements", None),
        (r"puppy.*(food|meal|kibble|gravy)|food.*puppy", "dog-food", "puppy-food"),
        (r"wet|gravy|pouch|jelly|canned|chunks", "dog-food", "wet-dog-food"),
        (r"food|meal|kibble|feed|diet|dry", "dog-food", "dry-dog-food"),
    ],
    "cats": [
        (r"litter|bentonite|tofu\s+litter|clumping|deodoriz|potty", "cat-litter", "clumping-litter"),
        (r"toy|scratch|teaser|catnip|tunnel", "cat-toys", None),
        (r"wet|gravy|pouch|jelly|tuna|salmon|mackerel|sardine|chunks", "cat-food", "wet-cat-food"),
        (r"food|meal|kibble|feed|diet|dry|treat", "cat-food", "dry-cat-food"),
    ],
    "birds": [
        (r"food|seed|feed|millet|mix|pellet|grain|mineral|cuttle", "bird-food", None),
        (r".", "bird-accessories", None),
    ],
    "fish": [
        (r"food|pellet|flake|feed|dried|bloodworm|brine", "fish-food", None),
        (r".", "aquarium-care", None),
    ],
    "small-pets": [
        (r".", "small-pet-care", None),
    ],
}


def classify_marketplace(title, cat_path=""):
    """Conservative marketplace-title -> (pet_slug, cat_slug, sub_slug) or None.

    Species is decided by the title first; the site category path is only a
    fallback. Category rules run in order; first hit wins.
    """
    t = norm(title)
    if not t:
        return None
    c = norm(cat_path)
    pet = next((p for p, rx in _SPECIES_ANIMAL if re.search(rf"\b{rx}", t)), None)
    if pet is None:
        pet = next((p for p, rx in _SPECIES_BRAND if re.search(rf"\b{rx}", t)), None)
    if pet is None:
        pet = next((p for p, rx in _SPECIES if re.search(rf"\b{rx}", c)), None)
    if pet is None:
        return None
    text = f"{t} {c}".strip()
    for rx, cat, sub in _CATEGORY_RULES.get(pet, []):
        if re.search(rx, text):
            return (pet, cat, sub)
    return None


# ------------------------------------------------------------- AWS SigV4 ----

def _hmac_sha256(key, msg):
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _aws_quote(s, safe="-_.~"):
    return urllib.parse.quote(s, safe=safe)


def sigv4_authorization(method, service, region, host, path, query, headers,
                        payload, access_key, secret_key):
    """Returns (headers_with_auth, canonical_signature). `headers` must already
    contain host + x-amz-date (+ x-amz-target / content-type for PA-API)."""
    amz_date = headers["x-amz-date"]
    date_stamp = amz_date[:8]

    canon_uri = _aws_quote(path or "/", safe="-_.~/")
    canon_qs = "&".join(
        f"{_aws_quote(k)}={_aws_quote(v)}"
        for k, v in sorted(query.items())
    )
    hdrs = {k.lower().strip(): re.sub(r"\s+", " ", str(v).strip())
            for k, v in headers.items()}
    canon_headers = "".join(f"{k}:{hdrs[k]}\n" for k in sorted(hdrs))
    signed_headers = ";".join(sorted(hdrs))
    payload_hash = hashlib.sha256(payload or b"").hexdigest()
    canon_request = "\n".join(
        [method, canon_uri, canon_qs, canon_headers, signed_headers, payload_hash])

    scope = f"{date_stamp}/{region}/{service}/aws4_request"
    string_to_sign = "\n".join(
        ["AWS4-HMAC-SHA256", amz_date, scope,
         hashlib.sha256(canon_request.encode()).hexdigest()])

    k_signing = _hmac_sha256(
        _hmac_sha256(
            _hmac_sha256(
                _hmac_sha256(("AWS4" + secret_key).encode(), date_stamp),
                region),
            service),
        "aws4_request")
    signature = hmac.new(k_signing, string_to_sign.encode(),
                         hashlib.sha256).hexdigest()

    auth = (f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}")
    out = dict(headers)
    out["Authorization"] = auth
    return out, signature


# -------------------------------------------------------------- Amazon ------

PAAPI_RESOURCES = [
    "ItemInfo.Title",
    "ItemInfo.Features",
    "ItemInfo.ByLineInfo",
    "ItemInfo.Classifications",
    "Images.Primary.Large",
    "Images.Variants.Large",
    "Offers.Listings.Price",
    "Offers.Listings.SavingBasis",
    "BrowseNodeInfo.BrowseNodes",
]

DEFAULT_PAAPI_KEYWORDS = [
    "dog food", "dog treats", "dog dental chews", "dog shampoo",
    "dog harness leash", "cat food", "cat litter", "cat toys",
    "bird food", "fish food aquarium", "hamster food", "rabbit food",
]


def _paapi_creds(env):
    return {
        "key": _env(env, "PAAPI_ACCESS_KEY"),
        "secret": _env(env, "PAAPI_SECRET_KEY"),
        "tag": _env(env, "PAAPI_PARTNER_TAG"),
        "host": _env(env, "PAAPI_HOST", "webservices.amazon.in"),
        "region": _env(env, "PAAPI_REGION", "eu-west-1"),
    }


def paapi_enabled(env):
    c = _paapi_creds(env)
    return bool(c["key"] and c["secret"] and c["tag"])


def amazon_search_items(keywords, creds, max_pages=3, item_count=10, say=print):
    """SearchItems call(s) for `keywords`; returns raw item dicts."""
    resources = list(PAAPI_RESOURCES)
    items = []
    for page in range(1, max(1, max_pages) + 1):
        payload = json.dumps({
            "Keywords": keywords,
            "ItemCount": item_count,
            "ItemPage": page,
            "PartnerTag": creds["tag"],
            "PartnerType": "Associates",
            "Marketplace": "www.amazon.in",
            "Resources": resources,
        }).encode()
        headers = {
            "host": creds["host"],
            "content-type": "application/json; charset=utf-8",
            "x-amz-date": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()),
            "x-amz-target": "com.amazon.paapi5.v1.ProductAdvertisingAPIv1.SearchItems",
        }
        headers, _ = sigv4_authorization(
            "POST", "ProductAdvertisingAPI", creds["region"], creds["host"],
            "/paapi5/searchitems", {}, headers, payload,
            creds["key"], creds["secret"])
        url = f"https://{creds['host']}/paapi5/searchitems"
        for attempt in range(2):
            try:
                raw = _http(url, headers=headers, method="POST", data=payload)
                break
            except urllib.error.HTTPError as e:
                body = e.read()[:400]
                if e.code == 429 and attempt == 0:
                    say(f"    paapi 429 on '{keywords}' p{page}; backing off")
                    time.sleep(6)
                    headers["x-amz-date"] = time.strftime(
                        "%Y%m%dT%H%M%SZ", time.gmtime())
                    headers, _ = sigv4_authorization(
                        "POST", "ProductAdvertisingAPI", creds["region"],
                        creds["host"], "/paapi5/searchitems", {}, headers,
                        payload, creds["key"], creds["secret"])
                    continue
                say(f"    paapi {e.code} on '{keywords}' p{page}: {body[:160]!r}")
                return items
            except Exception as e:
                say(f"    paapi error on '{keywords}' p{page}: {e}")
                return items
        try:
            data = json.loads(raw)
        except Exception:
            say(f"    paapi bad json on '{keywords}' p{page}")
            return items
        for err in data.get("Errors") or []:
            say(f"    paapi {err.get('Code')}: {err.get('Message')}")
            return items
        found = (data.get("SearchResult") or {}).get("Items") or []
        items.extend(found)
        total = (data.get("SearchResult") or {}).get("TotalResultCount", 0)
        if not found or len(items) >= total or page * item_count >= total:
            break
        time.sleep(1.2)
    time.sleep(1.2)
    return items


def amazon_item_to_record(item):
    """PA-API item -> Shopify-shaped record."""
    info = item.get("ItemInfo") or {}
    title = (info.get("Title") or {}).get("DisplayValue") or ""
    features = (info.get("Features") or {}).get("DisplayValues") or []
    brand = ((info.get("ByLineInfo") or {}).get("Brand") or {}).get("DisplayValue") or \
            ((info.get("ByLineInfo") or {}).get("Manufacturer") or {}).get("DisplayValue") or ""
    binding = ((info.get("Classifications") or {}).get("Binding") or {}).get("DisplayValue") or ""
    nodes = [b.get("DisplayName") or "" for b in
             ((item.get("BrowseNodeInfo") or {}).get("BrowseNodes") or [])]
    cat_path = " > ".join(dict.fromkeys(n for n in nodes if n))

    imgs = []
    prim = (((item.get("Images") or {}).get("Primary") or {}).get("Large") or {}).get("URL")
    if prim:
        imgs.append({"src": prim})
    for v in ((item.get("Images") or {}).get("Variants") or []):
        u = (v.get("Large") or {}).get("URL")
        if u:
            imgs.append({"src": u})

    # variant title carries the product title so grams_from_title() can pull
    # the pack weight for Phase-1 MRP matching (marketplaces have no variants)
    variants = []
    for l in ((item.get("Offers") or {}).get("Listings") or []):
        price = (l.get("Price") or {}).get("Amount")
        mrp = (l.get("SavingBasis") or {}).get("Amount")
        if price:
            variants.append({"title": title or "Standard",
                             "price": price,
                             "compare_at_price": mrp or price})
            break

    asin = item.get("ASIN") or ""
    desc = ". ".join(f.strip() for f in features if f and f.strip())
    return {
        "id": asin or re.sub(r"[^A-Za-z0-9]", "", title)[:24],
        "asin": asin,
        "title": title,
        "vendor": brand,
        "product_type": cat_path or binding,
        "body_html": desc,
        "handle": asin,
        "tags": [],
        "images": imgs,
        "variants": variants,
        "_site": "amazon.in",
        "_url": item.get("DetailPageURL") or (f"https://www.amazon.in/dp/{asin}" if asin else ""),
        "_target": classify_marketplace(title, cat_path or binding),
    }


# ------------------------------------------------------------ Rainforest ----

def rainforest_enabled(env):
    return bool(_env(env, "RAINFOREST_API_KEY"))


def _rf_request(key, env, params, say=print):
    q = {"api_key": key,
         "amazon_domain": _env(env, "RAINFOREST_DOMAIN", "amazon.in")}
    postcode = _env(env, "RAINFOREST_POSTCODE")
    if postcode:
        q["customer_postcode"] = postcode
    q.update(params)
    url = "https://api.rainforestapi.com/request?" + urllib.parse.urlencode(q)
    try:
        return json.loads(_http(url, timeout=60))
    except Exception as e:
        say(f"  rainforest {params.get('type')} {params.get('search_term') or params.get('asin') or ''}: {e}")
        return None


def rainforest_search_asins(query, key, env, max_pages=2, say=print):
    """type=search -> ordered unique ASINs (sponsored dupes removed)."""
    asins, seen = [], set()
    for page in range(1, max_pages + 1):
        data = _rf_request(key, env, {"type": "search", "search_term": query,
                                      "page": page}, say)
        if not data:
            break
        found = data.get("search_results") or []
        for r in found:
            a = r.get("asin")
            if a and a not in seen:
                seen.add(a); asins.append(a)
        if not found or not (data.get("pagination") or {}).get("total_pages", 1) > page:
            break
        time.sleep(1.0)
    time.sleep(1.0)
    return asins


def rainforest_product(asin, key, env, say=print):
    data = _rf_request(key, env, {"type": "product", "asin": asin}, say)
    time.sleep(1.0)
    return (data or {}).get("product")


def _rf_price(node):
    return ((node or {}).get("price") or {}).get("value")


# Amazon browse-node path (after the species segment) -> our (category, subcategory).
# Longest-prefix match: deep leaves fall back to their parent's bucket.
_AMZ_TAXONOMY = {
    "cats": {
        ("Food", "Wet"): ("cat-food", "wet-cat-food"),
        ("Food", "Dry"): ("cat-food", "dry-cat-food"),
        ("Food", "Food Toppers"): ("cat-food", "food-toppers"),
        ("Food",): ("cat-food", None),
        ("Treats", "Snacks", "Crunchy Treats"): ("cat-treats", "crunchy-treats"),
        ("Treats", "Snacks", "Soft Treats"): ("cat-treats", "soft-treats"),
        ("Treats", "Pastes"): ("cat-treats", "pastes"),
        ("Treats", "Catnip"): ("cat-treats", "catnip-treats"),
        ("Treats",): ("cat-treats", None),
        ("Litter & Housebreaking", "Litter Boxes"): ("cat-litter", "litter-boxes"),
        ("Litter & Housebreaking", "Litter Scoops"): ("cat-litter", "litter-accessories"),
        ("Litter & Housebreaking", "Odor & Stain Removers"): ("cat-litter", "odor-removers"),
        ("Litter & Housebreaking", "Litter"): ("cat-litter", "litter"),
        ("Litter & Housebreaking",): ("cat-litter", None),
        ("Toys", "Catnip Toys"): ("cat-toys", "catnip-toys"),
        ("Toys", "Interactive Toys"): ("cat-toys", "interactive-toys"),
        ("Toys", "Feather Toys"): ("cat-toys", "feather-toys"),
        ("Toys", "Balls"): ("cat-toys", "balls"),
        ("Toys", "Mice & Animal Toys"): ("cat-toys", "mice-toys"),
        ("Toys", "Plush Toys"): ("cat-toys", "plush-toys"),
        ("Toys",): ("cat-toys", None),
        ("Beds & Furniture", "Scratching Pads"): ("cat-toys", "scratching-pads"),
        ("Beds & Furniture", "Scratching Posts"): ("cat-toys", "scratching-posts"),
        ("Beds & Furniture", "Trees"): ("cat-toys", "cat-trees"),
        ("Beds & Furniture", "Cat Houses & Condos"): ("cat-toys", "cat-houses"),
        ("Beds & Furniture",): ("cat-toys", None),
        ("Grooming", "Brushes"): ("cat-grooming", "brushes"),
        ("Grooming",): ("cat-grooming", "shampoos"),
        ("Health Supplies", "Digestive Remedies"): ("cat-health", "digestive-care"),
        ("Health Supplies", "Dental Care"): ("cat-health", "dental-care"),
        ("Health Supplies", "Relaxants"): ("cat-health", "relaxants"),
        ("Health Supplies", "Bone & Joint Health Supplements"): ("cat-health", "bone-joint"),
        ("Health Supplies",): ("cat-health", "supplements"),
        ("Feeding & Watering Supplies",): ("cat-feeding", "bowls"),
    },
    "dogs": {
        ("Food", "Semi-Moist"): ("dog-food", "wet-dog-food"),
        ("Food", "Wet"): ("dog-food", "wet-dog-food"),
        ("Food", "Dry"): ("dog-food", "dry-dog-food"),
        ("Food", "Food Toppers"): ("dog-food", "food-toppers"),
        ("Food",): ("dog-food", None),
        ("Treats", "Cookies, Biscuits & Snacks"): ("dog-treats", "biscuits-snacks"),
        ("Treats", "Jerky"): ("dog-treats", "natural-jerky"),
        ("Treats", "Bones"): ("dog-treats", "bones"),
        ("Treats", "Rawhide"): ("dog-treats", "rawhide"),
        ("Treats",): ("dog-treats", None),
        ("Health Supplies", "Dental Care"): ("dog-treats", "dental-chews"),
        ("Health Supplies", "Supplements & Vitamins", "Multivitamins"): ("health-supplements", "multivitamins"),
        ("Health Supplies", "Supplements & Vitamins", "Probiotics"): ("health-supplements", "probiotics"),
        ("Health Supplies", "Supplements & Vitamins", "Herbal Supplements"): ("health-supplements", "herbal"),
        ("Health Supplies", "Supplements & Vitamins", "Fish Oil Supplements"): ("health-supplements", "fish-oil"),
        ("Health Supplies", "Supplements & Vitamins"): ("health-supplements", "supplements"),
        ("Health Supplies", "Bone & Joint Health Supplements"): ("health-supplements", "bone-joint"),
        ("Health Supplies", "Digestive Remedies"): ("health-supplements", "digestive-care"),
        ("Health Supplies", "Relaxants"): ("health-supplements", "relaxants"),
        ("Health Supplies",): ("health-supplements", None),
        ("Grooming",): ("grooming-bath", "shampoos"),
        ("Toys", "Chew Toys"): ("beds-toys", "chew-toys"),
        ("Toys", "Squeak Toys"): ("beds-toys", "squeak-toys"),
        ("Toys", "Interactive Toys"): ("beds-toys", "interactive-toys"),
        ("Toys", "Balls"): ("beds-toys", "balls"),
        ("Toys",): ("beds-toys", None),
        ("Beds & Furniture", "Beds"): ("beds-toys", "beds"),
        ("Beds & Furniture",): ("beds-toys", None),
        ("Feeding & Watering Supplies", "Basic Bowls"): ("dog-feeding", "bowls"),
        ("Feeding & Watering Supplies", "Food Storage"): ("dog-feeding", "food-storage"),
        ("Feeding & Watering Supplies",): ("dog-feeding", None),
        ("Litter & Housebreaking",): ("grooming-bath", "waste-management"),
        ("Collars, Harnesses & Leashes",): ("walk-gear", "harnesses-leashes"),
    },
}


_TITLE_CAT = re.compile(r"\bcats?\b|\bkittens?\b|\bfeline\b", re.I)
_TITLE_DOG = re.compile(r"\bdogs?\b|\bpupp(?:y|ies)\b|\bcanine\b", re.I)


def _amz_target(categories, text=""):
    """Map an Amazon browse-node path to (pet, category, subcategory) or None.
    categories = rainforest product['categories'] list."""
    names = [c.get("name") for c in (categories or []) if isinstance(c, dict) and c.get("name")]
    pet = rest = None
    for i, n in enumerate(names):
        if n in ("Dogs", "Cats"):
            pet, rest = n.lower(), names[i + 1:]
            break
    if pet is None:
        return None
    table = _AMZ_TAXONOMY.get(pet, {})
    cat = sub = None
    hit = False
    for k in range(len(rest), -1, -1):
        got = table.get(tuple(rest[:k]))
        if got:
            cat, sub = got
            hit = True
            break
    if not hit:
        return None
    low = (text or "").lower()
    # Amazon sellers mis-file listings under the wrong species node (a "cat
    # food" breadcrumbed Dogs > Food > Dry). When the title asserts exactly
    # one species and it contradicts the browse node, trust the title and
    # remap the same path through the other species' taxonomy table; if that
    # table can't map it, return None so the regex classifier handles it.
    says_cat, says_dog = bool(_TITLE_CAT.search(low)), bool(_TITLE_DOG.search(low))
    if says_cat != says_dog:
        want = "cats" if says_cat else "dogs"
        if want != pet:
            other = _AMZ_TAXONOMY.get(want, {})
            remapped = False
            for k in range(len(rest), -1, -1):
                got = other.get(tuple(rest[:k]))
                if got:
                    pet, cat, sub = want, got[0], got[1]
                    remapped = True
                    break
            if not remapped:
                return None
    low = (text or "").lower()
    if cat == "cat-litter" and sub == "litter" and ("clumping" in low or "bentonite" in low):
        sub = "clumping-litter"
    if cat == "dog-food":
        if re.search(r"\bpuppy\b|puppies|\bstarter\b|weaning", low):
            sub = "puppy-food"
        elif "vet" in low or "prescription" in low or "veterinary" in low:
            sub = "vet-diet"
    return (pet, cat, sub)


def rf_product_to_record(p):
    """Rainforest product dict -> Shopify-shaped record w/ variant families."""
    if not p:
        return {"title": ""}
    asin = p.get("asin") or ""
    brand = (p.get("brand") or p.get("manufacturer") or "").strip()
    title = (p.get("title") or "").strip()
    cat_path = " > ".join(c.get("name") or "" for c in (p.get("categories") or []))

    variants = []
    for v in p.get("variants") or []:
        price = _rf_price(v)
        if not price:
            continue
        variants.append({
            "id": v.get("asin"),
            "title": (v.get("title") or "Standard")[:100],
            "price": price,
            "compare_at_price": ((v.get("price") or {}).get("rrp") or {}).get("value") or price,
            "featured_image": (v.get("main_image") or {}).get("link"),
        })
    if not variants:
        price = _rf_price(p) or _rf_price(p.get("buybox_winner")) or _rf_price((p.get("buybox_winner") or {}).get("rrp") and p.get("buybox_winner"))
        if price:
            variants.append({"id": asin, "title": title[:100] or "Standard",
                             "price": price, "compare_at_price": price,
                             "featured_image": (p.get("main_image") or {}).get("link")})

    imgs = [{"src": im.get("link")} for im in (p.get("images") or []) if im.get("link")]
    if not imgs and (p.get("main_image") or {}).get("link"):
        imgs = [{"src": p["main_image"]["link"]}]

    desc = (p.get("description") or "").strip() or \
        ". ".join(b.strip() for b in (p.get("feature_bullets") or []) if b.strip())
    # Rainforest exposes the attribute table under "specifications" (older
    # docs/mock payloads sometimes use "attributes") — accept both.
    attrs = {}
    for a in (p.get("attributes") or p.get("specifications") or []):
        if isinstance(a, dict) and a.get("name") and a.get("value"):
            attrs[a["name"]] = a["value"]

    return {
        "id": asin or re.sub(r"[^A-Za-z0-9]", "", title)[:24],
        "asin": asin,
        "title": title,
        "vendor": brand,
        "product_type": cat_path,
        "body_html": desc,
        "handle": asin,
        "tags": [],
        "images": imgs,
        "variants": variants,
        "_site": "amazon.in",
        "_url": p.get("link") or (f"https://www.amazon.in/dp/{asin}" if asin else ""),
        # prefer Amazon's own browse-node path; regex classifier is fallback
        "_target": _amz_target(p.get("categories"), f"{brand} {title}")
                   or classify_marketplace(f"{brand} {title}", cat_path),
        "_attrs": attrs,
        "_rating": p.get("rating"), "_ratings_total": p.get("ratings_total"),
    }


def collect_rainforest(env, say, fill_queries=None, discover=True):
    """Paid Amazon.in data via rainforestapi.com — no affiliate needed.
    search -> ASIN list -> product fetch (1 credit each, capped)."""
    if not rainforest_enabled(env):
        say("  amazon.in/rainforest skipped (RAINFOREST_API_KEY not set)")
        return []
    key = _env(env, "RAINFOREST_API_KEY")
    pages = int(_env(env, "RAINFOREST_PAGES_PER_SEARCH", "2") or 2)
    max_fetch = int(_env(env, "RAINFOREST_MAX_PRODUCT_FETCHES", "200") or 200)

    asins, seen = [], set()
    def _add(a):
        if a not in seen:
            seen.add(a); asins.append(a)

    for q in (fill_queries or [])[:60]:
        say(f"  rainforest fill-search: {q!r}")
        for a in rainforest_search_asins(q, key, env, max_pages=1, say=say)[:3]:
            _add(a)
    if discover:
        kws = [k.strip() for k in _env(env, "RAINFOREST_SEARCH_KEYWORDS").split(",") if k.strip()] \
            or DEFAULT_PAAPI_KEYWORDS
        for kw in kws:
            say(f"  rainforest discover-search: {kw!r}")
            for a in rainforest_search_asins(kw, key, env, max_pages=pages, say=say):
                _add(a)

    out = []
    stamp = time.strftime("%Y%m%d")
    for asin in asins[:max_fetch]:
        p = rainforest_product(asin, key, env, say)
        if p:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(os.path.join(DATA_DIR, f"rainforest_{stamp}.jsonl"),
                      "a", encoding="utf-8") as f:
                f.write(json.dumps({"fetched": stamp, "product": p},
                                   ensure_ascii=False) + "\n")
        rec = rf_product_to_record(p)
        if rec["title"]:
            out.append(rec)
    say(f"  amazon.in/rainforest: {len(out)} products ({len(asins)} asins, cap {max_fetch})")
    if out:
        rainforest_write_csv(out, say)
    return out


DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def rainforest_write_csv(records, say=print):
    """Flatten fetched products to database/data/rainforest_products.csv —
    one row per variant; opens in Excel for manual review/fill-ins."""
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, "rainforest_products.csv")
    cols = ["asin", "variant_asin", "brand", "title", "variant_label",
            "price_inr", "mrp_inr", "weight_grams", "image", "variant_image",
            "url", "category", "pet", "cat", "sub", "rating", "ratings_total",
            "description"]
    def _g(t):
        t2 = (t or "").lower().replace(",", "")
        m = re.search(r"(\d+(?:\.\d+)?)\s*kg", t2)
        if m: return int(float(m[1]) * 1000)
        m = re.search(r"(\d+)\s*g(?:m|ms|rams)?\b", t2)
        return int(m[1]) if m else ""
    n = 0
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in records:
            pet, cat, sub = (r.get("_target") or (None, None, None))
            for v in (r.get("variants") or [{}]):
                w.writerow({
                    "asin": r.get("asin"), "variant_asin": v.get("id"),
                    "brand": r.get("vendor"), "title": r.get("title"),
                    "variant_label": v.get("title"),
                    "price_inr": v.get("price"),
                    "mrp_inr": v.get("compare_at_price"),
                    "weight_grams": _g(v.get("title") or r.get("title")),
                    "image": (r.get("images") or [{}])[0].get("src"),
                    "variant_image": (v.get("featured_image") or {}).get("src")
                                     if isinstance(v.get("featured_image"), dict)
                                     else v.get("featured_image"),
                    "url": r.get("_url"), "category": r.get("product_type"),
                    "pet": pet, "cat": cat, "sub": sub,
                    "rating": r.get("_rating"),
                    "ratings_total": r.get("_ratings_total"),
                    "description": (r.get("body_html") or "")[:500],
                })
                n += 1
    say(f"  rainforest csv -> {path} ({n} rows)")


def collect_rainforest_dump(env, say):
    """Replay saved data/rainforest_*.jsonl dumps as records — free re-import
    after the subscription ends (no API key needed)."""
    files = sorted(glob.glob(os.path.join(DATA_DIR, "rainforest_*.jsonl")))
    if not files:
        return []
    out, seen = [], set()
    for fp in files:
        for line in open(fp, encoding="utf-8"):
            try:
                p = json.loads(line).get("product") or {}
            except Exception:
                continue
            a = p.get("asin")
            if not a or a in seen:
                continue
            seen.add(a)
            rec = rf_product_to_record(p)
            if rec["title"]:
                out.append(rec)
    say(f"  rainforest dump: {len(out)} products from {len(files)} file(s)")
    return out


def collect_amazon(env, say, fill_queries=None, discover=True):
    """Amazon records: one search per `fill_queries` entry (products missing
    image/description) + discovery keyword searches."""
    if not paapi_enabled(env):
        say("  amazon.in skipped (PAAPI_* credentials not set)")
        return []
    creds = _paapi_creds(env)
    pages = int(_env(env, "PAAPI_PAGES_PER_SEARCH", "3") or 3)
    extra = _env(env, "PAAPI_EXTRA_RESOURCES")
    if extra:
        PAAPI_RESOURCES.extend(x.strip() for x in extra.split(",") if x.strip())

    out = []
    max_fill = int(_env(env, "PAAPI_MAX_FILL_SEARCHES", "60") or 60)
    for kw in (fill_queries or [])[:max_fill]:
        say(f"  amazon fill-search: {kw!r}")
        for it in amazon_search_items(kw, creds, max_pages=1, item_count=5, say=say):
            rec = amazon_item_to_record(it)
            if rec["title"]:
                out.append(rec)

    if discover:
        kws = [k.strip() for k in _env(env, "PAAPI_SEARCH_KEYWORDS").split(",") if k.strip()] \
            or DEFAULT_PAAPI_KEYWORDS
        for kw in kws:
            say(f"  amazon discover-search: {kw!r}")
            for it in amazon_search_items(kw, creds, max_pages=pages, say=say):
                rec = amazon_item_to_record(it)
                if rec["title"]:
                    out.append(rec)
    say(f"  amazon.in: {len(out)} records")
    return out


# ------------------------------------------------------------ Flipkart ------

def _fk_creds(env):
    return {
        "id": _env(env, "FLIPKART_AFFILIATE_ID"),
        "token": _env(env, "FLIPKART_AFFILIATE_TOKEN"),
    }


def flipkart_enabled(env):
    c = _fk_creds(env)
    return bool(c["id"] and c["token"])


_FK_PET_HINT = re.compile(r"pet|animal|dog|cat|bird|fish|aquar|veterin", re.I)


def flipkart_list_feeds(creds, say=print):
    """-> [{name, url}] of category feed endpoints that look pet-related."""
    url = f"https://affiliate-api.flipkart.net/affiliate/api/{creds['id']}.json"
    try:
        data = json.loads(_http(url, headers={
            "Fk-Affiliate-Id": creds["id"],
            "Fk-Affiliate-Token": creds["token"],
        }))
    except Exception as e:
        say(f"  flipkart feed list failed: {e}")
        return []
    listings = (((data or {}).get("apiGroups") or {}).get("affiliate") or {}) \
        .get("apiListings") or {}
    feeds = []
    for name, entry in listings.items():
        variants = (entry or {}).get("availableVariants") or {}
        for ver in sorted(variants, reverse=True):
            get_url = (variants[ver] or {}).get("get")
            if get_url:
                feeds.append({"name": name, "url": get_url})
                break
    return feeds


def flipkart_feed_products(feed_url, creds, max_pages=25, say=print):
    """Follow a feed's nextUrl chain; yields raw product dicts."""
    url, pages = feed_url, 0
    while url and pages < max_pages:
        try:
            raw = _http(url, headers={
                "Fk-Affiliate-Id": creds["id"],
                "Fk-Affiliate-Token": creds["token"],
            })
            data = json.loads(raw)
        except Exception as e:
            say(f"  flipkart feed page failed: {e}")
            break
        prods = data.get("products") or []
        for p in prods:
            yield p
        url = data.get("nextUrl") or ""
        pages += 1
        time.sleep(0.4)


def flipkart_product_to_record(raw):
    """Flipkart affiliate product -> Shopify-shaped record."""
    v1 = raw.get("productBaseInfoV1") or {}
    title = v1.get("title") or ""
    brand = v1.get("productBrand") or ""
    desc = strip_html(v1.get("productDescription") or "")
    attrs = (v1.get("productAttributes") or {})
    cat_path = (v1.get("categoryPath") or
                attrs.get("categoryPath") or "")

    img_urls = v1.get("imageUrls") or {}
    imgs = []
    for key in ("unknown", "800x800", "400x400", "200x200"):
        u = img_urls.get(key)
        if u:
            imgs = [{"src": u}]
            break

    def _amt(node):
        try:
            return float((node or {}).get("amount") or 0) or None
        except (TypeError, ValueError):
            return None

    mrp = _amt(v1.get("maximumRetailPrice"))
    price = _amt(v1.get("flipkartSpecialPrice")) or _amt(v1.get("flipkartSellingPrice"))
    # variant title carries the product title so grams_from_title() can pull
    # the pack weight for Phase-1 MRP matching (marketplaces have no variants)
    variants = []
    if v1.get("inStock") and (mrp or price):
        variants.append({"title": title or "Standard",
                         "price": price or mrp,
                         "compare_at_price": mrp or price})

    item_id = str(raw.get("itemId") or v1.get("itemId") or "")
    return {
        "id": re.sub(r"[^A-Za-z0-9]", "", item_id)[:24] or
              re.sub(r"[^A-Za-z0-9]", "", title)[:24],
        "title": title,
        "vendor": brand,
        "product_type": cat_path,
        "body_html": desc,
        "handle": item_id,
        "tags": [],
        "images": imgs,
        "variants": variants,
        "_site": "flipkart.com",
        "_url": v1.get("productUrl") or "",
        "_target": classify_marketplace(title, cat_path),
    }


def collect_flipkart(env, say, discover=True):
    """Pull pet-related affiliate feeds; returns normalized records."""
    if not flipkart_enabled(env):
        say("  flipkart.com skipped (FLIPKART_* credentials not set)")
        return []
    creds = _fk_creds(env)
    feeds = flipkart_list_feeds(creds, say)
    wanted = [w.strip().lower() for w in
              _env(env, "FLIPKART_FEED_CATEGORIES").split(",") if w.strip()]
    if wanted:
        feeds = [f for f in feeds if f["name"].lower() in wanted]
        say(f"  flipkart feeds (env-pinned): {[f['name'] for f in feeds]}")
    else:
        feeds = [f for f in feeds if _FK_PET_HINT.search(f["name"])]
        say(f"  flipkart pet-looking feeds: {[f['name'] for f in feeds]}")
    max_pages = int(_env(env, "FLIPKART_MAX_PAGES", "25") or 25)
    out = []
    for f in feeds:
        got = 0
        for p in flipkart_feed_products(f["url"], creds, max_pages, say):
            rec = flipkart_product_to_record(p)
            if rec["title"]:
                out.append(rec)
                got += 1
        say(f"    {f['name']}: {got} products")
    say(f"  flipkart.com: {len(out)} records")
    return out


# ------------------------------------------------- Open Pet Food Facts ------
# Free open database — no auth. Rate limit: be polite, ~1 req/s.

OPFF_SEARCH = ("https://world.openpetfoodfacts.org/cgi/search.pl"
               "?search_terms={q}&search_simple=1&action=process&json=1"
               "&page_size={n}&fields=product_name,brands,generic_name,"
               "categories,ingredients_text,quantity,code,image_front_url,"
               "image_url,url")
OPFF_PRODUCT = "https://world.openpetfoodfacts.org/api/v2/product/{code}.json"


def opff_search(query, page_size=10, say=print):
    """OPFF name search -> Shopify-shaped records."""
    url = OPFF_SEARCH.format(q=urllib.parse.quote(query), n=page_size)
    try:
        data = json.loads(_http(url))
    except Exception as e:
        say(f"  opff '{query}' failed: {e}")
        return []
    out = []
    for p in data.get("products") or []:
        rec = opff_to_record(p)
        if rec["title"]:
            out.append(rec)
    time.sleep(0.8)
    return out


def opff_by_barcode(code, say=print):
    try:
        data = json.loads(_http(OPFF_PRODUCT.format(code=urllib.parse.quote(str(code)))))
    except Exception as e:
        say(f"  opff barcode {code} failed: {e}")
        return None
    p = data.get("product")
    return opff_to_record(p) if p else None


def opff_to_record(p):
    title = (p.get("product_name") or "").strip()
    brand = (p.get("brands") or "").split(",")[0].strip()
    desc_parts = [p.get("generic_name") or "",
                  p.get("ingredients_text") or ""]
    desc = ". ".join(d.strip() for d in desc_parts if d and d.strip())
    cat_path = (p.get("categories") or "").replace(",", " > ")
    imgs = [{"src": p[k]} for k in ("image_front_url", "image_url") if p.get(k)]
    code = str(p.get("code") or "")
    return {
        "id": code or re.sub(r"[^A-Za-z0-9]", "", title)[:24],
        "gtin": code,
        "title": title,
        "vendor": brand,
        "product_type": cat_path,
        "body_html": desc,
        "handle": code,
        "tags": [],
        "images": imgs,
        "variants": [],          # OPFF has no pricing
        "_site": "openpetfoodfacts.org",
        "_url": p.get("url") or
                (f"https://world.openpetfoodfacts.org/product/{code}" if code else ""),
        "_target": classify_marketplace(f"{brand} {title}", cat_path),
    }


def collect_opff(env, say, fill_queries=None, discover=True):
    out = []
    max_q = int(_env(env, "OPFF_MAX_QUERIES", "80") or 80)
    for q in (fill_queries or [])[:max_q]:
        out += opff_search(q, page_size=5, say=say)
    if discover:
        for kw in [k.strip() for k in _env(env, "OPFF_SEARCH_KEYWORDS").split(",") if k.strip()] \
                or DEFAULT_PAAPI_KEYWORDS:
            out += opff_search(kw, page_size=15, say=say)
    say(f"  openpetfoodfacts.org: {len(out)} records")
    return out


# ------------------------------------------- Flipkart public search page ----

_FK_INIT = re.compile(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\})\s*;?\s*</script>",
                      re.S)
_FK_PET_VERTICALS = {"petfood", "petsupplies", "petsupply", "petaccessories",
                     "petgrooming", "pethealthcare", "pettoys"}


def _fk_find_products(o, out):
    if isinstance(o, dict):
        pi = o.get("productInfo")
        if isinstance(pi, dict) and (pi.get("value") or {}).get("itemId"):
            out.append(o)
            return
        for v in o.values():
            _fk_find_products(v, out)
    elif isinstance(o, list):
        for v in o:
            _fk_find_products(v, out)


def flipkart_search_scrape(query, max_pages=1, say=print):
    """Public flipkart.com search -> Shopify-shaped records (pet verticals only)."""
    out = []
    for page in range(1, max(1, max_pages) + 1):
        url = ("https://www.flipkart.com/search?q=" + urllib.parse.quote(query)
               + f"&page={page}")
        try:
            html = _http(url, headers=BROWSER_UA).decode("utf-8", "replace")
        except Exception as e:
            say(f"  fk-search '{query}' p{page} failed: {e}")
            break
        m = _FK_INIT.search(html)
        if not m:
            say(f"  fk-search '{query}' p{page}: no __INITIAL_STATE__ (blocked?)")
            break
        try:
            state = json.loads(m.group(1))
        except Exception:
            say(f"  fk-search '{query}' p{page}: bad state json")
            break
        prods = []
        _fk_find_products(state, prods)
        if not prods:
            break
        for p in prods:
            rec = fk_search_to_record((p.get("productInfo") or {}).get("value") or {})
            if rec["title"]:
                out.append(rec)
        time.sleep(1.0)
    return out


def fk_search_to_record(v):
    titles = v.get("titles") or {}
    title = titles.get("title") or titles.get("newTitle") or ""
    brand = titles.get("superTitle") or (v.get("productBrand") or "")
    analytics = v.get("analyticsData") or {}
    cat_path = " > ".join(x for x in [analytics.get("superCategory"),
                                      analytics.get("category"),
                                      analytics.get("subCategory"),
                                      analytics.get("vertical")] if x)

    imgs = []
    for im in ((v.get("media") or {}).get("images") or []):
        u = im.get("url") or ""
        if u:
            imgs.append({"src": u.replace("{@width}", "600")
                               .replace("{@height}", "600")
                               .replace("{@quality}", "80")})

    pricing = v.get("pricing") or {}
    price = (pricing.get("finalPrice") or {}).get("value")
    mrp = (pricing.get("mrp") or {}).get("value")
    in_stock = (v.get("availability") or {}).get("displayState") == "IN_STOCK"
    variants = []
    if in_stock and (price or mrp):
        variants.append({"title": title or "Standard",
                         "price": price or mrp,
                         "compare_at_price": mrp or price})

    specs = [s for s in (v.get("keySpecs") or []) if s]
    base = v.get("baseUrl") or ""
    item_id = v.get("itemId") or ""
    return {
        "id": re.sub(r"[^A-Za-z0-9]", "", item_id)[:24] or
              re.sub(r"[^A-Za-z0-9]", "", title)[:24],
        "title": title,
        "vendor": brand,
        "product_type": cat_path,
        "body_html": ". ".join(specs),
        "handle": item_id,
        "tags": [],
        "images": imgs,
        "variants": variants,
        "_site": "flipkart.com",
        "_url": ("https://www.flipkart.com" + base) if base.startswith("/") else base,
        "_target": classify_marketplace(title, cat_path),
    }


# --------------------------------------------- Amazon public search page ----

_AMZ_BLOCKED = re.compile(r"enter the characters|api-services-support|"
                          r"robot check|/errors/validateCaptcha", re.I)


def _amt(txt):
    m = re.search(r"([\d,]+(?:\.\d+)?)", txt or "")
    return float(m.group(1).replace(",", "")) if m else None


def amazon_search_scrape(query, max_pages=1, say=print, state=None):
    """Public amazon.in search -> Shopify-shaped records.

    `state` is a shared dict — once Amazon serves a captcha ('blocked': True)
    we stop calling it for the rest of the run."""
    state = state if state is not None else {}
    if state.get("blocked"):
        return []
    out = []
    for page in range(1, max(1, max_pages) + 1):
        url = (f"https://www.amazon.in/s?k={urllib.parse.quote(query)}"
               + (f"&page={page}" if page > 1 else ""))
        try:
            html = _http(url, headers=BROWSER_UA).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (503, 429):
                state["blocked"] = True
                say(f"  amz-search blocked ({e.code}); skipping rest of amazon scrape")
            else:
                say(f"  amz-search '{query}' p{page} failed: {e}")
            break
        except Exception as e:
            say(f"  amz-search '{query}' p{page} failed: {e}")
            break
        if _AMZ_BLOCKED.search(html) or len(html) < 20000:
            state["blocked"] = True
            say(f"  amz-search captcha on '{query}'; skipping rest of amazon scrape")
            break
        for rec in _amazon_parse_results(html):
            out.append(rec)
        time.sleep(2.5)
    return out


def _amazon_parse_results(html):
    """Split search html into result blocks -> records."""
    records = []
    for block in re.split(r'data-component-type="s-search-result"', html)[1:]:
        asin_m = re.search(r'data-asin="(B0[A-Z0-9]{8,9})"', block)
        title_m = re.search(r"<h2[^>]*>.*?<span[^>]*>(.*?)</span>", block, re.S)
        img_m = re.search(r'class="s-image"[^>]*\ssrc="([^"]+)"', block)
        if not asin_m or not title_m:
            continue
        title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()
        asin = asin_m.group(1)
        price = mrp = None
        offscreen = re.findall(r'<span class="a-offscreen">([^<]+)</span>', block)
        if offscreen:
            price = _amt(offscreen[0])
            mrp_m = re.search(
                r'<span class="a-price a-text-price"[^>]*>.*?'
                r'<span class="a-offscreen">([^<]+)</span>', block, re.S)
            mrp = _amt(mrp_m.group(1)) if mrp_m else None
        variants = [{"title": title, "price": price,
                     "compare_at_price": mrp or price}] if price else []
        brand_m = re.search(
            r'<h5[^>]*>.*?<span[^>]*>(.*?)</span>', block, re.S)
        records.append({
            "id": asin,
            "asin": asin,
            "title": title,
            "vendor": (re.sub(r"<[^>]+>", "", brand_m.group(1)).strip()
                       if brand_m else ""),
            "product_type": "",
            "body_html": "",
            "handle": asin,
            "tags": [],
            "images": [{"src": img_m.group(1)}] if img_m else [],
            "variants": variants,
            "_site": "amazon.in",
            "_url": f"https://www.amazon.in/dp/{asin}",
            "_target": classify_marketplace(title, ""),
        })
    return records


def amazon_dp_description(asin, say=print, state=None):
    """Fetch a /dp/ product page -> description text (feature bullets)."""
    state = state if state is not None else {}
    if state.get("blocked"):
        return ""
    try:
        html = _http(f"https://www.amazon.in/dp/{asin}", headers=BROWSER_UA,
                     timeout=40).decode("utf-8", "replace")
    except Exception as e:
        say(f"  amz-dp {asin} failed: {e}")
        return ""
    if _AMZ_BLOCKED.search(html):
        state["blocked"] = True
        return ""
    bullets = re.findall(
        r'id="feature-bullets"[^>]*>(.*?)</ul>', html, re.S)
    desc = ""
    if bullets:
        items = re.findall(r'<span class="a-list-item">(.*?)</span>',
                           bullets[0], re.S)
        desc = ". ".join(strip_html(i) for i in items
                         if strip_html(i) and "make sure" not in i.lower())
    if not desc:
        m = re.search(r'id="productDescription"[^>]*>.*?<span[^>]*>(.*?)</span>',
                      html, re.S)
        if m:
            desc = strip_html(m.group(1))
    time.sleep(2.0)
    return desc


def collect_public(env, say, fill_queries=None, discover=True):
    """Public-page scraping + open APIs — needs no credentials.

    OPFF runs first (polite API), then Flipkart search scrape, then Amazon
    search scrape (throttled ~2.5s/req, stops entirely once captcha'd).
    Set DISABLE_PUBLIC_SCRAPES=1 to skip all of this."""
    if _env(env, "DISABLE_PUBLIC_SCRAPES") in ("1", "true", "yes"):
        say("  public scrapes disabled (DISABLE_PUBLIC_SCRAPES)")
        return []
    out = []
    max_q = int(_env(env, "SCRAPE_MAX_FILL_QUERIES", "80") or 80)
    fill_queries = (fill_queries or [])[:max_q]

    amz_state = {}
    fk_pages = int(_env(env, "FLIPKART_SCRAPE_PAGES", "1") or 1)
    amz_pages = int(_env(env, "AMAZON_SCRAPE_PAGES", "1") or 1)

    # fill-mode: one query per product needing fields
    for q in fill_queries:
        say(f"  public fill-search: {q!r}")
        out += opff_search(q, page_size=5, say=say)
        out += flipkart_search_scrape(q, max_pages=fk_pages, say=say)
        out += amazon_search_scrape(q, max_pages=amz_pages, say=say,
                                    state=amz_state)

    if discover:
        fk_kws = [k.strip() for k in
                  _env(env, "FLIPKART_SEARCH_KEYWORDS").split(",") if k.strip()] \
                 or DEFAULT_PAAPI_KEYWORDS
        for kw in fk_kws:
            say(f"  fk discover-search: {kw!r}")
            out += flipkart_search_scrape(kw, max_pages=fk_pages, say=say)
        amz_kws = [k.strip() for k in
                   _env(env, "AMAZON_SEARCH_KEYWORDS").split(",") if k.strip()] \
                  or DEFAULT_PAAPI_KEYWORDS
        for kw in amz_kws:
            if amz_state.get("blocked"):
                break
            say(f"  amz discover-search: {kw!r}")
            out += amazon_search_scrape(kw, max_pages=amz_pages, say=say,
                                        state=amz_state)

    say(f"  public sources: {len(out)} records"
        + (" (amazon blocked mid-run)" if amz_state.get("blocked") else ""))
    return out


# ------------------------------------------------------ shared match guards --

PET_CONFLICT = {
    "dogs": ("cat", "kitten", "fish", "bird", "rabbit", "hamster", "guinea"),
    "cats": ("dog", "puppy", "fish", "bird", "rabbit", "hamster"),
    "birds": ("dog", "cat", "fish", "rabbit"),
    "fish": ("dog", "cat", "bird", "rabbit"),
    "small-pets": ("dog", "cat", "fish", "bird"),
}
WET_WORDS = ("wet", "gravy", "pouch", "jelly", "canned", "chunks")
FLAVOR_WORDS = ("tuna", "chicken", "salmon", "mackerel", "sardine", "beef", "lamb",
                "ocean fish", "egg", "veg", "catla", "rohu", "mutton", "rice")
FORM_WORDS = ("flakes", "granules", "pellets", "crisps")
FRESH_WORDS = ("fresh", "biryani", "home style", "ready to eat", "home meals")
GENERIC_TOKENS = {"pet", "pets", "dog", "dogs", "cat", "cats", "puppy", "adult",
                  "kitten", "for", "the", "and", "food", "dry", "wet", "pack",
                  "with", "combo", "of", "a", "in", "all", "breed", "natural",
                  "premium", "flavour", "flavor", "new", "buy", "online",
                  "india", "size", "small", "large", "medium"}
DESCRIPTOR_TOKENS = {"pouch", "pouches", "pack", "months", "flakes", "stick",
                     "sticks", "treat", "treats", "chunks", "gravy", "pieces",
                     "combo", "real", "super", "weight", "control", "dusting",
                     "high", "protein", "oats", "meat", "himalayan", "drops",
                     "digestion", "antiseptic", "wound", "flea", "tick",
                     "anti", "fungal", "medicated", "fish", "plus", "junior"}

# known brand spellings across marketplaces -> all accepted forms
BRAND_ALIASES = {
    "meo": ["meo", "me-o", "me o"],
    "me-o": ["meo", "me-o", "me o"],
    "ninja": ["ninja", "godrej ninja"],
    "kitekat": ["kitekat", "kite kat", "kitekatt"],
    "smartheart": ["smartheart", "smart heart"],
    "smart heart": ["smartheart", "smart heart"],
    "royal canin": ["royal canin", "royalcanin"],
    "purepet": ["purepet", "pure pet"],
    "meat up": ["meat up", "meatup"],
    "farmina": ["farmina", "n&d", "nd"],
}
# common misspellings/compound words in our import -> corrected forms
NAME_ALIASES = {
    "dentasticks": "dentastix",
    "oceanfish": "ocean fish",
    "saradine": "sardine",
    "kitekat": "kite kat",
    "smartheart": "smartheart",
}


def brand_tokens(brand):
    """Every accepted spelling of the brand's first token/phrase."""
    b = norm(brand)
    if not b:
        return set()
    forms = {b, b.split()[0]}
    for key, alts in BRAND_ALIASES.items():
        if b == key or b.startswith(key + " "):
            forms |= set(alts)
            forms |= {a.split()[0] for a in alts}
    return forms


def match_guards(pet_slug, our_name, brand, remote_title, remote_vendor=""):
    """Same gate as catalog_bot.image_ok, importable for tests and other
    scripts. Returns (ok, reason)."""
    rt = norm(remote_title)
    rv = norm(remote_vendor)
    bt = brand_tokens(brand)
    if bt and not any(t in rt or t in rv for t in bt):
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
        return False, f"spec-digits:{sorted(our_digits - rem_digits)}"
    of = {f for f in FLAVOR_WORDS if f in on}
    rf = {f for f in FLAVOR_WORDS if f in rt}
    if of and rf and not of & rf:
        return False, f"flavor-conflict:{sorted(of)}vs{sorted(rf)}"
    ofm = {f for f in FORM_WORDS if f in on}
    rfm = {f for f in FORM_WORDS if f in rt}
    if ofm and rfm and not ofm & rfm:
        return False, f"format-conflict:{sorted(ofm)}vs{sorted(rfm)}"
    if "dry" in on and any(w in rt for w in FRESH_WORDS):
        return False, "dry-fresh-conflict"
    ours_d = {t for t in on.split() if len(t) >= 4 and t not in GENERIC_TOKENS
              and not t.isdigit() and t not in bt}
    missing = {t for t in ours_d
               if t not in rt and t.rstrip("s") not in rt
               and NAME_ALIASES.get(t, t) not in rt}
    missing = {t for t in missing
               if t not in DESCRIPTOR_TOKENS and t not in FLAVOR_WORDS}
    if missing:
        return False, f"missing-token:{sorted(missing)}"
    return True, ""


def query_variants(name, brand, max_q=4):
    """Different search phrasings to reach a confident match.

    brand+name (normalized), alias-brand+name, brand+name-without-size-words,
    alias-brand+alias-fixed-name."""
    b = norm(brand or "")
    n = norm(name or "")
    # fix known misspellings/compounds in our name
    n_fixed = n
    for wrong, right in NAME_ALIASES.items():
        n_fixed = re.sub(rf"\b{re.escape(wrong)}\b", right, n_fixed)
    n_tight = re.sub(r"\b\d+(?:\.\d+)?\s*(kg|g|ml|l|cm|pcs|pack|packs|x)\b",
                     "", n_fixed)
    n_tight = re.sub(r"\s+", " ", n_tight).strip()
    forms = [b] + [a for a in brand_tokens(brand) if a != b]
    qs = []
    for bf in forms:
        for nn in (n_fixed, n_tight):
            q = " ".join(t for t in (bf + " " + nn).split() if t)[:80].strip()
            if q and q not in qs:
                qs.append(q)
    return qs[:max_q]


def upload_to_supabase(supa_url, service_key, bucket, path, image_bytes):
    """Same storage call catalog_bot uses."""
    req = urllib.request.Request(
        f"{supa_url}/storage/v1/object/{bucket}/{path}",
        data=image_bytes, method="POST",
        headers={"apikey": service_key,
                 "Authorization": f"Bearer {service_key}",
                 "Content-Type": "image/jpeg", "x-upsert": "true"})
    urllib.request.urlopen(req, timeout=60)
    return f"{supa_url}/storage/v1/object/public/{bucket}/{path}"


# ------------------------------------------------------------- top-level ----

def collect(env, say, fill_queries=None, discover=True):
    """All enabled sources, Shopify-shaped: public scrapes (no creds) plus
    the credentialed Flipkart affiliate + Amazon PA-API paths."""
    remote = []
    remote += collect_public(env, say, fill_queries=fill_queries,
                             discover=discover)
    remote += collect_flipkart(env, say, discover=discover)
    remote += collect_amazon(env, say, fill_queries=fill_queries,
                             discover=discover)
    return remote
