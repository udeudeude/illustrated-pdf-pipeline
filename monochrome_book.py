"""Black-ink editorial photo booklet from an editable JSON specification.

Uses Letter pages, black/white/gray vector graphics, greyscale photographic
XObjects, a real typographic hierarchy and no large decorative dark panels.
Images are supplied locally: acquisition/provenance belong to the caller.

Usage: python monochrome_book.py spec.json output.pdf
"""
import argparse
import hashlib
import io
import json
from pathlib import Path

import fitz
from PIL import Image, ImageOps, ImageStat
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from image_sources_txt import write_image_sources

W, H = 612, 792  # US letter, 8.5 by 11 inches
M = 47
INNER = W - M * 2
FONTS = {
    'serif': '/usr/share/fonts/truetype/ebgaramond/EBGaramond12-Regular.ttf',
    'serif-italic': '/usr/share/fonts/truetype/ebgaramond/EBGaramond12-Italic.ttf',
    'serif-bold': '/usr/share/fonts/truetype/ebgaramond/EBGaramond12-Bold.ttf',
    'sans': '/usr/share/fonts/truetype/lato/Lato-Regular.ttf',
    'sans-bold': '/usr/share/fonts/truetype/lato/Lato-Bold.ttf',
    'sans-black': '/usr/share/fonts/truetype/lato/Lato-Black.ttf',
}


def setup_fonts():
    """Use the preferred editorial fonts, with known portable TrueType fallbacks.

    GitHub runners and ChatGPT machines ship different font packages. Never
    prevent a perfectly valid PDF from rendering because a named face moved.
    The supplied skill intentionally contains no font files.
    """
    alternatives = {
        'serif': ('LiberationSerif-Regular.ttf', 'DejaVuSerif.ttf'),
        'serif-italic': ('LiberationSerif-Italic.ttf', 'DejaVuSerif-Italic.ttf'),
        'serif-bold': ('LiberationSerif-Bold.ttf', 'DejaVuSerif-Bold.ttf'),
        'sans': ('LiberationSans-Regular.ttf', 'DejaVuSans.ttf'),
        'sans-bold': ('LiberationSans-Bold.ttf', 'DejaVuSans-Bold.ttf'),
        'sans-black': ('LiberationSans-Bold.ttf', 'DejaVuSans-Bold.ttf'),
    }
    for name, preferred in FONTS.items():
        if name in pdfmetrics.getRegisteredFontNames():
            continue
        choices = [Path(preferred)]
        for filename in alternatives[name]:
            if filename.startswith('Liberation'):
                choices.extend(Path('/usr/share/fonts/truetype')/folder/filename
                               for folder in ('liberation2', 'liberation'))
            else:
                choices.append(Path('/usr/share/fonts/truetype/dejavu')/filename)
        for path in choices:
            if not path.is_file():
                continue
            try:
                pdfmetrics.registerFont(TTFont(name, str(path)))
                break
            except Exception:
                continue
        else:
            raise FileNotFoundError('No usable TrueType font for '+name)


def wrap(text, font, size, max_width):
    lines, line = [], ''
    for word in str(text or '').split():
        if pdfmetrics.stringWidth(word, font, size) > max_width:
            # A too-long source or word cannot corrupt page geometry.
            if line:
                lines.append(line)
                line = ''
            while pdfmetrics.stringWidth(word, font, size) > max_width:
                j = 1
                while j < len(word) and pdfmetrics.stringWidth(word[:j+1], font, size) < max_width:
                    j += 1
                lines.append(word[:j]); word=word[j:]
        trial = (line+' '+word).strip()
        if line and pdfmetrics.stringWidth(trial,font,size) > max_width:
            lines.append(line); line=word
        else:
            line=trial
    if line: lines.append(line)
    return lines


def textblock(c, text, x, top, width, *, font='serif', size=12,
              leading=17.5, gray=0.05, max_lines=100, bottom=0):
    lines=wrap(text,font,size,width)
    if len(lines)>max_lines or top-(len(lines)-1)*leading < bottom:
        raise ValueError('Text does not fit editorial text area: '+str(text)[:85])
    c.setFillGray(gray);c.setFont(font,size)
    for i,line in enumerate(lines):
        c.drawString(x,top-i*leading,line)
    return top-len(lines)*leading


