"""Real-photo experimental folio test: print/screen image, text, and page safety."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import fitz
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publish
from scripts.verify_publication import main as verify

out=Path("output")
sources=[(out/"image_01.jpg").resolve(),(out/"image_02.jpg").resolve()]
assert all(path.is_file() for path in sources), "Source photograph fixtures missing"
metadata=json.loads((out/"manifest.json").read_text())["images"]
spec=json.loads(Path("examples/radio-star-fountain.json").read_text())
spec["title"]="Objects in the Margin"
spec["subtitle"]="An experimental typographic index of two original image records"
spec["design"]="experimental"
spec["output"]="experimental-objects.pdf"
spec["sections"][0]["title"]="Radio components"
spec["sections"][0]["body"]=(
    "The photograph records the kit as supplied. Its individual components "
    "remain visible in the original photographic frame, without an editorial crop. ")*13
spec["sections"][0]["facts"]=[
    f"Supplied observation {i:02d} is preserved as a complete attributed source record."
    for i in range(1,21)]
spec["sections"][1]["title"]="The readymade"
spec["sections"][1]["facts"]=[
    "The source identifies the work as a readymade.",
    "The cited photograph is attributed to Alfred Stieglitz.",
    "The photograph comes from the original Wikimedia source record."
]
for edition in ("screen","print"):
    with tempfile.TemporaryDirectory(prefix="experimental-proof-") as temporary:
        root=Path(temporary)
        prior_root,prior_acquire=publish.ROOT,publish.acquire
        publish.ROOT=root
        def cached(item,index,rights_policy="review"):
            return sources[index-1],dict(metadata[index-1])
        publish.acquire=cached
        try:
            current=dict(spec)
            current["edition"]=edition
            if edition=="print":
                current["press"]={"bleed_mm":3,"crop_marks":True,"min_effective_ppi":240}
            spec_path=root/"spec.json"
            spec_path.write_text(json.dumps(current))
            publish.publication(current)
            pdf_path=root/"experimental-objects.pdf"
            verify(pdf_path,spec_path,root/"manifest.json")
            with fitz.open(pdf_path) as pdf:
                assert len(pdf)==7, ("No orphaned source-note folio is acceptable",len(pdf))
                text=" ".join(page.get_text() for page in pdf)
                assert "EXPERIMENTAL INDEX" in text
                assert "The source register" in text
                assert text.count("The source register")==2, "20 notes must occupy two balanced folios"
                assert "OBJECT NOTES / SOURCE-SUPPLIED" in text, "Three short source notes should stay on the object leaf"
                assert "PLATE / REVISITED" in text, "Underfilled essay continuation missing its photographic anchor"
                assert "READING / CONTEXT" in text
                assert "OBJECTS / IMAGES" in pdf[0].get_text()
                assert len(pdf.get_toc())==2
                assert len({img[0] for page in pdf for img in page.get_images(full=True)})>=2
                assert sum(len(page.get_links()) for page in pdf)>=4
                for i in range(1,21):
                    assert text.count(f"Supplied observation {i:02d}")==1, ("Missing or repeated record",i)
                for page_number,page in enumerate(pdf,1):
                    for block in page.get_text("dict")["blocks"]:
                        if block["type"]!=0:continue
                        x0,y0,x1,y1=block["bbox"]
                        assert x0>=-1 and x1<=page.rect.width+1
                        assert y0>=-1 and y1<=page.rect.height+1,(page_number,block["bbox"])
            proof=out/("qa_experimental_"+edition)
            proof.mkdir(exist_ok=True)
            shutil.copy2(pdf_path,proof/"experimental-objects.pdf")
            for img in root.glob("experimental-objects_page_*.png"):
                shutil.copy2(img,proof/img.name)
            if edition=="print":
                shutil.copy2(root/"press_preflight.json",proof/"press_preflight.json")
            print("EXPERIMENTAL",edition,"VERIFIED",len(fitz.open(pdf_path)),"pages / 20 verbatim records / real source photos")
        finally:
            publish.ROOT,publish.acquire=prior_root,prior_acquire
