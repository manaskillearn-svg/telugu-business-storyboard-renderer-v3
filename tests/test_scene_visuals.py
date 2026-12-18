import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from app import draw_scene


class SceneVisualQualityTests(unittest.TestCase):
    def _render(self, kind, business_type):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / f"{kind}.png"
        data = {
            "project": {
                "business_name": "Demo Business",
                "business_type": business_type,
                "product_or_service": business_type,
            },
            "branding": {"brand_color": "#2878A8", "cta": "Contact us"},
        }
        scene = {
            "type": kind,
            "purpose": f"{kind} scene",
            "visual_prompt": f"A detailed {business_type} scene",
            "subtitle_te": "Demo caption",
            "subtitle_native_te": "మంచి సేవ",
            "board": {"headline": f"{kind.title()} moment", "elements": [{"text": business_type}]},
        }
        draw_scene(data, scene, 0, 5, path)
        self.assertTrue(path.exists())
        image = Image.open(path).convert("RGB")
        self.assertEqual(image.size, (1080, 1920))
        return image.copy()

    def test_business_categories_produce_distinct_artwork(self):
        food = self._render("solution", "restaurant food")
        education = self._render("solution", "education training")
        self.assertIsNotNone(ImageChops.difference(food, education).getbbox())

    def test_story_beats_produce_distinct_compositions(self):
        hook = self._render("hook", "retail shop")
        benefit = self._render("benefit", "retail shop")
        self.assertIsNotNone(ImageChops.difference(hook, benefit).getbbox())


if __name__ == "__main__":
    unittest.main()