def preprocess_image(path, out, *, lift=9, contrast=1.0):
    """Convert a photographic input into a genuine single-channel print object.

    Photo-specific tonal compensation is intentional; source file is untouched.
    Edits are recorded in the booklet's manifest. No synthetic illustration.
    """
    with Image.open(path) as img:
        img=ImageOps.exif_transpose(img)
        img.load()
        if img.width*img.height > 65_000_000 or min(img.size)<240:
            raise ValueError('Source raster out of supported print bounds')
        original_mode=img.mode
        gray=ImageOps.grayscale(img)
        # Constrain the histogram gently, retaining low-key detail and avoiding
        # crushing dark fabric or overexposing the light agricultural background.
        gray=ImageOps.autocontrast(gray,cutoff=(0.45,0.45),preserve_tone=False)
        lut=[max(0,min(255,int((v/255.0)**(1.0/contrast)*(255-lift)+lift))) for v in range(256)]
        gray=gray.point(lut)
        gray.save(out,'JPEG',quality=91,subsampling=0,optimize=True)
    return {'input':str(path),'original_mode':original_mode,
            'output':str(out),'image_pixels':list(gray.size),
            'tonal_operation':'grayscale; gentle histogram remap; shadow floor '+str(lift),
            'prepared_sha256':hashlib.sha256(Path(out).read_bytes()).hexdigest()}


def draw_photo(c, path, frame, *, contain=True):
    """Place an uncropped photo in the available rectangle, returning its bounds."""
    with Image.open(path) as img:
        if img.mode != 'L': raise ValueError('Only 8-bit grayscale photographic masters allowed')
        x,y,w,h=frame
        z=min(w/img.width,h/img.height)
        iw,ih=img.width*z,img.height*z
        px,py=x+(w-iw)/2,y+(h-ih)/2
        # ImageReader wraps the grayscale JPEG without converting back to RGB.
        c.drawImage(ImageReader(img),px,py,width=iw,height=ih)
    return (px,py,iw,ih)


def rule(c,y,x=M,width=INNER,gray=.65,thickness=.5):
    c.setStrokeGray(gray);c.setLineWidth(thickness);c.line(x,y,x+width,y)


def kicker(c,value,x,y,tracking=1.9,size=8):
    c.setFillGray(.23)
    t=c.beginText(x,y)
    t.setFont('sans-bold',size); t.setCharSpace(tracking);t.setFillGray(.23)
    t.textOut(value.upper());t.setCharSpace(0);c.drawText(t)


def footer(c,publication,index):
    rule(c,43,gray=.82,thickness=.45)
    c.setFillGray(.31);c.setFont('sans',7.4)
    c.drawString(M,28,publication[:68].upper())
    c.drawRightString(W-M,28,f'{index:02d}  /  BLACK INK EDITION')


def page_header(c,title,index,chapter=None):
    kicker(c,'ARCHIVE / FIELD NOTES' if not chapter else chapter,M,H-48,size=7.3)
    c.setFillGray(.40);c.setFont('sans',8)
    c.drawRightString(W-M,H-47,f'{index:02d}')
    rule(c,H-64,gray=.50,thickness=.65)


def paragraph_group(c,paras,x,y,w,*,font='serif',size=12.5,leading=18,bottom=90):
    for para in paras:
        y=textblock(c,para,x,y,w,font=font,size=size,leading=leading,
                    gray=.07,bottom=bottom)-10
    return y


