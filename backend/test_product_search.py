import os
import unittest

from app.services.product_search import _vec_literal, product_search_text
from app.routers.storefront import _search_term_patterns


class SearchTermPatternsTests(unittest.TestCase):
    """Pure tests for the multi-term keyword matcher."""

    def test_multi_term_split(self):
        self.assertEqual(_search_term_patterns("royal canin maxi 10kg"),
                         ["%royal%", "%canin%", "%maxi%", "%10kg%"])

    def test_wildcards_escaped(self):
        self.assertEqual(_search_term_patterns("100% _x"), ["%100\\%%", "%\\_x%"])

    def test_blank_and_cap(self):
        self.assertEqual(_search_term_patterns("   "), [])
        self.assertEqual(len(_search_term_patterns(" ".join(f"t{i}" for i in range(12)))), 8)


class ProductSearchTextTests(unittest.TestCase):
    """Pure tests for the canonical text embedded per product."""

    def test_combines_fields(self):
        text = product_search_text({
            "name": "Royal Canin Maxi Adult",
            "brand_name": "Royal Canin",
            "category_name": "Dog Food",
            "subcategory_name": "Dry Dog Food",
            "tags": ["Adult", "Large Breed"],
            "description": "Complete nutrition for large dogs.",
        })
        self.assertIn("Royal Canin Maxi Adult", text)
        self.assertIn("Tags: Adult, Large Breed", text)
        self.assertIn("Complete nutrition", text)

    def test_missing_fields_ok(self):
        text = product_search_text({"name": "Solo Product"})
        self.assertEqual(text, "Solo Product")

    def test_description_truncated(self):
        text = product_search_text({"name": "N", "description": "x " * 1000})
        self.assertLess(len(text), 500)


class VecLiteralTests(unittest.TestCase):
    def test_format(self):
        self.assertEqual(_vec_literal([0.1, -0.25, 1.0]), "[0.100000,-0.250000,1.000000]")


@unittest.skipIf(os.getenv("EMBEDDING_TESTS") != "1", "set EMBEDDING_TESTS=1 to load the ONNX model")
class EmbeddingSmokeTests(unittest.TestCase):
    """Known-answer check that the model ranks a matching product above noise."""

    def test_semantic_ranking(self):
        import numpy as np
        from app.services.product_search import embed_texts

        query = "royal canin maxi 10kg"
        docs = [
            "Royal Canin Maxi Adult Dry Dog Food. Royal Canin. Dog Food. "
            "Tags: Adult, Large Breed. Complete nutrition for large adult dogs.",
            "Whiskas Hairball Control Tuna. Whiskas. Cat Food. Tags: Hairball Control.",
            "Me-O Clumping Cat Litter Lavender. Me-O. Cat Litter & Hygiene.",
        ]
        vecs = embed_texts([query] + docs)
        q = np.array(vecs[0])
        sims = [float(np.dot(np.array(v), q) / (np.linalg.norm(v) * np.linalg.norm(q))) for v in vecs[1:]]
        self.assertGreater(sims[0], 0.6)
        self.assertEqual(sims.index(max(sims)), 0)


if __name__ == "__main__":
    unittest.main()
