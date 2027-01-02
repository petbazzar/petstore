"""product_variants.image_url — per-variant product image.

Each pack/packaging option can carry its own photo (e.g. "with container" vs
"refill" on marketplace variation families). NULL falls back to
master_products.image_url wherever the image is resolved. The column is
created lazily on first use (same convention as ensure_location_tables);
restricted deployments can apply database/migrations/014_variant_image.sql
ahead of time.
"""
import threading

_lock = threading.Lock()
_ensured = False


def ensure_variant_image_schema(conn) -> None:
    """Add product_variants.image_url once per process, on the caller's
    connection (mock-friendly: a MagicMock conn just records the execute)."""
    global _ensured
    if _ensured:
        return
    with _lock:
        if _ensured:
            return
        with conn.cursor() as cur:
            cur.execute("SET LOCAL lock_timeout = '2500'")
            cur.execute(
                "ALTER TABLE product_variants ADD COLUMN IF NOT EXISTS image_url TEXT"
            )
            cur.execute(
                "ALTER TABLE product_variants ADD COLUMN IF NOT EXISTS display_name TEXT"
            )
        conn.commit()
        _ensured = True


def _reset_variant_image_schema() -> None:
    """Test hook: forces the next ensure_variant_image_schema() call to run."""
    global _ensured
    _ensured = False
