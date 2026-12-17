"""Museum layout integration: actual image bytes, long essay and complete object notes."""
import json
import shutil
import sys
import tempfile
from pathlib import Path
import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publish
from scripts.verify_publication import main as verify

base=Path("output")
original=json.loads((base/"manifest.json").read_text())
source_images=[(base/"image_01.jpg").resolve(),(base/"image_02.jpg").resolve()]
assert all(p.exists() for p in source_images)

with tempfile.TemporaryDirectory(prefix="illustrated-museum-") as temporary:
    root=Path(temporary)
    previous_root=publish.ROOT
    previous_acquire=publish.acquire
    publish.ROOT=root

    def cached_image(item,index,rights_policy="review"):
        return source_images[index-1],dict(original["images"][index-1])
    publish.acquire=cached_image
    try:
        facts=[f"Catalogued observation {i:02d} preserves its entire evidence record and correct index."
               for i in range(1,23)]
        sections=[
            {"title":"Antenna and Receiver","eyebrow":"OBJECT STUDY / RADIO",
             "body":("This exhibit places communication technology in a curatorial setting. "
                      "Components, assemblies and their documented sources deserve careful interpretation. ")*25,
             "facts":facts,"image":{"url":"https://example.org/museum-one","caption":"Fixture"}},
            {"title":"The Readymade","eyebrow":"OBJECT STUDY / ART",
             "body":"The photographic record supplies the exhibit's visual and historical context.",
             "facts":["One object and its context.","The image is credited."],
             "image":{"url":"https://example.org/museum-two","caption":"Fixture"}}
        ]
        spec={"title":"Object Studies","subtitle":"Two works under close examination",
              "design":"museum","edition":"screen","output":"museum.pdf",
              "sections":sections}
        specfile=root/"spec.json";specfile.write_text(json.dumps(spec))
        publish.publication(spec)
        doc=fitz.open(root/"museum.pdf")
        verify(root/"museum.pdf",specfile,root/"manifest.json")
        body=" ".join(p.get_text() for p in doc)
        assert len(doc)>=5, "Long museum text did not flow"
        assert len(doc)<=12, "Museum pagination is excessive"
        assert "READING ROOM" in body, "No museum continuation"
        assert "PLATE 01" in body, "Museum cover preview absent"
        assert "OBJECT / CONTEXT" in body, "Museum first page absent"
        assert all(f"Catalogued observation {i:02d}" in body for i in range(1,23))
        assert len(doc.get_toc())==2
        museum_second=doc.get_toc()[1][2]-1
        assert "Readymade" in doc[museum_second].get_text(), "Museum title broke within a word"
        assert "Readymad\\ne" not in doc[museum_second].get_text(), "Orphan display glyph"
        assert "OBJECT REGISTER" in body, "Evidence pages need a distinct register label"
        assert all("NOTE 01" not in pg.get_text() or "OBJECT REGISTER" in pg.get_text() for pg in doc), "Orphan note on narrative page"
        qa=base/"qa_museum"
        qa.mkdir(exist_ok=True)
        shutil.copy2(root/"museum.pdf",qa/"museum.pdf")
        for photo in root.glob("museum_page_*.png"):
            shutil.copy2(photo,qa/photo.name)
        print("MUSEUM VERIFIED",len(doc),"pages / two distinct photos / complete evidence")
    finally:
        publish.ROOT=previous_root
        publish.acquire=previous_acquire
