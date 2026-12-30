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
