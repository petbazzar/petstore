#!/usr/bin/env python3
"""Convert rainforest_*.jsonl dumps to a flat CSV review sheet (Excel-friendly).

Usage:
    python dump_to_csv.py                       # all data/rainforest_*.jsonl -> data/rainforest_products.csv
    python dump_to_csv.py data/archive/sanity_products.jsonl   # single file -> alongside it as .csv
"""
import csv
import glob
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")

COLS = [
    "asin", "fetched", "brand", "manufacturer", "title", "sub_title",
    "categories_flat", "search_alias", "keywords",
    "rating", "ratings_total", "bestsellers_rank_flat",
    "price", "rrp", "currency",
    "variants_count", "variant_asins", "variant_titles", "variant_prices", "variant_images",
    "main_image", "images_count", "gallery",
    "description", "feature_bullets", "ingredients", "important_information",
    "specifications", "weight", "item_volume", "model_number", "color",
    "whats_in_the_box", "is_bundle", "amazons_choice", "link",
]


def flat(node):
    """list[dict{name,value}] -> 'k: v | k: v'"""
    if not isinstance(node, list):
        return ""
    parts = []
    for it in node:
        if isinstance(it, dict):
            parts.append(f"{it.get('name','')}: {it.get('value','')}")
        else:
            parts.append(str(it))
    return " | ".join(p for p in parts if p.strip(": "))


def money(node):
    p = _d((node or {}).get("price"))
    return p.get("value"), p.get("currency") or "INR"


def _d(x):
    return x if isinstance(x, dict) else {}


def _imglink(i):
    if isinstance(i, dict):
        return i.get("link") or ""
    return i if isinstance(i, str) else ""


def row(p, fetched):
    vs = p.get("variants") or []
    price, cur = money(_d(p.get("buybox_winner")) or p)
    rrp = ((_d(_d(p.get("buybox_winner")) or p).get("price") or {}).get("rrp") or {}).get("value")
    imgs = [l for l in (_imglink(i) for i in (p.get("images") or [])) if l]
    vimg, vpr, vt, va = [], [], [], []
    for v in vs:
        if isinstance(v, dict):
            va.append(v.get("asin") or "")
            vt.append(v.get("title") or "")
            vpr.append(str((_d(v.get("price"))).get("value") or ""))
            vimg.append(_imglink(v.get("main_image")))
    return {
        "asin": p.get("asin"), "fetched": fetched,
        "brand": p.get("brand"), "manufacturer": p.get("manufacturer"),
        "title": p.get("title"), "sub_title": p.get("sub_title"),
        "categories_flat": p.get("categories_flat"),
        "search_alias": p.get("search_alias"),
        "keywords": p.get("keywords"),
        "rating": p.get("rating"), "ratings_total": p.get("ratings_total"),
        "bestsellers_rank_flat": p.get("bestsellers_rank_flat"),
        "price": price, "rrp": rrp or "", "currency": cur,
        "variants_count": len(vs),
        "variant_asins": " | ".join(va), "variant_titles": " | ".join(vt),
        "variant_prices": " | ".join(vpr), "variant_images": " | ".join(vimg),
        "main_image": _imglink(p.get("main_image")),
        "images_count": p.get("images_count") or len(imgs),
        "gallery": " | ".join(imgs),
        "description": (p.get("description") or "")[:2000],
        "feature_bullets": " | ".join(b for b in (p.get("feature_bullets") or []) if b),
        "ingredients": p.get("ingredients_flat") or "",
        "important_information": flat(p.get("important_information")),
        "specifications": flat(p.get("specifications")),
        "weight": p.get("weight"), "item_volume": p.get("item_volume"),
        "model_number": p.get("model_number"), "color": p.get("color"),
        "whats_in_the_box": flat(p.get("whats_in_the_box")),
        "is_bundle": p.get("is_bundle"), "amazons_choice": p.get("amazons_choice"),
        "link": p.get("link"),
    }


def convert(files, out_path):
    n = 0
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for fp in files:
            for line in open(fp, encoding="utf-8"):
                try:
                    rec = json.loads(line)
                    w.writerow(row(rec.get("product") or {}, rec.get("fetched")))
                    n += 1
                except Exception:
                    pass
    print(f"{n} rows -> {out_path}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        src = sys.argv[1]
        convert([src], os.path.splitext(src)[0] + "_full.csv")
    else:
        convert(sorted(glob.glob(os.path.join(DATA, "rainforest_*.jsonl"))),
                os.path.join(DATA, "rainforest_products.csv"))
