"""Shop branding storefronts — subdomain validation + lazy schema.

Pure validation helpers are kept DB-free so tests run without Postgres.
Spec: docs/specs/shop-branding-storefronts.md
"""
import os
import re
from typing import Optional

from app.db import get_db

STOREFRONT_BASE_DOMAIN = os.getenv("STOREFRONT_BASE_DOMAIN", "uyimo.in").strip().lower()

SUBDOMAIN_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{1,28}[a-z0-9])?$")

# Labels we would ever point at real infrastructure — shops cannot claim them.
RESERVED_SUBDOMAINS = frozenset({
    "www", "api", "admin", "shop", "app", "m", "mail", "support",
    "assets", "cdn", "status", "docs", "noreply", "smtp", "static",
})

# Preset brand colors — keys stored in shops.brand_color; portals map keys to
# hex so every shop site stays on-brand without free-form input.
BRAND_COLORS = {
    "teal":    {"primary": "#0f766e", "accent": "#14b8a6"},
    "indigo":  {"primary": "#4338ca", "accent": "#6366f1"},
    "rose":    {"primary": "#be123c", "accent": "#fb7185"},
    "amber":   {"primary": "#b45309", "accent": "#f59e0b"},
    "emerald": {"primary": "#047857", "accent": "#34d399"},
    "violet":  {"primary": "#6d28d9", "accent": "#a78bfa"},
    "slate":   {"primary": "#334155", "accent": "#64748b"},
    "cyan":    {"primary": "#0e7490", "accent": "#22d3ee"},
}

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-f]{3}|[0-9a-f]{6})$")


def normalize_hex_color(value: Optional[str]) -> Optional[str]:
    """'#RGB'/'#RRGGBB' → lowercase '#rrggbb'; ''/None → None; else ValueError."""
    if value is None:
        return None
    v = value.strip().lower()
    if not v:
        return None
    if not HEX_COLOR_RE.match(v):
        raise ValueError("Use a hex color like #0f766e")
    if len(v) == 4:
        v = "#" + "".join(c * 2 for c in v[1:])
    return v


def resolve_brand(shop: dict) -> dict:
    """Effective site colors — custom hexes win over the preset palette."""
    preset = BRAND_COLORS.get(shop.get("brand_color") or "") or {}
    return {
        "primary": shop.get("brand_primary") or preset.get("primary"),
        "secondary": shop.get("brand_secondary") or preset.get("accent"),
    }


_schema_ready = False


def ensure_shop_storefront_schema() -> None:
    """Idempotent shop-storefront columns; runs once per process."""
    global _schema_ready
    if _schema_ready:
        return
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SET LOCAL lock_timeout = '2500'")
            cur.execute(
                """
                ALTER TABLE shops
                    ADD COLUMN IF NOT EXISTS subdomain TEXT,
                    ADD COLUMN IF NOT EXISTS subdomain_status VARCHAR(12),
                    ADD COLUMN IF NOT EXISTS subdomain_requested_at TIMESTAMPTZ,
                    ADD COLUMN IF NOT EXISTS subdomain_reviewed_at TIMESTAMPTZ,
                    ADD COLUMN IF NOT EXISTS subdomain_admin_notes TEXT,
                    ADD COLUMN IF NOT EXISTS brand_logo_url TEXT,
                    ADD COLUMN IF NOT EXISTS brand_color VARCHAR(20),
                    ADD COLUMN IF NOT EXISTS brand_primary VARCHAR(7),
                    ADD COLUMN IF NOT EXISTS brand_secondary VARCHAR(7),
                    ADD COLUMN IF NOT EXISTS brand_tagline VARCHAR(120),
                    ADD COLUMN IF NOT EXISTS brand_hero_headline VARCHAR(140),
                    ADD COLUMN IF NOT EXISTS brand_hero_text VARCHAR(240),
                    ADD COLUMN IF NOT EXISTS brand_hero_cta VARCHAR(40),
                    ADD COLUMN IF NOT EXISTS brand_hero_image_url TEXT
                """
            )
            cur.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS shops_subdomain_key "
                "ON shops (subdomain) WHERE subdomain IS NOT NULL"
            )
            conn.commit()
    _schema_ready = True


def normalize_subdomain(raw: Optional[str]) -> str:
    return (raw or "").strip().lower()


def validate_subdomain(name: str) -> Optional[str]:
    """Return an error message, or None when the label is usable."""
    if not name:
        return "Choose a site name"
    if len(name) < 3:
        return "Use at least 3 characters"
    if len(name) > 30:
        return "Use at most 30 characters"
    if not SUBDOMAIN_RE.match(name):
        return "Only lowercase letters, numbers and hyphens (not at the start or end)"
    if name in RESERVED_SUBDOMAINS:
        return "This name is reserved — pick another"
    return None


def extract_subdomain(host: str, base_domain: Optional[str] = None) -> Optional[str]:
    """`happypaws.uyimo.in:443` -> `happypaws`; anything else -> None."""
    base = (base_domain or STOREFRONT_BASE_DOMAIN).lower()
    h = (host or "").strip().lower().split(":")[0].rstrip(".")
    suffix = "." + base
    if not h.endswith(suffix):
        return None
    sub = h[: -len(suffix)]
    if not sub or "." in sub or sub in RESERVED_SUBDOMAINS:
        return None
    return sub


def storefront_url(subdomain: str, base_domain: Optional[str] = None) -> str:
    return f"https://{subdomain}.{(base_domain or STOREFRONT_BASE_DOMAIN).lower()}"


def storefront_payload(shop: dict, base_domain: Optional[str] = None) -> dict:
    """Response shape shared by the shop-facing GET and the public resolver."""
    sub = shop.get("subdomain")
    status = shop.get("subdomain_status")
    return {
        "subdomain": sub,
        "status": status,
        "url": storefront_url(sub, base_domain) if sub and status == "approved" else (
            f"{sub}.{(base_domain or STOREFRONT_BASE_DOMAIN).lower()}" if sub else None
        ),
        "requested_at": shop.get("subdomain_requested_at"),
        "reviewed_at": shop.get("subdomain_reviewed_at"),
        "admin_notes": shop.get("subdomain_admin_notes"),
        "brand_logo_url": shop.get("brand_logo_url"),
        "brand_color": shop.get("brand_color"),
        "brand_primary": shop.get("brand_primary"),
        "brand_secondary": shop.get("brand_secondary"),
        "brand_tagline": shop.get("brand_tagline"),
        "brand_hero_headline": shop.get("brand_hero_headline"),
        "brand_hero_text": shop.get("brand_hero_text"),
        "brand_hero_cta": shop.get("brand_hero_cta"),
        "brand_hero_image_url": shop.get("brand_hero_image_url"),
    }
