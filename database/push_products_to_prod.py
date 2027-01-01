"""Push the Amazon-sourced master catalog (brands, master_products,
product_variants, product_images) from the dev DB to production, clear one
prod shop's shop_listings (default: the "kiriba" shop), and delete prod's
old Shopify-era catalog leftovers.

Upserts by natural keys (slug / sku) and translates all FK ids through
slug maps, so prod does not need dev-identical id values. After the sync,
prod master_products whose slug is not in dev's catalog are DELETED
(cascading variants/images/facets/embeddings/listings) — unless one of
their variants is linked from a custom_product_requests row (shop-created
products are kept). Orphaned prod-only brands/subcategories/categories are
pruned afterwards; prod-only pet_types are reported but kept.

Dry-run by default: all writes execute inside ONE prod transaction and are
rolled back, so the report is accurate and surfaces real conflicts (e.g. a
brand whose name is taken by a different slug in prod). Pass --apply to
commit instead.

Env (backend/.env or environment):
  DATABASE_URL        - source (dev) Postgres
  PROD_DATABASE_URL   - target (prod) Postgres
  CLEAR_SHOP_PATTERN  - ILIKE pattern matching the prod shop(s) to strip,
                        default %kiruba% ("Kiruba pets")

Usage:
  python database/push_products_to_prod.py          # dry-run report
  python database/push_products_to_prod.py --apply

After --apply, on prod (not done here):
  DATABASE_URL=<prod> python -m app.services.product_facets   # from backend/
  product_embeddings backfills lazily on first prod search;
  run database/migrate_images_to_prod.py --apply if new image URLs still
  point at the dev Supabase bucket.
"""
import os
import pathlib
import sys

import psycopg
from psycopg.types.json import Jsonb
from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
env = dotenv_values(ROOT / "backend" / ".env")
SRC = os.getenv("DATABASE_URL") or env["DATABASE_URL"]
DST = os.getenv("PROD_DATABASE_URL") or env.get("PROD_DATABASE_URL", "")
if not DST:
    sys.exit("Set PROD_DATABASE_URL (environment or backend/.env) to the target database URL")

APPLY = "--apply" in sys.argv
SHOP_PATTERN = os.getenv("CLEAR_SHOP_PATTERN") or env.get("CLEAR_SHOP_PATTERN") or "%kiruba%"

JSONB_COLS = {
    "master_products": {"specifications_json"},
    "product_variants": {"attributes_json"},
}


def prod_columns(cur, table):
    res = cur.execute(
        """SELECT column_name FROM information_schema.columns
           WHERE table_schema = 'public' AND table_name = %s
           ORDER BY ordinal_position""",
        (table,),
    )
    return {r[0] for r in res.fetchall()}


def fetch_rows(cur, table):
    res = cur.execute(f"SELECT * FROM {table} ORDER BY id")
    cols = [d.name for d in res.description]
    return [dict(zip(cols, r)) for r in res.fetchall()], cols


def upsert_many(dst, table, rows, key, jsonb_cols):
    """Batched INSERT ... ON CONFLICT(key) DO UPDATE. `rows` are dicts sharing
    the same keys (excluding 'id')."""
    if not rows:
        return
    ins = [c for c in rows[0] if c != "id"]
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in ins if c != key)
    sql = (
        f"INSERT INTO {table} ({', '.join(ins)}) VALUES ({', '.join(['%s'] * len(ins))}) "
        f"ON CONFLICT ({key}) DO UPDATE SET {updates}"
    )
    data = [[Jsonb(r[c]) if c in jsonb_cols else r[c] for c in ins] for r in rows]
    with dst.cursor() as cur:
        cur.executemany(sql, data)


def slug_id_map(dst, table, slugs):
    """{slug: id} for the given slugs in prod."""
    return {r[0]: r[1] for r in dst.execute(
        f"SELECT slug, id FROM {table} WHERE slug = ANY(%s)", (slugs,)).fetchall()}


