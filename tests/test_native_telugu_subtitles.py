import unittest

from app import centered_preserve_script, wrap_preserve_script
from storyboard_engine import StoryboardRequest, _normalise


class FakeDraw:
    def __init__(self):
        self.drawn = []

    def textbbox(self, xy, text, font):
        return (0, 0, len(text) * 20, 40)

    def text(self, xy, text, font, fill):
        self.drawn.append((xy, text, fill))


class NativeTeluguSubtitleTests(unittest.TestCase):
    def test_wrap_preserves_telugu_script(self):
        draw = FakeDraw()
        text = "మీ వ్యాపారాన్ని పరిచయం చేయండి"
        lines = wrap_preserve_script(draw, text, object(), width=150, limit=4)
        self.assertTrue(lines)
        self.assertIn("మీ", " ".join(lines))
        self.assertTrue(any(any("\\u0c00" <= ch <= "\\u0c7f" for ch in line) for line in lines))

    def test_centered_caption_draws_native_text(self):
        draw = FakeDraw()
        text = "మీ క్యాటలాగ్ ప్రారంభించండి"
        centered_preserve_script(draw, text, 500, object(), "white", width=850)
        self.assertTrue(draw.drawn)
        self.assertEqual(" ".join(item[1] for item in draw.drawn), text)

    def test_storyboard_normalisation_keeps_valid_native_caption(self):
        scenes = []
        for kind in ("hook", "problem", "solution", "benefit", "cta"):
            scenes.append({
                "type": kind,
                "duration_seconds": 10,
                "dialogue_te": "Mee business ni parichayam cheyyandi",
                "dialogue_voice_te": "మీ వ్యాపారాన్ని పరిచయం చేయండి",
                "subtitle_te": "Mee business",
                "subtitle_native_te": "మీ వ్యాపారం",
                "board": {"headline": "Mee business", "elements": []},
            })
        request = StoryboardRequest(
            business_name="Mana Digital Solutions",
            reel_length_seconds=50,
        )
        result = _normalise({"scenes": scenes}, request)
        self.assertEqual(result["scenes"][0]["subtitle_native_te"], "మీ వ్యాపారం")

    def test_storyboard_normalisation_rejects_non_telugu_native_caption(self):
        scenes = []
        for kind in ("hook", "problem", "solution", "benefit", "cta"):
            scenes.append({
                "type": kind,
                "duration_seconds": 10,
                "dialogue_te": "Mee business ni parichayam cheyyandi",
                "dialogue_voice_te": "మీ వ్యాపారాన్ని పరిచయం చేయండి",
                "subtitle_te": "Mee business",
                "subtitle_native_te": "not Telugu",
                "board": {"headline": "Mee business", "elements": []},
            })
        request = StoryboardRequest(
            business_name="Mana Digital Solutions",
            reel_length_seconds=50,
        )
        result = _normalise({"scenes": scenes}, request)
        self.assertEqual(result["scenes"][0]["subtitle_native_te"], "")


if __name__ == "__main__":
    unittest.main()
