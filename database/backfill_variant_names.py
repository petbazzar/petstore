"""Backfill product_variants.display_name = "<size-stripped master> — <label>".

Idempotent: only fills rows where display_name IS NULL (admin edits win).
Run: DATABASE_URL=... python backfill_variant_names.py [--dry]
"""
import os
import sys

import psycopg

BASE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(BASE, "..", "backend"))
from app.services.variant_names import variant_display_name

env = {}
for line in open(os.path.join(BASE, "..", "backend", ".env"), encoding="utf-8"):
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")

db = os.getenv("DATABASE_URL") or env["DATABASE_URL"]
dry = "--dry" in sys.argv

conn = psycopg.connect(db)
cur = conn.cursor()
cur.execute("ALTER TABLE product_variants ADD COLUMN IF NOT EXISTS display_name TEXT")
cur.execute(
    """SELECT pv.id, pv.label, mp.name
       FROM product_variants pv JOIN master_products mp ON mp.id = pv.master_product_id
       WHERE pv.display_name IS NULL"""
)
rows = cur.fetchall()
filled = 0
for vid, label, master in rows:
    dn = variant_display_name(master, label)
    if not dn:
        continue
    if dry and filled < 12:
        print(f"  {vid}: {master[:60]}  [{label}]  ->  {dn[:80]}")
    if not dry:
        cur.execute("UPDATE product_variants SET display_name=%s WHERE id=%s", (dn, vid))
    filled += 1
if not dry:
    conn.commit()
print(f"{'[dry] would fill' if dry else 'filled'} display_name on {filled}/{len(rows)} variants")