def sync_brands(src, dst):
    """Upsert dev brands into prod. When a dev brand's NAME already exists in
    prod under a different slug (e.g. Amazon seller-name variants created by
    shop requests), the prod row is overwritten in place with dev's slug and
    fields — preserving its id so existing prod products stay attached — and
    dev products map onto it. Prod-only brands are reported, not deleted."""
    pcols = prod_columns(dst, "brands")
    rows, _ = fetch_rows(src, "brands")
    prod_by_slug = {r[1]: r[0] for r in dst.execute("SELECT id, slug FROM brands")}
    prod_by_name = {r[1]: (r[0], r[2]) for r in dst.execute("SELECT id, lower(name), slug FROM brands")}
    id_map = {}
    touched = set()
    new = merged = 0
    for row in rows:
        row = {c: v for c, v in row.items() if c in pcols}
        cols = [c for c in row if c != "id"]
        if row["slug"] in prod_by_slug:
            pid = prod_by_slug[row["slug"]]
            sets = ", ".join(f"{c} = %s" for c in cols if c != "slug")
            dst.execute(
                f"UPDATE brands SET {sets} WHERE id = %s",
                [row[c] for c in cols if c != "slug"] + [pid],
            )
        elif row["name"].lower() in prod_by_name:
            pid, old_slug = prod_by_name[row["name"].lower()]
            sets = ", ".join(f"{c} = %s" for c in cols)
            dst.execute(f"UPDATE brands SET {sets} WHERE id = %s", [row[c] for c in cols] + [pid])
            merged += 1
            print(f"  brand merged: prod slug '{old_slug}' -> '{row['slug']}' (name '{row['name']}')", flush=True)
        else:
            pid = dst.execute(
                f"INSERT INTO brands ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) RETURNING id",
                [row[c] for c in cols],
            ).fetchone()[0]
            new += 1
        touched.add(pid)
        id_map[row["id"]] = pid
    print(f"brands: {len(rows)} synced ({new} new, {merged} merged by name)", flush=True)
    return id_map


def sync_slug_table(src, dst, table, fk_maps=None):
    """Upsert every dev row into prod ON CONFLICT (slug); return {dev_id: prod_id}."""
    pcols = prod_columns(dst, table)
    jb = JSONB_COLS.get(table, set())
    rows, _ = fetch_rows(src, table)
    existing = {r[0] for r in dst.execute(f"SELECT slug FROM {table}")}
    mapped = []
    for row in rows:
        row = {c: v for c, v in row.items() if c in pcols}
        for col, mapping in (fk_maps or {}).items():
            if row.get(col) is not None:
                row[col] = mapping[row[col]]
        mapped.append((row["id"], row["slug"], {c: v for c, v in row.items() if c != "id"}))
    upsert_many(dst, table, [m[2] for m in mapped], "slug", jb)
    prod = slug_id_map(dst, table, [m[1] for m in mapped])
    new = sum(1 for _, s, _ in mapped if s not in existing)
    print(f"{table}: {len(rows)} rows upserted ({new} new)", flush=True)
    return {dev_id: prod[slug] for dev_id, slug, _ in mapped}


def clear_shop_listings(dst):
    shops = dst.execute(
        "SELECT id, name, slug FROM shops WHERE name ILIKE %s OR slug ILIKE %s ORDER BY id",
        (SHOP_PATTERN, SHOP_PATTERN),
    ).fetchall()
    if not shops:
        print(f"WARNING: no prod shop matches {SHOP_PATTERN!r} — nothing cleared", flush=True)
        return
    for sid, sname, sslug in shops:
        n_list = dst.execute(
            "SELECT COUNT(*) FROM shop_listings WHERE shop_id = %s", (sid,)
        ).fetchone()[0]
        n_refs = dst.execute(
            """SELECT COUNT(*) FROM order_items oi
               JOIN shop_listings sl ON sl.id = oi.shop_listing_id
               WHERE sl.shop_id = %s""",
            (sid,),
        ).fetchone()[0]
        dst.execute(
            """UPDATE order_items SET shop_listing_id = NULL
               WHERE shop_listing_id IN (SELECT id FROM shop_listings WHERE shop_id = %s)""",
            (sid,),
        )
        dst.execute("DELETE FROM shop_listings WHERE shop_id = %s", (sid,))
        print(
            f"shop {sid} ({sname} / {sslug}): cleared {n_list} listings, "
            f"nulled {n_refs} order_item refs (stock_movements cascaded)",
            flush=True,
        )


