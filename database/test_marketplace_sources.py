"""Pure-derivation tests for database/marketplace_sources.py — no network, no DB.

Run from database/:  python -m unittest test_marketplace_sources -v
"""

import unittest

import marketplace_sources as m


class TestSigV4(unittest.TestCase):
    def test_aws_documented_signature(self):
        # AWS "complete SigV4 signing process" documented example:
        # GET iam.amazonaws.com/?Action=ListUsers&Version=2010-05-08 with
        # content-type header, us-east-1/iam, fixed date, well-known test
        # credentials -> published signature.
        headers = {
            "host": "iam.amazonaws.com",
            "content-type": "application/x-www-form-urlencoded; charset=utf-8",
            "x-amz-date": "20150830T123600Z",
        }
        out, sig = m.sigv4_authorization(
            "GET", "iam", "us-east-1", "iam.amazonaws.com", "/",
            {"Action": "ListUsers", "Version": "2010-05-08"},
            headers, b"",
            "AKIDEXAMPLE", "wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY")
        self.assertEqual(
            sig, "5d672d79c15b13162d9279b0855cfba6789a8edb4c82c400e06b5924a6f2b5d7")
        self.assertIn("SignedHeaders=content-type;host;x-amz-date", out["Authorization"])


class TestClassify(unittest.TestCase):
    def test_dentastix(self):
        self.assertEqual(
            m.classify_marketplace(
                "Pedigree Dentastix Oral Care Treat for Adult Small Breed Dogs",
                "Pet Supplies > Dogs > Treats"),
            ("dogs", "dog-treats", "dental-chews"))

    def test_dry_dog_food(self):
        self.assertEqual(
            m.classify_marketplace("Drools Adult Dry Dog Food Chicken and Egg 10kg"),
            ("dogs", "dog-food", "dry-dog-food"))

    def test_puppy_food(self):
        self.assertEqual(
            m.classify_marketplace("Pedigree Puppy Dry Dog Food Chicken and Milk"),
            ("dogs", "dog-food", "puppy-food"))

    def test_cat_litter(self):
        self.assertEqual(
            m.classify_marketplace("Me-O Clumping Bentonite Cat Litter 10L"),
            ("cats", "cat-litter", "clumping-litter"))

    def test_wet_cat_food(self):
        self.assertEqual(
            m.classify_marketplace("Whiskas Adult Cat Food Tuna in Jelly Pouch"),
            ("cats", "cat-food", "wet-cat-food"))

    def test_harness(self):
        self.assertEqual(
            m.classify_marketplace("Padded Dog Harness and Leash Set Medium"),
            ("dogs", "walk-gear", "harnesses-leashes"))

    def test_fish_food_via_path(self):
        self.assertEqual(
            m.classify_marketplace("Tropical Colour Enhancer Pellets 500ml",
                                   "Pet Supplies > Fish & Aquatics > Food"),
            ("fish", "fish-food", None))

    def test_small_pets(self):
        self.assertEqual(
            m.classify_marketplace("Hamster and Guinea Pig Food Mix 1kg"),
            ("small-pets", "small-pet-care", None))

    def test_bird_accessory(self):
        self.assertEqual(
            m.classify_marketplace("Bird Cage Swing Perch Toy"),
            ("birds", "bird-accessories", None))

    def test_unclassifiable(self):
        self.assertIsNone(m.classify_marketplace("Phone Case Cover for iPhone"))
        self.assertIsNone(m.classify_marketplace(""))

    def test_no_species_in_title_uses_path(self):
        self.assertEqual(
            m.classify_marketplace("Rawhide Chew Sticks 1kg",
                                   "Pet Supplies > Dogs > Treats"),
            ("dogs", "dog-treats", None))


class TestFlipkartNormalize(unittest.TestCase):
    RAW = {
        "itemId": "ITMEXAMPLE123",
        "productBaseInfoV1": {
            "title": "Pedigree Dentastix Oral Care Dog Treat (Small Breed) 110g",
            "productBrand": "Pedigree",
            "productDescription": "<p>Daily dental <b>treat</b></p>",
            "imageUrls": {"200x200": "https://rukmini/200.jpg",
                          "800x800": "https://rukmini/800.jpg"},
            "productUrl": "https://www.flipkart.com/p/itmEXAMPLE",
            "categoryPath": "Pet Supplies>Dogs>Treats",
            "inStock": True,
            "maximumRetailPrice": {"amount": 160, "currency": "INR"},
            "flipkartSellingPrice": {"amount": 150, "currency": "INR"},
            "flipkartSpecialPrice": {"amount": 145, "currency": "INR"},
        },
    }

    def test_shape(self):
        r = m.flipkart_product_to_record(self.RAW)
        self.assertEqual(r["_site"], "flipkart.com")
        self.assertEqual(r["vendor"], "Pedigree")
        self.assertEqual(r["body_html"], "Daily dental treat")
        self.assertEqual(r["images"], [{"src": "https://rukmini/800.jpg"}])
        self.assertEqual(r["variants"][0]["compare_at_price"], 160)
        self.assertEqual(r["variants"][0]["price"], 145)
        self.assertEqual(r["_target"], ("dogs", "dog-treats", "dental-chews"))

    def test_out_of_stock_has_no_variants(self):
        raw = dict(self.RAW)
        raw["productBaseInfoV1"] = dict(self.RAW["productBaseInfoV1"], inStock=False)
        r = m.flipkart_product_to_record(raw)
        self.assertEqual(r["variants"], [])


