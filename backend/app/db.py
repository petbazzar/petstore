import math
import threading
from contextlib import contextmanager
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from app.config import DATABASE_URL

_pool_lock = threading.Lock()
_pool: ConnectionPool | None = None


def _get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = ConnectionPool(
                    conninfo=DATABASE_URL,
                    min_size=1,
                    max_size=10,
                    timeout=15,
                    max_idle=300,
                    kwargs={"row_factory": dict_row, "prepare_threshold": None},
                    open=True,
                )
    return _pool


@contextmanager
def get_db():
    with _get_pool().connection() as conn:
        yield conn


def calc_distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Haversine distance in km (with 1.22 road-routing factor for realistic urban Madurai distance)."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    straight_km = 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(straight_km * 1.22, 2)


def compute_delivery_quote(distance_km: float, max_delivery_km: float, free_above_inr: float, slabs: list[dict], order_subtotal: float = 0.0) -> dict:
    """Evaluate shop-defined distance-based delivery slabs."""
    if distance_km > float(max_delivery_km):
        return {
            "can_deliver": False,
            "distance_km": distance_km,
            "delivery_charge_inr": None,
            "estimated_time": "Store pickup only (beyond delivery radius)",
            "max_delivery_km": float(max_delivery_km),
        }

    matched_slab = None
    sorted_slabs = sorted(slabs, key=lambda s: float(s["min_km"]))
    for s in sorted_slabs:
        if float(s["min_km"]) <= distance_km <= float(s["max_km"]):
            matched_slab = s
            break
    if not matched_slab and sorted_slabs:
        matched_slab = sorted_slabs[-1]

    charge = float(matched_slab["charge_inr"]) if matched_slab else 40.0
    eta = matched_slab["estimated_time_label"] if matched_slab else "Same Day"

    if order_subtotal >= float(free_above_inr) and float(free_above_inr) > 0:
        charge = 0.0

    return {
        "can_deliver": True,
        "distance_km": distance_km,
        "delivery_charge_inr": charge,
        "estimated_time": eta,
        "max_delivery_km": float(max_delivery_km),
        "free_delivery_above_inr": float(free_above_inr),
    }