def cover(c,spec,prepared):
    title=spec['title']
    page_header(c,title,1,chapter=spec.get('masthead','ILLUSTRATED / FIELD NOTES'))
    c.bookmarkPage('cover')
    kicker(c,spec.get('series','MONOCHROME DOCUMENTARY'),M,H-115,size=8.0)
    # An actual typographic title, not Helvetica sitting inside a gray box.
    title_lines=wrap(title,'serif',51,INNER)
    if len(title_lines)>3: raise ValueError('Cover title too long')
    y=H-169
    c.setFillGray(0);c.setFont('serif',51)
    for t in title_lines:
        c.drawString(M,y,t);y-=48
    rule(c,y-1,gray=.08,thickness=1.5)
    subtitle=spec.get('subtitle','')
    y=textblock(c,subtitle,M,y-34,INNER*.92,font='serif-italic',size=16.2,
                leading=20,gray=.27,max_lines=3)-12
    xphoto=M+248
    imframe=(xphoto,181,W-M-xphoto,305)
    draw_photo(c,prepared[0]['path'],imframe)
    # Left narrow introductory narrative is deliberately shorter than the photo.
    kicker(c,'AN EDITORIAL NOTE',M,468,size=7.7)
    textblock(c,spec.get('introduction',''),M,436,218,
              size=12.5,leading=17.5,max_lines=15,bottom=185)
    rule(c,160,gray=.73)
    c.setFillGray(.25);c.setFont('sans',8.3)
    c.drawString(M,143,spec.get('source_descriptor','SOURCE PHOTOGRAPHS / DOCUMENTED ORIGINS')[:76])
    textblock(c,spec.get('colophon',''),M,120,INNER,font='sans',
              size=8.6,leading=12.5,gray=.25,max_lines=2,bottom=85)
    footer(c,title,1);c.showPage()


def portrait_plate(c,spec,item,photo,i,number):
    title=spec['title']
    page_header(c,title,number,chapter=item.get('kicker','DOCUMENTARY / PLATE'))
    c.bookmarkPage(f'section{i+1}')
    c.addOutlineEntry(item['title'],f'section{i+1}',level=0)
    x0=M
    xphoto=M
    photo_w=295
    top=H-97
    # Portrait fills the left, reader commentary stacks on the right.
    box=(xphoto,201,photo_w,498)
    bx,by,bw,bh=draw_photo(c,photo['path'],box)
    kicker(c,f'PLATE {i+1:02d}',M+315,top-1)
    title_lines=wrap(item['title'],'serif',27,INNER-317)
    if len(title_lines)>4: raise ValueError('Portrait plate title too long')
    y=top-54
    c.setFillGray(0);c.setFont('serif',27)
    for line in title_lines:c.drawString(M+315,y,line);y-=29
    rule(c,y-8,x=M+315,width=INNER-315,gray=.45)
    y-=38
    paras=item.get('paragraphs') or [item.get('body','')]
    y=paragraph_group(c,paras,M+315,y,INNER-315,size=11.5,leading=16,
                      bottom=315)
    kicker(c,item.get('detail_label','LOOK CLOSELY / FULL FRAME'),M+315,273,size=7)
    c.setFillGray(.27);c.setFont('sans',8.8)
    for n,line in enumerate(wrap(item.get('short_note',''), 'sans',8.8,INNER-315)[:4]):
        c.drawString(M+315,253-n*13,line)
    rule(c,179,gray=.55)
    textblock(c,item.get('caption',''),M,161,INNER*.8,font='sans',size=9,
              leading=12,max_lines=2,bottom=140,gray=.15)
    footer(c,title,number);c.showPage()


def landscape_plate(c,spec,item,photo,i,number):
    title=spec['title']
    page_header(c,title,number,chapter=item.get('kicker','DOCUMENTARY / PLATE'))
    c.bookmarkPage(f'section{i+1}');c.addOutlineEntry(item['title'],f'section{i+1}',level=0)
    kicker(c,f'PLATE {i+1:02d}   /   ' + item.get('image_kind','SOURCE PHOTOGRAPH'),M,H-108)
    title_lines=wrap(item['title'],'serif',35,INNER)
    if len(title_lines)>2:raise ValueError('Landscape plate title too long')
    yy=H-153;c.setFillGray(0);c.setFont('serif',35)
    for line in title_lines:c.drawString(M,yy,line);yy-=37
    rule(c,yy-6,gray=.50)
    photo_top=yy-26
    photo_rect=(M,photo_top-342,INNER,342)
    _,by,_,bh=draw_photo(c,photo['path'],photo_rect)
    capy=photo_rect[1]-17
    kicker(c,'FIGURE / '+f'{i+1:02d}',M,capy,size=7)
    textblock(c,item.get('caption',''),M+91,capy,INNER-95,
              font='sans',size=8.5,leading=11,gray=.19,max_lines=2,bottom=capy-12)
    rule(c,capy-34,gray=.62)
    paras=item.get('paragraphs') or [item.get('body','')]
    x=M;py=capy-65;first=paras[0]
    # Body is two distinct columns with clear editorial separation.
    left_w=247;right_x=M+273;right_w=INNER-273
    y0=textblock(c,first,x,py,left_w,font='serif',size=12,
                 leading=16,max_lines=9,bottom=92)
    if len(paras)>1:
        py2=textblock(c,' '.join(paras[1:]),right_x,py,right_w,
                      font='serif',size=12,leading=16,max_lines=9,bottom=92)
    elif item.get('short_note'):
        kicker(c,item.get('detail_label','IMAGE / CONTEXT'),right_x,py,size=7.2)
        textblock(c,item['short_note'],right_x,py-24,right_w,font='serif-italic',
                  size=12,leading=16,max_lines=8,bottom=92)
    footer(c,title,number);c.showPage()


