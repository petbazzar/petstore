import unittest

from fastapi import HTTPException

from app.routers.shop import (
    ServicePackageIn,
    ServicePackageUpdate,
    package_insert_values,
    validate_service_package_update,
)
from app.routers.storefront import resolve_booking_price
from app.services.service_pricing import (
    effective_from_price,
    normalize_price_bands,
    resolve_band,
)

BANDS = [
    {"label": "Medium (5 – 15 kg)", "min_kg": 5, "max_kg": 15, "price_inr": 249},
    {"label": "Small (below 5 kg)", "min_kg": 0, "max_kg": 5, "price_inr": 199},
    {"label": "Giant (above 40 kg)", "min_kg": 40, "max_kg": None, "price_inr": 799},
    {"label": "Large (15 – 25 kg)", "min_kg": 15, "max_kg": 25, "price_inr": 499},
    {"label": "XL (25 – 40 kg)", "min_kg": 25, "max_kg": 40, "price_inr": 699},
]

EXISTING_FLAT = {
    "service_type": "grooming",
    "variant_name": "Premium Spa",
    "pet_types": ["Dogs", "Cats"],
    "description": "",
    "price_inr": 999,
    "price_on_request": False,
    "pricing_mode": "flat",
    "price_bands": [],
    "duration_label": "",
    "is_active": True,
}


def expect_400(fn, *args):
    try:
        fn(*args)
    except HTTPException as exc:
        assert exc.status_code == 400, exc.status_code
        return
    except ValueError:
        return
    raise AssertionError("expected HTTP 400 / ValueError")


class NormalizeBandsTests(unittest.TestCase):
    def test_sorts_bands_by_ceiling(self):
        bands = normalize_price_bands(BANDS)
        self.assertEqual([b["label"] for b in bands], [
            "Small (below 5 kg)", "Medium (5 – 15 kg)", "Large (15 – 25 kg)",
            "XL (25 – 40 kg)", "Giant (above 40 kg)",
        ])

    def test_empty_returns_empty(self):
        self.assertEqual(normalize_price_bands([]), [])
        self.assertEqual(normalize_price_bands(None), [])

    def test_rejects_missing_label(self):
        with self.assertRaises(ValueError):
            normalize_price_bands([{"label": "", "min_kg": 0, "max_kg": 5, "price_inr": 100}])

    def test_rejects_zero_price(self):
        with self.assertRaises(ValueError):
            normalize_price_bands([{"label": "Small", "min_kg": 0, "max_kg": 5, "price_inr": 0}])

    def test_rejects_max_below_min(self):
        with self.assertRaises(ValueError):
            normalize_price_bands([{"label": "Bad", "min_kg": 10, "max_kg": 5, "price_inr": 100}])


class ResolveBandTests(unittest.TestCase):
    def test_boundary_values(self):
        # Ceilings are exclusive: [min, max) so "below 5" stops at exactly 5.
        self.assertEqual(resolve_band(BANDS, 5)["price_inr"], 249)   # 5 → Medium
        self.assertEqual(resolve_band(BANDS, 4.9)["price_inr"], 199)
        self.assertEqual(resolve_band(BANDS, 15)["price_inr"], 499)  # 15 → Large
        self.assertEqual(resolve_band(BANDS, 25)["price_inr"], 699)  # 25 → XL
        self.assertEqual(resolve_band(BANDS, 40)["price_inr"], 799)  # 40 → Giant

    def test_open_ended_top_band(self):
        self.assertEqual(resolve_band(BANDS, 60)["price_inr"], 799)

    def test_below_all_bands(self):
        low_only = [{"label": "Puppy", "min_kg": 1, "max_kg": 5, "price_inr": 100}]
        self.assertIsNone(resolve_band(low_only, 0.5))

    def test_unsorted_input_resolves(self):
        self.assertEqual(resolve_band(BANDS, 30)["price_inr"], 699)


class EffectiveFromPriceTests(unittest.TestCase):
    def test_weight_band_returns_min_band(self):
        self.assertEqual(effective_from_price("weight_band", 0, BANDS), 199)

    def test_weight_band_no_bands(self):
        self.assertIsNone(effective_from_price("weight_band", 0, []))

    def test_flat(self):
        self.assertEqual(effective_from_price("flat", 499, []), 499)

    def test_hourly(self):
        self.assertEqual(effective_from_price("hourly", 999, []), 999)


