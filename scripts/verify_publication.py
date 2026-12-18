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
    assert len(doc)>=(len(spec["sections"])+1+int(spec.get("include_source_page",False))), "Too few publication pages"
    assert manifest["pages"]==len(doc), "Manifest page count mismatch"
    # Independently cross-check the declared language and structural claims.
    # Searchable text is useful but is not a PDF/UA substitute.
    access=manifest.get("accessibility")
    assert isinstance(access,dict), "Missing accessibility evidence in manifest"
    assert access.get("pdf_audit")=="accessibility_report.json", "Unexpected accessibility audit path"
    report_path=Path(manifest_path).parent / "accessibility_report.json"
    assert report_path.is_file(), "Missing independent accessibility report"
    report=json.loads(report_path.read_text())
    catalog=doc.pdf_catalog()
    language=doc.xref_get_key(catalog,"Lang")
    tree=doc.xref_get_key(catalog,"StructTreeRoot")
    marked=doc.xref_get_key(catalog,"MarkInfo")
    independently_tagged=tree[0]=="xref" and marked[0]=="dict" and "/Marked true" in marked[1]
    assert language[0]=="string", "Missing document language"
    assert language[1]==access.get("document_language")==report.get("language"), "PDF language disagreement"
    assert report.get("pdf_pages")==len(doc), "Stale accessibility audit page count"
    assert report.get("tagged_structure_tree")== (tree[0]=="xref"), "Unreliable structure tree audit"
    assert report.get("mark_info_declares_tagged")== (
        marked[0]=="dict" and "/Marked true" in marked[1]), "Unreliable tagged metadata"
    if access.get("tagged_pdf_verified") or report.get("pdf_ua_certified"):
        assert independently_tagged, "PDF accessibility certification claims lack structural tags"
    if spec.get("accessible_reader") is True:
        companion=access.get("semantic_html_companion")
        assert companion==Path(pdf_path).stem+".html", "Missing HTML companion manifest entry"
        assert (Path(manifest_path).parent / companion).is_file(), "Missing accessible HTML reader"
    else:
        assert access.get("semantic_html_companion") is None, "Unexpected accessible HTML declaration"
    assert manifest["required_images"]==len(spec["sections"]), "Manifest image count mismatch"
    rights=manifest.get('rights_review_summary')
    assert isinstance(rights,dict), "Missing source-rights evidence summary"
    images=manifest['images']
    pending=[i+1 for i,item in enumerate(images) if item.get('rights_review_required',True)]
    complete=sum(item.get('rights_evidence',{}).get('evidence_record_complete') is True
                 for item in images)
    assert rights['policy']==spec.get('rights_policy','review'), "Wrong rights policy"
    assert rights['source_image_count']==len(images), "Wrong rights image count"
    assert rights['pending_chapters']==pending, "Wrong rights pending chapters"
    assert rights['evidence_complete_count']==complete, "Wrong rights evidence count"
    assert rights['all_evidence_complete']==(not pending), "Wrong rights completion claim"
    assert rights['legal_clearance_certified'] is False, "Unsupported legal certification"
    for item in images:
        evidence=item['rights_evidence']
        assert evidence['image_sha256']==item['sha256'], "Rights approval not tied to exact source bytes"
        assert item['rights_review_required']==(not evidence['evidence_record_complete']), "Rights warning disagreement"
        assert item['rights_reviewed']==evidence['evidence_record_complete'], "Rights review status disagreement"
        assert evidence['legal_clearance_certified'] is False, "Unsupported legal certification"
    if rights['policy']=='reviewed_only':
        assert not pending, "Unreviewed image in strict release"
    assert doc.metadata["title"]==spec["title"], "PDF title metadata mismatch"
    text=compact(" ".join(page.get_text() for page in doc))
    source_name = manifest.get("image_sources_txt")
    assert source_name and source_name.endswith("-image-sources.txt"), "Missing source text sidecar path"
    sidecar = Path(manifest_path).parent / source_name
    assert sidecar.is_file(), "Source text sidecar was not created"
    sources_text = sidecar.read_text(encoding="utf-8")
    assert all((item.get("source") or "") in sources_text for item in manifest["images"]), "Provenance missing from text sidecar"
    if spec.get("include_source_page", False):
        assert "IMAGE CREDITS" in text or "IMAGE SOURCES" in text, "Explicitly requested credit page missing"
    else:
        assert not any(x in text for x in ("IMAGE CREDITS", "IMAGE SOURCES", "Where the images came from")), "Unrequested source page inside PDF"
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
