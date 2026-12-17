"""Offline tests of semantic companion, image custody and honest PDF audit."""
import hashlib
import json
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image
from reportlab.pdfgen import canvas

from accessible_export import (
    declare_pdf_language, pdf_accessibility_audit,
    validate_reader_spec, write_accessible_reader,
)


class ReaderParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.images = []
        self.links = []
    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        self.tags.append((tag, attributes))
        if tag == "img":
            self.images.append(attributes)
        if tag == "a":
            self.links.append(attributes)


class AccessibleReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.photo = self.root / "photo.jpg"
        pixels = Image.new("RGB", (320, 240), (100, 145, 120))
        pixels.save(self.photo, quality=94)
        self.spec = {
            "title": 'Object study <with meaning> & context',
            "subtitle": "Descriptive example & typographic proof",
            "language": "en-US",
            "accessible_reader": True,
            "design": "reference",
            "sections": [
                {
                    "title": "An object <script>alert(1)</script>",
                    "eyebrow": "DOCUMENTARY RECORD",
                    "body": "First paragraph.\n\nSecond paragraph, preserving & and <br> literally.",
                    "image": {
                        "alt_text": "A green-toned rectangular source photograph with an even surface."
                    },
                    "facts": ["One complete note & source.", "Second <strong>literal</strong> note."],
                },
                {
                    "title": "A second chapter",
                    "body": "A different body.",
                    "image": {"alt_text": "The same photograph is used again as a documented source."},
                    "facts": [],
                },
            ],
        }
        self.asset_meta = {
            "caption": "Original photograph",
            "credit": "Documentary photographer",
            "source": "https://example.org/image",
            "sha256": "a" * 64,
        }
        self.credits = [
            {
                "caption": "Original photograph",
                "credits": ["Documentary photographer"],
                "chapters": [{"number": 1}, {"number": 2}],
                "rights_review_required": True,
                "licenses": [],
                "sources": ["https://example.org/image"],
                "license_urls": [],
                "modifications": [],
            }
        ]
        self.pdf_path = self.root / "book.pdf"

    def reader(self):
        assets = [(self.photo, dict(self.asset_meta)) for _ in self.spec["sections"]]
        file = write_accessible_reader(self.spec, assets, self.credits,
                                       self.pdf_path, self.root)
        return file, ReaderParser()

    def test_missing_alt_fails_before_download(self):
        del self.spec["sections"][1]["image"]["alt_text"]
        with self.assertRaisesRegex(ValueError, "Chapter 2.*alt_text"):
            validate_reader_spec(self.spec)

    def test_language_validation_and_flag(self):
        self.spec["language"] = 'en-US) /OpenAction'
        with self.assertRaisesRegex(ValueError, "language"):
            validate_reader_spec(self.spec)
        self.spec["language"] = "fr-CA"
        self.assertEqual(validate_reader_spec(self.spec), "fr-CA")
        self.spec["accessible_reader"] = "yes"
        with self.assertRaisesRegex(ValueError, "boolean"):
            validate_reader_spec(self.spec)

    def test_semantic_structure_all_source_text_and_escaped_html(self):
        file, parser = self.reader()
        markup = file.read_text(encoding="utf-8")
        parser.feed(markup)
        self.assertTrue(markup.startswith("<!doctype html>"))
        self.assertIn('<html lang="en-US">', markup)
        self.assertEqual(len([tag for tag, _ in parser.tags if tag == "h1"]), 1)
        self.assertEqual(len([tag for tag, _ in parser.tags if tag == "h2"]), 3)
        self.assertEqual(len([tag for tag, _ in parser.tags if tag == "article"]), 3)
        self.assertEqual(len(parser.images), 2)
        self.assertTrue(all(img.get("alt") for img in parser.images))
        self.assertIn("First paragraph.", markup)
        self.assertIn("Second paragraph, preserving &amp; and &lt;br&gt; literally.", markup)
        self.assertIn("One complete note &amp; source.", markup)
        self.assertIn("Second &lt;strong&gt;literal&lt;/strong&gt; note.", markup)
        self.assertNotIn("<script>", markup)
        self.assertNotIn("<strong>literal</strong>", markup)
        self.assertIn("Rights review required.", markup)
        self.assertIn('href="#main"', markup)
        self.assertIn('href="#chapter-2"', markup)

    def test_actual_offline_jpeg_bytes_deduplicated(self):
        file, parser = self.reader()
        parser.feed(file.read_text())
        self.assertEqual(parser.images[0]["src"], parser.images[1]["src"])
        stored = self.root / parser.images[0]["src"]
        self.assertTrue(stored.is_file())
        self.assertEqual(hashlib.sha256(stored.read_bytes()).hexdigest(),
                         hashlib.sha256(self.photo.read_bytes()).hexdigest())
        self.assertEqual(len(list((self.root / "reader-assets").glob("*.jpg"))), 1)
        self.assertEqual(parser.images[0]["width"], "320")
        self.assertEqual(parser.images[0]["height"], "240")
        self.assertFalse(any(str(x).startswith("https:") for x in [
            img["src"] for img in parser.images
        ]), "Images must load without internet")

    def test_untrusted_external_link_is_not_live(self):
        self.asset_meta["source"] = 'javascript:alert("bad")'
        self.credits[0]["sources"] = ['javascript:alert("bad")']
        file, parser = self.reader()
        parser.feed(file.read_text())
        self.assertTrue(all(not link.get("href", "").startswith("javascript:")
                            for link in parser.links))

    def test_report_observes_untagged_pdf_and_language(self):
        doc = canvas.Canvas(str(self.pdf_path))
        doc.setTitle(self.spec["title"])
        doc.drawString(80, 600, "Searchable text and source context")
        doc.bookmarkPage("chapter1")
        doc.addOutlineEntry("Chapter", "chapter1")
        doc.drawImage(str(self.photo), 80, 320, width=190, height=160)
        doc.showPage()
        doc.save()
        declare_pdf_language(self.pdf_path, "en-US")
        data = pdf_accessibility_audit(self.pdf_path, reader_available=True)
        self.assertEqual(data["language"], "en-US")
        self.assertEqual(data["selectable_text_pages"], 1)
        self.assertEqual(data["pages_with_photographs"], 1)
        self.assertEqual(data["bookmarks"], 1)
        self.assertFalse(data["tagged_structure_tree"])
        self.assertFalse(data["mark_info_declares_tagged"])
        self.assertFalse(data["pdf_ua_certified"])
        self.assertFalse(data["reading_order_independently_validated"])
        self.assertEqual(data["status"], "untagged_pdf_requires_semantic_tags")
        self.assertTrue(data["accessible_html_companion"])

    def test_reader_opt_out_does_not_generate_files(self):
        self.spec["accessible_reader"] = False
        self.assertIsNone(write_accessible_reader(
            self.spec, [], [], self.pdf_path, self.root
        ))
        self.assertFalse((self.root / "reader-assets").exists())


if __name__ == "__main__":
    unittest.main()
