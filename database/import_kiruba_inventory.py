"""Import the Kiruba pets inventory xlsx as shop_listings in the prod DB.

Each row (Company / Product / MRP / Quantity) is matched to a prod
product_variants row by token-similarity between the excel product name and
the variant label, gated by brand and by pack size parsed from the name
(e.g. "Starter Mini 1Kg" -> weight_grams 1000). When no size parses, the
variant whose mrp_inr is closest to the excel MRP wins among the top name
matches.

Dry-run by default (writes execute in one prod transaction then roll back);
pass --apply to commit.

Usage:
  python import_kiruba_inventory.py [--file PATH] [--apply]

Env (backend/.env): PROD_DATABASE_URL (target). SHOP_PATTERN env or
backend/.env CLEAR_SHOP_PATTERN overrides the default %kiruba% shop match.
"""
import os
import pathlib
import re
import sys
from difflib import SequenceMatcher

import openpyxl
import psycopg
from dotenv import dotenv_values

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
env = dotenv_values(ROOT / "backend" / ".env")
DST = os.getenv("PROD_DATABASE_URL") or env.get("PROD_DATABASE_URL", "")
if not DST:
    sys.exit("Set PROD_DATABASE_URL (environment or backend/.env)")
SHOP_PATTERN = os.getenv("CLEAR_SHOP_PATTERN") or env.get("CLEAR_SHOP_PATTERN") or "%kiruba%"
APPLY = "--apply" in sys.argv
XLSX = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--file=")),
            r"C:\Users\santh\Downloads\Inventory of Petshop for Online Purchase_19 Dec 2026.xlsx")

MIN_SCORE = 0.45
SIZE_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(kilos?|kgs?|grams?|gms?|g|ml|litres?|ltrs?|l|lbs?|pounds?|oz)s?\b", re.I)
PACK_RE = re.compile(r"(?:pack\s*of|x)\s*(\d+)", re.I)
_UNIT_G = {"kg": 1000, "kilo": 1000, "kilos": 1000, "l": 1000, "ltr": 1000,
           "litre": 1000, "litres": 1000, "lb": 454, "lbs": 454, "pound": 454,
           "pounds": 454, "oz": 28}
UNITS = {"kg", "kilo", "kilos", "g", "gm", "gms", "gram", "grams",
         "ml", "l", "ltr", "ltrs", "litre", "litres"}
STOP = {"pack", "of", "the", "a", "for", "and", "food", "dry", "wet",
        "pet", "pets", "new", "with", "complete", "nutrition", "flavour",
        "flavor", "packs"} | UNITS


def norm(text):
    t = re.sub(r"[^a-z0-9 ]", " ", (text or "").lower())
    return " ".join(t.split())


def tokens(text, drop_stop=True):
    tks = norm(text).split()
    return {t for t in tks if not (drop_stop and t in STOP)}


def _tok_eq(a, b):
    return a == b or (len(a) > 4 and a in b) or (len(b) > 4 and b in a)


def size_grams(text):
    """Total grams implied by size mentions; last mention wins, times
    'pack of N' when present."""
    out = None
    for m in SIZE_RE.finditer(text or ""):
        v = float(m.group(1))
        unit = m.group(2).lower().rstrip("s")
        out = int(round(v * _UNIT_G.get(m.group(2).lower(), _UNIT_G.get(unit, 1))))
    if out:
        pk = PACK_RE.search(text or "")
        if pk:
            out *= int(pk.group(1))
    return out


YOUNG = {"puppy", "puppies", "kitten", "kittens", "starter", "junior", "baby"}
OLD = {"adult", "senior", "mature"}


def stage(toks):
    if toks & YOUNG:
        return "young"
    if toks & OLD:
        return "adult"
    return None


def score(excel_name, excel_brand, label, brand_name):
    et = tokens(excel_name)
    lt = tokens(label)
    if not et or not lt:
        return 0.0
    inter = {a for a in et for b in lt if _tok_eq(a, b)}
    union = et | lt
    jac = len(inter) / len(union)
    seq = SequenceMatcher(None, " ".join(sorted(et)), " ".join(sorted(lt))).ratio()
    s = 0.65 * jac + 0.35 * seq

    cand = tokens(label, drop_stop=False) | tokens(brand_name, drop_stop=False)
    bt = tokens(excel_brand, drop_stop=False)
    csq, bsq = norm(excel_brand).replace(" ", ""), norm(brand_name).replace(" ", "")
    brand_ok = bool(bt) and (
        all(any(_tok_eq(t, c) for c in cand) for t in bt)
        or (csq and (csq == bsq or (len(csq) >= 5 and csq in norm(label).replace(" ", "")))))
    s += 0.15 if brand_ok else -0.35

    es, ls = stage(et), stage(lt | tokens(brand_name))
    if es and ls and es != ls:
        s -= 0.35  # puppy/kitten/starter vs adult mismatch
    return s