def sync_products(src, dst, brand_map, pt_map, cat_map, sub_map):
    pcols = prod_columns(dst, "master_products")
    rows, _ = fetch_rows(src, "master_products")
    existing = {r[0] for r in dst.execute("SELECT slug FROM master_products")}
    mapped = []
    for row in rows:
        row = {c: v for c, v in row.items() if c in pcols or c == "id"}
        row["brand_id"] = brand_map.get(row["brand_id"])
        row["pet_type_id"] = pt_map.get(row["pet_type_id"])
        row["category_id"] = cat_map.get(row["category_id"])
        row["subcategory_id"] = sub_map.get(row["subcategory_id"])
        mapped.append((row["id"], row["slug"], {c: v for c, v in row.items() if c != "id"}))
    upsert_many(dst, "master_products", [m[2] for m in mapped],
                "slug", JSONB_COLS["master_products"])
    prod = slug_id_map(dst, "master_products", [m[1] for m in mapped])
    new = sum(1 for _, s, _ in mapped if s not in existing)
    print(f"master_products: {len(rows)} rows upserted ({new} new)", flush=True)
    return {dev_id: prod[slug] for dev_id, slug, _ in mapped}


def sync_variants(src, dst, prod_map):
    pcols = prod_columns(dst, "product_variants")
    rows, _ = fetch_rows(src, "product_variants")
    existing = {r[0] for r in dst.execute("SELECT sku FROM product_variants")}
    mapped, skipped = [], 0
    for row in rows:
        row = {c: v for c, v in row.items() if c in pcols or c == "id"}
        if row["master_product_id"] not in prod_map:
            skipped += 1  # product created after our snapshot — next run picks it up
            continue
        row["master_product_id"] = prod_map[row["master_product_id"]]
        mapped.append({c: v for c, v in row.items() if c != "id"})
    upsert_many(dst, "product_variants", mapped, "sku", JSONB_COLS["product_variants"])
    new = sum(1 for m in mapped if m["sku"] not in existing)
    print(f"product_variants: {len(mapped)} rows upserted ({new} new, {skipped} skipped)", flush=True)


def sync_images(src, dst, prod_map):
    pcols = prod_columns(dst, "product_images")
    rows, _ = fetch_rows(src, "product_images")
    prod_ids = [p for p in prod_map.values() if p is not None]
    deleted = dst.execute(
        "DELETE FROM product_images WHERE master_product_id = ANY(%s)", (prod_ids,)
    ).rowcount
    ins_cols = [c for c in rows[0] if c in pcols and c != "id"] if rows else []
    data = [
        [prod_map[r["master_product_id"]] if c == "master_product_id" else r[c] for c in ins_cols]
        for r in rows if r["master_product_id"] in prod_map
    ]
    if data:
        with dst.cursor() as cur:
            cur.executemany(
                f"INSERT INTO product_images ({', '.join(ins_cols)}) "
                f"VALUES ({', '.join(['%s'] * len(ins_cols))})", data)
    print(f"product_images: replaced {deleted} prod rows with {len(data)} dev rows", flush=True)


