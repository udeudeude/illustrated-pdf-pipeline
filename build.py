"""Download actual online images, embed them, and fail if any image is missing."""
from pathlib import Path
from io import BytesIO
import hashlib, json, time
import requests
from PIL import Image, ImageOps
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as PdfImage, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
import fitz

OUT=Path("output"); OUT.mkdir(exist_ok=True)
SOURCES=[
 ("HackerBox 0066", "https://hackerboxes.com/products/hackerbox-0066-radio-star"),
 ("Dada artwork", "https://commons.wikimedia.org/wiki/File:Marcel_Duchamp,_1917,_Fountain,_photograph_by_Alfred_Stieglitz.jpg")
]
session=requests.Session()
session.headers.update({"User-Agent":"IllustratedPDFResearch/0.1 (educational illustration; contact via GitHub repository)"})
def fetch(url):
    last=None
    for i in range(4):
        try:
            r=session.get(url,timeout=35)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            last=e; time.sleep(i+1)
    raise RuntimeError(f"Download failed {url}: {last}")
def wikimedia():
    api="https://commons.wikimedia.org/w/api.php"
    name="File:Marcel Duchamp, 1917, Fountain, photograph by Alfred Stieglitz.jpg"
    j=fetch(api+"?action=query&format=json&prop=imageinfo&iiprop=url&iiurlwidth=800&titles="+requests.utils.quote(name)).json()
    info=next(iter(j["query"]["pages"].values()))["imageinfo"][0]
    return info.get("thumburl") or info["url"]
def hackerbox():
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(fetch(SOURCES[0][1]).text,"html.parser")
    tag=soup.find("meta",attrs={"property":"og:image"})
    if not tag or not tag.get("content"): raise RuntimeError("Product photograph not found")
    url=tag["content"]
    if url.startswith("//"): url="https:"+url
    return url
def acquire(label,url):
    data=fetch(url).content
    if len(data)<5000: raise RuntimeError(f"{label}: suspiciously small image")
    im=Image.open(BytesIO(data))
    im.verify()
    im=Image.open(BytesIO(data))
    im=ImageOps.exif_transpose(im).convert("RGB")
    if min(im.size)<250: raise RuntimeError(f"{label}: insufficient image resolution {im.size}")
    path=OUT/(label.lower().replace(" ","_")+".jpg")
    im.save(path,quality=90,optimize=True)
    return path,{"label":label,"source":url,"dimensions":list(im.size),"sha256":hashlib.sha256(data).hexdigest()}
items=[]
for label,url in [("HackerBox 0066",hackerbox()),("Dada artwork",wikimedia())]:
    items.append(acquire(label,url))
styles=getSampleStyleSheet()
styles["Title"].textColor=colors.HexColor("#202734")
doc=SimpleDocTemplate(str(OUT/"hackerbox_0066_and_dada.pdf"),pagesize=(612,792),rightMargin=54,leftMargin=54,topMargin=48,bottomMargin=48)
story=[Paragraph("HackerBox 0066 & Dada",styles["Title"]),Spacer(1,16)]
story.append(Paragraph("HackerBox 0066: Radio Star",styles["Heading2"]))
contents=["Collectable reference card","FM radio receiver kit with digital tuner","Three-watt, four-ohm loudspeaker","LoRa32 module with OLED display and SMA dipole antenna","Quarter-wave ground-plane SMA antenna kit","Pirate skull Hack The Planet sticker","DedSec hacker sticker","Laser-cut HackerBoxes phone stand"]
story.append(Paragraph("Official box contents: "+ "; ".join(contents)+".",styles["BodyText"]))
for path,meta in items:
    story.append(Spacer(1,14))
    story.append(Paragraph(meta["label"],styles["Heading2"]))
    with Image.open(path) as im: w,h=im.size
    scale=min(490/w,390/h)
    story.append(PdfImage(str(path),width=w*scale,height=h*scale))
    story.append(Spacer(1,6))
    story.append(Paragraph("Source: "+meta["source"].replace("&","&amp;"),styles["BodyText"]))
doc.build(story)
pdf=fitz.open(str(OUT/"hackerbox_0066_and_dada.pdf"))
image_pages=sum(bool(p.get_images(full=True)) for p in pdf)
unique={i[0] for p in pdf for i in p.get_images(full=True)}
if len(unique)<2 or image_pages<2:
    raise RuntimeError(f"PDF verification failed: {len(unique)} distinct images across {image_pages} pages")
for n,p in enumerate(pdf):
    p.get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(str(OUT/f"page_{n+1}.png"))
(OUT/"manifest.json").write_text(json.dumps({"images":[m for _,m in items],"pdf_embedded_images":len(unique),"pages":len(pdf)},indent=2))
print("SUCCESS",len(unique),"embedded images",len(pdf),"pages")