def sources_page(c,spec,prepared,number):
    title=spec['title']
    page_header(c,title,number,chapter='RESEARCH / IMAGE REGISTER')
    c.bookmarkPage('sources')
    c.addOutlineEntry('Photograph sources','sources',level=0)
    kicker(c,'IMAGE REGISTER  /  SOURCES LINKED, RIGHTS NOT CERTIFIED',M,H-113)
    c.setFont('serif',38);c.setFillGray(0);c.drawString(M,H-164,'Where the images came from')
    c.setFillGray(.29);c.setFont('serif-italic',13.5)
    c.drawString(M,H-191,'Every photograph has a linked original-source record.')
    y=H-239
    for i,(section,photo) in enumerate(zip(spec['sections'],prepared),1):
        rule(c,y+16,gray=.7)
        if len(prepared)==2:
            # A two-photograph source register is a visual closing spread,
            # not a contact sheet of postage-stamp thumbnails. Give each
            # genuine grayscale plate a real presence and constrain the
            # bibliographic text to the opposite margin.
            photo_x=M+307
            draw_photo(c,photo['path'],(photo_x,y-127,INNER-307,129))
            kicker(c,f'{i:02d}  /  PHOTOGRAPH',M,y,size=7)
            c.setFillGray(0);c.setFont('serif',20)
            title_lines=wrap(section['title'],'serif',20,276)
            if len(title_lines)>2:raise ValueError('Source title too long')
            for k,line in enumerate(title_lines):
                c.drawString(M,y-30-21*k,line)
            c.setFillGray(.31);c.setFont('sans',8.5)
            credit_lines=wrap(section.get('credit',''),'sans',8.5,277)
            if len(credit_lines)>2:raise ValueError('Credit needs editorial shortening')
            for k,line in enumerate(credit_lines):
                c.drawString(M,y-75-12*k,line)
            url=section.get('source','')
            if url:
                assert url.startswith('https://'), 'source links must be HTTPS'
                c.setFillGray(.17);c.setFont('sans-bold',8)
                c.drawString(M,y-111,'OPEN ORIGINAL FILE  /  SOURCE LINK')
                c.linkURL(url,(M,y-118,M+266,y-99),relative=0)
            c.setFillGray(.47);c.setFont('sans',7.2)
            c.drawRightString(W-M,y-141,f'PHOTOGRAPH / {i:02d}')
            y-=164
        else:
            img_w,img_h=108,96
            draw_photo(c,photo['path'],(M,y-img_h+10,img_w,img_h))
            x=M+131
            kicker(c,f'{i:02d}  /  PHOTOGRAPH',x,y,size=7)
            c.setFillGray(0);c.setFont('serif',17)
            tlines=wrap(section['title'],'serif',17,INNER-135)
            if len(tlines)>2:raise ValueError('Source title too long')
            for k,line in enumerate(tlines):c.drawString(x,y-27-18*k,line)
            c.setFillGray(.33);c.setFont('sans',8.4)
            for k,line in enumerate(wrap(section.get('credit',''), 'sans',8.4,INNER-135)[:2]):
                c.drawString(x,y-56-12*k,line)
            url=section.get('source','')
            if url:
                assert url.startswith('https://'), 'source links must be HTTPS'
                c.setFillGray(.2);c.setFont('sans',8.0)
                c.drawString(x,y-80,'VIEW ORIGINAL SOURCE  /  LINK')
                c.linkURL(url,(x,y-87,W-M,y-69),relative=0)
            y-=133
    if y<116:raise ValueError('Source register overcrowded')
    rule(c,178,gray=.55)
    kicker(c,'PRINTING / REPRODUCTION',M,153,size=7.5)
    textblock(c,spec.get('print_note',''),M,129,INNER,font='serif',
              size=11.5,leading=15.5,gray=.16,max_lines=3,bottom=93)
    footer(c,title,number);c.showPage()


