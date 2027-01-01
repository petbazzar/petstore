import unittest

from app.services.product_facets import (
    derive_facets,
    pack_size_bands,
    pack_size_case_sql,
    pack_size_predicate,
)


class DeriveFacetsTests(unittest.TestCase):
    def derive(self, name="", tags=None, specs=None, category=""):
        return derive_facets(name, tags or [], specs or {}, category)

    def test_puppy_food_life_stage(self):
        f = self.derive(
            "Royal Canin Mini Puppy Dry Dog Food",
            tags=["Puppy Essential", "Immunity Boost"],
            specs={"Life Stage": "Puppy"},
            category="dog-food",
        )
        self.assertEqual(f["life_stage"], {"puppy"})

    def test_adult_senior_conflict_resolves_by_specs(self):
        f = self.derive(
            "Senior Care Adult Dog Formula",
            specs={"Life Stage": "Senior"},
        )
        self.assertEqual(f["life_stage"], {"senior"})

    def test_adult_kept_when_no_senior_spec(self):
        f = self.derive("Adult Dog Complete Food", specs={"Life Stage": "Adult"})
        self.assertEqual(f["life_stage"], {"adult"})

    def test_breed_size_from_specs(self):
        f = self.derive(
            "Royal Canin Maxi Adult",
            tags=["Large Breed"],
            specs={"Breed Size": "Large"},
        )
        self.assertEqual(f["breed_size"], {"large"})

    def test_breed_size_maxi_in_name(self):
        f = self.derive("Royal Canin Maxi Starter")
        self.assertIn("large", f["breed_size"])

    def test_special_diet_grain_free(self):
        f = self.derive(
            "Farmina N&D Grain Free Herring Cat Food",
            tags=["Grain-Free", "96% Animal Protein"],
        )
        self.assertIn("grain-free", f["special_diet"])
        self.assertIn("high-protein", f["special_diet"])

    def test_vet_diet_prescription(self):
        f = self.derive(
            "Royal Canin Veterinary Diet Hypoallergenic",
            tags=["Vet Diet", "Prescription", "Hypoallergenic"],
            specs={"Diet Type": "Vet Diet"},
        )
        self.assertIn("vet-diet", f["special_diet"])
        self.assertIn("hypoallergenic", f["special_diet"])

    def test_concern_tick_flea(self):
        f = self.derive(
            "Frontline Plus Spot-On Flea & Tick Treatment",
            tags=["Tick & Flea", "Vet Recommended"],
            specs={"Use": "Flea & tick control"},
        )
        self.assertIn("tick-flea", f["concern"])

    def test_concern_dental_and_joint(self):
        f = self.derive(
            "Dental Chew Bone with Calcium",
            tags=["Dental Care", "Calcium Rich"],
        )
        self.assertIn("dental", f["concern"])
        self.assertIn("joint", f["concern"])

    def test_concern_hairball_cat(self):
        f = self.derive(
            "Whiskas Hairball Control Tuna Adult Cat Food",
            tags=["Hairball Control"],
            category="cat-food",
        )
        self.assertIn("hairball", f["concern"])

    def test_special_diet_sterilised(self):
        f = self.derive("Royal Canin Sterilised 37 Cat Food", category="cat-food")
        self.assertIn("sterilised", f["special_diet"])

    def test_special_diet_sterilised_neutered_variant(self):
        f = self.derive("Neutered Adult Maintenance", tags=["For neutered cats"])
        self.assertIn("sterilised", f["special_diet"])

    def test_special_diet_indoor(self):
        f = self.derive("Royal Canin Indoor 27 Cat Food", category="cat-food")
        self.assertIn("indoor", f["special_diet"])

    def test_no_facets_for_generic_product(self):
        f = self.derive("Generic Rope Toy", tags=["Durable"])
        self.assertTrue(all(not v for v in f.values()))

    def test_output_shape_has_all_types(self):
        f = self.derive("x")
        self.assertEqual(set(f.keys()), {"life_stage", "breed_size", "special_diet", "concern"})


class PackSizeTests(unittest.TestCase):
    def test_bands_are_ordered_and_cover_range(self):
        bands = pack_size_bands()
        self.assertEqual([b["band"] for b in bands], ["u1", "1_3", "3_10", "10plus"])
        self.assertEqual(bands[0]["min_g"], 0)
        self.assertIsNone(bands[-1]["max_g"])

    def test_predicate_single_band(self):
        sql = pack_size_predicate(["1_3"])
        self.assertEqual(sql, "(pv.weight_grams >= 1000 AND pv.weight_grams < 3000)")

    def test_predicate_multi_band_or(self):
        sql = pack_size_predicate(["u1", "10plus"])
        self.assertIn("OR", sql)
        self.assertIn("pv.weight_grams >= 0", sql)
        self.assertIn("pv.weight_grams >= 10000", sql)

    def test_predicate_unknown_band_yields_empty(self):
        self.assertEqual(pack_size_predicate(["bogus"]), "")
        self.assertEqual(pack_size_predicate([]), "")

    def test_case_sql_covers_all_bands(self):
        sql = pack_size_case_sql()
        for band in ("u1", "1_3", "3_10", "10plus"):
            self.assertIn(f"'{band}'", sql)


if __name__ == "__main__":
    unittest.main()
