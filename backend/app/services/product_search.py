"""Semantic product search — free/open-source embeddings, no API key.

Model: ``BAAI/bge-small-en-v1.5`` (384-dim, Apache-2.0) served locally by
``fastembed`` (ONNX Runtime — no torch, no external API calls). First use
downloads the ONNX weights once (~90 MB) into the HF cache dir.

Storage: pgvector ``product_embeddings`` table, lazily created on first use
(same pattern as ``ensure_product_facet_schema``); for restricted DB roles
apply ``database/migrations/015_product_embeddings.sql`` manually. If the
``vector`` extension can't be created, or fastembed isn't installed, the
feature disables itself and search stays keyword-only — no failures.

Freshness: a daemon backfill embeds any products missing an embedding row on
first search per process (covers catalog imports); admin product saves call
``refresh_product_embedding`` for immediate re-embed. Full rebuild:
``python -m app.services.product_search``.

Env: ``SEMANTIC_SEARCH=false`` disables everything;
``SEMANTIC_MIN_SIMILARITY`` (cosine, default 0.45) tunes recall;
``EMBEDDING_MODEL`` overrides the model (must stay 384-dim).
"""

import hashlib
import logging
import re
import threading
from typing import Optional

from app.cache import cache
from app.config import EMBEDDING_BATCH_SIZE, EMBEDDING_MODEL, SEMANTIC_MIN_SIMILARITY, SEMANTIC_SEARCH_ENABLED

logger = logging.getLogger(__name__)

EMBEDDING_DIM = 384
_CANDIDATE_LIMIT = 300

