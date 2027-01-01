"""Migrate catalog product images from the source (dev) Supabase project's
storage bucket into the PROD project's bucket, then repoint
master_products.image_url / product_images.image_url to the new public URLs.

The prod DB was seeded with image URLs hosted on the dev project
(cgfnodsvvgctttwhveiq). This script downloads each public object, uploads it
to the prod bucket at the same storage path, and rewrites the URLs inside one
transaction. Source objects are left untouched.

Env (backend/.env):
  PROD_DATABASE_URL                 - prod Postgres (also identifies the project)
  PROD_SUPABASE_URL                 - https://<prod-ref>.supabase.co
  PROD_SUPABASE_SERVICE_ROLE_KEY    - service_role key of the prod project
  SOURCE_PROJECT_REF                - default cgfnodsvvgctttwhveiq
  SUPABASE_PRODUCTS_BUCKET          - default product-media

Usage:
  python database/migrate_images_to_prod.py          # dry-run: list what would move
  python database/migrate_images_to_prod.py --apply
"""

import os
import sys
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

import psycopg
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", "backend", ".env"))

DSN = os.environ["PROD_DATABASE_URL"]
SUPA = (os.getenv("PROD_SUPABASE_URL") or "").rstrip("/")
SKEY = os.getenv("PROD_SUPABASE_SERVICE_ROLE_KEY") or ""
SRC_REF = os.getenv("SOURCE_PROJECT_REF", "cgfnodsvvgctttwhveiq")
BUCKET = os.getenv("SUPABASE_PRODUCTS_BUCKET", "product-media")

SRC_PREFIX = f"https://{SRC_REF}.supabase.co/storage/v1/object/public/{BUCKET}/"
DST_PREFIX = f"{SUPA}/storage/v1/object/public/{BUCKET}/"
UA = {"User-Agent": "uyimo image migration"}


def collect_paths(cur):
    cur.execute(
        "SELECT DISTINCT image_url FROM master_products WHERE image_url LIKE %s",
        (SRC_PREFIX + "%",),
    )
    urls = {r[0] for r in cur.fetchall()}
    cur.execute(
        "SELECT DISTINCT image_url FROM product_images WHERE image_url LIKE %s",
        (SRC_PREFIX + "%",),
    )
    urls |= {r[0] for r in cur.fetchall()}
    cur.execute(
        "SELECT DISTINCT image_url FROM product_variants WHERE image_url LIKE %s",
        (SRC_PREFIX + "%",),
    )
    urls |= {r[0] for r in cur.fetchall()}
    return sorted(urls)


def download(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def upload(storage_path: str, data: bytes) -> None:
    req = urllib.request.Request(
        f"{SUPA}/storage/v1/object/{BUCKET}/{storage_path}",
        data=data,
        method="POST",
        headers={
            "apikey": SKEY,
            "Authorization": f"Bearer {SKEY}",
            "Content-Type": "application/octet-stream",
            "x-upsert": "true",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        if r.status not in (200, 201):
            raise RuntimeError(f"upload {storage_path}: HTTP {r.status}")


def main() -> None:
    apply = "--apply" in sys.argv
    if apply and (not SUPA or not SKEY):
        raise SystemExit("Set PROD_SUPABASE_URL and PROD_SUPABASE_SERVICE_ROLE_KEY in backend/.env")
    with psycopg.connect(DSN, prepare_threshold=None) as conn:
        cur = conn.cursor()
        urls = collect_paths(cur)
        print(f"{len(urls)} distinct image URL(s) on {SRC_REF} to migrate into {SUPA}/{BUCKET}")

        failed = []
        if not apply:
            for i, url in enumerate(urls, 1):
                print(f"  [{i}/{len(urls)}] {url[len(SRC_PREFIX):]}")
        else:
            def copy_one(url):
                path = url[len(SRC_PREFIX):]
                upload(path, download(url))
                return path

            workers = int(os.getenv("IMG_WORKERS", "12"))
            with ThreadPoolExecutor(max_workers=workers) as ex:
                futs = [ex.submit(copy_one, u) for u in urls]
                for i, fut in enumerate(as_completed(futs), 1):
                    try:
                        fut.result()
                    except Exception as e:
                        failed.append(str(e))
                        print(f"  [{i}/{len(urls)}] FAILED: {e}", flush=True)
                    if i % 250 == 0 or i == len(urls):
                        print(f"  [{i}/{len(urls)}] copied (failures: {len(failed)})", flush=True)

        if not apply:
            print("dry-run — pass --apply to copy objects and rewrite URLs")
            return

        # Repoint every remaining URL in one shot; rows already on prod URLs are
        # untouched because they don't match SRC_PREFIX.
        cur.execute(
            "UPDATE master_products SET image_url = replace(image_url, %s, %s) WHERE image_url LIKE %s",
            (SRC_PREFIX, DST_PREFIX, SRC_PREFIX + "%"),
        )
        mp = cur.rowcount
        cur.execute(
            "UPDATE product_images SET image_url = replace(image_url, %s, %s) WHERE image_url LIKE %s",
            (SRC_PREFIX, DST_PREFIX, SRC_PREFIX + "%"),
        )
        pi = cur.rowcount
        cur.execute(
            "UPDATE product_variants SET image_url = replace(image_url, %s, %s) WHERE image_url LIKE %s",
            (SRC_PREFIX, DST_PREFIX, SRC_PREFIX + "%"),
        )
        pv = cur.rowcount
        if failed:
            print(f"{len(failed)} objects failed to copy — NOT committing URL rewrite")
            conn.rollback()
            sys.exit(1)
        conn.commit()
        print(f"repointed {mp} master_products + {pi} product_images + {pv} product_variants rows -> {DST_PREFIX}")
        print("done. source objects in the old bucket were left in place.")


if __name__ == "__main__":
    main()
