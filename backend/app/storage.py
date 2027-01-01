import os
import re
import uuid
import urllib.request
import urllib.error
from typing import Optional
from app.config import SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY

SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
STORAGE_BUCKET = os.getenv("SUPABASE_STORAGE_BUCKET", "pet-discovery-media")
PRODUCTS_BUCKET = os.getenv("SUPABASE_PRODUCTS_BUCKET", "product-media")
SHOPS_BUCKET = os.getenv("SUPABASE_SHOPS_BUCKET", "shop-media")


def _safe_filename(name: str) -> str:
    base = re.sub(r"[^a-zA-Z0-9._-]+", "-", name or "file").strip("-")
    return base[:80] or "upload"


def upload_to_supabase_storage(
    file_bytes: bytes,
    filename: str,
    content_type: str,
    folder: str = "listings",
    bucket: Optional[str] = None,
) -> dict:
    """Upload bytes to Supabase Storage public bucket and return public URL + storage path."""
    supa_url = (os.getenv("SUPABASE_URL") or SUPABASE_URL or "").rstrip("/")
    supa_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or SUPABASE_SERVICE_ROLE_KEY or os.getenv("SUPABASE_PUBLISHABLE_KEY") or SUPABASE_PUBLISHABLE_KEY
    if not supa_url or not supa_key:
        raise RuntimeError("Supabase Storage is not configured (missing SUPABASE_URL / key)")

    target_bucket = bucket or STORAGE_BUCKET
    safe = _safe_filename(filename)
    storage_path = f"{folder}/{uuid.uuid4().hex[:12]}-{safe}"
    endpoint = f"{supa_url}/storage/v1/object/{target_bucket}/{storage_path}"

    req = urllib.request.Request(
        endpoint,
        data=file_bytes,
        method="POST",
        headers={
            "apikey": supa_key,
            "Authorization": f"Bearer {supa_key}",
            "Content-Type": content_type or "application/octet-stream",
            "x-upsert": "true",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            if resp.status not in (200, 201):
                raise RuntimeError(f"Storage upload failed: HTTP {resp.status}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Supabase Storage upload error ({e.code}): {detail}") from e

    public_url = f"{supa_url}/storage/v1/object/public/{target_bucket}/{storage_path}"
    return {
        "url": public_url,
        "storage_path": storage_path,
        "bucket": target_bucket,
    }


def delete_from_supabase_storage(public_url: str) -> bool:
    """Best-effort delete of a storage object behind a public URL in our bucket.

    Returns True when the object is gone (deleted or already missing). URLs that
    do not point at this project's bucket (external/scraped images) return False
    without issuing any request.
    """
    supa_url = (os.getenv("SUPABASE_URL") or SUPABASE_URL or "").rstrip("/")
    supa_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or SUPABASE_SERVICE_ROLE_KEY or os.getenv("SUPABASE_PUBLISHABLE_KEY") or SUPABASE_PUBLISHABLE_KEY
    if not supa_url or not supa_key or not public_url:
        return False
    prefix = f"{supa_url}/storage/v1/object/public/"
    if not public_url.startswith(prefix):
        return False
    bucket, _, storage_path = public_url[len(prefix):].partition("/")
    if not bucket or not storage_path:
        return False
    endpoint = f"{supa_url}/storage/v1/object/{bucket}/{storage_path}"
    req = urllib.request.Request(
        endpoint,
        method="DELETE",
        headers={"apikey": supa_key, "Authorization": f"Bearer {supa_key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status in (200, 204)
    except urllib.error.HTTPError as e:
        return e.code == 404
    except Exception:
        return False
