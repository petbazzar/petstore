"""One-off inventory import for shop 11 (Madurai Kiruba Pets).

Reads the shop's Excel inventory, maps each line to the master catalog
(existing variant, else a new variant on the matched product, else a new
needs_review master product), and creates shop_listings rows.

Usage:  python import_inventory.py          # dry run
        python import_inventory.py --apply  # write to DB
"""
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

from app.db import get_db

SHOP_ID = int(os.getenv("IMPORT_SHOP_ID", "11"))
OWNER_ID = int(os.getenv("IMPORT_OWNER_ID", "34"))
XLSX = r"C:\Users\santh\Downloads\Inventory of Petshop for Online Purchase_19 Dec 2026.xlsx"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

BRAND_MAP = [
    (r"^royal canin", "Royal Canin"),
    (r"^pedigree", "Pedigree"),
    (r"^whiskas", "Whiskas"),
    (r"^chappi", "Chappi"),
    (r"^smart ?heart", "SmartHeart"),
    (r"^temptations", "Temptations"),
    (r"^me[- ]?o\b", "Me-O"),
    (r"^ninja", "Ninja"),
    (r"^kitekat", "KiteKat"),
]
CAT_BRANDS = {"Whiskas", "KiteKat", "Me-O", "Temptations"}
LIFESTAGE = {"puppy", "kitten", "adult", "senior", "starter", "mother", "baby", "junior"}
STOP = {"kg", "g", "ml", "l", "pack", "of", "pouch", "pouches", "tin", "can", "offer",
        "the", "and", "with", "dry", "food", "cat", "dog", "pet",
        "royal", "canin", "pedigree", "whiskas", "chappi", "smart", "heart",
        "temptations", "ninja", "kitekat", "meo", "me"}
DOG_CAT, DOG_TREAT, CAT_FOOD, CAT_TREAT, CAT_LITTER = 1, 2, 4, 23, 5


def read_items():
    z = zipfile.ZipFile(XLSX)
    shared = ["".join(t.text or "" for t in si.iter(f"{NS}t"))
              for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(f"{NS}si")]
    rows = []
    for row in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(f"{NS}row"):
        vals = []
        for c in row.findall(f"{NS}c"):
            v = c.find(f"{NS}v")
            vals.append(shared[int(v.text)] if c.get("t") == "s" and v is not None
                        else (v.text if v is not None else ""))
        rows.append(vals)
    items = [r for r in rows[3:] if len(r) >= 5 and r[0].strip().isdigit()]
    merged = {}
    for r in items:
        key = r[2].strip().lower()
        if key in merged:
            merged[key]["qty"] += int(float(r[4]))
        else:
            merged[key] = {"name": r[2].strip(), "mrp": float(r[3]), "qty": int(float(r[4]))}
    return list(merged.values())


def size_g(name):
    m = re.search(r"(\d+(?:\.\d+)?)\s*kg", name, re.I)
    if m:
        return int(float(m.group(1)) * 1000)
    m = re.search(r"(\d+)\s*g\b", name, re.I)
    return int(m.group(1)) if m else None


def toks(t):
    t = re.sub(r"\d+(?:\.\d+)?\s*(kg|g|ml|l)\b", " ", t.lower())
    t = re.sub(r"pack of \d+|\d+\s*\+\s*\d+|\d+|x", " ", t)
    return {w for w in re.findall(r"[a-z]+", t) if w not in STOP and len(w) > 1}


