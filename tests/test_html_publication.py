"""Source-to-PDF acceptance of image-rich, layout-faithful HTML output."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageDraw
import fitz
from scripts.html_publication import publish_html, safe_layout_path, prepare_html, deny_resources


class LayoutFaithfulPublicationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.layout = self.root / "color.html"
        self.mono = self.root / "mono.html"
        html = """<!doctype html><html><head><style>
        @page{size:letter;margin:0}
        .page{page-break-after:always;width:8.5in;min-height:11in}
        img{width:190px;height:160px;object-fit:contain}
        </style></head><body>
        <div class="page"><h1>Historical mechanical writing</h1><p>Overview research.</p></div>
        <div class="page"><h2>Inspection activities</h2>
        <figure><img src="{{photo_01}}"><figcaption>Letterpress</figcaption></figure>
        <figure><img src="{{photo_02}}"><figcaption>Typewriter</figcaption></figure>
        </div></body></html>"""
        self.layout.write_text(html)
        self.mono.write_text(html.replace("Historical mechanical writing",
                                          "Historical mechanical writing | print study"))
        self.spec = self.root / "request.json"
        self.request = {"type": "html_publication", "title": "Mechanical methods",
                        "output": "mechanical-methods.pdf",
                        "html_source": "layouts/test-color.html",
                        "black_ink_html_source": "layouts/test-mono.html",
                        "assets": [{"label": "Letterpress"}, {"label": "Typewriter"}]}
        self.spec.write_text(json.dumps(self.request))
        self.out = self.root / "out"
        self.out.mkdir()
        self.photos = []
        for i in (1, 2):
            fn = f"photo-{i:02d}.jpg"
            image = Image.new("RGB", (420, 320), (i*37, 96, 122))
            ImageDraw.Draw(image).rectangle([45, 60, 330, 260], fill=(20, i*40, 180))
            image.save(self.out / fn, format="JPEG")
            self.photos.append({"file": fn, "label": f"Photograph {i}",
                                "source": f"https://example.org/{i}"})
        (self.out / "image-sources.txt").write_text("Actual image metadata separate.")

    def tearDown(self):
        self.tmp.cleanup()

    def test_real_pdf_pair_with_visible_grayscale_images(self):
        with patch("scripts.html_publication.safe_layout_path", side_effect=[self.layout, self.mono]), patch(
                "scripts.html_publication.acquire", return_value=self.photos):
            result = publish_html(self.spec, self.out)
        self.assertEqual(len(result["publications"]), 2)
        for n in result["publications"]:
            with fitz.open(self.out / n) as doc:
                self.assertEqual(doc.page_count, 2)
                self.assertEqual(len(doc[1].get_image_info()), 2)
                self.assertGreater((self.out / n).stat().st_size, 5000)
                if n.endswith("-black-ink.pdf"):
                    for obj in doc[1].get_image_info(xrefs=True):
                        self.assertIn("/DeviceGray", doc.xref_object(obj["xref"]))

    def test_color_ink_in_black_edition_is_rejected(self):
        self.mono.write_text(self.mono.read_text().replace(
            "<h2>Inspection activities</h2>",
            '<h2 style="color:#bb0000">Inspection activities</h2>'))
        with patch("scripts.html_publication.safe_layout_path", side_effect=[self.layout, self.mono]), patch(
                "scripts.html_publication.acquire", return_value=self.photos):
            with self.assertRaisesRegex(RuntimeError, "colored text"):
                publish_html(self.spec, self.out)

    def test_remote_resource_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "forbidden"):
            deny_resources("https://example.org/remote-image.jpg")

    def test_image_marker_must_be_real_img(self):
        self.layout.write_text("<html><body><img src='https://example.com/test.png'></body></html>")
        photos = [dict(p, _full_path=str(self.out / p["file"])) for p in self.photos]
        with self.assertRaisesRegex(ValueError, "placeholders"):
            prepare_html(self.layout, photos, "Sample")

    def test_invalid_source_paths_rejected(self):
        for value in ("../../secrets.html", "/tmp/picture.html", "requests/example.json", "layouts/../evil.html"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                safe_layout_path(value)


if __name__ == "__main__":
    unittest.main()
