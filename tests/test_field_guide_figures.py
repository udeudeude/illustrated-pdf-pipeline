"""Regression: a requested figure must appear beside the real activity, not only on the cover."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import fitz
from scripts.publish_illustrated_guide import publish


class ActivityFigureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.output = self.root / "out"
        self.output.mkdir()
        self.pictures = []
        for i in (1, 2):
            filename = f"photo-{i:02d}.jpg"
            img = Image.new("RGB", (460, 380), (50+i*30, 90+i*35, 170-i*25))
            img.save(self.output / filename)
            self.pictures.append({"file": filename, "label": f"Real test photo {i}",
                                  "source": f"https://example.org/{i}"})
        self.spec = {
            "title": "Field study of scientific instruments",
            "type": "illustrated_field_guide", "output": "research-guide.pdf",
            "assets": [{"label": "source one", "image": {"url": "https://example.org/1"}},
                       {"label": "source two", "image": {"url": "https://example.org/2"}}],
            "activities": [
                {"title": "First physical assembly", "result": "Assemble an instrument.",
                 "start": ["Identify parts", "Verify assembly"], "figure": 0},
                {"title": "Second physical assembly", "result": "Inspect the device.",
                 "start": ["Power it on", "Record measurements"], "figure": 1}
            ]
        }
        self.path = self.root / "source.json"

    def tearDown(self):
        self.tmp.cleanup()

    def run_publish(self):
        self.path.write_text(json.dumps(self.spec))
        with patch("scripts.publish_illustrated_guide.acquire", return_value=self.pictures):
            return publish(self.path, self.output)

    def test_requested_activity_photos_are_visible_on_activity_page(self):
        audit = self.run_publish()
        self.assertEqual(audit["activities_with_photos"], [1, 2])
        self.assertEqual(audit["illustrated_activity_pages"], [2])
        with fitz.open(self.output / "research-guide.pdf") as doc:
            self.assertEqual(len(doc), 2)
            self.assertEqual(len(doc[1].get_image_info()), 2)

    def test_out_of_range_figure_is_rejected(self):
        self.spec["activities"][1]["figure"] = 2
        with self.assertRaisesRegex(ValueError, "invalid photographic figure"):
            self.run_publish()

    def test_long_activity_does_not_hide_photo(self):
        self.spec["activities"][0]["start"] = [
            "Perform extended procedure step " + str(i) + " with extra words"
            for i in range(90)
        ]
        with self.assertRaisesRegex(ValueError, "too little space|overflows"):
            self.run_publish()


if __name__ == "__main__":
    unittest.main()