def publish(spec_path,destination):
    spec_path=Path(spec_path)
    spec=json.loads(spec_path.read_text(encoding='utf-8'))
    sections=spec.get('sections',[])
    if not isinstance(sections,list) or not 1<=len(sections)<=8:
        raise ValueError('This photo-essay layout supports 1 to 8 plates')
    if len(sections)>3 and spec.get('include_source_page',False):
        raise ValueError('On-page image register supports at most 3 plates; use the separate source notes file for 4-8 plates')
    setup_fonts()
    dest=Path(destination);dest.parent.mkdir(parents=True,exist_ok=True)
    photos=[];audits=[]
    workdir=dest.parent/(dest.stem+'_masters');workdir.mkdir(exist_ok=True)
    for i,section in enumerate(sections):
        inp=(spec_path.parent/section['image_path']).resolve()
        if not inp.is_file():raise FileNotFoundError(inp)
        prepared=workdir/f'monochrome-photo-{i+1:02d}.jpg'
        audit=preprocess_image(inp,prepared,**section.get('tonal_adjust',{}))
        audits.append(audit)
        photos.append({'path':prepared,'audit':audit})
    c=canvas.Canvas(str(dest),pagesize=(W,H),pageCompression=1)
    c.setTitle(spec['title']);c.setAuthor(spec.get('author','Illustrated editorial study'))
    cover(c,spec,photos)
    for i,(section,photo) in enumerate(zip(sections,photos)):
        with Image.open(photo['path']) as ph:
            w,h=ph.size
        if h>=w*1.15:
            portrait_plate(c,spec,section,photo,i,i+2)
        else:
            landscape_plate(c,spec,section,photo,i,i+2)
    include_source_page = spec.get("include_source_page", False)
    if not isinstance(include_source_page, bool):
        raise ValueError("include_source_page must be a boolean")
    if include_source_page:
        sources_page(c,spec,photos,len(sections)+2)
    c.save()
    source_notes_file = None
    if spec.get("write_sources_txt", True):
        source_notes_file = dest.with_name(dest.stem + "-image-sources.txt")
        write_image_sources(source_notes_file, spec["title"], sections)
    # Read the finished document and require actual grayscale image objects.
    with fitz.open(dest) as doc:
        assert len(doc)==len(sections)+1+int(include_source_page)
        assert tuple(round(x) for x in doc[0].rect[2:])==(W,H)
        images={x[0] for p in doc for x in p.get_images(full=True)}
        assert len(images)>=len(sections)
        for xref in images:
            raw=doc.xref_object(xref)
            if '/DeviceRGB' in raw or '/DeviceCMYK' in raw:
                raise AssertionError('Non-grayscale image XObject in black-only edition')
            if '/DeviceGray' not in raw:
                raise AssertionError('Photograph is not declared DeviceGray')
        # Content streams may contain embedded RGB operators if an accidental
        # color fill or illustration is introduced; this is not permitted.
        import re
        for page in doc:
            b=b'\n'.join(doc.xref_stream(x) for x in page.get_contents())
            if re.search(rb'(?<![A-Za-z])(?:rg|RG|k|K)(?![A-Za-z])',b):
                raise AssertionError('Color-only vector operator in black ink document')
            for block in page.get_text('dict')['blocks']:
                if block.get('type')==0:
                    x0,y0,x1,y1=block['bbox']
                    if x0<M-9 or x1>W-M+9 or y0<25 or y1>H-25:
                        raise AssertionError('Text overflow near print margin')
        record={'output':str(dest),'pages':len(doc),'images':len(images),
                'image_modes':['DeviceGray']*len(images),'inks':['black'],
                'page_size':'US Letter','image_sources_txt':(source_notes_file.name if source_notes_file else None),
                'include_source_page':include_source_page,'links':sum(len(p.get_links()) for p in doc),
                'bookmarks':len(doc.get_toc()),'photos':audits}
    dest.with_suffix('.audit.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in record.items() if k!='photos'},indent=2))
    return record


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('spec');ap.add_argument('output')
    ar=ap.parse_args()
    publish(ar.spec,ar.output)