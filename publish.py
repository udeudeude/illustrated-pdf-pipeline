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
        trial=(current+" "+word).strip()
        if pdfmetrics.stringWidth(trial,font,size)>width and current:
            lines.append(current); current=word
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
    base("cover")
    c.setFillColor(ink);c.setFont(bold,10);c.drawString(48,H-110,"ILLUSTRATED EDITION")
    y=paragraph(c,spec["title"],48,H-175,W-96,bold,37,44,ink,limit=4)
    y=paragraph(c,spec.get("subtitle",""),48,y-22,W-100,serif,16,24,muted,limit=5)
    c.setStrokeColor(accent);c.setLineWidth(1.2);c.line(48,y-35,W-48,y-35)
    c.setFont(sans,10);c.setFillColor(ink)
    c.drawString(48,y-69,"CONTENTS")
    cy=y-104
    for i,s in enumerate(sections):
        c.setFont(serif,17);c.drawString(55,cy,s["title"][:48])
        c.setFont(sans,9);c.drawRightString(W-55,cy,str(i+2).zfill(2))
        cy-=35
    if cy<85: raise ValueError("Too many sections for single contents page")
    c.showPage()
    for i,(section,(path,meta)) in enumerate(zip(sections,assets)):
        base(section["title"])
        c.bookmarkPage(f"section{i+1}")
        c.addOutlineEntry(section["title"],f"section{i+1}",level=0)
        c.setFillColor(accent);c.setFont(bold,9)
        c.drawString(48,H-100,section.get("eyebrow","SECTION").upper()[:70])
        y=paragraph(c,section["title"],48,H-154,W-96,serif if design=="museum" else bold,37,44,ink,limit=2)
        image=Image.open(path)
        iw,ih=image.size
        maxw,maxh=W-96,365
        scale=min(maxw/iw,maxh/ih)
        dw,dh=iw*scale,ih*scale
        top=y-23
        if top-dh<250: raise ValueError("Image and text do not fit page")
        c.drawImage(str(path),48+(maxw-dw)/2,top-dh,width=dw,height=dh)
        y=top-dh-21
        y=paragraph(c,meta["caption"],48,y,W-96,sans,9,13,muted,limit=3)-14
        y=paragraph(c,section.get("body",""),48,y,W-96,serif,12,18,ink,limit=7)-16
        for fact in section.get("facts",[]):
            if y<80: raise ValueError("Facts overflow page")
            y=paragraph(c,"• "+fact,52,y,W-105,sans,9.5,14,ink,limit=2)-5
        c.showPage()
    base("credits")
    c.setFillColor(ink);c.setFont(bold,30);c.drawString(48,H-142,"IMAGE CREDITS")
    y=H-192
    for i,(_,meta) in enumerate(assets):
        y=paragraph(c,f"{i+1:02d}  {meta['caption']}",48,y,W-96,bold,10,15,ink,limit=3)-8
        y=paragraph(c,meta["credit"],48,y,W-96,sans,9,14,muted,limit=2)-6
        y=paragraph(c,meta["source"],48,y,W-96,sans,7.5,12,muted,limit=5)-25
        if y<65: raise ValueError("Credits overflow; use fewer images per document")
    c.showPage();c.save()
    pdf=fitz.open(str(target))
    distinct={img[0] for page in pdf for img in page.get_images(full=True)}
    if len(distinct)<len(assets): raise RuntimeError(f"Embedded images missing: {len(distinct)}/{len(assets)}")
    for i,p in enumerate(pdf):
        p.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).save(str(ROOT/f"page_{i+1:02d}.png"))
    manifest={"title":spec["title"],"pages":len(pdf),"embedded_images":len(distinct),"required_images":len(assets),"edition":edition,"design":design,"images":[meta for _,meta in assets]}
    (ROOT/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print("VERIFIED",target,"pages",len(pdf),"images",len(distinct))
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("spec")
    args=parser.parse_args()
    publication(json.loads(Path(args.spec).read_text()))
