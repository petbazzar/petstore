"""Offer ranking — how a variant's shop offers are ordered for the customer.

Shop-first spec P2: the default shop is chosen FOR the customer, not for a
price war. Shops compete on proximity, reliability and relationship — price is
deliberately the last tiebreaker so the list can't become a sticker-price
leaderboard.
"""

from typing import Optional


def offer_rank_key(offer: dict, preferred_shop_id: Optional[int] = None):
    delivery = offer.get("delivery") or {}
    rating = offer.get("rating")
    return (
        # 1. The customer's preferred shop always wins (P4 — inert until set)
        offer.get("shop_id") != preferred_shop_id if preferred_shop_id else False,
        # 2. Then shops that can actually fulfill (deliverable + in stock)
        not delivery.get("can_deliver"),
        (offer.get("stock_qty") or 0) <= 0,
        # 3. Then nearest — each shop naturally wins its own catchment
        offer.get("distance_km") if offer.get("distance_km") is not None else 9999,
        # 4. Then best-rated
        -(float(rating) if rating is not None else 0.0),
        # 5. Landed cost last — never first
        float(offer.get("price_inr") or 0) + float(delivery.get("delivery_charge_inr") or 0),
    )


def rank_offers(offers: list, preferred_shop_id: Optional[int] = None) -> list:
    return sorted(offers, key=lambda o: offer_rank_key(o, preferred_shop_id))


def prefer_shop(payload: dict, preferred_shop_id: Optional[int]) -> dict:
    """Re-rank every variant's offers in a product-detail payload with the
    customer's preferred shop first. Cached payloads stay user-agnostic — the
    preference re-sort happens after cache retrieval."""
    if not preferred_shop_id:
        return payload
    variants = []
    for v in payload.get("variants", []):
        v_copy = dict(v)
        v_copy["offers"] = rank_offers(v.get("offers") or [], preferred_shop_id)
        variants.append(v_copy)
    out = dict(payload)
    out["variants"] = variants
    return out
