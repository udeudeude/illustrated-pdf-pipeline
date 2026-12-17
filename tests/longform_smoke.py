"""Offline integration test for long documents, repeated images, and page flow.
Runs after the normal sample build; it reuses those genuine downloaded photo bytes.
"""
import json, sys, tempfile, shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
import publish
from scripts.verify_publication import main as verify

base=Path("output")
manifest=json.loads((base/"manifest.json").read_text())
source_photos=[base/"image_01.jpg",base/"image_02.jpg"]
assert all(p.exists() for p in source_photos), "Run the basic publisher first"

with tempfile.TemporaryDirectory(prefix="illustrated-longform-") as directory:
    root=Path(directory)
    previous_root=publish.ROOT
    previous_acquire=publish.acquire
    publish.ROOT=root

    def fixture_acquire(item,index,rights_policy='review'):
        pick=(index-1)%2
        return source_photos[pick].resolve(),dict(manifest["images"][pick])

    publish.acquire=fixture_acquire
    try:
        sections=[]
        for i in range(14):
            chapter=i+1
            body=("The evidence for this chapter comes from a visible, credited source. "
                  "A deliberately long paragraph needs to flow across pages without being clipped, "
                  "discarded, or overlapped by a footer. ")*(32 if i==0 else 3)
            facts=[f"Evidence item {chapter}.{j}: keep this complete factual line together in the layout."
                   for j in range(1,15)]
            sections.append({"title":f"Chapter {chapter:02d}: Source Study",
                             "eyebrow":f"LONG FORM / CHAPTER {chapter:02d}",
                             "body":body,"facts":facts,
                             "image":{"url":"https://example.org/fixtures","caption":"Test image"}})
        spec={"title":"Long-form Pagination Test",
              "subtitle":"Fourteen chapters and shared photographs",
              "design":"field-guide","edition":"print",
              "output":"longform.pdf","sections":sections}
        spec_path=root/"spec.json"
        spec_path.write_text(json.dumps(spec))
        publish.publication(spec)
        doc=fitz.open(root/"longform.pdf")
        verify(root/"longform.pdf",spec_path,root/"manifest.json")
        text=" ".join(page.get_text() for page in doc)
        assert text.count("CONTENTS")>=2, "Contents should span two pages"
        assert "IMAGE CREDITS" in text or "IMAGE SOURCES" in text, "A source-credit page must exist"
        assert text.count("CONTINUED")>=2, "Long body and contents should continue"
        assert text.count("FIELD NOTES")>=len(sections)-2, "Overflowing fact lists should become composed evidence spreads"
        credits=json.loads((root/"manifest.json").read_text())["credit_records"]
        assert len(credits)==2, "Repeated photo sources should be credited exactly once each"
        assert sum(len(c["chapters"]) for c in credits)==len(sections), "Credit source references lost"
        assert all(len(c["chapters"])==7 for c in credits), "Each source should list all seven referencing chapters"
        assert len(doc)>len(sections)+3, "Long prose did not flow onto extra pages"
        assert len(doc)<=34, "Evidence sheets must not inflate prior longform page count"
        assert text.count("FIELD NOTES")<=len(sections), "No chapter should spill into multiple evidence sheets on this fixture"
        qa=base/"qa_longform"
        qa.mkdir(exist_ok=True)
        shutil.copy2(root/"longform.pdf",qa/"longform.pdf")
        for raster in sorted(root.glob("longform_page_*.png")):
            shutil.copy2(raster,qa/raster.name)
        print("LONGFORM VERIFIED",len(doc),"pages,",
              len(doc.get_toc()),"bookmarks,",sum(len(x.get_links()) for x in doc),"links")
    finally:
        publish.ROOT=previous_root
        publish.acquire=previous_acquire
