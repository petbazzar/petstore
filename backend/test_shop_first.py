"""Shop-first experience — pure tests for the P2 offer ranking and P5 coupon
services. No database needed."""

import unittest
from datetime import datetime, timedelta, timezone

from app.services.offer_ranking import offer_rank_key, rank_offers
from app.services.coupons import coupon_discount, coupon_error, normalize_code


def _offer(shop_id, distance=2.0, price=100.0, fee=40.0, stock=5, can_deliver=True, rating=4.5):
    return {
        "shop_id": shop_id,
        "distance_km": distance,
        "price_inr": price,
        "stock_qty": stock,
        "rating": rating,
        "delivery": {"can_deliver": can_deliver, "delivery_charge_inr": fee},
    }


class OfferRankingTests(unittest.TestCase):
    def test_price_is_last_not_first(self):
        cheap_far = _offer(1, distance=9.0, price=90.0, fee=0.0)
        near_pricier = _offer(2, distance=1.0, price=120.0, fee=40.0)
        ranked = rank_offers([cheap_far, near_pricier])
        self.assertEqual(ranked[0]["shop_id"], 2)

    def test_undeliverable_shops_rank_below_deliverable(self):
        undeliverable_close = _offer(1, distance=0.5, can_deliver=False)
        deliverable_far = _offer(2, distance=8.0)
        ranked = rank_offers([undeliverable_close, deliverable_far])
        self.assertEqual(ranked[0]["shop_id"], 2)

    def test_out_of_stock_below_in_stock(self):
        oos_near = _offer(1, distance=0.5, stock=0)
        stocked_far = _offer(2, distance=8.0)
        ranked = rank_offers([oos_near, stocked_far])
        self.assertEqual(ranked[0]["shop_id"], 2)

    def test_preferred_shop_wins(self):
        preferred_far = _offer(7, distance=9.0, price=200.0)
        cheap_near = _offer(2, distance=0.5, price=90.0)
        ranked = rank_offers([cheap_near, preferred_far], preferred_shop_id=7)
        self.assertEqual(ranked[0]["shop_id"], 7)

    def test_preferred_none_keeps_distance_order(self):
        ranked = rank_offers([_offer(1, distance=5.0), _offer(2, distance=1.0)])
        self.assertEqual(ranked[0]["shop_id"], 2)

    def test_rating_breaks_distance_tie_before_price(self):
        better_rated = _offer(1, distance=2.0, price=150.0, rating=4.9)
        cheaper_same_km = _offer(2, distance=2.0, price=100.0, rating=4.0)
        ranked = rank_offers([cheaper_same_km, better_rated])
        self.assertEqual(ranked[0]["shop_id"], 1)

    def test_landed_cost_final_tiebreak(self):
        a = _offer(1, distance=2.0, price=100.0, fee=50.0)
        b = _offer(2, distance=2.0, price=120.0, fee=10.0)
        ranked = rank_offers([a, b])
        self.assertEqual(ranked[0]["shop_id"], 2)


class CouponMathTests(unittest.TestCase):
    def _coupon(self, **kw):
        base = {
            "kind": "percent", "percent": 10, "value_inr": None,
            "max_discount_inr": None, "min_order_inr": 0,
            "active": True, "valid_from": None, "valid_until": None,
        }
        base.update(kw)
        return base

    def test_normalize_code(self):
        self.assertEqual(normalize_code(" festive-10!! "), "FESTIVE-10")
        self.assertEqual(normalize_code(None), "")

    def test_percent_discount(self):
        self.assertEqual(coupon_discount(self._coupon(percent=20), 1000), 200.0)

    def test_percent_capped(self):
        c = self._coupon(percent=50, max_discount_inr=100)
        self.assertEqual(coupon_discount(c, 1000), 100.0)

    def test_flat_discount(self):
        self.assertEqual(coupon_discount(self._coupon(kind="flat", value_inr=75), 500), 75.0)

    def test_discount_never_exceeds_subtotal(self):
        self.assertEqual(coupon_discount(self._coupon(kind="flat", value_inr=500), 300), 300.0)

    def test_inactive_coupon_rejected(self):
        self.assertIsNotNone(coupon_error(self._coupon(active=False), 500))

    def test_missing_coupon_rejected(self):
        self.assertIsNotNone(coupon_error(None, 500))

    def test_min_order_enforced(self):
        c = self._coupon(min_order_inr=499)
        self.assertIsNotNone(coupon_error(c, 400))
        self.assertIsNone(coupon_error(c, 500))

    def test_validity_window(self):
        now = datetime.now(timezone.utc)
        future = self._coupon(valid_from=now + timedelta(days=1))
        self.assertIsNotNone(coupon_error(future, 500, now))
        expired = self._coupon(valid_until=now - timedelta(days=1))
        self.assertIsNotNone(coupon_error(expired, 500, now))
        live = self._coupon(valid_from=now - timedelta(days=1), valid_until=now + timedelta(days=1))
        self.assertIsNone(coupon_error(live, 500, now))

    def test_valid_coupon_no_error(self):
        self.assertIsNone(coupon_error(self._coupon(), 500))


if __name__ == "__main__":
    unittest.main()