def load_rows(path):
    ws = openpyxl.load_workbook(path, read_only=True).worksheets[0]
    rows = []
    for r in ws.iter_rows(min_row=4, values_only=True):
        if not r or r[2] is None:
            continue
        rows.append({
            "sl": r[0], "company": str(r[1] or "").strip(),
            "product": str(r[2]).strip(),
            "mrp": float(r[3] or 0), "qty": int(r[4] or 0),
        })
    return rows


def main():
    items = load_rows(XLSX)
    print(f"{len(items)} inventory rows from {os.path.basename(XLSX)}", flush=True)

    with psycopg.connect(DST, prepare_threshold=None) as dst:
        shops = dst.execute(
            "SELECT id, name FROM shops WHERE name ILIKE %s OR slug ILIKE %s",
            (SHOP_PATTERN, SHOP_PATTERN)).fetchall()
        if len(shops) != 1:
            sys.exit(f"expected 1 prod shop matching {SHOP_PATTERN!r}, got {shops}")
        shop_id, shop_name = shops[0]
        print(f"target shop: {shop_id} ({shop_name})", flush=True)

        variants = dst.execute(
            """SELECT pv.id, pv.label, pv.weight_grams, pv.mrp_inr, b.name
               FROM product_variants pv
               JOIN master_products mp ON mp.id = pv.master_product_id AND mp.is_active
               LEFT JOIN brands b ON b.id = mp.brand_id
               WHERE pv.is_active""").fetchall()
        variants = [(v, l, w, m, b, norm(f"{b or ''} {l}"))
                    for v, l, w, m, b in variants]
        print(f"{len(variants)} active variants to match against", flush=True)

        listing_rows, misses = [], []
        for it in items:
            want_g = size_grams(it["product"])
            bt = tokens(it["company"], drop_stop=False)
            cands = [v for v in variants
                     if bt and all(t in v[5].split() or t in v[5] for t in bt)]
            if len(cands) < 3:
                cands = variants
            best = None
            for vid, label, wg, mrp, bname, _ in cands:
                eff_g = wg or size_grams(label)
                s = score(it["product"], it["company"], label, bname)
                if want_g and eff_g and eff_g != want_g:
                    s -= 0.5  # same-name different-size penalty
                if best is None or s > best[0]:
                    best = (s, vid, label, wg, mrp, bname)
            s, vid, label, wg, mrp, bname = best
            eff_g = wg or size_grams(label)
            ok = s >= MIN_SCORE and (not want_g or eff_g is None or eff_g == want_g)
            if ok:
                listing_rows.append((vid, it["mrp"], it["qty"]))
                print(f"  OK  {it['product']} -> [{wg}g ₹{mrp}] {label[:80]}  ({s:.2f})", flush=True)
            else:
                misses.append((it, s, label, wg))
                print(f"  MISS {it['product']} (best {s:.2f}: {label[:70]} [{wg}g])", flush=True)

        print(f"matched {len(listing_rows)} / {len(items)}; misses {len(misses)}", flush=True)

        dedup = {}
        for v, p, q in listing_rows:
            dedup[v] = (p, q)
        listing_rows = [(v, p, q) for v, (p, q) in dedup.items()]

        if listing_rows:
            with dst.cursor() as cur:
                cur.executemany(
                    """INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty, is_active)
                       VALUES (%s, %s, %s, %s, TRUE)
                       ON CONFLICT (shop_id, variant_id) DO UPDATE
                       SET price_inr = EXCLUDED.price_inr, stock_qty = EXCLUDED.stock_qty,
                           is_active = TRUE, updated_at = NOW()""",
                    [(shop_id, v, p, q) for v, p, q in listing_rows],
                )
        print(f"shop_listings upserted: {len(listing_rows)}", flush=True)

        if APPLY:
            dst.commit()
            print("committed to prod.", flush=True)
        else:
            dst.rollback()
            print("dry-run — rolled back. Pass --apply to commit.", flush=True)


if __name__ == "__main__":
    main()
