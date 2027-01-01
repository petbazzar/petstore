"""Delete orphaned objects from the prod product-media bucket — anything not
referenced by a prod DB image_url after the rebuild.

    python cleanup_bucket.py            # dry-run: list orphans only
    python cleanup_bucket.py --apply    # actually delete
"""
import json
import os
import sys
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
env = {}
for line in open(os.path.join(BASE, "..", "backend", ".env"), encoding="utf-8"):
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")

SUPA = (env.get("PROD_SUPABASE_URL") or env.get("SUPABASE_URL", "")).rstrip("/")
SKEY = env.get("PROD_SUPABASE_SERVICE_ROLE_KEY") or env.get("SUPABASE_SERVICE_ROLE_KEY", "")
BUCKET = env.get("SUPABASE_PRODUCTS_BUCKET", "product-media")
APPLY = "--apply" in sys.argv

import psycopg  # noqa: E402

u = env["PROD_DATABASE_URL"]
if ".pooler." in u and "postgres." not in u.split("@")[0]:
    u = u.replace("postgresql://postgres:", "postgresql://postgres.sogwrxsiggvnhusrkjab:")
conn = psycopg.connect(u)
cur = conn.cursor()

PREFIX = f"{SUPA}/storage/v1/object/public/{BUCKET}/"
referenced = set()
for sql in (
    "SELECT image_url FROM master_products WHERE image_url IS NOT NULL",
    "SELECT image_url FROM product_images WHERE image_url IS NOT NULL",
    "SELECT image_url FROM product_variants WHERE image_url IS NOT NULL",
):
    cur.execute(sql)
    for (url,) in cur.fetchall():
        if url and url.startswith(PREFIX):
            referenced.add(url[len(PREFIX):])
print(f"{len(referenced)} referenced object paths in prod DB", flush=True)


def list_all():
    objs, offset = [], 0
    while True:
        body = json.dumps({"prefix": "products/", "limit": 1000, "offset": offset,
                           "sortBy": {"column": "name", "order": "asc"}}).encode()
        req = urllib.request.Request(
            f"{SUPA}/storage/v1/object/list/{BUCKET}", data=body, method="POST",
            headers={"apikey": SKEY, "Authorization": f"Bearer {SKEY}",
                     "Content-Type": "application/json"})
        batch = json.loads(urllib.request.urlopen(req, timeout=60).read())
        objs += [f"products/{o['name']}" for o in batch]
        if len(batch) < 1000:
            return objs
        offset += 1000


objects = list_all()
orphans = [o for o in objects if o not in referenced]
print(f"{len(objects)} objects in bucket, {len(orphans)} orphans", flush=True)
for o in orphans[:25]:
    print(f"  orphan: {o}")
if len(orphans) > 25:
    print(f"  ... +{len(orphans) - 25} more")

if APPLY and orphans:
    deleted = 0
    for i in range(0, len(orphans), 1000):
        chunk = orphans[i:i + 1000]
        body = json.dumps({"prefixes": chunk}).encode()
        req = urllib.request.Request(
            f"{SUPA}/storage/v1/object/{BUCKET}", data=body, method="DELETE",
            headers={"apikey": SKEY, "Authorization": f"Bearer {SKEY}",
                     "Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=120)
        deleted += len(chunk)
        print(f"deleted {deleted}/{len(orphans)}", flush=True)
elif not APPLY:
    print("dry-run — pass --apply to delete")
conn.close()
