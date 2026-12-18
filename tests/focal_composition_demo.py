"""Real-image editorial proof: compare two explicitly composed focal crops.

Uses already acquired source photographs from the live publication, never
reconstructs photographs or substitutes external links for image bytes.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
import publish
from scripts.verify_publication import main as verify

out=Path("output")
sources=[(out/"image_01.jpg").resolve(),(out/"image_02.jpg").resolve()]
original_manifest=json.loads((out/"manifest.json").read_text())
original_spec=json.loads(Path("examples/radio-star-fountain.json").read_text())
qa=out/"qa_focal"
qa.mkdir(exist_ok=True)
for label,design,subject,focal in (
    ("editorial-focal-study","editorial",0,[.47,.54]),
    ("museum-focal-study","museum",1,[.52,.40]),
):
    spec=json.loads(json.dumps(original_spec))
    spec["design"]=design
    spec["output"]=label+".pdf"
    # The kit's component inventory MUST remain whole: on an editorial
    # edition the controlled crop is decorative, on the COVER ONLY.
    # The museum specimen demonstrates the different, opt-in plate semantics.
    fit_key="cover_fit" if design=="editorial" else "plate_fit"
    focal_key="cover_focal" if design=="editorial" else "plate_focal"
    spec["sections"][subject]["image"][fit_key]="cover"
    spec["sections"][subject]["image"][focal_key]=focal
    with tempfile.TemporaryDirectory(prefix="illustrated-focal-") as temporary:
        root=Path(temporary)
        previous_root,previous_acquire=publish.ROOT,publish.acquire
        publish.ROOT=root
        def cached(item,index,rights_policy="review"):
            return sources[index-1],dict(original_manifest["images"][index-1])
        publish.acquire=cached
        try:
            specfile=root/"spec.json"
            specfile.write_text(json.dumps(spec))
            publish.publication(spec)
            target=root/spec["output"]
            verify(target,specfile,root/"manifest.json")
            doc=fitz.open(target)
            audit=json.loads((root/"manifest.json").read_text())
            changed=audit["images"][subject].get("image_modifications",[])
            assert changed and "editorial crop" in changed[0],changed
            credits=audit["credit_records"]
            assert any(row["modifications"] for row in credits)
            assert len(doc)==3,(design,len(doc))
            if design=="editorial":
                # Preserve the complete inventory on the chapter page.
                assert "EDITED FRAME" not in doc[1].get_text()
            assert len(doc.get_toc())==2
            assert "EDITORIAL CROP" in (root/(target.stem+"-image-sources.txt")).read_text(encoding="utf-8"), "Editorial photo modification not described in separate source text"
            assert len({i[0] for page in doc for i in page.get_images(full=True)})>=2
            shutil.copy2(target,qa/target.name)
            shutil.copy2(root/"manifest.json",qa/(label+"-manifest.json"))
            for page in root.glob(target.stem+"_page_*.png"):
                shutil.copy2(page,qa/page.name)
            print("FOCAL STUDY VERIFIED",label,len(doc),"pages",
                  "native source, original retained, modified frame disclosed")
        finally:
            publish.ROOT,publish.acquire=previous_root,previous_acquire
