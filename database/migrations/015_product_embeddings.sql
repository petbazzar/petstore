BEGIN;

-- Semantic product search: 384-dim embeddings (BAAI/bge-small-en-v1.5 via
-- fastembed/ONNX, no API key) powering the hybrid fill in
-- GET /api/storefront/products. Populated by
-- app.services.product_search.rebuild_all(); the backend also creates this
-- lazily on first search, mirroring ensure_product_facet_schema.
-- NOTE: CREATE EXTENSION vector usually needs elevated DB privileges —
-- run this file as the owner/DBA role on restricted deployments.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS product_embeddings (
    master_product_id INT PRIMARY KEY REFERENCES master_products(id) ON DELETE CASCADE,
    embedding vector(384) NOT NULL,
    text TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_product_embeddings_hnsw
    ON product_embeddings USING hnsw (embedding vector_cosine_ops);

COMMIT;
