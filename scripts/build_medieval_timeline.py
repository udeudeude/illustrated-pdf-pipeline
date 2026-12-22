import os, io, json, math, textwrap, requests
from PIL import Image, ImageOps
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from urllib.parse import quote
OUT='output/requests/medieval-timeline-all-illustrated.pdf'
os.makedirs('output/requests',exist_ok=True)
items=[
(500,'King Arthur','legend','King Arthur'),(510,'Merlin','legend','Merlin'),(515,'Beowulf','legend','Beowulf'),(520,'Lancelot','legend','Lancelot'),(525,'Morgan le Fay','legend','Morgan le Fay'),(550,'Tristan and Iseult','legend','Tristan and Iseult'),
(545,'Justinian I','historical','Justinian I'),(790,'Charlemagne','myth','Charlemagne'),(778,'Roland','myth','Roland'),(800,'Ogier the Dane','legend','Ogier the Dane'),(800,'Wayland the Smith','legend','Wayland the Smith'),(800,'Siegfried','legend','Sigurd'),(840,'The Heliand','text','Heliand'),(845,'Ragnar Lodbrok','legend','Ragnar Lodbrok'),(855,'Pope Joan','legend','Pope Joan'),(885,'Alfred the Great','myth','Alfred the Great'),
(1066,'William the Conqueror','historical','William the Conqueror'),(1070,'El Cid','myth','El Cid'),(1170,'Eleanor of Aquitaine','historical','Eleanor of Aquitaine'),(1187,'Saladin','myth','Saladin'),(1191,'Richard the Lionheart','myth','Richard I of England'),(1193,'Robin Hood','legend','Robin Hood'),(1215,'Prester John','legend','Prester John'),(1215,'Genghis Khan','historical','Genghis Khan'),(1280,'Marco Polo','myth','Marco Polo'),(1298,'William Wallace','myth','William Wallace'),(1300,'William Tell','legend','William Tell'),(1300,'Pied Piper','legend','Pied Piper of Hamelin'),(1324,'Mansa Musa','historical','Mansa Musa'),(1350,'Till Eulenspiegel','legend','Till Eulenspiegel'),(1430,'Joan of Arc','historical','Joan of Arc'),(1460,'Vlad the Impaler','myth','Vlad the Impaler')]
session=requests.Session()
session.headers.update({'User-Agent':'MedievalTimelineEducationalPoster/1.0 (educational research; contact: timeline@example.org)'})
def get_image(title):
    api='https://en.wikipedia.org/w/api.php'
    try:
        j=session.get(api,params={'action':'query','titles':title,'prop':'pageimages','format':'json','pithumbsize':360,'redirects':1},timeout=18).json()
        pages=list(j['query']['pages'].values())
        u=pages[0].get('thumbnail',{}).get('source')
        if not u: return None,None
        r=session.get(u,timeout=25)
        r.raise_for_status()
        im=Image.open(io.BytesIO(r.content)).convert('RGB')
        return im,u
    except Exception as e:
        print('IMAGE FAILURE',title,str(e)[:130],flush=True)
        return None,None
W,H=4320,1728
c=canvas.Canvas(OUT,pagesize=(W,H),pageCompression=1)
c.setTitle('Medieval Personalities: A Scaled Illustrated Timeline')
paper=HexColor('#FAF8F2');ink=HexColor('#26313B')
colors={'historical':'#1D857A','myth':'#BF7836','legend':'#805FA4','text':'#3776A7'}
c.setFillColor(paper);c.rect(0,0,W,H,fill=1,stroke=0)
c.setFillColor(ink);c.setFont('Helvetica-Bold',53);c.drawString(130,H-112,'MEDIEVAL PERSONALITIES')
c.setFont('Helvetica',26);c.drawString(134,H-158,'HISTORY  /  LEGEND  /  HEROIC LITERATURE     |     450-1500')
for i,(k,label) in enumerate([('historical','Documented'),('myth','Historical, mythologized'),('legend','Legend / uncertain'),('text','Cultural work')]):
    x=135+i*460;c.setFillColor(HexColor(colors[k]));c.roundRect(x,H-230,24,24,6,fill=1,stroke=0);c.setFillColor(ink);c.setFont('Helvetica',20);c.drawString(x+37,H-224,label)
