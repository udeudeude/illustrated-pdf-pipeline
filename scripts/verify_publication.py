"""Verify document semantics and embedded image integrity.
Usage: python scripts/verify_publication.py output/publication.pdf examples/radio-star-fountain.json output/manifest.json
"""
import json, re, sys
from pathlib import Path
import fitz

def compact(text):
    return re.sub(r"\s+", " ", text).strip()

def main(pdf_path, spec_path, manifest_path):
    spec=json.loads(Path(spec_path).read_text())
    manifest=json.loads(Path(manifest_path).read_text())
    doc=fitz.open(pdf_path)
    assert len(doc)>=(len(spec["sections"])+2), "Too few publication pages"
    assert manifest["pages"]==len(doc), "Manifest page count mismatch"
    assert manifest["required_images"]==len(spec["sections"]), "Manifest image count mismatch"
    assert doc.metadata["title"]==spec["title"], "PDF title metadata mismatch"
    text=compact(" ".join(page.get_text() for page in doc))
    assert "IMAGE CREDITS" in text or "IMAGE SOURCES" in text, "Credits missing"
    assert "CONTENTS" in text, "Contents missing"
    destinations={row[1] for row in doc.get_toc()}
    for section in spec["sections"]:
        assert section["title"] in destinations, "Missing section bookmark: "+section["title"]
        # Include textual content across page boundaries, not merely a heading.
        for value in [section.get("body","")]+section.get("facts",[]):
            words=compact(value).split()
            if words:
                assert compact(" ".join(words[:4])) in text, "Missing text near: "+value[:50]
    photos=sum(bool(page.get_images(full=True)) for page in doc)
    assert photos>=len(spec["sections"]), f"Missing photos on section pages ({photos})"
    unique={img[0] for page in doc for img in page.get_images(full=True)}
    assert len(unique)>=len({image["sha256"] for image in manifest["images"]}), "Missing distinct source images"
    links=sum(len(page.get_links()) for page in doc)
    assert links>=len(spec["sections"]), "Expected clickable contents entries"
    # Detect gross page overflow; fonts may extend a few points beyond baseline.
    for page_no,page in enumerate(doc):
        for block in page.get_text("dict")["blocks"]:
            if block["type"]!=0: continue
            x0,y0,x1,y1=block["bbox"]
            assert x0>=-2 and x1<=page.rect.width+2 and y0>=-2 and y1<=page.rect.height+2, \
                f"Text off page {page_no+1}: {block['bbox']}"
    print(f"VERIFIED {pdf_path}: {len(doc)} pages, {len(unique)} distinct image objects, {photos} image pages, {links} links, {len(destinations)} bookmarks")

if __name__=="__main__":
    if len(sys.argv)!=4: raise SystemExit("Provide PDF, JSON specification and manifest")
    main(*sys.argv[1:])
