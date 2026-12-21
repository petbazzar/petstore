"""ShopDiscoveryService — list every approved shop enriched with distance and
serviceability for the customer's selected location.

All active shops are always returned (browsing is never restricted); deliverable
shops are simply prioritized in the sort order. Uses PostGIS ST_Distance when
available, Haversine otherwise (both apply the 1.22 road factor).
"""
from typing import Optional

from app.db import calc_distance_km
from app.services.serviceability import check_serviceability
from app.services.tables import ensure_location_tables, postgis_enabled


def discover_shops(
    cur,
    lat: float,
    lng: float,
    pincode: str = "",
    service_type: Optional[str] = None,
) -> list[dict]:
    """Return all approved shops sorted deliverable-first, then by distance."""
    ensure_location_tables(cur.connection)

    capability = ""
    if service_type == "grooming":
        capability = "AND s.offers_grooming"
    elif service_type == "hostel":
        capability = "AND s.offers_hostel"
    elif service_type == "vet":
        capability = "AND s.offers_vet"
    elif service_type == "training":
        capability = "AND s.offers_training"
    elif service_type == "mating":
        capability = "AND s.offers_mating"

    if postgis_enabled(cur.connection):
        dist_sql = "ROUND((ST_Distance(s.geog, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography) / 1000.0 * 1.22)::numeric, 2) AS pg_dist"
    else:
        dist_sql = "NULL AS pg_dist"

    cur.execute(
        f"""
        SELECT s.id, s.name, s.slug, s.locality, s.city, s.address, s.pincode,
               s.phone, s.image_url, s.rating, s.review_count, s.status,
               s.latitude, s.longitude, s.max_delivery_km, s.free_delivery_above_inr,
               s.offers_products, s.offers_grooming, s.offers_hostel, s.offers_vet, s.offers_training, s.offers_mating,
               {dist_sql}
        FROM shops s
        WHERE s.status = 'approved' {capability}
        """,
        (lng, lat) if postgis_enabled(cur.connection) else (),
    )
    shops = cur.fetchall()

    enriched = []
    for s in shops:
        res = check_serviceability(cur, s, lat, lng, pincode)
        item = dict(s)
        item.pop("pg_dist", None)
        item["distance_km"] = float(s["pg_dist"]) if s.get("pg_dist") is not None else res["distance_km"]
        item["serviceability"] = res
        item["deliverable"] = res["deliverable"]
        item["delivery"] = {
            "can_deliver": res["deliverable"],
            "distance_km": res["distance_km"],
            "delivery_charge_inr": res["delivery_fee_inr"],
            "estimated_time": res["estimated_time"],
            "reason": res["reason"],
            "min_order_inr": res.get("min_order_inr", 0),
            "delivery_mode": res.get("delivery_mode"),
        }
        enriched.append(item)

    enriched.sort(key=lambda x: (not x["deliverable"], x["distance_km"]))
    return enriched
