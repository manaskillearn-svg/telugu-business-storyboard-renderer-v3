import unittest
from app import _photo_query


class SceneVisualQualityTests(unittest.TestCase):
    def test_business_categories_select_distinct_photo_assets(self):
        data = {"project": {"business_type": "restaurant", "product_or_service": "food"}}
        food = _photo_query(data, {"type": "solution"})
        education = _photo_query({"project": {"business_type": "education", "product_or_service": "training"}}, {"type": "solution"})
        self.assertNotEqual(food, education)
        self.assertIn("photography", food)

    def test_story_beats_request_distinct_photographic_scenes(self):
        data = {"project": {"business_type": "retail shop", "product_or_service": "clothing"}}
        queries = [_photo_query(data, {"type": kind}) for kind in ("hook", "problem", "solution", "benefit", "cta")]
        self.assertEqual(len(set(queries)), 5)


if __name__ == "__main__":
    unittest.main()