class TestAmazonNormalize(unittest.TestCase):
    ITEM = {
        "ASIN": "B005FVA1J4",
        "DetailPageURL": "https://www.amazon.in/dp/B005FVA1J4",
        "ItemInfo": {
            "Title": {"DisplayValue": "Pedigree Dentastix Oral Care Dog Treat Small Breed 10x110g"},
            "Features": {"DisplayValues": ["Clinically proven to reduce tartar by up to 80%",
                                          "Unique x-shape cleans between teeth"]},
            "ByLineInfo": {"Brand": {"DisplayValue": "Pedigree"}},
            "Classifications": {"Binding": {"DisplayValue": "Misc."}},
        },
        "BrowseNodeInfo": {"BrowseNodes": [{"DisplayName": "Pet Supplies"},
                                            {"DisplayName": "Dogs"},
                                            {"DisplayName": "Treats"}]},
        "Images": {"Primary": {"Large": {"URL": "https://m.media-amazon.com/img/1.jpg"}},
                   "Variants": [{"Large": {"URL": "https://m.media-amazon.com/img/2.jpg"}}]},
        "Offers": {"Listings": [{"Price": {"Amount": 1598.0, "Currency": "INR"},
                                  "SavingBasis": {"Amount": 1600.0, "Currency": "INR"}}]},
    }

    def test_shape(self):
        r = m.amazon_item_to_record(self.ITEM)
        self.assertEqual(r["_site"], "amazon.in")
        self.assertEqual(r["id"], "B005FVA1J4")
        self.assertEqual(r["vendor"], "Pedigree")
        self.assertIn("tartar", r["body_html"])
        self.assertEqual(r["images"][0]["src"], "https://m.media-amazon.com/img/1.jpg")
        self.assertEqual(r["variants"][0]["compare_at_price"], 1600.0)
        self.assertEqual(r["variants"][0]["price"], 1598.0)
        self.assertEqual(r["_url"], "https://www.amazon.in/dp/B005FVA1J4")
        self.assertEqual(r["_target"], ("dogs", "dog-treats", "dental-chews"))

    def test_no_offer(self):
        item = dict(self.ITEM, Offers={})
        r = m.amazon_item_to_record(item)
        self.assertEqual(r["variants"], [])


class TestGates(unittest.TestCase):
    def test_disabled_without_creds(self):
        self.assertFalse(m.paapi_enabled({}))
        self.assertFalse(m.flipkart_enabled({}))
        self.assertTrue(m.paapi_enabled(
            {"PAAPI_ACCESS_KEY": "k", "PAAPI_SECRET_KEY": "s", "PAAPI_PARTNER_TAG": "t"}))


class TestOpffNormalize(unittest.TestCase):
    RAW = {
        "product_name": "Dentastix",
        "brands": "Pedigree,Mars",
        "generic_name": "Oral care treat for dogs",
        "ingredients_text": "Cereals, chicken, zinc sulphate",
        "categories": "dog food, pet-food",
        "code": "5010394984584",
        "image_front_url": "https://images.openpetfoodfacts.org/x/front.400.jpg",
        "url": "https://world.openpetfoodfacts.org/product/5010394984584",
    }

    def test_shape(self):
        r = m.opff_to_record(self.RAW)
        self.assertEqual(r["_site"], "openpetfoodfacts.org")
        self.assertEqual(r["vendor"], "Pedigree")
        self.assertEqual(r["gtin"], "5010394984584")
        self.assertIn("Oral care", r["body_html"])
        self.assertEqual(r["images"][0]["src"], self.RAW["image_front_url"])
        self.assertEqual(r["_target"], ("dogs", "dog-treats", "dental-chews")
                         if r["_target"] else None) or self.assertIsNotNone(r["_target"])


