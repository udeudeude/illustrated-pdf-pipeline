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

ROOT=Path("output")
ROOT.mkdir(exist_ok=True)
S=requests.Session()
S.headers["User-Agent"]="IllustratedPDFPipeline/1.0 (educational publication; github.com/udeudeude/illustrated-pdf-pipeline)"
def get(url):
    if not url.startswith("https://"): raise ValueError("Only HTTPS sources accepted")
    error=None
    for attempt in range(4):
        try:
            r=S.get(url,timeout=40)
            r.raise_for_status()
            if len(r.content)>25_000_000: raise ValueError("Image exceeds 25MB")
            return r
        except requests.RequestException as e:
            error=e
            time.sleep(attempt+1)
    raise RuntimeError(f"Download failed: {url}: {error}")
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
def acquire(item,index):
    url=source_url(item)
    if url.startswith("//"): url="https:"+url
    if url.startswith("http://"): url="https://"+url[7:]
    raw=get(url).content
    if len(raw)<4000: raise RuntimeError("Suspiciously small image")
    image=Image.open(BytesIO(raw)); image.verify()
    image=ImageOps.exif_transpose(Image.open(BytesIO(raw))).convert("RGB")
    if min(image.size)<250: raise RuntimeError("Image resolution insufficient")
    path=ROOT/f"image_{index:02d}.jpg"
    image.save(path,quality=92,optimize=True)
    return path,{"source":item.get("source",item["url"]),"download":url,"credit":item.get("credit",""),"caption":item.get("caption",""),"dimensions":image.size,"sha256":hashlib.sha256(raw).hexdigest()}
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
    if not sections: raise ValueError("At least one section required")
    assets=[acquire(s["image"],i+1) for i,s in enumerate(sections)]
    edition=spec.get("edition","screen")
    if edition not in ("screen","print"): raise ValueError("Unknown edition")
    design=spec.get("design","editorial")
    if design not in ("editorial","field-guide","museum"): raise ValueError("Unknown design")
    W,H=595.28,841.89
    paper=HexColor("#F5F0E6") if edition=="screen" else HexColor("#FFFFFF")
    ink=HexColor("#1E252B")
    accent=HexColor("#B44332") if edition=="screen" else HexColor("#444444")
    muted=HexColor("#657077")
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
                photo_path=assets[j][0]
                photo=Image.open(photo_path)
                iw,ih=photo.size
                scale=min(box_w/iw,219/ih)
                dw,dh=iw*scale,ih*scale
                c.drawImage(str(photo_path),box_x+(box_w-dw)/2,115+(219-dh)/2,width=dw,height=dh)
            c.setFillColor(paper);c.setFont(sans,8)
            c.drawString(61,99,sections[0]["title"].upper()[:35])
            c.drawString(355,99,sections[1]["title"].upper()[:22])
        c.showPage()
    for i,(section,(path,meta)) in enumerate(zip(sections,assets)):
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
        dw,dh=iw*scale,ih*scale
        if top-dh<215: raise ValueError("Image cannot fit alongside heading")
        c.drawImage(str(path),48+(maxw-dw)/2,top-dh,width=dw,height=dh)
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
        for lines in fact_lines:
            needed=len(lines)*14+5
            if y-needed<82:
                y=continued()
            c.setFillColor(ink);c.setFont(sans,9.5)
            for line in lines:
                c.drawString(52,y,line);y-=14
            y-=5
        c.showPage()
    # Image credits can continue for documents of arbitrary section count.
    base("credits")
    c.setFillColor(ink);c.setFont(bold,30)
    c.drawString(48,H-142,"IMAGE CREDITS")
    y=H-192
    for i,(_,meta) in enumerate(assets):
        lines1=wrap(f"{i+1:02d}  {meta['caption']}",bold,10,W-96)
        lines2=wrap(meta["credit"],sans,9,W-96)
        lines3=wrap(meta["source"],sans,7.5,W-96)
        needed=len(lines1)*15+len(lines2)*14+len(lines3)*12+39
        if y-needed<65:
            c.showPage();base("credits")
            c.setFillColor(ink);c.setFont(bold,24)
            c.drawString(48,H-130,"IMAGE CREDITS / CONTINUED")
            y=H-174
        y=paragraph(c,f"{i+1:02d}  {meta['caption']}",48,y,W-96,bold,10,15,ink,limit=20)-8
        y=paragraph(c,meta["credit"],48,y,W-96,sans,9,14,muted,limit=20)-6
        y=paragraph(c,meta["source"],48,y,W-96,sans,7.5,12,muted,limit=40)-25
    c.showPage();c.save()
    pdf=fitz.open(str(target))
    distinct={img[0] for page in pdf for img in page.get_images(full=True)}
    unique_sources=len({meta["sha256"] for _,meta in assets})
    photographed_pages=sum(bool(page.get_images(full=True)) for page in pdf)
    if len(distinct)<unique_sources or photographed_pages<len(assets):
        raise RuntimeError(f"Embedded source images/pages incomplete: unique={len(distinct)}/{unique_sources}; pages={photographed_pages}/{len(assets)}")
    for i,p in enumerate(pdf):
        p.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).save(str(ROOT/f"{target.stem}_page_{i+1:02d}.png"))
    manifest={"title":spec["title"],"pages":len(pdf),"embedded_images":len(distinct),"unique_source_images":unique_sources,"image_pages":photographed_pages,"required_images":len(assets),"edition":edition,"design":design,"images":[meta for _,meta in assets]}
    (ROOT/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print("VERIFIED",target,"pages",len(pdf),"images",len(distinct))
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("spec")
    args=parser.parse_args()
    publication(json.loads(Path(args.spec).read_text()))
