import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

import app


class BusinessBrandingTests(unittest.TestCase):
    def test_version_and_business_monograms(self):
        self.assertEqual(app.VERSION, "3.21.1")
        self.assertEqual(app._business_monogram("Siri Fashion Studio"), "SF")
        self.assertEqual(app._business_monogram("Mana Cafe"), "MC")
        self.assertEqual(app._business_monogram("Solo"), "SO")

    def test_cta_scene_renders_customer_business_name(self):
        canvas = Image.new("RGBA", (app.W, app.H), (12, 39, 72, 255))
        scene = {"type": "cta", "visual_prompt": "sarees boutique"}
        data = {
            "project": {
                "business_name": "Siri Fashion Studio",
                "business_type": "retail clothing boutique",
                "product_or_service": "Sarees and ethnic wear",
            },
            "branding": {"brand_color": "#8B4F7D"},
        }
        app.scene_art(canvas, scene, 4, (139, 79, 125), data)
        self.assertEqual(canvas.size, (1080, 1920))

    def test_full_scene_image_is_written(self):
        data = {
            "project": {
                "business_name": "Siri Fashion Studio",
                "product_or_service": "Sarees and ethnic wear",
            },
            "branding": {
                "brand_color": "#8B4F7D",
                "text_color": "#FFFFFF",
                "cta": "Visit our studio",
            },
        }
        scene = {
            "type": "cta",
            "duration_seconds": 10,
            "subtitle_te": "Visit Siri Fashion Studio",
            "dialogue_te": "Visit Siri Fashion Studio",
            "board": {
                "headline": "Your style, your choice",
                "elements": [{"text": "Sarees"}, {"text": "Ethnic wear"}],
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "scene.png"
            from unittest.mock import patch
            with patch.object(app, "_download_commons_photo", return_value=None):
                app.draw_scene(data, scene, 4, 5, output)
            self.assertTrue(output.exists())
            with Image.open(output) as image:
                self.assertEqual(image.size, (1080, 1920))
                self.assertEqual(image.mode, "RGB")


if __name__ == "__main__":
    unittest.main()
