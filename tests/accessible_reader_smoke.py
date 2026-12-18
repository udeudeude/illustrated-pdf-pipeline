"""Live-source companion integration using actual downloaded publication photographs."""
import json
import shutil
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publish
from scripts.verify_publication import main as verify


class ReaderImages(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images = []
        self.section_titles = 0
        self.notes = 0
    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "img":
            self.images.append(fields)
        if tag == "h2":
            self.section_titles += 1
        if tag == "li":
            self.notes += 1


out = Path("output")
sources = [(out / f"image_{n:02d}.jpg").resolve() for n in (1, 2)]
assert all(source.exists() for source in sources), "Real source-image files missing"
metadata = json.loads((out / "manifest.json").read_text())["images"]
spec = json.loads(Path("examples/radio-star-fountain.json").read_text())
spec.update(
    output="accessible-editorial.pdf",
    accessible_reader=True,
    tagged_pdf=True,
    language="en-US",
)
spec["sections"][0]["image"]["alt_text"] = (
    "Overhead product photograph of the Radio Star kit components, including "
    "a speaker, electronic boards and other radio and antenna supplies."
)
spec["sections"][1]["image"]["alt_text"] = (
    "Alfred Stieglitz's black-and-white photograph of Duchamp's porcelain "
    "urinal, titled Fountain, with the artist's signature on its side."
)

with tempfile.TemporaryDirectory(prefix="accessible-proof-") as temporary:
    root = Path(temporary)
    old_root, old_acquire = publish.ROOT, publish.acquire
    publish.ROOT = root
    def cached(item, index, rights_policy="review"):
        return sources[index - 1], dict(metadata[index - 1])
    publish.acquire = cached
    try:
        path = root / "spec.json"
        path.write_text(json.dumps(spec, indent=2))
        publish.publication(spec)
        proof = root / spec["output"]
        verify(proof, path, root / "manifest.json")
        reader = root / "accessible-editorial.html"
        parser = ReaderImages()
        markup = reader.read_text(encoding="utf-8")
        parser.feed(markup)
        assert len(parser.images) == 2, "Two meaningful source photos must be present"
        assert parser.section_titles == 3, "Two chapters and source register must be semantically headed"
        assert parser.notes >= len(spec["sections"]), "Contents links are missing"
        for image in parser.images:
            assert image["alt"].strip()
            file = (root / image["src"]).resolve()
            assert file.is_file() and file.is_relative_to(root.resolve())
            assert file.stat().st_size > 1000
        manifest = json.loads((root / "manifest.json").read_text())
        audit = json.loads((root / "accessibility_report.json").read_text())
        assert manifest["accessibility"]["semantic_html_companion"] == reader.name
        assert manifest["accessibility"]["tagged_pdf_verified"] is False
        assert manifest["accessibility"]["tagged_reading_pdf_structure_checked"] is True
        from scripts.semantic_order import audit_reading_order
        order = audit_reading_order(root / "accessible-editorial-tagged.pdf", spec)
        assert order["chapter_count"] == 2
        assert sum(ch["authored_notes_checked"] for ch in order["chapters"]) == 8
        tagged_file = root / "accessible-editorial-tagged.pdf"
        tagged_report = json.loads((root / "tagged_pdf_report.json").read_text())
        assert tagged_report["structurally_tagged"] is True
        assert tagged_report["figure_alternatives"] == 2
        assert tagged_report["pdf_ua_certified"] is False
        with fitz.open(tagged_file) as tagged_doc:
            assert len(tagged_doc) >= 3
            assert len(tagged_doc.get_toc()) >= 2
            assert not any("Image sources and rights" in p.get_text() for p in tagged_doc)
            assert len({img[0] for page in tagged_doc for img in page.get_images(full=True)}) >= 2
        assert audit["language"] == "en-US"
        assert audit["accessible_html_companion"] is True
        assert audit["tagged_structure_tree"] is False
        assert audit["pdf_ua_certified"] is False
        doc = fitz.open(proof)
        assert doc.page_count == 3
        assert len(doc.get_toc()) == 2
        assert len({im[0] for p in doc for im in p.get_images(full=True)}) == 2
        qa = out / "qa_accessible"
        qa.mkdir(parents=True, exist_ok=True)
        (qa / "semantic_order_audit.json").write_text(json.dumps(order, indent=2))
        for filename in (proof, reader, tagged_file, root / "tagged_pdf_report.json",
                         root / "accessibility_report.json", root / "manifest.json"):
            shutil.copy2(filename, qa / filename.name)
        shutil.copytree(root / "reader-assets", qa / "reader-assets", dirs_exist_ok=True)
        for page in root.glob("accessible-editorial*_page_*.png"):
            shutil.copy2(page, qa / page.name)
        print("ACCESSIBLE READER VERIFIED", len(doc), "PDF pages; 2 genuine local",
              "source images with authored alternatives; PDF remains untagged")
    finally:
        publish.ROOT, publish.acquire = old_root, old_acquire
