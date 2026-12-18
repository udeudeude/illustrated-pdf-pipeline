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
                             "image":{"url":"https://example.org/fixtures","caption":"Test image",
                             "alt_text":("Source photograph of the original Radio Star kit components."
                                         if i%2==0 else
                                         "Alfred Stieglitz documentary photograph of Fountain, the signed urinal.")}})
        spec={"title":"Long-form Pagination Test",
              "subtitle":"Fourteen chapters and shared photographs",
              "design":"field-guide","edition":"print",
              "output":"longform.pdf","sections":sections,
              "accessible_reader":True,"tagged_pdf":True,"language":"en-US"}
        spec_path=root/"spec.json"
        spec_path.write_text(json.dumps(spec))
        publish.publication(spec)
        doc=fitz.open(root/"longform.pdf")
        verify(root/"longform.pdf",spec_path,root/"manifest.json")
        text=" ".join(page.get_text() for page in doc)
        assert text.count("CONTENTS")>=2, "Contents should span two pages"
        assert "IMAGE CREDITS" not in text and "IMAGE SOURCES" not in text, "Unrequested source appendix in long-form PDF"\n        sources_txt=(root/"longform-image-sources.txt").read_text(encoding="utf-8")\n        assert "https://" in sources_txt and "Image sources" in sources_txt, "Separate plain-text source record missing"
        assert text.count("CONTINUED")>=2, "Long body and contents should continue"
        assert text.count("FIELD NOTES")>=len(sections)-2, "Overflowing fact lists should become composed evidence spreads"
        credits=json.loads((root/"manifest.json").read_text())["credit_records"]
        assert len(credits)==2, "Repeated photo sources should be credited exactly once each"
        assert sum(len(c["chapters"]) for c in credits)==len(sections), "Credit source references lost"
        assert all(len(c["chapters"])==7 for c in credits), "Each source should list all seven referencing chapters"
        assert len(doc)>len(sections)+3, "Long prose did not flow onto extra pages"
        assert len(doc)<=34, "Evidence sheets must not inflate prior longform page count"
        assert text.count("FIELD NOTES")<=len(sections), "No chapter should spill into multiple evidence sheets on this fixture"
        # Structural-order audit uses the actual, more than fourteen-page tagged PDF.
        from scripts.semantic_order import audit_reading_order
        tagged=root/"longform-tagged.pdf"
        assert tagged.is_file(), "The long-form tagged reader was not published"
        order=audit_reading_order(tagged,spec)
        assert order["chapter_count"]==14
        assert sum(row["authored_notes_checked"] for row in order["chapters"])==196
        assert order["pages"]>=15, "Long-form PDF is not exercising multipage structure"
        assert order["pages"]<=20, "Tagged reading edition regressed into excessive page fragmentation"
        with fitz.open(tagged) as reading:
            for page in reading:
                for image in page.get_images(full=True):
                    natural_width, natural_height = image[2], image[3]
                    maximum_mm = 45 if natural_height > natural_width else 65
                    for rect in page.get_image_rects(image[0]):
                        assert rect.height <= maximum_mm*72/25.4 + 2, (
                            f"Tagged image exceeds declared portrait/landscape reading limit: {rect.height:.1f} pt")
            orphan_pages=[i+1 for i,page in enumerate(reading)
                          if len(page.get_text().strip())<80 and not page.get_images(full=True)]
        assert not orphan_pages, f"Empty/heading-only tagged pages: {orphan_pages}"
        with fitz.open(tagged) as reading:
            stranded=[i+1 for i,page in enumerate(reading)
                      if 0<page.get_text().count("Evidence item")<=4
                      and "Chapter " not in page.get_text()]
        assert not stranded, f"Sparse orphan evidence folios: {stranded}"
        qa=base/"qa_longform"
        qa.mkdir(exist_ok=True)
        shutil.copy2(root/"longform.pdf",qa/"longform.pdf")
        shutil.copy2(tagged,qa/"longform-tagged.pdf")
        shutil.copy2(spec_path,qa/"source-spec.json")
        (qa/"semantic_order_audit.json").write_text(json.dumps(order,indent=2))
        with fitz.open(tagged) as reading:
            for number,page in enumerate(reading,1):
                image=page.get_pixmap(matrix=fitz.Matrix(1.05,1.05),alpha=False)
                image.save(qa/f"tagged_page_{number:02d}.png")
        for raster in sorted(root.glob("longform_page_*.png")):
            shutil.copy2(raster,qa/raster.name)
        print("LONGFORM VERIFIED",len(doc),"pages,",
              len(doc.get_toc()),"bookmarks,",sum(len(x.get_links()) for x in doc),"links")
    finally:
        publish.ROOT=previous_root
        publish.acquire=previous_acquire
