"""Scientific/technical publishing style: source-supplied evidence, real uncropped figures.

No fabricated findings, charts, measurements, or captions. Extra content
flows to balanced analysis and documented-feature sheets.
"""
import math
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from image_composition import draw_image

EDGE=HexColor("#D6DCDF")
PALE=HexColor("#F1F4F4")

def _title_lines(title,font,width):
    for size in range(32,21,-1):
        if any(pdfmetrics.stringWidth(word,font,size)>width for word in title.split()):
            continue
        rows=[]; row=""
        for word in title.split():
            candidate=(row+" "+word).strip()
            if row and pdfmetrics.stringWidth(candidate,font,size)>width:
                rows.append(row);row=word
            else:row=candidate
        if row:rows.append(row)
        if len(rows)<=2:return size,rows
    raise ValueError("Scientific title requires an editorially shortened heading")

def _lines_on_two_columns(c,lines,x_left,x_right,top,bottom,font,size,leading,ink):
    capacity=int((top-bottom)/leading)+1
    if capacity<2:raise ValueError("Scientific text column has no usable height")
    sheets=math.ceil(len(lines)/(capacity*2))
    taken=min(capacity*2,math.ceil(len(lines)/sheets)) if sheets else 0
    if len(lines)-taken==1 and taken>=4:taken-=1
    first=min(capacity,math.ceil(taken/2))
    c.setFont(font,size);c.setFillColor(ink)
    for k,line in enumerate(lines[:taken]):
        col,row=(0,k) if k<first else (1,k-first)
        c.drawString(x_left if col==0 else x_right,top-row*leading,line)
    return lines[taken:]

def _evidence_pages(c,facts,title,image_path,chapter,W,H,base,fonts,colors,wrap):
    sans,bold,serif=fonts
    ink,accent,muted,paper=colors
    if not facts:return
    max_height=430
    prepared=[]
    for i,fact in enumerate(facts,1):
        lines=wrap(str(fact),sans,10,206)
        height=34+15*len(lines)
        if height>max_height:
            raise ValueError(f"Scientific evidence item {i} too long; divide it at a meaningful boundary")
        prepared.append((i,lines,height))
    # Minimal greedy sheet count, followed by evenly populated sheets.
    count=0;probe=0
    while probe<len(prepared):
        max_end=probe
        for end in range(len(prepared),probe,-1):
            if any(sum(row[2] for row in prepared[probe:mid])<=max_height and
                   sum(row[2] for row in prepared[mid:end])<=max_height
                   for mid in range(probe,end+1)):
                max_end=end;break
        if max_end==probe:raise ValueError("Scientific evidence cannot fit")
        count+=1;probe=max_end
    start=0;sheet=0
    while start<len(prepared):
        chosen=None
        balanced_end=min(len(prepared),start+math.ceil((len(prepared)-start)/count))
        for end in range(balanced_end,start,-1):
            options=[]
            for middle in range(start,end+1):
                l=sum(row[2] for row in prepared[start:middle])
                r=sum(row[2] for row in prepared[middle:end])
                if l<=max_height and r<=max_height:options.append((abs(l-r),middle))
            if options:
                chosen=(end,min(options)[1]);break
        if chosen is None:raise ValueError("Scientific evidence cannot be paginated")
        end,middle=chosen;sheet+=1
        base(title)
        c.setFillColor(accent);c.setFont(bold,9)
        c.drawString(48,H-101,f"TECHNICAL REGISTER   /   CHAPTER {chapter:02d}")
        c.setFillColor(ink);c.setFont(serif,30)
        c.drawString(48,H-156,"Documented features")
        c.setStrokeColor(EDGE);c.setLineWidth(.8);c.line(48,H-175,W-48,H-175)
        c.setFillColor(muted);c.setFont(sans,8.5)
        c.drawString(48,H-201,f"{len(prepared)} SOURCE-SUPPLIED ENTRIES    /    SHEET {sheet:02d}")
        iw,ih=Image.open(image_path).size
        factor=min(85/iw,77/ih)
        c.drawImage(str(image_path),W-48-iw*factor,H-267,width=iw*factor,height=ih*factor)
        c.setStrokeColor(EDGE);c.line(W/2,120,W/2,H-254)
        for col,group in enumerate((prepared[start:middle],prepared[middle:end])):
            x=48 if col==0 else W/2+16
            y=H-274
            for number,lines,height in group:
                c.setFillColor(accent);c.setFont(bold,9)
                c.drawString(x,y,f"{number:02d}")
                c.setStrokeColor(EDGE);c.line(x+30,y+5,x+224,y+5)
                c.setFillColor(ink);c.setFont(sans,10)
                for j,line in enumerate(lines):
                    c.drawString(x+30,y-20-j*15,line)
                y-=height
            if y<H-274-max_height-1:raise AssertionError("Evidence page overflow")
        c.showPage();start=end;count=max(1,count-1)