def slugify(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-") or "product"


def size_label(sz, name):
    if sz and sz >= 1000:
        return f"{sz / 1000:g} kg"
    if sz:
        return f"{sz} g"
    m = re.search(r"(\d+\s*\+\s*\d+\s*offer pack)", name, re.I)
    return m.group(1) if m else "Pack"


def pet_type_id(brand, name):
    if brand in CAT_BRANDS or re.search(r"kitten|cat\b|persian", name, re.I):
        return 2
    return 1


def category_id(pt, name):
    n = name.lower()
    if re.search(r"litter", n):
        return CAT_LITTER
    if re.search(r"treat|jerky|biscrok|dentast|creamy|delite|temptations", n):
        return CAT_TREAT if pt == 2 else DOG_TREAT
    return CAT_FOOD if pt == 2 else DOG_CAT


def line_base(name):
    base = re.sub(r"\d+\s*\+\s*\d+\s*offer pack", " ", name, flags=re.I)
    base = re.sub(r"\d+(?:\.\d+)?\s*(kg|g)\b", " ", base, flags=re.I)
    return re.sub(r"\s+", " ", base).strip(" -")


def main():
    apply = "--apply" in sys.argv
    items = read_items()
    print(f"{len(items)} unique inventory lines")

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name FROM brands")
            brands = {r["name"]: r["id"] for r in cur.fetchall()}
            cur.execute(
                """SELECT pv.id, pv.master_product_id AS pid, mp.name, b.name AS brand,
                          pv.weight_grams, pv.mrp_inr, pv.label
                   FROM product_variants pv
                   JOIN master_products mp ON mp.id = pv.master_product_id
                   JOIN brands b ON b.id = mp.brand_id
                   WHERE mp.is_active AND pv.is_active"""
            )
            variants = cur.fetchall()
            cur.execute("SELECT sku FROM product_variants")
            used_skus = {r["sku"] for r in cur.fetchall()}
            cur.execute("SELECT slug FROM master_products")
            used_slugs = {r["slug"] for r in cur.fetchall()}

    prods_by_brand = {}
    for v in variants:
        prods_by_brand.setdefault(v["brand"], {}).setdefault(v["name"], []).append(v)
    prodtoks = {b: {p: toks(p) for p in ps} for b, ps in prods_by_brand.items()}

    def uniq(base, used):
        s, i = base, 2
        while s in used:
            s, i = f"{base}-{i}", i + 1
        used.add(s)
        return s

    actions = []  # (kind, item, product_name, pid_or_None, variant_id_or_None, variant_label, sz)
    new_products = {}  # (brand, line_key) -> product info to create
    for it in items:
        brand = next((b for pat, b in BRAND_MAP if re.search(pat, it["name"], re.I)), None)
        sz = size_g(it["name"])
        label = size_label(sz, it["name"])
        itok = toks(it["name"])
        best, score, second = None, 0.0, 0.0
        stages = itok & LIFESTAGE
        wet = bool(re.search(r"gravy|jelly|wet|pouch|\btin\b|mousse|saradine|pilchard", it["name"], re.I))
        if brand in prodtoks:
            for pname, pt in prodtoks[brand].items():
                if stages and (pt & LIFESTAGE) and not stages & pt:
                    continue  # life-stage conflict (e.g. adult item vs puppy product)
                if wet and re.search(r"\bdry\b", pname, re.I):
                    continue  # wet pouch/gravy item vs dry-food product
                if re.search(r"\bdry\b", it["name"], re.I) and re.search(r"gravy|jelly|wet|pouch|mousse", pname, re.I):
                    continue  # dry item vs wet product
                inter = itok & pt
                s = (len(inter) / len(itok) if itok else 0) + 0.15 * (len(inter) / max(1, len(pt)))
                if s > score:
                    second, score, best = score, s, pname
                elif s > second:
                    second = s
        if best and not ({t for t in itok if len(t) >= 5 and t != "gravy"} - prodtoks[brand][best]):
            pass  # signature tokens all present
        else:
            best, score = None, 0.0
        if best and score >= 0.7:
            # prefer a tied product that already has this pack size, else most variants
            tied = [p for p, pt in prodtoks[brand].items()
                    if abs(((len(itok & pt) / len(itok) if itok else 0) + 0.15 * (len(itok & pt) / max(1, len(pt)))) - score) < 0.05]
            best = max(tied, key=lambda p: (
                any(v["weight_grams"] == sz for v in prods_by_brand[brand][p] if sz),
                len(prods_by_brand[brand][p]), -min(v["pid"] for v in prods_by_brand[brand][p])))
            vs = prods_by_brand[brand][best]
            exact = [v for v in vs if sz and v["weight_grams"] == sz]
            if exact:
                pick = min(exact, key=lambda v: abs(float(v["mrp_inr"]) - it["mrp"]))
                actions.append(("exact", it, brand, best, vs[0]["pid"], pick["id"], pick["label"], sz))
            else:
                actions.append(("new_variant", it, brand, best, vs[0]["pid"], None, label, sz))
        else:
            line_key = " ".join(sorted(itok)) or slugify(it["name"])
            key = (brand or "Misc", line_key)
            if key not in new_products:
                pt = pet_type_id(brand or "", it["name"])
                cat = category_id(pt, it["name"])
                suffix = {DOG_CAT: "Dry Dog Food", CAT_FOOD: "Cat Food", DOG_TREAT: "Dog Treats",
                          CAT_TREAT: "Cat Treats", CAT_LITTER: "Cat Litter"}[cat]
                if cat in (DOG_CAT, CAT_FOOD) and re.search(r"gravy|jelly|wet|saradine|pilchard", it["name"], re.I):
                    suffix = "Wet Cat Food" if pt == 2 else "Wet Dog Food"
                pname = f"{line_base(it['name'])} {suffix}"
                new_products[key] = {"name": pname, "brand": brand, "pt": pt, "cat": cat, "items": []}
            new_products[key]["items"].append((it, label, sz))
            actions.append(("new_product", it, brand, line_base(it["name"]), key, None, label, sz))

    from collections import Counter
    kinds = Counter(a[0] for a in actions)
    print(f"exact variant: {kinds['exact']}   new variant on product: {kinds['new_variant']}   "
          f"new products: {len(new_products)} covering {kinds['new_product']} lines\n")

    print("--- new master products to create ---")
    for (brand, _), p in sorted(new_products.items(), key=lambda kv: kv[1]["name"]):
        print(f"  [{brand}] {p['name']}  ({len(p['items'])} variants, pet={p['pt']} cat={p['cat']})")
    print("\n--- exact/new-variant matches ---")
    for kind, it, brand, prod, pid, vid, label, sz in actions:
        if kind != "new_product":
            tag = "EXACT" if kind == "exact" else "NEW-VAR"
            print(f"  {tag} {it['name'][:48]:50} -> {prod[:44]:46} [{label}] x{it['qty']}")

    if not apply:
        return

    with get_db() as conn:
        with conn.cursor() as cur:
            # create missing brands + master products
            for key, p in new_products.items():
                if p["brand"] and p["brand"] not in brands:
                    cur.execute("INSERT INTO brands (name, slug) VALUES (%s, %s) RETURNING id",
                                (p["brand"], slugify(p["brand"])))
                    brands[p["brand"]] = cur.fetchone()["id"]
                slug = uniq(slugify(p["name"]), used_slugs)
                cur.execute(
                    """INSERT INTO master_products (name, slug, brand_id, pet_type_id, category_id,
                           description, specifications_json, image_url, is_active)
                       VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, '', TRUE) RETURNING id""",
                    (p["name"], slug, brands.get(p["brand"]), p["pt"], p["cat"],
                     f"{p['name']} — listed by Madurai Kiruba Pets.",
                     '{"_low_confidence": ["image", "specs"]}'),
                )
                p["pid"] = cur.fetchone()["id"]

            def new_variant(pid, label, sz, mrp, pname):
                sku = uniq(slugify(f"{pname}-{label}"), used_skus)
                cur.execute(
                    """INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr, is_active)
                       VALUES (%s, %s, %s, %s, %s, TRUE) RETURNING id""",
                    (pid, sku, label, sz, mrp),
                )
                return cur.fetchone()["id"]

            created_listings = 0
            for kind, it, brand, prod, ref, vid, label, sz in actions:
                if kind == "exact":
                    variant_id = vid
                elif kind == "new_variant":
                    variant_id = new_variant(ref, label, sz, it["mrp"], prod)
                else:
                    p = new_products[ref]
                    variant_id = new_variant(p["pid"], label, sz, it["mrp"], p["name"])
                cur.execute(
                    """INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty, low_stock_threshold, is_active)
                       VALUES (%s, %s, %s, %s, 2, TRUE)
                       ON CONFLICT (shop_id, variant_id) DO UPDATE
                       SET price_inr = EXCLUDED.price_inr, stock_qty = shop_listings.stock_qty + EXCLUDED.stock_qty,
                           updated_at = NOW() RETURNING id""",
                    (SHOP_ID, variant_id, it["mrp"], it["qty"]),
                )
                lid = cur.fetchone()["id"]
                cur.execute(
                    """INSERT INTO stock_movements (shop_listing_id, shop_id, change_qty, previous_qty, new_qty, reason, note, created_by)
                       VALUES (%s, %s, %s, 0, %s, 'listing_added', 'Inventory import 19 Dec 2026', %s)""",
                    (lid, SHOP_ID, it["qty"], it["qty"], OWNER_ID),
                )
                created_listings += 1
        conn.commit()
    try:
        from app.cache import cache
        cache.invalidate_prefix("storefront:")
    except Exception:
        pass
    print(f"\ninserted {created_listings} listings, {len(new_products)} new master products for shop {SHOP_ID}")


if __name__ == "__main__":
    main()
