"""Publish subject-specific requests/<slug>.json from GitHub push without Actions dispatch."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
SAFE_NAME=re.compile(r"[a-z0-9][a-z0-9-]{2,70}\.json\Z")
SAFE_PDF=re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.pdf\Z")

def request_path(name):
    p=Path(name)
    if p.is_absolute() or len(p.parts)!=2 or p.parts[0]!="requests" or not SAFE_NAME.fullmatch(p.name):
        raise ValueError("Expected requests/<lowercase-subject-slug>.json")
    return p

def changed_requests(before,after="HEAD"):
    if not re.fullmatch(r"[0-9a-f]{40}",before):
        raise ValueError("Invalid before commit SHA")
    if after!="HEAD" and not re.fullmatch(r"[0-9a-f]{40}",after):
        raise ValueError("Invalid after commit SHA")
    args=["git","ls-tree","-r","--name-only",after,"--","requests/"] if before=="0"*40 else ["git","diff","--name-only","--diff-filter=AM",before,after,"--","requests/"]
    names=subprocess.run(args,check=True,capture_output=True,text=True).stdout.splitlines()
    paths=sorted({str(request_path(n)) for n in names if n.endswith(".json")})
    if not 1<=len(paths)<=6:
        raise ValueError("Expected 1-6 added or modified requests in push")
    return paths

def profile(spec):
    if not isinstance(spec,dict) or not isinstance(spec.get("title"),str) or not spec["title"].strip():
        raise ValueError("Every publication needs a title")
    if "layout_contract" in spec and not isinstance(spec["layout_contract"],dict):
        raise ValueError("layout_contract must be an object")
    name=spec.get("output")
    if not isinstance(name,str) or not SAFE_PDF.fullmatch(name):
        raise ValueError("Provide a safe PDF filename without directories")
    if spec.get("type")=="html_publication":
        if not isinstance(spec.get("assets"),list) or not 1<=len(spec["assets"])<=8:
            raise ValueError("HTML publication requires 1-8 authentic photographic assets")
        if not isinstance(spec.get("html_source"),str):
            raise ValueError("HTML publication requires a repository-local html_source")
        return "html_publication"
    if spec.get("type")=="editorial_report":
        from scripts.editorial_report import validate
        validate(spec)
        return "editorial_report"
    if spec.get("type")=="illustrated_field_guide":
        if not 1<=len(spec.get("activities",[]))<=8 or len(spec.get("assets",[]))<2:
            raise ValueError("Field guide needs 1-8 activities and 2+ photographs")
        return "field_guide"
    if not isinstance(spec.get("sections"),list) or not spec["sections"]:
        raise ValueError("Illustrated publication requires sections")
    if spec.get("black_ink") is not None:
        if spec.get("edition","screen")!="screen" or not 1<=len(spec["sections"])<=8:
            raise ValueError("Pairs support 1-8 sections, edition screen")
        return "paired"
    return "color"

def inspect_pdf(path,dest,expected_images):
    rasters=[]
    review_flags=[]
    illustrated_pages=[]
    with fitz.open(path) as doc:
        images={i["xref"] for page in doc for i in page.get_image_info(xrefs=True)
                if i.get("xref",0)>0}
        if not doc.page_count or len(images)<expected_images:
            raise RuntimeError("Missing real embedded photographs: "+path.name)
        for index,page in enumerate(doc,1):
            # Intentionally only flag sparse pages for human editorial judgment.
            # Empty space may be legitimate; no automatic compression is done.
            word_count=len(page.get_text("words"))
            if page.get_image_info():
                illustrated_pages.append(index)
            if index==doc.page_count and index>1:
                body_ends=[block[3] for block in page.get_text("blocks")
                           if len(block)>4 and isinstance(block[4],str) and block[4].strip()
                           and block[1]>=54 and block[3]<=page.rect.height-51]
                fraction=max(body_ends,default=0)/page.rect.height
                if fraction<.56:
                    review_flags.append({"page":index,"reason":"Last page has low body coverage; inspect for accidental orphan content or intentional negative space",
                                         "body_bottom_fraction":round(fraction,3)})
            if index>1 and word_count<55 and not page.get_image_info():
                review_flags.append({"page":index,"reason":"Sparse text-only page; inspect for orphan content",
                                     "words":word_count})
            if not page.get_text().strip():
                raise RuntimeError(f"Page {index} lacks text: {path.name}")
            for block in page.get_text("dict")["blocks"]:
                if block.get("type")==0:
                    x0,y0,x1,y1=block["bbox"]
                    if x0< -3 or y0< -3 or x1>page.rect.width+3 or y1>page.rect.height+3:
                        raise RuntimeError(f"Text off page {index}: {path.name}")
            png=f"{path.stem}-page-{index:02d}.png"
            page.get_pixmap(matrix=fitz.Matrix(1.6,1.6),alpha=False).save(str(dest/png))
            rasters.append(png)
        if expected_images and len(doc)>2 and illustrated_pages==[1]:
            review_flags.append({"reason":"All photographs occur only on overview page; assess whether activities require in-context illustrations",
                                 "illustrated_pages":illustrated_pages})
        return {"pdf":path.name,"pages":len(doc),"embedded_images":len(images),
                "illustrated_pages":illustrated_pages,
                "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"rendered_pages":rasters,
                "editorial_review_flags":review_flags}

def publish_request(name):
    spec_path=request_path(str(name))
    spec=json.loads(spec_path.read_text(encoding="utf-8"))
    kind=profile(spec)
    target=Path("output/requests")/spec_path.stem
    target.mkdir(parents=True,exist_ok=True)
    research_sidecar=None
    if kind=="html_publication":
        from scripts.html_publication import publish_html
        record=publish_html(spec_path,target)
        names=record["publications"]
        expected=len(spec["assets"])
        sidecar=target/record["sources"]
    elif kind=="editorial_report":
        from scripts.editorial_report import publish_report
        report=publish_report(spec_path,target)
        names=[item["file"] for item in report["publications"]]
        expected=len(spec.get("assets",[]))
        sidecar=target/report["sources"]
        if report.get("research_sources"):
            research_sidecar=target/report["research_sources"]
            if not research_sidecar.is_file():
                raise RuntimeError("Missing separate research source notes")
    elif kind=="field_guide":
        from scripts.publish_illustrated_guide import publish
        record=publish(spec_path,outdir=target)
        names=[record["pdf"]];expected=2
        sidecar=target/"image-sources.txt"
    else:
        import publish
        publish.ROOT=target
        if kind=="paired":
            import publish_pair
            record=publish_pair.paired_publication(spec_path)
            names=[record["color"]["file"],record["black_ink"]["file"]]
            if len(spec["sections"])>=2:
                from scripts.verify_pair import verify
                verify(target/(Path(spec["output"]).stem+"-paired-audit.json"))
        else:
            from scripts.verify_publication import main as verify_publication
            publish.publication(spec)
            verify_publication(target/spec["output"],spec_path,target/"manifest.json")
            names=[spec["output"]]
        manifest=json.loads((target/"manifest.json").read_text(encoding="utf-8"))
        expected=len({entry["sha256"] for entry in manifest["images"]})
        sidecar=target/manifest["image_sources_txt"]
    if not sidecar.is_file():
        raise RuntimeError("Missing separate photograph source sidecar")
    books=[inspect_pdf(target/pdf,target,expected) for pdf in names]
    if "layout_contract" in spec:
        from scripts.layout_contract import inspect as inspect_layout
        for pdf in names:
            errors=inspect_layout(target/pdf,spec["layout_contract"])
            if errors:
                raise RuntimeError("Publication violates layout contract ("+pdf+"): "+"; ".join(errors))
    if kind in ("paired","editorial_report","html_publication") and (kind=="paired" or spec.get("black_ink") or spec.get("black_ink_html_source")):
        with fitz.open(target/names[-1]) as mono:
            for page in mono:
                for img in page.get_images(full=True):
                    obj=mono.xref_object(img[0])
                    if "/DeviceGray" not in obj or "/DeviceRGB" in obj or "/DeviceCMYK" in obj:
                        raise RuntimeError("Black-ink edition contains color image")
    audit={"request":str(spec_path),"title":spec["title"],"profile":kind,
           "publications":books,"image_sources_txt":sidecar.name,
           "research_sources_txt":research_sidecar.name if research_sidecar else None,
           "actual_images_embedded":bool(expected and all(b["embedded_images"]>=expected for b in books)),
           "all_pages_rasterized":True,
           "human_visual_inspection_complete":False,"rights_independently_cleared":False}
    (target/"request-audit.json").write_text(json.dumps(audit,indent=2),encoding="utf-8")
    shutil.copyfile(spec_path,target/"editable-request.json")
    print(json.dumps(audit,indent=2))
    return audit

def main():
    parser=argparse.ArgumentParser()
    choice=parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--spec")
    choice.add_argument("--changed-since")
    parser.add_argument("--after",default=os.environ.get("GITHUB_SHA","HEAD"))
    args=parser.parse_args()
    names=[str(request_path(args.spec))] if args.spec else changed_requests(args.changed_since,args.after)
    for name in names: publish_request(name)

if __name__=="__main__":
    main()
