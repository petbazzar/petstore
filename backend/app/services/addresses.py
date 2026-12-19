"""AddressService — saved customer addresses + recent locations.

Guests have no user row, so recents can also be tracked by an opaque client_key
generated and stored in the browser (never PII)."""
from typing import Optional

from app.services.tables import ensure_location_tables


def list_addresses(cur, user_id: int) -> list[dict]:
    ensure_location_tables(cur.connection)
    cur.execute(
        "SELECT * FROM customer_addresses WHERE user_id = %s "
        "ORDER BY is_default DESC, updated_at DESC",
        (user_id,),
    )
    return cur.fetchall()


def create_address(cur, user_id: int, a: dict) -> dict:
    ensure_location_tables(cur.connection)
    if a.get("is_default"):
        cur.execute("UPDATE customer_addresses SET is_default = FALSE WHERE user_id = %s", (user_id,))
    elif not list_addresses(cur, user_id):
        a["is_default"] = True  # first address becomes default
    cur.execute(
        """
        INSERT INTO customer_addresses
            (user_id, label, address_line, locality, city, pincode, lat, lng, is_default)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            user_id, a.get("label", "Home"), a.get("address_line", ""),
            a.get("locality", ""), a.get("city", "Madurai"), a.get("pincode", ""),
            a["lat"], a["lng"], bool(a.get("is_default")),
        ),
    )
    return cur.fetchone()


def update_address(cur, user_id: int, address_id: int, a: dict) -> Optional[dict]:
    ensure_location_tables(cur.connection)
    if a.get("is_default"):
        cur.execute("UPDATE customer_addresses SET is_default = FALSE WHERE user_id = %s", (user_id,))
    cur.execute(
        """
        UPDATE customer_addresses SET
            label = COALESCE(%s, label),
            address_line = COALESCE(%s, address_line),
            locality = COALESCE(%s, locality),
            city = COALESCE(%s, city),
            pincode = COALESCE(%s, pincode),
            lat = COALESCE(%s, lat),
            lng = COALESCE(%s, lng),
            is_default = COALESCE(%s, is_default),
            updated_at = NOW()
        WHERE id = %s AND user_id = %s
        RETURNING *
        """,
        (
            a.get("label"), a.get("address_line"), a.get("locality"), a.get("city"),
            a.get("pincode"), a.get("lat"), a.get("lng"), a.get("is_default"),
            address_id, user_id,
        ),
    )
    return cur.fetchone()


def delete_address(cur, user_id: int, address_id: int) -> bool:
    ensure_location_tables(cur.connection)
    cur.execute(
        "DELETE FROM customer_addresses WHERE id = %s AND user_id = %s RETURNING id",
        (address_id, user_id),
    )
    return cur.fetchone() is not None


def list_recent_locations(cur, user_id: Optional[int], client_key: Optional[str], limit: int = 6) -> list[dict]:
    ensure_location_tables(cur.connection)
    if user_id:
        cur.execute(
            "SELECT name, pincode, lat, lng, is_gps, last_used_at FROM customer_recent_locations "
            "WHERE user_id = %s ORDER BY last_used_at DESC LIMIT %s",
            (user_id, limit),
        )
    elif client_key:
        cur.execute(
            "SELECT name, pincode, lat, lng, is_gps, last_used_at FROM customer_recent_locations "
            "WHERE client_key = %s ORDER BY last_used_at DESC LIMIT %s",
            (client_key, limit),
        )
    else:
        return []
    return cur.fetchall()


def record_recent_location(
    cur,
    user_id: Optional[int],
    client_key: Optional[str],
    name: str,
    pincode: str,
    lat: float,
    lng: float,
    is_gps: bool = False,
) -> None:
    """Upsert a recent location; dedupes on (user|client, name). Keeps last 20."""
    if not user_id and not client_key:
        return
    ensure_location_tables(cur.connection)
    cur.execute(
        """
        INSERT INTO customer_recent_locations (user_id, client_key, name, pincode, lat, lng, is_gps, last_used_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
        """,
        (user_id, client_key, name, pincode, lat, lng, is_gps),
    )
    # Replace older duplicate entries for the same place
    cur.execute(
        """
        DELETE FROM customer_recent_locations
        WHERE id IN (
            SELECT id FROM customer_recent_locations
            WHERE name = %s AND COALESCE(user_id, -1) = COALESCE(%s, -1)
              AND COALESCE(client_key, '') = COALESCE(%s, '')
            ORDER BY last_used_at ASC OFFSET 1
        )
        """,
        (name, user_id, client_key),
    )
    # Cap history at 20 entries per identity
    cur.execute(
        """
        DELETE FROM customer_recent_locations
        WHERE id IN (
            SELECT id FROM customer_recent_locations
            WHERE COALESCE(user_id, -1) = COALESCE(%s, -1)
              AND COALESCE(client_key, '') = COALESCE(%s, '')
            ORDER BY last_used_at DESC OFFSET 20
        )
        """,
        (user_id, client_key),
    )
