"""Single-species storefront focus (pilot: dogs-only).

When ``config.PET_TYPE_FOCUS`` is a pet_types slug (e.g. "dogs"), customer-facing
list/read endpoints scope every species dimension to that pet type and writes
that carry a pet_type_id are validated against it. Non-focus rows remain in the
database; they are simply unreachable. Unset = multi-species (default).
"""
from __future__ import annotations

from typing import Optional

from app.config import PET_TYPE_FOCUS


def focus_slug() -> str:
    return PET_TYPE_FOCUS


def focus_pet_type(cur) -> Optional[dict]:
    """Return the focused pet_types row {"id", "slug", "name"} or None."""
    if not PET_TYPE_FOCUS:
        return None
    cur.execute(
        "SELECT id, slug, name FROM pet_types WHERE slug = %s",
        (PET_TYPE_FOCUS,),
    )
    return cur.fetchone()


def pet_types_scope_sql(column: str = "pt.slug") -> tuple[str, list]:
    """(sql_fragment, params) to AND into a WHERE clause, or ("", []) when off."""
    if not PET_TYPE_FOCUS:
        return "", []
    return f" AND {column} = %s", [PET_TYPE_FOCUS]


# Service listings (grooming / hostel / vet / training / mating) still serve
# these extra species alongside the focused one — most shops groom and board
# cats too. Products and pet listings stay strictly single-species.
SERVICE_EXTRA_SLUGS = ("cats",)


def service_pet_slugs() -> Optional[list[str]]:
    """pet_types slugs services may serve, or None when focus is off."""
    if not PET_TYPE_FOCUS:
        return None
    return [PET_TYPE_FOCUS, *[s for s in SERVICE_EXTRA_SLUGS if s != PET_TYPE_FOCUS]]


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
