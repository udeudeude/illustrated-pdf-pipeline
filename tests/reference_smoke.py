"""Real-photo, offline reference-atlas integration and page-safety regression."""
import json
import shutil
import sys
import tempfile
from pathlib import Path
import fitz
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import publish
from scripts.verify_publication import main as verify

out=Path("output")
sources=[(out/"image_01.jpg").resolve(),(out/"image_02.jpg").resolve()]
assert all(path.exists() for path in sources), "No original photographic fixtures"
meta=json.loads((out/"manifest.json").read_text())["images"]
spec=json.loads(Path("examples/radio-star-fountain.json").read_text())
spec["title"]="A Field Reference to Objects and Images"
spec["subtitle"]="Evidence, descriptions and source records"
spec["output"]="reference-atlas.pdf"
spec["design"]="reference"
spec["sections"][0]["title"]="Receiver components and antennas"
spec["sections"][0]["body"]=(
    "The record illustrates a collection of physical components. Each source photograph "
    "remains unaltered so that separate objects and their arrangements remain visible. "
    "The source, credit and relevant entry numbers appear in an independent image register. ")*24
spec["sections"][0]["facts"]=[
    f"Documented item {i:02d} preserves its complete descriptive record without inventing a measurement."
    for i in range(1,29)]
spec["sections"][1]["title"]="Readymade and photographic record"
for variant in ("screen","print"):
    with tempfile.TemporaryDirectory(prefix="reference-atlas-") as temporary:
        root=Path(temporary)
        prior_root,prior_acquire=publish.ROOT,publish.acquire
        publish.ROOT=root
        def cached(item,index,rights_policy="review"):
            return sources[index-1],dict(meta[index-1])
        publish.acquire=cached
        try:
            edition=dict(spec)
            edition["edition"]=variant
            if variant=="print":
                edition["press"]={"bleed_mm":3,"crop_marks":True,"min_effective_ppi":240}
            path=root/"spec.json"
            path.write_text(json.dumps(edition))
            publish.publication(edition)
            output=root/"reference-atlas.pdf"
            doc=fitz.open(output)
            verify(output,path,root/"manifest.json")
            assert 5<=len(doc)<=15, f"Unexpected page economy: {len(doc)}"
            text=" ".join(p.get_text() for p in doc)
            assert "ILLUSTRATED REFERENCE" in text and "FIELD INDEX" in text
            assert "SOURCE / OPEN ORIGINAL" in text
            assert "QUICK REFERENCE" in text, "Brief source records should be integrated"
            assert sum("REFERENCE READING" in p.get_text() for p in doc)<=2, "Orphaned prose continuation returned"
            assert len(doc.get_toc())==2
            assert "ENTRY 01" in doc[0].get_text(), "Reference image cover missing"
            assert sum(bool(p.get_images(full=True)) for p in doc)>=2
            for i in range(1,29):
                assert text.count(f"Documented item {i:02d}")==1, f"Lost/duplicated record {i}"
            for n,page in enumerate(doc,1):
                for block in page.get_text("dict")["blocks"]:
                    if block["type"]!=0:continue
                    x0,y0,x1,y1=block["bbox"]
                    assert x0>=-1 and y0>=-1 and x1<=page.rect.width+1 and y1<=page.rect.height+1,(n,block["bbox"])
            qa=out/("qa_reference_"+variant)
            qa.mkdir(exist_ok=True)
            shutil.copy2(output,qa/"reference-atlas.pdf")
            for img in root.glob("reference-atlas_page_*.png"):
                shutil.copy2(img,qa/img.name)
            if variant=="print":
                report=json.loads((root/"press_preflight.json").read_text())
                assert not report["pdf_x_compliant"]
                shutil.copy2(root/"press_preflight.json",qa/"press_preflight.json")
            print("REFERENCE",variant,"VERIFIED",len(doc),"pages / 28 intact records / two photos")
        finally:
            publish.ROOT,publish.acquire=prior_root,prior_acquire