class PackageInsertValuesTests(unittest.TestCase):
    def test_weight_band_derives_from_price(self):
        body = ServicePackageIn(
            service_type="grooming", variant_name="Premium Bath",
            pricing_mode="weight_band", price_bands=BANDS,
        )
        mode, bands, price = package_insert_values(body)
        self.assertEqual(mode, "weight_band")
        self.assertEqual(price, 199)
        self.assertEqual(len(bands), 5)

    def test_weight_band_requires_bands(self):
        body = ServicePackageIn(service_type="grooming", variant_name="Bath", pricing_mode="weight_band")
        expect_400(package_insert_values, body)

    def test_flat_keeps_price(self):
        body = ServicePackageIn(service_type="grooming", variant_name="Nail Cut", price_inr=99)
        mode, bands, price = package_insert_values(body)
        self.assertEqual((mode, bands, price), ("flat", [], 99))

    def test_hourly_keeps_rate(self):
        body = ServicePackageIn(service_type="grooming", variant_name="DeShedding", pricing_mode="hourly", price_inr=999)
        mode, bands, price = package_insert_values(body)
        self.assertEqual((mode, bands, price), ("hourly", [], 999))

    def test_invalid_mode(self):
        body = ServicePackageIn(service_type="grooming", variant_name="X", pricing_mode="bogus")
        expect_400(package_insert_values, body)


class ValidateUpdatePricingTests(unittest.TestCase):
    def test_rejects_invalid_mode(self):
        expect_400(validate_service_package_update, ServicePackageUpdate(pricing_mode="bogus"), EXISTING_FLAT)

    def test_switch_to_weight_band_requires_bands(self):
        expect_400(
            validate_service_package_update,
            ServicePackageUpdate(pricing_mode="weight_band"),
            EXISTING_FLAT,
        )

    def test_switch_to_weight_band_with_bands_ok(self):
        validate_service_package_update(
            ServicePackageUpdate(pricing_mode="weight_band", price_bands=BANDS),
            EXISTING_FLAT,
        )

    def test_band_validation_propagates(self):
        expect_400(
            validate_service_package_update,
            ServicePackageUpdate(pricing_mode="weight_band", price_bands=[{"label": "S", "min_kg": 0, "max_kg": 5, "price_inr": 0}]),
            EXISTING_FLAT,
        )

    def test_weight_band_existing_still_requires_bands(self):
        banded = {**EXISTING_FLAT, "pricing_mode": "weight_band", "price_bands": []}
        expect_400(validate_service_package_update, ServicePackageUpdate(variant_name="New"), banded)


class ResolveBookingPriceTests(unittest.TestCase):
    def pkg(self, **kw):
        base = {"price_inr": 199, "pricing_mode": "flat", "price_bands": []}
        base.update(kw)
        return base

    def test_flat(self):
        price, label = resolve_booking_price(self.pkg(price_inr=499), None)
        self.assertEqual((price, label), (499.0, ""))

    def test_weight_band_resolves(self):
        pkg = self.pkg(pricing_mode="weight_band", price_bands=BANDS)
        price, label = resolve_booking_price(pkg, 12)
        self.assertEqual((price, label), (249.0, "Medium (5 – 15 kg)"))

    def test_weight_band_requires_weight(self):
        pkg = self.pkg(pricing_mode="weight_band", price_bands=BANDS)
        expect_400(resolve_booking_price, pkg, None)
        expect_400(resolve_booking_price, pkg, 0)

    def test_weight_band_out_of_range(self):
        pkg = self.pkg(pricing_mode="weight_band", price_bands=[{"label": "S", "min_kg": 0, "max_kg": 5, "price_inr": 100}])
        expect_400(resolve_booking_price, pkg, 50)

    def test_hourly_returns_rate(self):
        price, label = resolve_booking_price(self.pkg(pricing_mode="hourly", price_inr=999), None)
        self.assertEqual((price, label), (999.0, "per hour"))


if __name__ == "__main__":
    unittest.main()
