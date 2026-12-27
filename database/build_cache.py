"""Fetch all Shopify source catalogs once into cache.json for per-product research."""
import json, os, sys, time, urllib.request

SITES = ["supertails.com", "zigly.com", "goofytails.com", "captainzack.in",
         "petsworld.in", "petslike.in", "pawsindia.com", "himalayawellness.in",
         "acana.in", "orijen.in", "headsupfortails.com"]
OUT = os.path.join(os.path.dirname(__file__), "research", "cache.json")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

def get(u):
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())

records = []
for site in SITES:
    n = 0
    for page in range(1, 60):
        try:
            d = get(f"https://{site}/products.json?limit=250&page={page}")
        except Exception as e:
            print(site, "page", page, "ERR", e)
            break
        if not d["products"]:
            break
        for p in d["products"]:
            records.append({"site": site, "title": p.get("title") or "",
                            "handle": p.get("handle") or "",
                            "vendor": p.get("vendor") or "",
                            "body": p.get("body_html") or "",
                            "images": [i.get("src") for i in (p.get("images") or []) if i.get("src")],
                            "variants": [{"title": v.get("title"), "price": v.get("price"),
                                          "compare": v.get("compare_at_price")} for v in p.get("variants", [])]})
        n += len(d["products"])
        time.sleep(0.3)
    print(site, n, flush=True)

json.dump(records, open(OUT, "w", encoding="utf-8"))
print("TOTAL", len(records), "->", OUT)