def render_scientific_chapter(c,section,path,meta,index,W,H,base,fonts,colors,wrap,
                              edition="screen",press_opts=None):
    sans,bold,serif=fonts
    ink,accent,muted,paper=colors
    title=section["title"];chapter=index+1
    base(title)
    c.bookmarkPage(f"section{chapter}")
    c.addOutlineEntry(title,f"section{chapter}",level=0)
    c.setFillColor(accent);c.setFont(bold,9)
    c.drawString(48,H-93,f"VISUAL RESEARCH   /   CHAPTER {chapter:02d}")
    title_size,heading=_title_lines(title,serif,W-96)
    c.setFillColor(ink);c.setFont(serif,title_size)
    for j,line in enumerate(heading):
        c.drawString(48,H-147-j*(title_size+6),line)
    c.setStrokeColor(EDGE);c.setLineWidth(.85);c.line(48,H-230,W-48,H-230)
    c.setFillColor(muted);c.setFont(sans,8)
    eyebrow_lines=wrap(str(section.get("eyebrow","SOURCE DOCUMENTATION")).upper(),sans,8,W-96)
    if len(eyebrow_lines)>2:raise ValueError("Scientific eyebrow too long")
    for j,line in enumerate(eyebrow_lines):
        c.drawString(48,H-250-j*11,line)
    x,y,w,h=48,341,W-96,230
    c.setFillColor(PALE if edition=="screen" else HexColor("#FAFAFA"))
    c.rect(x,y,w,h,fill=1,stroke=0)
    c.setStrokeColor(EDGE);c.rect(x,y,w,h,fill=0,stroke=1)
    image_spec=section.get("image",{})
    fit=image_spec.get("plate_fit","contain")
    min_ppi=(int(press_opts.get("min_effective_ppi",240))
             if edition=="print" and press_opts and fit=="cover" else None)
    photo_frame=(x+11,y+12,316,h-24)
    if edition=="print" and press_opts and fit=="contain":
        iw,ih=Image.open(path).size
        required=int(press_opts.get("min_effective_ppi",240))
        if not 36<=required<=1200:raise ValueError("min_effective_ppi out of range")
        scale=min(316/iw,(h-24)/ih,72/required)
        dw,dh=iw*scale,ih*scale
        photo_frame=(x+11+(316-dw)/2,y+12+(h-24-dh)/2,dw,dh)
    geometry=draw_image(c,path,photo_frame,
                        fit=fit,focal=image_spec.get("plate_focal",[.5,.5]),
                        min_effective_ppi=min_ppi)
    if geometry["editorially_cropped"]:
        meta.setdefault("image_modifications",[]).append(
            f"Chapter {chapter:02d} scientific figure: explicit crop at focal "
            f"{geometry['focal']}; original source retained.")
    side_x=x+343;side_width=w-353
    c.setFillColor(accent);c.setFont(bold,8.5)
    c.drawString(side_x,y+h-30,f"FIGURE {chapter:02d}")
    c.setStrokeColor(EDGE);c.line(side_x,y+h-39,W-58,y+h-39)
    cap_lines=wrap(str(meta.get("caption","")),sans,9,side_width)
    if len(cap_lines)>12:raise ValueError("Scientific figure caption requires shortening")
    c.setFillColor(ink);c.setFont(sans,9);cy=y+h-59
    for line in cap_lines:
        c.drawString(side_x,cy,line);cy-=13
    credit_lines=wrap(str(meta.get("credit","")),sans,7.5,side_width)
    if len(credit_lines)>4:raise ValueError("Scientific source byline too long")
    c.setFillColor(muted);c.setFont(sans,7.5)
    for line in credit_lines:
        c.drawString(side_x,cy-10,line);cy-=10
    if cy<y+35:raise ValueError("Scientific figure legend overlaps source-link area")
    source=meta.get("source","")
    if isinstance(source,str) and source.startswith("https://"):
        c.setFillColor(accent);c.setFont(bold,7.5)
        c.drawString(side_x,y+16,"VIEW ORIGINAL SOURCE")
        c.linkURL(source,(side_x,y+10,W-58,y+h-10),relative=0,thickness=0)
    if geometry["editorially_cropped"]:
        c.setFillColor(accent);c.setFont(sans,7)
        c.drawRightString(x+w-13,y+9,"EDITORIAL CROP")
    c.setFillColor(accent);c.setFont(bold,8.5)
    c.drawString(48,314,"EXPLANATORY TEXT")
    c.setStrokeColor(EDGE);c.line(48,305,W-48,305)
    body=wrap(str(section.get("body","")),serif,10.5,226)
    remaining=_lines_on_two_columns(c,body,48,305,285,92,serif,10.5,15,ink)
    c.showPage();continuation=0
    while remaining:
        continuation+=1
        if continuation>100:raise ValueError("Excessive scientific narrative pagination")
        base(title)
        c.setFillColor(accent);c.setFont(bold,9)
        c.drawString(48,H-101,f"RESEARCH NOTES   /   CHAPTER {chapter:02d}   /   CONTINUED")
        c.setFillColor(ink);c.setFont(serif,27)
        size,head=_title_lines(title,serif,W-96);c.setFont(serif,min(size,27))
        for j,line in enumerate(head):
            c.drawString(48,H-149-j*34,line)
        c.setStrokeColor(EDGE);c.line(48,H-229,W-48,H-229)
        before=len(remaining)
        remaining=_lines_on_two_columns(c,remaining,48,305,H-254,94,serif,11,16,ink)
        if len(remaining)==before:raise ValueError("Scientific analysis could not advance")
        c.showPage()
    _evidence_pages(c,section.get("facts",[]),title,path,chapter,W,H,base,fonts,colors,wrap)
