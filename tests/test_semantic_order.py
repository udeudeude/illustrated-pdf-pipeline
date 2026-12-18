"""Real PDF structure-tree order tests, including adversarial tag mutations."""
import json
import re
import tempfile
import unittest
from pathlib import Path

import fitz
from PIL import Image

from accessible_export import write_accessible_reader
from scripts.semantic_order import audit_reading_order
from tagged_pdf import write_tagged_reading_pdf


class SemanticOrderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.photo = self.root / "fixture.jpg"
        Image.new("RGB", (480, 360), (40, 90, 130)).save(self.photo)
        self.spec = {
            "title": "Tagged structure specimen",
            "subtitle": "A two-chapter source integrity proof",
            "language": "en-US", "accessible_reader": True, "tagged_pdf": True,
            "sections": [
                {"title": "First object", "body": "First paragraph stays here.\n\nSecond paragraph stays here.",
                 "facts": ["First source note is preserved.", "Second note is distinct."],
                 "image": {"alt_text": "Authored alternative for the first test photograph."}},
                {"title": "Second object", "body": "Second chapter has different evidence.",
                 "facts": ["Third source note stays with chapter two."],
                 "image": {"alt_text": "A second and distinct authored alternative."}},
            ],
        }
        assets = [
            (self.photo, {"caption": "Fixture photograph", "credit": "Test creator", "source": "https://example.org/fixture"})
            for _ in self.spec["sections"]
        ]
        records = [{
            "caption": "Fixture photograph", "credits": ["Test creator"],
            "chapters": [{"number": 1}, {"number": 2}],
            "rights_review_required": True, "licenses": [], "sources": ["https://example.org/fixture"],
            "license_urls": [], "modifications": [],
        }]
        html = write_accessible_reader(self.spec, assets, records, self.root / "original.pdf", self.root)
        self.target = self.root / "reading-tagged.pdf"
        write_tagged_reading_pdf(
            html, self.target, [s["image"]["alt_text"] for s in self.spec["sections"]], "en-US"
        )

    def test_real_tag_tree_matches_two_chapters_figures_paragraphs_notes(self):
        audit = audit_reading_order(self.target, self.spec)
        self.assertEqual(audit["chapter_count"], 2)
        self.assertTrue(audit["semantic_tag_order_passed"])
        self.assertTrue(audit["authored_text_preservation_passed"])
        self.assertEqual(sum(c["authored_notes_checked"] for c in audit["chapters"]), 3)
        self.assertEqual(sum(c["authored_paragraphs_checked"] for c in audit["chapters"]), 3)
        self.assertFalse(audit["human_screen_reader_review_passed"])
        self.assertIsNone(audit["source_register_heading_page"])

    def test_rejects_swapped_semantic_chapters_even_if_all_text_is_present(self):
        with fitz.open(self.target) as doc:
            struct = int(doc.xref_get_key(doc.pdf_catalog(), "StructTreeRoot")[1].split()[0])
            top = int(re.search(r"[0-9]+", doc.xref_get_key(struct, "K")[1]).group())
            original = doc.xref_object(top)
            match = re.search(r"/K\s*\[([^\]]+)\]", original)
            self.assertIsNotNone(match)
            refs = re.findall(r"\d+\s+\d+\s+R", match.group(1))
            self.assertEqual(len(refs), 3)
            new = original[:match.start(1)] + " ".join([refs[0], refs[2], refs[1]]) + original[match.end(1):]
            doc.update_object(top, new)
            doc.saveIncr()
        with self.assertRaisesRegex(ValueError, "headings .*order"):
            audit_reading_order(self.target, self.spec)

    def test_rejects_substituted_source_note(self):
        self.spec["sections"][0]["facts"][1] = "This line never appeared in the real PDF."
        with self.assertRaisesRegex(ValueError, "authored note missing"):
            audit_reading_order(self.target, self.spec)

    def test_rejects_figure_misassigned_to_another_chapter(self):
        with fitz.open(self.target) as doc:
            figures = [xref for xref in range(1, doc.xref_length())
                       if re.search(r"/S\s*/Figure\b", doc.xref_object(xref))]
            self.assertEqual(len(figures), 2)
            first = doc.xref_object(figures[0])
            second = doc.xref_object(figures[1])
            alt0 = self.spec["sections"][0]["image"]["alt_text"]
            alt1 = self.spec["sections"][1]["image"]["alt_text"]
            self.assertIn(alt0, first)
            self.assertIn(alt1, second)
            doc.update_object(figures[0], first.replace(alt0, alt1))
            doc.update_object(figures[1], second.replace(alt1, alt0))
            doc.saveIncr()
        with self.assertRaisesRegex(ValueError, "substituted or reordered figure"):
            audit_reading_order(self.target, self.spec)

    def test_rejects_pdf_without_real_tag_tree(self):
        bare = self.root / "bare.pdf"
        with fitz.open() as doc:
            page = doc.new_page()
            page.insert_text((60, 60), "Untaged is not accessible")
            doc.save(bare)
        with self.assertRaisesRegex(ValueError, "no real structure tree"):
            audit_reading_order(bare, self.spec)


if __name__ == "__main__":
    unittest.main()
