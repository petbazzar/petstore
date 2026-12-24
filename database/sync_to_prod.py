"""Copy base schema + taxonomy/reference data from dev DB to the new production DB.

Copies ONLY reference data (pet types, categories, subcategories, attributes,
brands, breeds). Excludes master products, shops, users, orders, pets and all
transactional/shop data.
"""
import os
import pathlib
import sys

import psycopg
from psycopg.types.json import Jsonb
from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
env = dotenv_values(ROOT / "backend" / ".env")
SRC = env["DATABASE_URL"]
DST = os.getenv("PROD_DATABASE_URL") or env.get("PROD_DATABASE_URL", "")
if not DST:
    sys.exit("Set PROD_DATABASE_URL (environment or backend/.env) to the target database URL")

TABLES = [
    "pet_types",
    "categories",
    "subcategories",
    "category_attributes",
    "brands",
    "breeds",
]

with psycopg.connect(SRC) as src, psycopg.connect(DST, autocommit=True) as dst:
    # 1. Apply base schema + migrations to the new DB
    sql_files = [ROOT / "database" / "schema.sql"] + sorted(
        (ROOT / "database" / "migrations").glob("*.sql")
    )
    for f in sql_files:
        print(f"applying {f.name}")
        dst.execute(f.read_text(encoding="utf-8"))

    # 2. Copy reference data
    for table in TABLES:
        rows = src.execute(f"SELECT * FROM {table}").fetchall()
        if not rows:
            print(f"{table}: 0 rows")
            continue
        cols = [d.name for d in src.execute(f"SELECT * FROM {table} LIMIT 0").description]
        placeholders = ", ".join(["%s"] * len(cols))
        with dst.cursor() as cur:
            rows = [
                tuple(Jsonb(v) if isinstance(v, (dict, list)) else v for v in row)
                for row in rows
            ]
            cur.executemany(
                f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders}) "
                f"ON CONFLICT DO NOTHING",
                rows,
            )
            cur.execute(
                f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                f"COALESCE((SELECT MAX(id) FROM {table}), 1))"
            )
        print(f"{table}: copied {len(rows)} rows")

print("done")
