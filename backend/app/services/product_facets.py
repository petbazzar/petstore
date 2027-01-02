"""Typed product facets for grouped storefront filtering.

`master_products.tags` is a free-form vocabulary; this module derives
canonical facet values (life_stage, breed_size, special_diet, concern) from
tags + specifications_json + product names into the `product_facets` table.

The table is created/backfilled lazily on the first storefront products
request per process (same pattern as ensure_otp_schema in app/otp.py), so no
manual step is needed for normal deployments. For restricted database roles,
apply database/migrations/005_product_facets.sql ahead of time and run
`python -m app.services.product_facets` to backfill.
"""

import re
import threading
from typing import Optional

FACET_TYPES = ("life_stage", "breed_size", "special_diet", "concern")

_schema_ready = False
_ensure_lock = threading.Lock()

_SCHEMA_SQL = (
    """
    CREATE TABLE IF NOT EXISTS product_facets (
        id SERIAL PRIMARY KEY,
        master_product_id INT NOT NULL REFERENCES master_products(id) ON DELETE CASCADE,
        facet_type VARCHAR(40) NOT NULL,
        facet_value VARCHAR(80) NOT NULL,
        UNIQUE (master_product_id, facet_type, facet_value)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_product_facets_type_value ON product_facets(facet_type, facet_value)",
    "CREATE INDEX IF NOT EXISTS idx_product_facets_product ON product_facets(master_product_id)",
)

# (facet_type, canonical_value, regex) — evaluated against a normalized blob
# built from specs + tags + product name. First match per value wins.
_FACET_RULES = [
    # Life stage
    ("life_stage", "puppy", r"\bpupp(y|ies)|weaning|\bstarter\b|\bjunior\b"),
    ("life_stage", "kitten", r"\bkitten"),
    ("life_stage", "senior", r"\bsenior|ageing|aging|geriatric|7\+"),
    ("life_stage", "adult", r"\badult\b"),
    ("life_stage", "all-stages", r"all life stages|all stages"),
    # Breed size (tags/specs like "Large Breed", "Breed Size: Small", "maxi")
    ("breed_size", "small", r"small breed|\bmini\b|toy breed"),
    ("breed_size", "medium", r"medium breed|\bmedium\b"),
    ("breed_size", "large", r"large breed|\bmaxi\b|\blarge\b(?! pack)"),
    ("breed_size", "giant", r"\bgiant\b"),
    # Special diet
    ("special_diet", "grain-free", r"grain[ -]?free"),
    ("special_diet", "gluten-free", r"gluten[ -]?free"),
    ("special_diet", "vegetarian", r"vegetarian|\bvegan\b"),
    ("special_diet", "hypoallergenic", r"hypoallergenic|hydrolysed|hydrolyzed"),
    ("special_diet", "weight-management", r"weight (management|control)|obesity|satiety|low fat|light\b"),
    ("special_diet", "vet-diet", r"vet(ernary)? diet|prescription|clinical diet"),
    ("special_diet", "high-protein", r"high[ -]?protein|protein rich|96% animal protein"),
    ("special_diet", "low-glycemic", r"low glycemic|ancestral grain"),
    ("special_diet", "sterilised", r"sterili[sz]ed|neutered|spayed"),
    ("special_diet", "indoor", r"\bindoor\b"),
    # Health concern / use
    ("concern", "tick-flea", r"tick|flea|parasite"),
    ("concern", "deworming", r"deworm|worm(ing|er)?s?\b|drontal"),
    ("concern", "skin-coat", r"skin|coat|itch|dermat|shedding"),
    ("concern", "digestion", r"digest|stomach|gut|diarrh|probiotic|sensitive tummy"),
    ("concern", "hairball", r"hair\s?ball|trichobezoar"),
    ("concern", "dental", r"dental|tartar|teeth|oral care|plaque|breath"),
    ("concern", "joint", r"joint|hip|mobility|arthritis|bone|calcium"),
    ("concern", "immunity", r"immuni|multivitamin|vitamin"),
    ("concern", "urinary", r"urinary|struvite|kidney|renal"),
    ("concern", "wound", r"wound|first aid|antisep|injur|spray for cuts|healing"),
    ("concern", "ear-eye", r"\bear(s)?\b|\beye(s)?\b|epiotic"),
    ("concern", "liver", r"liver|liv\.?52|hepatic"),
    ("concern", "training", r"training"),
]

_CONCERN_ORDER = [
    "tick-flea", "deworming", "skin-coat", "digestion", "hairball", "dental",
    "joint", "immunity", "urinary", "ear-eye", "wound", "liver", "training",
]

_PACK_SIZE_BANDS = [
    ("u1", "Under 1 kg", 0, 1000),
    ("1_3", "1 – 3 kg", 1000, 3000),
    ("3_10", "3 – 10 kg", 3000, 10000),
    ("10plus", "10 kg & above", 10000, None),
]


def pack_size_bands() -> list[dict]:
    return [{"band": b, "label": l, "min_g": lo, "max_g": hi} for b, l, lo, hi in _PACK_SIZE_BANDS]


def pack_size_case_sql(column: str = "pv.weight_grams") -> str:
    """SQL CASE expression mapping a weight_grams column to band slugs."""
    parts = [f"WHEN {column} >= {lo} AND {column} < {hi} THEN '{b}'" for b, _, lo, hi in _PACK_SIZE_BANDS if hi]
    parts.append(f"WHEN {column} >= {_PACK_SIZE_BANDS[-1][2]} THEN '{_PACK_SIZE_BANDS[-1][0]}'")
    return f"CASE {' '.join(parts)} END"


def pack_size_predicate(bands: list[str]) -> str:
    """SQL boolean expression (on pv.weight_grams) for the selected bands."""
    clauses = []
    known = {b: (lo, hi) for b, _, lo, hi in _PACK_SIZE_BANDS}
    for band in bands:
        if band not in known:
            continue
        lo, hi = known[band]
        clauses.append(f"(pv.weight_grams >= {lo}" + (f" AND pv.weight_grams < {hi})" if hi else ")"))
    return " OR ".join(clauses) if clauses else ""


def derive_facets(
    name: str,
    tags: Optional[list],
    specs: Optional[dict],
    category_slug: str = "",
) -> dict:
    """Pure derivation of {facet_type: set(values)} for one product."""
    blob = " ".join(
        [name or "", category_slug or ""]
        + [str(t) for t in (tags or [])]
        + [f"{k} {v}" for k, v in (specs or {}).items()]
    ).lower()
    out = {t: set() for t in FACET_TYPES}
    for ftype, value, pattern in _FACET_RULES:
        if re.search(pattern, blob):
            out[ftype].add(value)
    # If specs explicitly declare a senior life stage, don't also mark "adult"
    # (matched incidentally from e.g. "adult dog" phrasing elsewhere).
    if "adult" in out["life_stage"] and "senior" in out["life_stage"]:
        if "senior" in str((specs or {}).get("Life Stage", "")).lower():
            out["life_stage"].discard("adult")
    return out


def ensure_product_facet_schema() -> None:
    """Create/backfill product_facets in a dedicated committed transaction
    (same pattern as ensure_otp_schema) so a later request failure can't roll
    back the schema while the process believes it exists."""
    global _schema_ready
    if _schema_ready:
        return
    # Serialized: concurrent first-requests must not each run a full-catalog
    # rebuild — several parallel fetchall()s can OOM a small instance.
    with _ensure_lock:
        if _schema_ready:
            return
        from app.db import get_db

        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SET LOCAL lock_timeout = '2500'")
                for stmt in _SCHEMA_SQL:
                    cur.execute(stmt)
                cur.execute("SELECT COUNT(*) AS c FROM product_facets")
                if cur.fetchone()["c"] == 0:
                    rebuild_product_facets(conn)
            conn.commit()
        _schema_ready = True


def rebuild_product_facets(conn) -> int:
    """Regenerate all facet rows from master_products. Idempotent; returns row count.
    Streams the catalog in chunks — fetchall() on a large catalog can OOM."""
    cur = conn.cursor()
    cur.execute("DELETE FROM product_facets")
    inserted = 0
    last_id = 0
    while True:
        cur.execute(
            """
            SELECT mp.id, mp.name, mp.tags, mp.specifications_json, c.slug AS category_slug
            FROM master_products mp
            LEFT JOIN categories c ON c.id = mp.category_id
            WHERE mp.is_active = TRUE
              AND mp.id > %s
              AND (mp.specifications_json -> '_low_confidence' ? 'product') IS NOT TRUE
            ORDER BY mp.id
            LIMIT 500
            """,
            (last_id,),
        )
        rows = cur.fetchall()
        if not rows:
            break
        last_id = rows[-1]["id"]
        batch: list[tuple] = []
        for row in rows:
            specs = row["specifications_json"] or {}
            if not isinstance(specs, dict):
                specs = {}
            derived = derive_facets(row["name"], row["tags"], specs, row["category_slug"] or "")
            for ftype, values in derived.items():
                for value in sorted(values):
                    batch.append((row["id"], ftype, value))
        if batch:
            cur.executemany(
                "INSERT INTO product_facets (master_product_id, facet_type, facet_value) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                batch,
            )
            inserted += len(batch)
    return inserted


def rebuild_all() -> None:
    """CLI entry: force-create schema + full rebuild (run after catalog changes)."""
    from app.db import get_db

    global _schema_ready
    with get_db() as conn:
        with conn.cursor() as cur:
            for stmt in _SCHEMA_SQL:
                cur.execute(stmt)
            n = rebuild_product_facets(conn)
        conn.commit()
        print(f"product_facets rebuilt: {n} facet rows")
    _schema_ready = True


if __name__ == "__main__":
    rebuild_all()
