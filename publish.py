"""Configurable illustrated PDF publisher. Usage: python publish.py examples/radio-star-fountain.json"""
import argparse, hashlib, json, re, time
from pathlib import Path
from urllib.parse import quote, urljoin
from io import BytesIO
import requests, fitz
from bs4 import BeautifulSoup
from PIL import Image, ImageOps
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from image_choices import choose_image
from image_sources_txt import write_image_sources
from source_transport import get_https
from gallery_layout import render_gallery_chapter
from scientific_layout import render_scientific_chapter
from reference_layout import render_reference_chapter
from experimental_layout import render_experimental_chapter
from image_composition import draw_image
from accessible_export import (validate_reader_spec, declare_pdf_language,
                               pdf_accessibility_audit, write_accessible_reader)
from tagged_pdf import write_tagged_reading_pdf

ROOT=Path("output")
ROOT.mkdir(exist_ok=True)
S=requests.Session()
S.headers["User-Agent"]="IllustratedPDFPipeline/1.0 (educational publication; github.com/udeudeude/illustrated-pdf-pipeline)"
def get(url):
    """Download only bounded public HTTPS content, validating redirects."""
    return get_https(S, url)
def source_url(item):
    mode=item.get("resolve","direct")
    if mode=="direct": return item["url"]
    if mode=="og:image":
        soup=BeautifulSoup(get(item["url"]).text,"html.parser")
        tag=soup.find("meta",attrs={"property":"og:image"})
        if not tag or not tag.get("content"): raise RuntimeError("Missing og:image")
        return urljoin(item["url"],tag["content"])
    if mode=="commons":
        title=item["commons_title"]
        api="https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=url&iiurlwidth=1200&titles="+quote(title)
        pages=get(api).json()["query"]["pages"]
        info=next(iter(pages.values()))["imageinfo"][0]
        return info.get("thumburl",info["url"])
    raise ValueError("Unknown image resolver "+mode)
def acquire(item, index, rights_policy="review"):
    """Select the best qualifying source and preserve candidate evaluation."""
    return choose_image(item, index, get, source_url, ROOT, rights_policy)

def aggregate_credits(assets, sections):
    """One bibliographic image record per distinct downloaded image, retaining every attribution."""
    entries={}
    for index, (_,meta) in enumerate(assets,1):
        digest=meta["sha256"]
        if digest not in entries:
            entries[digest]={"sha256":digest,"caption":meta["caption"],"chapters":[],
                             "credits":[],"sources":[],"licenses":[],"license_urls":[],
                             "modifications":[],"rights_review_required":False}
        item=entries[digest]
        item["chapters"].append({"number":index,"title":sections[index-1]["title"]})
        for modification in meta.get("image_modifications",[]):
            if modification not in item["modifications"]:
                item["modifications"].append(modification)
        item["rights_review_required"] = (item["rights_review_required"]
                                          or meta.get("rights_review_required", True))
        for field,key in (("credit","credits"),("source","sources"),("license","licenses"),("license_url","license_urls")):
            value=meta.get(field,"")
            if value and value not in item[key]: item[key].append(value)
    return list(entries.values())

def font_setup():
    choices=[("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf","DejaVu"),("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","DejaVuBold"),("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf","DejaVuSerif")]
    for path,name in choices:
        if Path(path).exists(): pdfmetrics.registerFont(TTFont(name,path))
    return ("DejaVu" if "DejaVu" in pdfmetrics.getRegisteredFontNames() else "Helvetica",
            "DejaVuBold" if "DejaVuBold" in pdfmetrics.getRegisteredFontNames() else "Helvetica-Bold",
            "DejaVuSerif" if "DejaVuSerif" in pdfmetrics.getRegisteredFontNames() else "Times-Roman")
