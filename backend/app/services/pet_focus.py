"""Storefront species focus (dogs + cats).

When ``config.PET_TYPE_FOCUS`` is set (a comma-separated list of pet_types
slugs, e.g. "dogs,cats"), customer-facing list/read endpoints scope every
species dimension to those pet types and writes that carry a pet_type_id are
validated against them. Non-focus rows remain in the database; they are
simply unreachable. Empty = multi-species (everything shown).
"""
from __future__ import annotations

from typing import Optional

from app.config import PET_TYPE_FOCUS


def focus_slug() -> str:
    return PET_TYPE_FOCUS


def focus_slugs() -> list[str]:
    """Allowed species slugs in display order; [] when focus is off."""
    return [s.strip() for s in PET_TYPE_FOCUS.split(",") if s.strip()]


def focus_pet_types(cur) -> list[dict]:
    """The focused pet_types rows (all of them), or [] when focus is off."""
    slugs = focus_slugs()
    if not slugs:
        return []
    if len(slugs) == 1:
        cur.execute(
            "SELECT id, slug, name FROM pet_types WHERE slug = %s",
            (slugs[0],),
        )
        row = cur.fetchone()
        return [row] if row else []
    cur.execute(
        "SELECT id, slug, name FROM pet_types WHERE slug = ANY(%s) ORDER BY display_order",
        (slugs,),
    )
    return cur.fetchall()


def focus_pet_type_ids(cur) -> set:
    """Allowed pet_type ids for write validation; empty set when focus is off."""
    return {r["id"] for r in focus_pet_types(cur)}


def focus_pet_type(cur) -> Optional[dict]:
    """The primary (first) focused pet_types row — used to coerce writes."""
    rows = focus_pet_types(cur)
    return rows[0] if rows else None


def pet_types_scope_sql(column: str = "pt.slug") -> tuple[str, list]:
    """(sql_fragment, params) to AND into a WHERE clause, or ("", []) when off."""
    slugs = focus_slugs()
    if not slugs:
        return "", []
    if len(slugs) == 1:
        return f" AND {column} = %s", slugs
    return f" AND {column} = ANY(%s)", [slugs]


# Service listings (grooming / hostel / vet / training / mating) may serve
# these extra species alongside the focused ones. Products and pet listings
# stay strictly within the focus set.
SERVICE_EXTRA_SLUGS = ("cats",)


def service_pet_slugs() -> Optional[list[str]]:
    """pet_types slugs services may serve, or None when focus is off."""
    slugs = focus_slugs()
    if not slugs:
        return None
    return slugs + [s for s in SERVICE_EXTRA_SLUGS if s not in slugs]


def service_pet_types(cur) -> Optional[list[dict]]:
    """pet_types rows for the service species, or None when focus is off."""
    slugs = service_pet_slugs()
    if slugs is None:
        return None
    cur.execute(
        "SELECT id, slug, name FROM pet_types WHERE slug = ANY(%s) ORDER BY display_order",
        (slugs,),
    )
    return cur.fetchall()
