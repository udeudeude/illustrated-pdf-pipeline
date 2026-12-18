"""Executable, offline regression tests for structurally tagged reading PDFs."""
import tempfile
import unittest
from pathlib import Path

import fitz
from PIL import Image

from accessible_export import validate_reader_spec, write_accessible_reader
from tagged_pdf import audit_tagged_reading_pdf, write_tagged_reading_pdf


class TaggedPDFTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.photo = self.root / "photo.jpg"
        Image.new("RGB", (300, 220), (70, 110, 130)).save(self.photo, quality=95)
        self.spec = {
            "title": "A documented object",
            "subtitle": "Actual photographic evidence",
            "language": "en-US",
            "accessible_reader": True,
            "tagged_pdf": True,
            "sections": [{
                "title": "A visual record",
                "body": "The full body remains selectable.\n\nA second paragraph.",
                "facts": ["A complete factual observation.", "Source preserved."],
                "image": {"alt_text": "A solid blue-gray rectangular photographic test image."},
            }],
        }
        self.metadata = {"sha256": "a" * 64, "caption": "Documented test photograph",
                         "credit": "Test photographer", "source": "https://example.org/photo"}
        self.credits = [{
            "caption": "Documented test photograph", "credits": ["Test photographer"],
            "chapters": [{"number": 1}], "rights_review_required": True,
            "licenses": [], "sources": ["https://example.org/photo"],
            "license_urls": [], "modifications": [],
        }]

    def make(self):
        html = write_accessible_reader(
            self.spec, [(self.photo, self.metadata)], self.credits,
            self.root / "book.pdf", self.root)
        target = self.root / "book-tagged.pdf"
        report = write_tagged_reading_pdf(
            html, target, [self.spec["sections"][0]["image"]["alt_text"]], "en-US")
        return html, target, report

    def test_builds_genuine_tagged_pdf_with_authored_figure_alternative(self):
        validate_reader_spec(self.spec)
        html, target, report = self.make()
        self.assertTrue(html.is_file())
        self.assertTrue(target.is_file())
        self.assertTrue(report["structurally_tagged"])
        self.assertGreaterEqual(report["heading_elements"], 2)
        self.assertEqual(report["semantic_figures"], 1)
        self.assertEqual(report["figure_alternatives"], 1)
        self.assertGreaterEqual(report["distinct_embedded_image_objects"], 1)
        self.assertFalse(report["pdf_ua_certified"])
        with fitz.open(str(target)) as doc:
            self.assertTrue(any("/Alt" in doc.xref_object(i)
                                for i in range(1, doc.xref_length())))
            self.assertIn("A visual record", "\n".join(page.get_text() for page in doc))
            self.assertGreaterEqual(len(doc.get_toc()), 2)
            self.assertFalse(any("Image sources and rights" in p.get_text() for p in doc))
            metadata_kind, metadata_ref = doc.xref_get_key(doc.pdf_catalog(), "Metadata")
            self.assertEqual(metadata_kind, "xref", "PDF/UA requires XMP metadata")
            xmp = doc.xref_stream(int(metadata_ref.split()[0]))
            self.assertIn(b'pdfuaid:part="1"', xmp,
                          "Generated PDF must declare the actual PDF/UA-1 candidate profile")

    def test_opt_in_preserves_tagged_source_appendix(self):
        html = write_accessible_reader(
            self.spec, [(self.photo, self.metadata)], self.credits,
            self.root / "book.pdf", self.root)
        target = self.root / "explicit-sources-tagged.pdf"
        report = write_tagged_reading_pdf(
            html, target, [self.spec["sections"][0]["image"]["alt_text"]],
            "en-US", include_source_page=True)
        self.assertGreaterEqual(report["heading_elements"], 3)
        with fitz.open(target) as doc:
            self.assertIn("Image sources and rights", " ".join(page.get_text() for page in doc))

    def test_requires_reader_and_correct_type_before_acquisition(self):
        self.spec["accessible_reader"] = False
        with self.assertRaisesRegex(ValueError, "tagged_pdf requires accessible_reader"):
            validate_reader_spec(self.spec)
        self.spec["accessible_reader"] = True
        self.spec["tagged_pdf"] = "yes"
        with self.assertRaisesRegex(ValueError, "tagged_pdf must be a boolean"):
            validate_reader_spec(self.spec)

    def test_fails_closed_if_existing_tagged_pdf_loses_figure_alt(self):
        _html, target, _report = self.make()
        with fitz.open(str(target)) as document:
            alt_xrefs = [i for i in range(1, document.xref_length())
                         if "/S /Figure" in document.xref_object(i)]
            self.assertEqual(len(alt_xrefs), 1)
            original = document.xref_object(alt_xrefs[0])
            document.update_object(alt_xrefs[0], original.replace("/Alt (", "/RemovedAlt ("))
            document.saveIncr()
        with self.assertRaisesRegex(RuntimeError, "lack alternative"):
            audit_tagged_reading_pdf(target, [
                self.spec["sections"][0]["image"]["alt_text"]], "en-US")

    def test_rejects_html_image_fetch_from_remote_url(self):
        html, target, _report = self.make()
        data = html.read_text()
        data = data.replace("reader-assets/", "https://example.invalid/photos/")
        html.write_text(data)
        with self.assertRaises(RuntimeError):
            write_tagged_reading_pdf(
                html, target, [self.spec["sections"][0]["image"]["alt_text"]], "en-US")


if __name__ == "__main__":
    unittest.main()