def wrap(text,font,size,width):
    lines=[]; current=""
    for word in str(text).split():
        # Split unbroken URLs and long terms rather than drawing off-page.
        chunks=[]
        while pdfmetrics.stringWidth(word,font,size)>width:
            cut=max(1, len(word)//2)
            while cut<len(word) and pdfmetrics.stringWidth(word[:cut+1],font,size)<=width:
                cut+=1
            while cut>1 and pdfmetrics.stringWidth(word[:cut],font,size)>width:
                cut-=1
            chunks.append(word[:cut])
            word=word[cut:]
        chunks.append(word)
        for part in chunks:
            trial=(current+" "+part).strip()
            if pdfmetrics.stringWidth(trial,font,size)>width and current:
                lines.append(current); current=part
            else: current=trial
    if current: lines.append(current)
    return lines
def paragraph(c,text,x,y,width,font,size,leading,color,limit=100):
    c.setFillColor(color);c.setFont(font,size)
    lines=wrap(text,font,size,width)
    if len(lines)>limit: raise ValueError("Text exceeds reserved layout area")
    for line in lines:
        c.drawString(x,y,line);y-=leading
    return y
def publication(spec):
    sections=spec["sections"]
    language=validate_reader_spec(spec)
    if not sections: raise ValueError("At least one section required")
    assets=[acquire(s["image"],i+1,spec.get("rights_policy","review"))
            for i,s in enumerate(sections)]
    if spec.get("accessible_reader"):
        for chapter,(_, meta) in enumerate(assets,1):
            chosen = next((c for c in meta.get("candidate_reports",[])
                           if c.get("status")=="selected"), {})
            if chosen.get("discovery_rank") and not meta.get("visual_review_verified"):
                raise ValueError(
                    f"Chapter {chapter}: search-discovered photograph has no byte-pinned "
                    "visual approval. Name a reviewed source explicitly before supplying "
                    "human-authored alternative text for an accessible edition.")
    edition=spec.get("edition","screen")
    if edition not in ("screen","print"): raise ValueError("Unknown edition")
    press_opts=spec.get("press")
    if press_opts is not None:
        if edition!="print": raise ValueError("Print proof requires edition=print")
        if not isinstance(press_opts,dict): raise ValueError("press must be an object")
    design=spec.get("design","editorial")
    if design not in ("editorial","field-guide","museum","scientific","reference","experimental"): raise ValueError("Unknown design")
    W,H=595.28,841.89
    paper=HexColor("#F5F0E6") if edition=="screen" else HexColor("#FFFFFF")
    ink=HexColor("#1E252B")
    accent=HexColor("#B44332") if edition=="screen" else HexColor("#444444")
    muted=HexColor("#657077")
    if design=="scientific":
        # Research typography is deliberately cooler and quieter than the
        # museum/gallery and general editorial editions.
        paper=HexColor("#F6F8F7") if edition=="screen" else HexColor("#FFFFFF")
        ink=HexColor("#1E3038")
        accent=HexColor("#156070") if edition=="screen" else HexColor("#35515B")
        muted=HexColor("#596F75")
    if design=="reference":
        # Reference-atlas green and quiet index typography.
        paper=HexColor("#F3F5EF") if edition=="screen" else HexColor("#FFFFFF")
        ink=HexColor("#24382F")
        accent=HexColor("#426B52") if edition=="screen" else HexColor("#33483B")
        muted=HexColor("#59695D")
    if design=="experimental":
        paper=HexColor("#F5EEE4") if edition=="screen" else HexColor("#FFFFFF")
        ink=HexColor("#282630")
        accent=HexColor("#923C31") if edition=="screen" else HexColor("#4A4343")
        muted=HexColor("#6C625D")
    sans,bold,serif=font_setup()
    filename=Path(spec.get("output","publication.pdf")).name
    target=ROOT/filename
    c=canvas.Canvas(str(target),pagesize=(W,H),pageCompression=1)
    c.setTitle(spec["title"]);c.setAuthor(spec.get("author","Illustrated PDF Pipeline"))
    page=0
    def base(section_name):
        nonlocal page
        page+=1
        c.setFillColor(paper);c.rect(0,0,W,H,fill=1,stroke=0)
        c.setFillColor(accent);c.rect(48,H-55,35,3,fill=1,stroke=0)
        c.setFillColor(muted);c.setFont(sans,8)
        c.drawString(48,31,spec["title"][:65])
        c.drawRightString(W-48,31,f"{page:02d}")
    def cover_photo(index, frame):
        """Opt-in decorative cover crops; documentary plates stay complete."""
        image_spec=sections[index].get("image",{})
        fit=image_spec.get("cover_fit","contain")
        focal=image_spec.get("cover_focal",[.5,.5])
        min_ppi=(int(press_opts.get("min_effective_ppi",240))
                 if fit=="cover" and edition=="print" and press_opts else None)
        geometry=draw_image(c,assets[index][0],frame,fit,focal,min_ppi)
        if geometry["editorially_cropped"]:
            assets[index][1].setdefault("image_modifications",[]).append(
                f"Cover panel {index+1:02d}: editorial crop at focal "
                f"{geometry['focal']}; original source retained.")

    # The contents uses chapter numbers, not guessed physical page numbers.
    # Later chapters can start on different sheets when earlier text flows.
    max_toc=10
    contents_pages=(len(sections)+max_toc-1)//max_toc
    per_contents_page=(len(sections)+contents_pages-1)//contents_pages
    for start in range(0,len(sections),per_contents_page):
        base("contents")
        is_first=(start==0)
        if is_first:
            c.setFillColor(ink);c.setFont(bold,10)
            c.drawString(48,H-110,"ILLUSTRATED EDITION")
            y=paragraph(c,spec["title"],48,H-175,W-96,bold,37,44,ink,limit=4)
            y=paragraph(c,spec.get("subtitle",""),48,y-22,W-100,serif,16,24,muted,limit=5)
            c.setStrokeColor(accent);c.setLineWidth(1.2)
            c.line(48,y-35,W-48,y-35)
            c.setFont(bold,10);c.setFillColor(ink);c.drawString(48,y-69,"CONTENTS")
            cy=y-104
        else:
            c.setFillColor(ink);c.setFont(bold,24)
            c.drawString(48,H-129,"CONTENTS / CONTINUED")
            cy=H-182
        for i in range(start,min(start+per_contents_page,len(sections))):
            item=sections[i]
            c.setFont(serif,17);c.setFillColor(ink)
            c.drawString(55,cy,item["title"][:48])
            c.setFont(sans,9);c.setFillColor(accent)
            c.drawRightString(W-55,cy,f"{i+1:02d}")
            c.linkRect("",f"section{i+1}",Rect=(48,cy-7,W-48,cy+19),relative=0,thickness=0)
            cy-=35
        if cy<68: raise ValueError("Contents page overfull; shorten title/subtitle")
        # When a short editorial has two or three subjects, make the opening
        # page a genuine illustrated cover rather than an almost blank TOC.
        # Both source photographs remain uncropped and proportionally scaled.
        if is_first and 2<=len(sections)<=3 and design=="editorial" and edition=="screen":
            panel_x,panel_y,panel_w,panel_h=48,86,W-96,265
            c.setFillColor(ink);c.rect(panel_x,panel_y,panel_w,panel_h,fill=1,stroke=0)
            for j,(box_x,box_w) in enumerate(((61,275),(355,175))):
                cover_photo(j,(box_x,115,box_w,219))
            c.setFillColor(paper);c.setFont(sans,8)
            c.drawString(61,99,sections[0]["title"].upper()[:35])
            c.drawString(355,99,sections[1]["title"].upper()[:22])
        if is_first and 2<=len(sections)<=3 and design=="editorial" and edition=="print":
            # A paper-conscious photographic opening, not a vacant TOC or
            # the dark full-ink screen diptych. Both plates stay uncropped.
            c.setStrokeColor(HexColor("#C1C1C1"));c.setLineWidth(.7)
            c.line(48,352,W-48,352)
            for j,(box_x,box_w) in enumerate(((53,274),(357,185))):
                cover_photo(j,(box_x,111,box_w,220))
                c.setFillColor(ink);c.setFont(sans,8)
                c.drawString(box_x,96,f"PLATE {j+1:02d}  /  "+sections[j]["title"].upper()[:26])
            c.setStrokeColor(HexColor("#C1C1C1"))
            c.line(48,87,W-48,87)
        if is_first and 2<=len(sections)<=3 and design=="museum" and edition=="screen":
            # Pale, asymmetrical gallery preview instead of the editorial
            # edition's dark diptych. Nothing is cropped or stretched.
            x0,y0=48,83
            c.setFillColor(HexColor("#E8E3DB"))
            c.rect(x0,y0,W-96,272,fill=1,stroke=0)
            for j,(box_x,box_w) in enumerate(((63,293),(374,154))):
                cover_photo(j,(box_x,114,box_w,218))
            c.setFont(bold,8);c.setFillColor(ink)
            c.drawString(63,98,"PLATE 01  /  "+sections[0]["title"].upper()[:31])
            c.drawString(374,98,"PLATE 02  /  "+sections[1]["title"].upper()[:14])
        if is_first and 2<=len(sections)<=3 and design=="scientific":
            # A research-figure index, not an unillustrated cover or a museum
            # object diptych. Documentary images stay fully visible by default.
            c.setStrokeColor(HexColor("#CBD4D8"));c.setLineWidth(.75)
            c.line(48,369,W-48,369)
            c.setFillColor(HexColor("#F2F5F5") if edition=="screen" else HexColor("#FAFAFA"))
            c.rect(48,85,W-96,271,fill=1,stroke=0)
            for j in range(2):
                bx=58+j*249
                cover_photo(j,(bx,122,229,213))
                c.setFont(bold,8);c.setFillColor(ink)
                c.drawString(bx,105,f"FIGURE {j+1:02d}   /   "+sections[j]["title"].upper()[:23])
        if is_first and 2<=len(sections)<=3 and design=="reference":
            c.setFillColor(HexColor("#E4EBE1") if edition=="screen" else HexColor("#F4F5F2"))
            c.rect(48,85,W-96,268,fill=1,stroke=0)
            for j in range(2):
                bx=59+j*249
                cover_photo(j,(bx,134,228,192))
                c.setFillColor(accent);c.setFont(bold,8)
                c.drawString(bx,114,f"ENTRY {j+1:02d}  /  "+sections[j]["title"].upper()[:22])
            c.setFillColor(muted);c.setFont(sans,8)
            c.drawString(59,96,"ORIGINAL PHOTOGRAPHS  /  DOCUMENTED SOURCES")
        if is_first and 2<=len(sections)<=3 and design=="experimental":
            # An asymmetrical exhibition-directory cover, not the generic
            # centered diptych. Source photographs remain fully visible.
            c.setFillColor(HexColor("#27262C") if edition=="screen" else HexColor("#F0ECE8"))
            c.rect(48,84,W-96,274,fill=1,stroke=0)
            c.setFillColor(accent);c.rect(48,84,8,274,fill=1,stroke=0)
            for j,(bx,bw,bh) in enumerate(((69,263,221),(363,164,173))):
                cover_photo(j,(bx,120,bw,bh))
                c.setFillColor(HexColor("#FFF4E8") if edition=="screen" else ink)
                c.setFont(bold,8)
                c.drawString(bx,103,f"NO. {j+1:02d}  /  "+sections[j]["title"].upper()[:19])
            c.setFillColor(HexColor("#FFF4E8") if edition=="screen" else accent)
            c.setFont(bold,8.5)
            c.drawString(363,308,"OBJECTS / IMAGES")
            c.setStrokeColor(HexColor("#D7B1A1") if edition=="screen" else accent)
            c.line(352,108,352,336)
        c.showPage()
    for i,(section,(path,meta)) in enumerate(zip(sections,assets)):
        if design=="museum":
            render_gallery_chapter(c,section,path,meta,i,W,H,base,
                                   (sans,bold,serif),(ink,accent,muted,paper),wrap)
            continue
        if design=="scientific":
            render_scientific_chapter(c,section,path,meta,i,W,H,base,
                                      (sans,bold,serif),(ink,accent,muted,paper),
                                      wrap,edition=edition,press_opts=press_opts)
            continue
        if design=="reference":
            render_reference_chapter(c,section,path,meta,i,W,H,base,
                                     (sans,bold,serif),(ink,accent,muted,paper),
                                     wrap,edition=edition,press_opts=press_opts)
            continue
        if design=="experimental":
            render_experimental_chapter(c,section,path,meta,i,W,H,base,
                                        (sans,bold,serif),(ink,accent,muted,paper),
                                        wrap,edition=edition,press_opts=press_opts)
            continue
        def continued():
            c.showPage()
            base(section["title"])
            c.setFillColor(accent);c.setFont(bold,9)
            c.drawString(48,H-100,section.get("eyebrow","SECTION").upper()[:58]+" / CONTINUED")
            c.setFillColor(ink);c.setFont(serif,26)
            c.drawString(48,H-146,section["title"][:46])
            return H-193
        base(section["title"])
        c.bookmarkPage(f"section{i+1}")
        c.addOutlineEntry(section["title"],f"section{i+1}",level=0)
        c.setFillColor(accent);c.setFont(bold,9)
        c.drawString(48,H-100,section.get("eyebrow","SECTION").upper()[:70])
        y=paragraph(c,section["title"],48,H-154,W-96,serif if design=="museum" else bold,37,44,ink,limit=2)
        image=Image.open(path)
        iw,ih=image.size
        maxw=W-96
        top=y-23
        body_lines=wrap(section.get("body",""),serif,12,W-96)
        fact_lines=[wrap("\u2022 "+fact,sans,9.5,W-105) for fact in section.get("facts",[])]
        cap_lines=wrap(meta["caption"],sans,9,W-96)
        desired_other=len(body_lines)*18+len(cap_lines)*13+sum(len(x)*14+5 for x in fact_lines)+37
        maxh=max(225,min(365,top-105-desired_other))
        scale=min(maxw/iw,maxh/ih)
        # A larger image box is not a substitute for native pixels. Constrain
        # physical print placement rather than claiming that upscaling fixes
        # effective resolution. This protects ordinary unreviewed sources too.
        if edition=="print" and press_opts is not None:
            required_ppi=int(press_opts.get("min_effective_ppi",240))
            if not 36 <= required_ppi <= 1200:
                raise ValueError("min_effective_ppi must be between 36 and 1200")
            scale=min(scale,72.0/required_ppi)
        image_spec=section.get("image",{})
        plate_fit=image_spec.get("plate_fit","contain")
        if plate_fit not in ("contain","cover"):
            raise ValueError("Unknown plate_fit")
        if plate_fit=="cover":
            # An expressly approved photographic banner. The PDF clips the
            # full original image: never create a low-resolution resample.
            frame_h=min(maxh,top-216)
            dw,dh=maxw,frame_h
        else:
            dw,dh=iw*scale,ih*scale
        if top-dh<215: raise ValueError("Image cannot fit alongside heading")
        if edition=="print" and maxw-dw>145:
            # An intentionally asymmetric object plate: a compact editorial
            # folio occupies the white gutter rather than floating the
            # reduced image in an otherwise arbitrary empty rectangle.
            image_x=W-48-dw
            c.setFillColor(accent);c.setFont(bold,9)
            c.drawString(48,top-25,f"PLATE {i+1:02d}")
            c.setFillColor(muted);c.setFont(sans,8)
            c.drawString(48,top-42,"SOURCE PHOTOGRAPH")
            c.setStrokeColor(HexColor("#BFBFBF"));c.setLineWidth(.7)
            c.line(48,top-58,min(image_x-18,159),top-58)
        else:
            image_x=48+(maxw-dw)/2
        if plate_fit=="cover":
            min_ppi=(int(press_opts.get("min_effective_ppi",240))
                     if edition=="print" and press_opts is not None else None)
            geometry=draw_image(c,path,(48,top-dh,dw,dh),"cover",
                                image_spec.get("plate_focal",[.5,.5]),
                                min_effective_ppi=min_ppi)
            if geometry["editorially_cropped"]:
                meta.setdefault("image_modifications",[]).append(
                    f"Chapter {i+1:02d} photographic banner: editorial crop "
                    f"at focal {geometry['focal']}; original source retained.")
                c.setFillColor(accent);c.setFont(sans,7)
                c.drawRightString(W-48,top-dh-10,
                                  "EDITED FRAME / ORIGINAL IN IMAGE SOURCES")
        else:
            c.drawImage(str(path),image_x,top-dh,width=dw,height=dh)
        y=top-dh-21
        y=paragraph(c,meta["caption"],48,y,W-96,sans,9,13,muted,limit=10)-14
        # Flow paragraphs across sheets, requiring at least two lines before a break.
        remaining=list(body_lines)
        while remaining:
            available=max(0,int((y-99)/18))
            if available<=1 and len(remaining)>1:
                y=continued()
                continue
            if available<=0:
                y=continued()
                continue
            n=min(len(remaining),available)
            if len(remaining)-n==1 and n>2:
                n-=1
            c.setFillColor(ink);c.setFont(serif,12)
            for line in remaining[:n]:
                c.drawString(48,y,line);y-=18
            remaining=remaining[n:]
        y-=16
        # Keep each factual item together. A continuation page is deliberate,
        # never a silent truncation or a partially printed bullet.
        # Keep brief notes in the chapter. Longer inventories become intentionally
        # composed two-column evidence spreads instead of sparse accidental continuations.
        total_fact_height=sum(len(lines)*14+5 for lines in fact_lines)
        if fact_lines and y-total_fact_height<82:
            c.showPage()
            clean_facts=[wrap(fact,serif,9.5,198)
                         for fact in section.get("facts",[])]
            heights=[max(57,len(lines)*16+20) for lines in clean_facts]
            if max(heights)>420: raise ValueError("One factual item exceeds a column")
            # Balance the number of notes across all sheets, rather than filling
            # one column and abandoning the next sheet with one isolated item.
            sheet_count=1
            while True:
                chunk_size=(len(clean_facts)+sheet_count-1)//sheet_count
                pages=[]
                valid=True
                for start in range(0,len(clean_facts),chunk_size):
                    end=min(start+chunk_size,len(clean_facts))
                    h=heights[start:end]
                    candidates=sorted(range(len(h)+1),
                        key=lambda cut:abs(sum(h[:cut])-sum(h[cut:])))
                    split=next((cut for cut in candidates
                                if sum(h[:cut])<=420 and sum(h[cut:])<=420),None)
                    if split is None:
                        valid=False
                        break
                    pages.append((start,end,start+split))
                if valid: break
                sheet_count+=1
            for sheet_no,(start,end,split) in enumerate(pages,1):
                base(section["title"])
                c.setFillColor(accent);c.setFont(bold,9)
                c.drawString(48,H-101,
                    section.get("eyebrow","SECTION").upper()[:46]+" / FIELD REGISTER")
                c.setFillColor(ink);c.setFont(serif,34)
                heading={"museum":"OBJECT NOTES","field-guide":"FIELD NOTES",
                         "editorial":"OBSERVATIONS"}[design]
                c.drawString(48,H-158,heading)
                c.setFillColor(muted);c.setFont(sans,9)
                c.drawString(50,H-185,
                    f"CHAPTER {i+1:02d}    /    {len(clean_facts)} ENTRIES"
                    +(f"    /    SHEET {sheet_no}" if len(pages)>1 else ""))
                # The small repeated photograph supplies a visual anchor without
                # stealing space or changing the original image's proportions.
                pw,ph=Image.open(path).size
                k=min(75/pw,75/ph)
                c.drawImage(str(path),W-137,H-198,
                            width=pw*k,height=ph*k)
                c.setStrokeColor(accent);c.setLineWidth(.8)
                c.line(48,H-222,W-48,H-222)
                c.setStrokeColor(HexColor("#C7C5BC"))
                c.line(W/2,111,W/2,H-254)
                def draw_register(column,indices):
                    x=52 if column==0 else W/2+18
                    ty=H-273
                    for pos in indices:
                        lines=clean_facts[pos]
                        c.setFillColor(accent);c.setFont(bold,8.5)
                        c.drawString(x,ty,f"{pos+1:02d}")
                        c.setFillColor(ink);c.setFont(serif,9.5)
                        for row,line in enumerate(lines):
                            c.drawString(x+33,ty-16*row,line)
                        ty-=heights[pos]
                draw_register(0,range(start,split))
                draw_register(1,range(split,end))
                c.setFillColor(muted);c.setFont(sans,8)
                c.drawString(48,76,("PHOTOGRAPH / "+meta.get("credit",""))[:70])
                c.showPage()
        else:
            for lines in fact_lines:
                c.setFillColor(ink);c.setFont(sans,9.5)
                for line in lines:
                    c.drawString(52,y,line);y-=14
                y-=5
            c.showPage()
    # Aggregate identical images. Preserve all distinct credits and source URLs,
    # along with the chapters where the image appears; never silently discard
    # provenance when a repeated photograph has variant metadata.
    credit_records=aggregate_credits(assets,sections)
    sources_file = ROOT / (target.stem + "-image-sources.txt")
    write_image_sources(sources_file, spec["title"], [
        {**meta, "title": section["title"]}
        for section, (_, meta) in zip(sections, assets)])
    include_source_page = spec.get("include_source_page", False)
    if not isinstance(include_source_page, bool):
        raise ValueError("include_source_page must be a boolean")
    # For short editorial publications, sources deserve their own illustrated
    # visual register. A source photograph is shown beside each rights record,
    # rather than hiding attribution in tiny footnotes and acres of whitespace.
    if include_source_page:
        if len(credit_records) <= 2:
            base("credits")
            c.setFillColor(ink);c.setFont(bold,30)
            c.drawString(48,H-142,"IMAGE SOURCES")
            c.setFillColor(muted);c.setFont(sans,9)
            c.drawString(48,H-166,
                         f"{len(credit_records)} DISTINCT IMAGES / PROVENANCE AND RIGHTS REVIEW")
            asset_lookup={meta["sha256"]:path for path,meta in assets}
            cy=H-222
            for i,record in enumerate(credit_records,1):
                c.setStrokeColor(HexColor("#C7C5BC"));c.setLineWidth(.7)
                c.line(48,cy+17,W-48,cy+17)
                c.setFillColor(accent);c.setFont(bold,9)
                c.drawString(48,cy,f"SOURCE {i:02d}")
                left_width=340
                body_y=paragraph(c,record["caption"],48,cy-26,left_width,
                                 serif,14,18,ink,limit=4)-11
                byline=" / ".join(record["credits"]) or "Creator not documented"
                body_y=paragraph(c,byline,48,body_y,left_width,sans,9,14,muted,limit=4)-7
                chapter_nums=", ".join(f"{ch['number']:02d}" for ch in record["chapters"])
                body_y=paragraph(c,"USED IN CHAPTERS "+chapter_nums,48,body_y,
                                 left_width,bold,8.5,12,accent,limit=3)-9
                license_text=", ".join(record["licenses"]) or "License not documented"
                rights_line=("REVIEW REQUIRED / " if record["rights_review_required"]
                             else "REVIEWED IN SPEC / ")+license_text
                body_y=paragraph(c,rights_line,48,body_y,left_width,
                                 sans,8,11,ink,limit=4)-5
                if record["modifications"]:
                    body_y=paragraph(c,"EDITORIAL CROP / original image retained",
                                     48,body_y,left_width,bold,8,11,accent,limit=2)-4
                for url in record["sources"]+record.get("license_urls",[]):
                    if not url.startswith("https://"): continue
                    top=body_y
                    body_y=paragraph(c,url,48,body_y,left_width,sans,7,10,muted,limit=5)-5
                    c.linkURL(url,(48,body_y+4,48+left_width,top+6),
                              relative=0,thickness=0)
                image_file=asset_lookup[record["sha256"]]
                img=Image.open(image_file)
                iw,ih=img.size
                factor=min(118/iw,152/ih)
                dw,dh=iw*factor,ih*factor
                c.drawImage(str(image_file),W-48-118+(118-dw)/2,
                            cy-148+(152-dh)/2,width=dw,height=dh)
                cy-=226
        else:
            base("credits")
            c.setFillColor(ink);c.setFont(bold,30)
            c.drawString(48,H-142,"IMAGE CREDITS")
            c.setFillColor(muted);c.setFont(sans,9)
            c.drawString(48,H-165,f"{len(credit_records)} DISTINCT SOURCE IMAGES")
            y=H-206
            for i,record in enumerate(credit_records,1):
                chapter_nums=", ".join(f"{ch['number']:02d}" for ch in record["chapters"])
                title=f"{i:02d}  {record['caption']}"
                captions=wrap(title,bold,10,W-96)
                byline="  /  ".join(record["credits"]) or "Uncredited source"
                bylines=wrap(byline,sans,9,W-96)
                usage="SECTIONS "+chapter_nums
                usages=wrap(usage,sans,8.5,W-96)
                license_line=(("License metadata: "+", ".join(record["licenses"])) if record["licenses"]
                              else "License: not documented")
                if record.get("rights_review_required",True):
                    license_line+=" / RIGHTS REVIEW REQUIRED"
                rights=wrap(license_line,sans,8,W-96)
                sources=[line for url in record["sources"] for line in wrap(url,sans,7.5,W-96)]
                mods=wrap(" / ".join(record["modifications"]),sans,8,W-96)
                needed=len(captions)*15+len(bylines)*14+len(usages)*12+len(rights)*12+len(sources)*12+len(mods)*12+56
                if y-needed<75:
                    c.showPage();base("credits")
                    c.setFillColor(ink);c.setFont(bold,24)
                    c.drawString(48,H-130,"IMAGE CREDITS / CONTINUED")
                    y=H-174
                y=paragraph(c,title,48,y,W-96,bold,10,15,ink,limit=20)-7
                y=paragraph(c,byline,48,y,W-96,sans,9,14,muted,limit=20)-4
                y=paragraph(c,usage,48,y,W-96,sans,8.5,12,accent,limit=20)-6
                y=paragraph(c,license_line,48,y,W-96,sans,8,12,muted,limit=20)-5
                if mods:
                    y=paragraph(c," / ".join(record["modifications"]),
                                48,y,W-96,sans,8,12,accent,limit=20)-5
                for url in record["sources"]:
                    top=y
                    y=paragraph(c,url,48,y,W-96,sans,7.5,12,muted,limit=40)-7
                    if url.startswith("https://"):
                        c.linkURL(url,(48,y+5,W-48,top+7),relative=0,thickness=0)
                y-=20
        c.showPage()
    c.save()
    # Natural language is declared but is not a substitute for PDF tagging.
    declare_pdf_language(target,language)

    pdf=fitz.open(str(target))
    distinct={img[0] for page in pdf for img in page.get_images(full=True)}
    unique_sources=len({meta["sha256"] for _,meta in assets})
    photographed_pages=sum(bool(page.get_images(full=True)) for page in pdf)
    if len(distinct)<unique_sources or photographed_pages<len(assets):
        raise RuntimeError(f"Embedded source images/pages incomplete: unique={len(distinct)}/{unique_sources}; pages={photographed_pages}/{len(assets)}")
    for i,p in enumerate(pdf):
        p.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).save(str(ROOT/f"{target.stem}_page_{i+1:02d}.png"))
    reader=write_accessible_reader(spec,assets,credit_records,target,ROOT)
    tagged_result=None
    if spec.get("tagged_pdf"):
        if reader is None:
            raise ValueError("tagged_pdf requires the semantic HTML reader")
        tagged_target=ROOT/(target.stem+"-tagged.pdf")
        tagged_result=write_tagged_reading_pdf(
            reader, tagged_target,
            [section["image"]["alt_text"].strip() for section in sections],
            language, include_source_page=include_source_page)
        (ROOT/"tagged_pdf_report.json").write_text(
            json.dumps(tagged_result,indent=2),encoding="utf-8")
        with fitz.open(str(tagged_target)) as tagged_document:
            for index,page in enumerate(tagged_document,1):
                page.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).save(
                    str(ROOT/f"{tagged_target.stem}_page_{index:02d}.png"))
    audit=pdf_accessibility_audit(target,reader_available=reader is not None)
    (ROOT/"accessibility_report.json").write_text(json.dumps(audit,indent=2))
    manifest={"image_sources_txt":sources_file.name,"include_source_page":include_source_page,"title":spec["title"],"pages":len(pdf),"embedded_images":len(distinct),"unique_source_images":unique_sources,"image_pages":photographed_pages,"required_images":len(assets),"edition":edition,"design":design,"images":[meta for _,meta in assets],"credit_records":credit_records,"unique_credits":len(credit_records)}
    manifest["accessibility"]={
        "pdf_audit":"accessibility_report.json",
        "tagged_pdf_verified":False,
        "document_language":audit["language"],
        "semantic_html_companion":reader.name if reader is not None else None,
        "html_requires_human_authored_alt":True,
        "tagged_reading_pdf":tagged_target.name if tagged_result else None,
        "tagged_reading_pdf_report":"tagged_pdf_report.json" if tagged_result else None,
        "tagged_reading_pdf_structure_checked":bool(tagged_result),
        "tagged_reading_pdf_pdf_ua_certified":False}
    # A source image can have an editor's declaration but still lack
    # complete, internally consistent evidence. Never call that clearance.
    pending=[i+1 for i,meta in enumerate(manifest['images'])
             if meta.get('rights_review_required',True)]
    manifest['rights_review_summary']={
        'policy': spec.get('rights_policy','review'),
        'source_image_count': len(manifest['images']),
        'evidence_complete_count': len(manifest['images'])-len(pending),
        'pending_chapters': pending,
        'all_evidence_complete': not pending,
        'legal_clearance_certified': False,
        'notes': 'Internal consistency of editor assertions, not proof of ownership, permission, copyright status or license compliance.'}
    if spec.get('rights_policy')=='reviewed_only' and pending:
        raise RuntimeError('Strict rights release requires evidence for all chapters')
    if press_opts is not None:
        from prepress import make_print_proof
        press_filename="press-"+target.name
        press_report=ROOT/"press_preflight.json"
        result=make_print_proof(target,ROOT/press_filename,
            bleed_mm=press_opts.get("bleed_mm",3),
            crop_marks=press_opts.get("crop_marks",True),
            min_effective_ppi=press_opts.get("min_effective_ppi",240),
            safe_mm=press_opts.get("safe_mm",8),
            strict=press_opts.get("strict",False),
            report_path=press_report)
        result["raster_color_management"]=[
            {"chapter":i+1, "source":meta.get("source", ""),
             "audit":meta.get("color_management", {})}
            for i,(_,meta) in enumerate(assets)]
        untagged=[entry["chapter"] for entry in result["raster_color_management"]
                  if entry["audit"].get("operation")=="untagged_rgb_assumed_srgb"]
        result["untagged_source_color_assumptions"]=untagged
        if untagged:
            result["warnings"].append(
                f"Original photos in chapters {untagged} had no embedded ICC profile; "
                "sRGB was assumed. This is not a validated press conversion.")
        press_report.write_text(json.dumps(result,indent=2))
        manifest["print_proof"]={
            "file":press_filename,"preflight":"press_preflight.json",
            "status":result["status"],
            "pdf_x_compliant":result["pdf_x_compliant"],
            "full_bleed_artwork":result["full_bleed_artwork"],
            "photo_color_management":"sRGB-normalized source photos; no press output intent",
            "untagged_source_color_assumptions":untagged}
    (ROOT/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print("VERIFIED",target,"pages",len(pdf),"images",len(distinct))
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("spec")
    args=parser.parse_args()
    publication(json.loads(Path(args.spec).read_text()))