left,right=145,W-145
axis_y=H/2-20
def yearx(y):return left+(y-450)/(1500-450)*(right-left)
c.setStrokeColor(HexColor('#77818A'));c.setLineWidth(4);c.line(left,axis_y,right,axis_y)
for yr in range(450,1501,50):
    x=yearx(yr);c.setStrokeColor(HexColor('#B1B8BB'));c.setLineWidth(1.5);c.line(x,axis_y-12,x,axis_y+12)
    c.setFillColor(ink);c.setFont('Helvetica-Bold',17);c.drawCentredString(x,axis_y-38,str(yr))
# Position cards in two banks, nearest open row, and preserve exact date on axis.
cardw,cardh=205,144
banks=[[],[]]
rows=5
for i,(yr,name,typ,article) in enumerate(sorted(items,key=lambda z:z[0])):
    anchor=yearx(yr)
    desired=max(left,min(right-cardw,anchor-cardw/2))
    bank=i%2
    best=None
    for b in (bank,1-bank):
        for row in range(rows):
            overlaps=[v for v in banks[b] if v[0]==row]
            if not overlaps: pos=desired
            else:
                last=max(v[1] for v in overlaps)
                pos=max(desired,last+cardw+10)
            penalty=(pos-desired)*2 + (b!=bank)*30+row*4
            if pos<=right-cardw and (best is None or penalty<best[0]):best=(penalty,b,row,pos)
    if best is None:
        b=bank;row=i%rows;pos=desired
    else:_,b,row,pos=best
    banks[b].append((row,pos))
    y=axis_y+66+row*(cardh+10) if b==0 else axis_y-76-cardh-row*(cardh+10)
    # bound cards within poster
    if y<62 or y+cardh>H-265: print('CARD OUT',name,y)
    c.setStrokeColor(HexColor(colors[typ]));c.setLineWidth(1.3)
    c.line(anchor,axis_y+8 if b==0 else axis_y-8,pos+cardw/2,y if b==0 else y+cardh)
    c.setFillColor(HexColor(colors[typ]));c.circle(anchor,axis_y,7,fill=1,stroke=0)
    c.setFillColor(HexColor('#FFFFFF'));c.setStrokeColor(HexColor('#D4D8D6'));c.roundRect(pos,y,cardw,cardh,10,fill=1,stroke=1)
    c.setFillColor(HexColor(colors[typ]));c.roundRect(pos,y+cardh-7,cardw,7,3,fill=1,stroke=0)
    im,url=get_image(article)
    if im is not None:
        im=ImageOps.fit(im,(196,91),method=Image.Resampling.LANCZOS,centering=(.5,.35))
        c.drawImage(ImageReader(im),pos+5,y+47,width=cardw-10,height=91,mask='auto')
    else:
        # explicitly marked unavailable, no generic image substituted
        c.setFillColor(HexColor('#ECEAE5'));c.rect(pos+5,y+47,cardw-10,91,fill=1,stroke=0)
        c.setFillColor(HexColor('#6E7477'));c.setFont('Helvetica',13);c.drawCentredString(pos+cardw/2,y+91,'Image unavailable')
    c.setFillColor(ink);c.setFont('Helvetica-Bold',17)
    n=name
    if c.stringWidth(n,'Helvetica-Bold',17)>cardw-14:
        c.setFont('Helvetica-Bold',14)
    c.drawCentredString(pos+cardw/2,y+27,n)
    c.setFillColor(HexColor(colors[typ]));c.setFont('Helvetica-Bold',14);c.drawCentredString(pos+cardw/2,y+9,'c. '+str(yr) if typ=='legend' else str(yr))
    print('ENTRY',name,'IMAGE',bool(im),url or '',flush=True)
c.setFillColor(ink);c.setFont('Helvetica',17)
c.drawString(135,40,'Dates of legendary figures indicate traditional story settings, not documented lifetimes. Artwork depicts later interpretations, not eyewitness portraits.')
c.save()
print('FINISHED',OUT,os.path.getsize(OUT),flush=True)