_SCHEMA_SQL = (
    "CREATE EXTENSION IF NOT EXISTS vector",
    """
    CREATE TABLE IF NOT EXISTS product_embeddings (
        master_product_id INT PRIMARY KEY REFERENCES master_products(id) ON DELETE CASCADE,
        embedding vector(384) NOT NULL,
        text TEXT NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_product_embeddings_hnsw ON product_embeddings USING hnsw (embedding vector_cosine_ops)",
)

# Tri-state: None = not checked yet, True/False = usable/disabled.
_schema_ok: Optional[bool] = None
_model = None
_model_err = False
_backfill_started = False
_state_lock = threading.Lock()


def semantic_enabled() -> bool:
    """Feature flag: off when SEMANTIC_SEARCH is disabled via env."""
    return SEMANTIC_SEARCH_ENABLED


def _get_model():
    """Lazy-load the ONNX embedder; raises on first failure and stays failed."""
    global _model, _model_err
    if _model_err:
        raise RuntimeError("embedding model unavailable")
    if _model is None:
        with _state_lock:
            if _model is None:
                try:
                    from fastembed import TextEmbedding
                    _model = TextEmbedding(model_name=EMBEDDING_MODEL)
                except Exception:
                    _model_err = True
                    logger.exception("fastembed unavailable — semantic search disabled")
                    raise RuntimeError("embedding model unavailable")
    return _model


def embed_texts(texts: list) -> list:
    """Batch-embed raw texts; returns plain float lists."""
    model = _get_model()
    return [list(map(float, vec)) for vec in model.embed(texts)]


def product_search_text(p: dict) -> str:
    """Canonical text embedded for a product (pure function)."""
    parts = [p.get("name") or "", p.get("brand_name") or "",
             p.get("category_name") or "", p.get("subcategory_name") or ""]
    tags = [t for t in (p.get("tags") or []) if t]
    if tags:
        parts.append("Tags: " + ", ".join(tags))
    desc = re.sub(r"\s+", " ", (p.get("description") or "")).strip()[:400]
    if desc:
        parts.append(desc)
    return ". ".join(x.strip() for x in parts if x and x.strip())


def _vec_literal(vec) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def ensure_product_embedding_schema() -> bool:
    """Create pgvector + table lazily; returns False when unavailable."""
    global _schema_ok
    if _schema_ok is not None:
        return _schema_ok
    ok = True
    try:
        from app.db import get_db
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SET LOCAL lock_timeout = '2500'")
                for stmt in _SCHEMA_SQL:
                    cur.execute(stmt)
            conn.commit()
    except Exception:
        logger.exception("product_embeddings schema unavailable — semantic search disabled")
        ok = False
    _schema_ok = ok
    if ok:
        _kick_backfill()
    return ok


def _missing_embedding_ids(cur, limit: int = EMBEDDING_BATCH_SIZE) -> list:
    cur.execute(
        """
        SELECT mp.id FROM master_products mp
        LEFT JOIN product_embeddings pe ON pe.master_product_id = mp.id
        WHERE mp.is_active = TRUE AND pe.master_product_id IS NULL
        ORDER BY mp.id
        LIMIT %s
        """,
        (limit,),
    )
    return [r["id"] for r in cur.fetchall()]


def _embed_products(cur, ids: list) -> int:
    cur.execute(
        """
        SELECT mp.id, mp.name, mp.description, mp.tags,
               b.name AS brand_name, c.name AS category_name, sc.name AS subcategory_name
        FROM master_products mp
        LEFT JOIN brands b ON b.id = mp.brand_id
        LEFT JOIN categories c ON c.id = mp.category_id
        LEFT JOIN subcategories sc ON sc.id = mp.subcategory_id
        WHERE mp.id = ANY(%s)
        """,
        (ids,),
    )
    rows = cur.fetchall()
    if not rows:
        return 0
    texts = [product_search_text(r) for r in rows]
    vectors = embed_texts(texts)
    for row, text, vec in zip(rows, texts, vectors):
        cur.execute(
            """
            INSERT INTO product_embeddings (master_product_id, embedding, text, updated_at)
            VALUES (%s, %s::vector, %s, NOW())
            ON CONFLICT (master_product_id) DO UPDATE
            SET embedding = EXCLUDED.embedding, text = EXCLUDED.text, updated_at = NOW()
            """,
            (row["id"], _vec_literal(vec), text),
        )
    return len(rows)


def _backfill_worker() -> None:
    try:
        from app.db import get_db
        with get_db() as conn:
            while True:
                with conn.cursor() as cur:
                    ids = _missing_embedding_ids(cur)
                    if not ids:
                        break
                    _embed_products(cur, ids)
                conn.commit()
    except Exception:
        logger.exception("product_embeddings backfill failed")


def _kick_backfill() -> None:
    global _backfill_started
    if _backfill_started:
        return
    with _state_lock:
        if _backfill_started:
            return
        _backfill_started = True
    threading.Thread(target=_backfill_worker, daemon=True).start()


def embed_query(q: str) -> Optional[str]:
    """Vector literal for a search query (cached ~10 min); None on failure."""
    if not SEMANTIC_SEARCH_ENABLED:
        return None
    normalized = q.strip().lower()
    key = f"embed:q:{hashlib.sha256((EMBEDDING_MODEL + '|' + normalized).encode()).hexdigest()}"
    hit = cache.get(key)
    if hit is not None:
        return hit
    try:
        vec = embed_texts([normalized])[0]
    except Exception:
        return None
    literal = _vec_literal(vec)
    cache.set(key, literal, ttl=600)
    return literal


def semantic_candidates(cur, qvec_literal: str, limit: int = _CANDIDATE_LIMIT) -> list:
    """Product ids nearest to the query vector, within the similarity floor."""
    cur.execute(
        """
        SELECT master_product_id
        FROM product_embeddings
        WHERE 1 - (embedding <=> %s::vector) >= %s
        ORDER BY embedding <=> %s::vector
        LIMIT %s
        """,
        (qvec_literal, SEMANTIC_MIN_SIMILARITY, qvec_literal, limit),
    )
    return [r["master_product_id"] for r in cur.fetchall()]


def refresh_product_embedding(cur, product_id: int) -> None:
    """Re-embed one product after an admin save; best-effort, never raises."""
    if not SEMANTIC_SEARCH_ENABLED or _schema_ok is not True:
        return
    try:
        cur.execute("DELETE FROM product_embeddings WHERE master_product_id = %s", (product_id,))
        cur.execute(
            """
            SELECT mp.id, mp.name, mp.description, mp.tags, mp.is_active,
                   b.name AS brand_name, c.name AS category_name, sc.name AS subcategory_name
            FROM master_products mp
            LEFT JOIN brands b ON b.id = mp.brand_id
            LEFT JOIN categories c ON c.id = mp.category_id
            LEFT JOIN subcategories sc ON sc.id = mp.subcategory_id
            WHERE mp.id = %s
            """,
            (product_id,),
        )
        row = cur.fetchone()
        if row and row["is_active"]:
            vec = embed_texts([product_search_text(row)])[0]
            cur.execute(
                """
                INSERT INTO product_embeddings (master_product_id, embedding, text, updated_at)
                VALUES (%s, %s::vector, %s, NOW())
                ON CONFLICT (master_product_id) DO UPDATE
                SET embedding = EXCLUDED.embedding, text = EXCLUDED.text, updated_at = NOW()
                """,
                (row["id"], _vec_literal(vec), product_search_text(row)),
            )
    except Exception:
        logger.exception("embedding refresh failed for product %s", product_id)


def rebuild_all() -> None:
    """CLI entry: force-create schema + embed every active product."""
    from app.db import get_db

    global _schema_ok
    with get_db() as conn:
        with conn.cursor() as cur:
            for stmt in _SCHEMA_SQL:
                cur.execute(stmt)
        conn.commit()
        total = 0
        with conn.cursor() as cur:
            cur.execute("SELECT mp.id FROM master_products mp WHERE mp.is_active = TRUE ORDER BY mp.id")
            ids = [r["id"] for r in cur.fetchall()]
            for i in range(0, len(ids), 256):
                total += _embed_products(cur, ids[i : i + 256])
        conn.commit()
        print(f"product_embeddings rebuilt: {total} products embedded")
    _schema_ok = True


if __name__ == "__main__":
    rebuild_all()