def purge_prod_leftovers(src, dst, brand_map, cat_map, sub_map, pt_map):
    """Delete prod catalog rows absent from the dev catalog (old Shopify-era
    data), then prune prod-only taxonomy rows left unreferenced."""
    dev_slugs = [r[0] for r in src.execute("SELECT slug FROM master_products")]
    stale = dst.execute(
        """SELECT id, name, COALESCE(specifications_json #>> '{_reference,site}', '(none)')
           FROM master_products
           WHERE NOT (slug = ANY(%s))
             AND NOT EXISTS (
                 SELECT 1 FROM product_variants pv
                 JOIN custom_product_requests cpr ON cpr.linked_variant_id = pv.id
                 WHERE pv.master_product_id = master_products.id)
           ORDER BY id""",
        (dev_slugs,),
    ).fetchall()
    by_site = {}
    for pid, name, site in stale:
        by_site.setdefault(site, []).append(name)
    print(f"stale prod products (not in dev, not shop-created): {len(stale)}", flush=True)
    for site, names in sorted(by_site.items(), key=lambda kv: -len(kv[1])):
        print(f"  {site}: {len(names)} — e.g. {', '.join(names[:3])}", flush=True)

    ids = [p[0] for p in stale]
    if ids:
        dst.execute(
            """UPDATE order_items SET variant_id = NULL
               WHERE variant_id IN (SELECT id FROM product_variants WHERE master_product_id = ANY(%s))""",
            (ids,),
        )
        dst.execute(
            """UPDATE order_items SET shop_listing_id = NULL
               WHERE shop_listing_id IN (
                   SELECT sl.id FROM shop_listings sl
                   JOIN product_variants pv ON pv.id = sl.variant_id
                   WHERE pv.master_product_id = ANY(%s))""",
            (ids,),
        )
        dst.execute(
            """UPDATE custom_product_requests SET linked_variant_id = NULL
               WHERE linked_variant_id IN (SELECT id FROM product_variants WHERE master_product_id = ANY(%s))""",
            (ids,),
        )
        dst.execute("DELETE FROM master_products WHERE id = ANY(%s)", (ids,))
        print(f"deleted {len(stale)} stale products (variants/images/listings cascaded)", flush=True)

    def prune(table, keep_ids, ref_col, extra_where=""):
        gone = dst.execute(
            f"""DELETE FROM {table} t
                WHERE NOT (t.id = ANY(%s))
                  AND NOT EXISTS (SELECT 1 FROM master_products mp WHERE mp.{ref_col} = t.id)
                  {extra_where}
                RETURNING t.name""",
            (list(keep_ids),),
        ).fetchall()
        print(f"{table}: pruned {len(gone)} prod-only unreferenced rows"
              + (f" — e.g. {', '.join(r[0] for r in gone[:5])}" if gone else ""), flush=True)

    prune("subcategories", sub_map.values(), "subcategory_id")
    prune("categories", cat_map.values(), "category_id",
          """AND NOT EXISTS (SELECT 1 FROM subcategories s WHERE s.category_id = t.id)
             AND NOT EXISTS (SELECT 1 FROM custom_product_requests r WHERE r.category_id = t.id)""")
    prune("brands", brand_map.values(), "brand_id")

    extra_pts = dst.execute(
        "SELECT name, slug FROM pet_types WHERE NOT (id = ANY(%s)) ORDER BY id",
        (list(pt_map.values()),),
    ).fetchall()
    for name, slug in extra_pts:
        print(f"  prod-only pet_type kept: {name} ({slug})", flush=True)


def main():
    with psycopg.connect(SRC) as src, psycopg.connect(DST, prepare_threshold=None) as dst:
        clear_shop_listings(dst)

        brand_map = sync_brands(src, dst)
        pt_map = sync_slug_table(src, dst, "pet_types")
        cat_map = sync_slug_table(src, dst, "categories", {"pet_type_id": pt_map})
        sub_map = sync_slug_table(src, dst, "subcategories", {"category_id": cat_map})

        prod_map = sync_products(src, dst, brand_map, pt_map, cat_map, sub_map)
        sync_variants(src, dst, prod_map)
        sync_images(src, dst, prod_map)

        purge_prod_leftovers(src, dst, brand_map, cat_map, sub_map, pt_map)

        if APPLY:
            dst.commit()
            print("committed to prod.", flush=True)
        else:
            dst.rollback()
            print("dry-run — rolled back. Pass --apply to commit.", flush=True)


if __name__ == "__main__":
    main()
