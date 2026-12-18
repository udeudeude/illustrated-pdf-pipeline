"""Generate a real two-object museum edition using the acquired source photos.
The longform stress test tests pagination; this artifact is for visual art direction.
"""
import json, shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
import publish
from scripts.verify_publication import main as verify

base=Path("output")
sources=[(base/"image_01.jpg").resolve(),(base/"image_02.jpg").resolve()]
manifest=json.loads((base/"manifest.json").read_text())
spec=json.loads(Path("examples/radio-star-fountain.json").read_text())
spec["design"]="museum"
spec["output"]="gallery-edition.pdf"
with tempfile.TemporaryDirectory(prefix="illustrated-gallery-") as temporary:
    root=Path(temporary)
    old_root,old_acquire=publish.ROOT,publish.acquire
    publish.ROOT=root
    def cached(item,index,rights_policy="review"):
        return sources[index-1],dict(manifest["images"][index-1])
    publish.acquire=cached
    try:
        specfile=root/"spec.json";specfile.write_text(json.dumps(spec))
        publish.publication(spec)
        doc=fitz.open(root/"gallery-edition.pdf")
        verify(root/"gallery-edition.pdf",specfile,root/"manifest.json")
        assert len(doc)==3, f"Short gallery editorial should fit three content pages, got {len(doc)}"
        assert len(doc.get_toc())==2
        titles=[doc[entry[2]-1].get_text() for entry in doc.get_toc()]
        assert "Radio Star" in titles[0]
        assert "Fountain" in titles[1]
        qa=base/"qa_gallery"
        qa.mkdir(exist_ok=True)
        shutil.copy2(root/"gallery-edition.pdf",qa/"gallery-edition.pdf")
        for page in root.glob("gallery-edition_page_*.png"):
            shutil.copy2(page,qa/page.name)
        print("GALLERY EDITION VERIFIED",len(doc),"pages, real source photographs")
    finally:
        publish.ROOT, publish.acquire=old_root,old_acquire