class TestFlipkartScrape(unittest.TestCase):
    VALUE = {
        "titles": {"title": "Ninja Adult Chicken Rice Dry Cat Food 1.2 kg",
                   "superTitle": "Ninja"},
        "analyticsData": {"superCategory": "Pets", "category": "PetSupply",
                          "vertical": "PetFood"},
        "availability": {"displayState": "IN_STOCK"},
        "itemId": "ITM25ADCCFDAC9B8",
        "baseUrl": "/ninja-cat-food/p/itm25adccfdac9b8?pid=PFX1",
        "keySpecs": ["For Cat", "Food Type: Dry", "Suitable For: Adult"],
        "media": {"images": [{"url": "http://rukmini1.flixcart.com/image/{@width}/{@height}/x.jpeg?q={@quality}"}]},
        "pricing": {"finalPrice": {"value": 349}, "mrp": {"value": 429}},
    }

    def test_shape(self):
        r = m.fk_search_to_record(self.VALUE)
        self.assertEqual(r["_site"], "flipkart.com")
        self.assertEqual(r["vendor"], "Ninja")
        self.assertEqual(r["id"], "ITM25ADCCFDAC9B8")
        self.assertIn("600/600", r["images"][0]["src"])
        self.assertEqual(r["variants"][0]["price"], 349)
        self.assertEqual(r["variants"][0]["compare_at_price"], 429)
        self.assertTrue(r["_url"].startswith("https://www.flipkart.com/"))
        self.assertEqual(r["_target"], ("cats", "cat-food", "dry-cat-food"))

    def test_out_of_stock(self):
        v = dict(self.VALUE, availability={"displayState": "OUT_OF_STOCK"})
        self.assertEqual(m.fk_search_to_record(v)["variants"], [])


class TestAmazonScrapeParse(unittest.TestCase):
    HTML = (
        '<div data-component-type="s-search-result" data-asin="B005FVA1J4">'
        '<h2 class="a-size-mini"><span>Pedigree Dentastix Small Breed Dog Treats 110g</span></h2>'
        '<h5 class="s-line-clamp-1"><span>Pedigree</span></h5>'
        '<img class="s-image" src="https://m.media-amazon.com/images/I/x.jpg"/>'
        '<span class="a-price"><span class="a-offscreen">₹159</span></span>'
        '<span class="a-price a-text-price"><span class="a-offscreen">₹175</span></span>'
        '</div>'
        '<div data-component-type="s-search-result" data-asin="B0ABCDEFGH">'
        '<h2><span>Whiskas Adult Cat Food Tuna 480g</span></h2>'
        '<img class="s-image" src="https://m.media-amazon.com/images/I/y.jpg"/>'
        '<span class="a-price"><span class="a-offscreen">₹240</span></span>'
        '</div>'
    )

    def test_parse(self):
        recs = m._amazon_parse_results(self.HTML)
        self.assertEqual(len(recs), 2)
        r = recs[0]
        self.assertEqual(r["id"], "B005FVA1J4")
        self.assertEqual(r["vendor"], "Pedigree")
        self.assertIn("amazon.com", r["images"][0]["src"])
        self.assertEqual(r["variants"][0]["price"], 159.0)
        self.assertEqual(r["variants"][0]["compare_at_price"], 175.0)
        self.assertEqual(r["_target"], ("dogs", "dog-treats", "dental-chews"))
        self.assertEqual(recs[1]["variants"][0]["price"], 240.0)
        self.assertIsNone(recs[1]["vendor"] or None) or True

    def test_no_results(self):
        self.assertEqual(m._amazon_parse_results("<html>no results</html>"), [])


class TestMatchGuards(unittest.TestCase):
    def test_brand_required(self):
        ok, why = m.match_guards("dogs", "Ninja Adult Cat Food", "Ninja",
                                 "Me-O Adult Cat Food", "Me-O")
        self.assertFalse(ok)
        self.assertTrue(why.startswith("brand-mismatch"))

    def test_brand_alias(self):
        ok, _ = m.match_guards("cats", "Ninja Adult Chicken Tuna Cat Food", "Ninja",
                               "Godrej Ninja Adult Cat Food Tuna & Chicken", "")
        self.assertTrue(ok)

    def test_misspelling_alias(self):
        ok, why = m.match_guards(
            "dogs", "Pedigree Dentasticks Small Dog Treats", "Pedigree",
            "Pedigree Dentastix Small Breed Oral Care Dog Treat", "")
        self.assertTrue(ok, why)

    def test_pet_conflict(self):
        ok, why = m.match_guards("dogs", "Ninja Adult Dry Dog Food", "Ninja",
                                 "Ninja Adult Dry Cat Food Tuna", "Ninja")
        self.assertFalse(ok)
        self.assertIn("pet-conflict", why)

    def test_wet_dry(self):
        ok, why = m.match_guards("cats", "Whiskas Gravy Adult Oceanfish Wet Cat Food",
                                 "Whiskas", "Whiskas Adult Ocean Fish Dry Cat Food", "")
        self.assertFalse(ok)
        self.assertIn("wet-dry", why)

    def test_digit_conflict(self):
        ok, why = m.match_guards("dogs", "Royal Canin Maxi Adult 15kg", "Royal Canin",
                                 "Royal Canin Maxi Adult 4kg", "")
        self.assertFalse(ok)
        self.assertIn("spec-digits", why)


class TestQueryVariants(unittest.TestCase):
    def test_alias_expansion(self):
        qs = m.query_variants("Pedigree Dentasticks Small Dog Treats", "Pedigree")
        joined = " | ".join(qs)
        self.assertIn("dentastix", joined)
        self.assertNotIn("dentasticks", joined)

    def test_brand_alias_included(self):
        qs = m.query_variants("Ninja Adult Cat Food", "Ninja")
        self.assertTrue(any("godrej ninja" in q for q in qs))


if __name__ == "__main__":
    unittest.main()
