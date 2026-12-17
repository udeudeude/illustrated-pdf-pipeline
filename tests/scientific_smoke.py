"""Offline scientific-edition integration using images acquired by the preceding job."""
import json, shutil, sys, tempfile
from pathlib import Path
import fitz
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import publish
from scripts.verify_publication import main as verify

base=Path("output")
sources=[(base/"image_01.jpg").resolve(),(base/"image_02.jpg").resolve()]
assert all(p.exists() for p in sources), "Missing real source photographs"
manifest=json.loads((base/"manifest.json").read_text())
assert len(manifest["images"])>=2
original=json.loads(Path("examples/radio-star-fountain.json").read_text())
original["design"]="scientific"
original["output"]="scientific-edition.pdf"
original["title"]="Evidence and the Photographic Record"
original["subtitle"]="Source-based study / illustrated technical edition"
original["sections"][0]["title"]="Radio receiver and antenna"
original["sections"][0]["body"]=(
    "This source document catalogues material visible in an original photograph. "
    "Only information explicitly provided by the author is admitted as evidence. "
    "A figure must remain legible without altering the source geometry. ")*27
original["sections"][0]["facts"]=[
    f"Source-supplied record {i:02d} is complete and retains its position in the scientific register."
    for i in range(1,25)]
original["sections"][1]["title"]="Fountain: documentary photograph"
for variant in ("screen","print"):
    with tempfile.TemporaryDirectory(prefix="science-proof-") as temporary:
        root=Path(temporary)
        previous_root,previous_acquire=publish.ROOT,publish.acquire
        publish.ROOT=root
        def cached(item,index,rights_policy="review"):
            return sources[index-1],dict(manifest["images"][index-1])
        publish.acquire=cached
        try:
            spec=dict(original);spec["edition"]=variant
            if variant=="print":
                spec["press"]={"bleed_mm":3,"crop_marks":True,"min_effective_ppi":240}
            path=root/"spec.json";path.write_text(json.dumps(spec))
            publish.publication(spec)
            doc=fitz.open(root/"scientific-edition.pdf")
            verify(root/"scientific-edition.pdf",path,root/"manifest.json")
            text=" ".join(page.get_text() for page in doc)
            assert 7<=len(doc)<=14, f"Suspicious pagination: {len(doc)} pages"
            assert "FIGURE 01" in text and "FIGURE 02" in text
            assert "TECHNICAL REGISTER" in text and "RESEARCH NOTES" in text
            assert "FIGURE 01" in doc[0].get_text(), "Scientific illustrated cover absent"
            assert len(doc.get_toc())==2
            for i in range(1,25):
                assert text.count(f"Source-supplied record {i:02d}")==1, f"Duplicate/missing item {i}"
            for page in doc:
                for block in page.get_text("dict")["blocks"]:
                    if block["type"]==0:
                        x0,y0,x1,y1=block["bbox"]
                        assert x0>=-1 and y0>=-1
                        assert x1<=page.rect.width+1 and y1<=page.rect.height+1
            qa=base/("qa_scientific_"+variant);qa.mkdir(exist_ok=True)
            shutil.copy2(root/"scientific-edition.pdf",qa/"scientific-edition.pdf")
            for page in root.glob("scientific-edition_page_*.png"):
                shutil.copy2(page,qa/page.name)
            if variant=="print":
                report=json.loads((root/"press_preflight.json").read_text())
                assert report["pdf_x_compliant"] is False, "Must not claim PDF/X"
                shutil.copy2(root/"press_preflight.json",qa/"press_preflight.json")
            print("SCIENTIFIC",variant,"VERIFIED",len(doc),"pages, 24 indexed notes, source photos")
        finally:
            publish.ROOT,publish.acquire=previous_root,previous_acquire
