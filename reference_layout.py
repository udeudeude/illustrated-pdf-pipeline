"""Reference-atlas layout: photographs as traceable objects, facts as scannable cards.

All narrative and records originate from the caller's specification. This
renderer never guesses an object's properties or substitutes new facts.
"""
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from image_composition import draw_image

RULE=HexColor("#C6D0C6")
PANEL=HexColor("#E8EDE6")

def _heading(text,font,width):
    words=str(text).split()
    if not words:
        raise ValueError("Reference heading cannot be empty")
    for size in range(31,19,-1):
        if any(pdfmetrics.stringWidth(word,font,size)>width for word in words):
            continue
        rows=[]; row=""
        for word in words:
            trial=(row+" "+word).strip()
            if row and pdfmetrics.stringWidth(trial,font,size)>width:
                rows.append(row);row=word
            else:
                row=trial
        if row:rows.append(row)
        if len(rows)<=2:return size,rows
    raise ValueError("Reference heading requires a shorter, word-safe title")

def _balanced_columns(c,lines,x0,x1,top,bottom,font,size,leading,color,even_sheets=False):
    capacity=int((top-bottom)/leading)+1
    if capacity<2:raise ValueError("No narrative text area")
    # Distribute long continuations evenly instead of filling two pages
    # and then stranding a lonely paragraph on a third.
    sheets=(len(lines)+capacity*2-1)//(capacity*2) if even_sheets else 1
    taken=min(capacity*2,(len(lines)+sheets-1)//sheets)
    if len(lines)-taken==1 and taken>=3:taken-=1
    first=min(capacity,(taken+1)//2)
    c.setFont(font,size);c.setFillColor(color)
    for n,line in enumerate(lines[:taken]):
        x=x0 if n<first else x1
        y=top-(n if n<first else n-first)*leading
        c.drawString(x,y,line)
    return lines[taken:]

def _cards(c,facts,title,chapter,W,H,base,fonts,colors,wrap):
    if not facts:return
    sans,bold,serif=fonts
    ink,accent,muted,paper=colors
    col_width=235
    prepared=[]
    for number,fact in enumerate(facts,1):
        lines=wrap(str(fact),sans,10,190)
        if not lines:continue
        height=max(65,34+len(lines)*15+17)
        if height>496:
            raise ValueError(f"Reference entry {number} too long; split into source records")
        prepared.append((number,lines,height))
    if not prepared:return
    limit=496
    start=0; sheet=0
    while start<len(prepared):
        # Choose the densest attainable spread, then its most balanced split.
        chosen=None
        for end in range(len(prepared),start,-1):
            candidates=[]
            for middle in range(start,end+1):
                left=sum(item[2] for item in prepared[start:middle])
                right=sum(item[2] for item in prepared[middle:end])
                if left<=limit and right<=limit:
                    candidates.append((abs(left-right),middle))
            if candidates:
                chosen=(end,min(candidates)[1])
                break
        if chosen is None:
            raise ValueError("Reference index pagination failed")
        end,middle=chosen;sheet+=1
        base(title)
        c.setFillColor(accent);c.setFont(bold,9)
        c.drawString(48,H-101,f"FIELD INDEX    /    ENTRY {chapter:02d}    /    SHEET {sheet:02d}")
        c.setFillColor(ink);c.setFont(serif,29)
        c.drawString(48,H-154,"Records at a glance")
        c.setStrokeColor(RULE);c.setLineWidth(.8)
        c.line(48,H-176,W-48,H-176)
        c.setFillColor(muted);c.setFont(sans,8)
        c.drawString(48,H-199,f"{len(prepared)} SOURCE-SUPPLIED RECORDS  /  ORIGINAL ORDER RETAINED")
        c.setStrokeColor(RULE);c.line(W/2,92,W/2,H-220)
        for column,group in enumerate((prepared[start:middle],prepared[middle:end])):
            x=48 if column==0 else 309
            y=H-235
            for number,lines,height in group:
                c.setFillColor(PANEL if paper!=HexColor("#FFFFFF") else HexColor("#F3F5F2"))
                c.roundRect(x,y-height+4,col_width,height-10,8,fill=1,stroke=0)
                c.setFillColor(accent);c.setFont(bold,8.5)
                c.drawString(x+12,y-19,f"REF {number:02d}")
                c.setStrokeColor(RULE);c.setLineWidth(.6)
                c.line(x+12,y-27,x+col_width-12,y-27)
                c.setFont(sans,10);c.setFillColor(ink)
                for n,line in enumerate(lines):
                    c.drawString(x+12,y-46-n*15,line)
                y-=height
            if y< H-235-limit-1:
                raise AssertionError("Reference card overflow")
        c.setFillColor(muted);c.setFont(sans,8)
        c.drawString(48,65,"An index of supplied observations, not independent fact verification.")
        c.showPage()
        start=end

def render_reference_chapter(c,section,path,meta,index,W,H,base,fonts,colors,wrap,
                             edition="screen",press_opts=None):
    sans,bold,serif=fonts
    ink,accent,muted,paper=colors
    title=section["title"];number=index+1
    base(title)
    c.bookmarkPage(f"section{number}")
    c.addOutlineEntry(title,f"section{number}",level=0)
    c.setFillColor(accent);c.setFont(bold,9)
    c.drawString(48,H-101,f"ILLUSTRATED REFERENCE    /    ENTRY {number:02d}")
    size,heading=_heading(title,serif,W-96)
    c.setFillColor(ink);c.setFont(serif,size)
    for j,line in enumerate(heading):
        c.drawString(48,H-156-j*(size+6),line)
    c.setStrokeColor(RULE);c.setLineWidth(.85)
    c.line(48,H-236,W-48,H-236)

    # An uncropped evidentiary image alongside a narrow archival caption rail.
    x,y,w,h=48,354,315,224
    c.setFillColor(PANEL if edition=="screen" else HexColor("#F5F5F3"))
    c.roundRect(x,y,w,h,5,fill=1,stroke=0)
    iw,ih=Image.open(path).size
    frame=(x+9,y+9,w-18,h-18)
    if edition=="print" and press_opts:
        ppi=int(press_opts.get("min_effective_ppi",240))
        if not 36<=ppi<=1200:raise ValueError("Invalid print resolution threshold")
        sw,sh=frame[2],frame[3]
        scale=min(sw/iw,sh/ih,72/ppi)
        dw,dh=iw*scale,ih*scale
        frame=(x+(w-dw)/2,y+(h-dh)/2,dw,dh)
    image_spec=section.get("image",{})
    fit=image_spec.get("plate_fit","contain")
    if fit!="contain":
        raise ValueError("Reference images are documentary: plate_fit must be 'contain'")
    draw_image(c,path,frame,fit="contain")
    rail_x=382;rail_w=W-48-rail_x
    c.setFillColor(accent);c.setFont(bold,9)
    c.drawString(rail_x,555,f"PLATE {number:02d}")
    c.setStrokeColor(RULE);c.line(rail_x,545,W-48,545)
    lines=wrap(str(meta.get("caption","")),sans,9,rail_w)
    if len(lines)>11:raise ValueError("Reference plate caption too long")
    cy=526;c.setFillColor(ink);c.setFont(sans,9)
    for line in lines:c.drawString(rail_x,cy,line);cy-=13
    credit=wrap(str(meta.get("credit","")),sans,7.5,rail_w)
    if len(credit)>4:raise ValueError("Reference credit requires a shorter source line")
    cy-=10;c.setFont(sans,7.5);c.setFillColor(muted)
    for line in credit:c.drawString(rail_x,cy,line);cy-=11
    if cy<389:raise ValueError("Reference caption overlaps the source link")
    url=meta.get("source","")
    if isinstance(url,str) and url.startswith("https://"):
        c.setFillColor(accent);c.setFont(bold,7.5)
        c.drawString(rail_x,367,"SOURCE / OPEN ORIGINAL")
        c.linkURL(url,(rail_x,359,W-48,385),relative=0,thickness=0)
    c.setFillColor(accent);c.setFont(bold,9)
    c.drawString(48,328,"ENTRY COMMENTARY")
    c.setStrokeColor(RULE);c.line(48,317,W-48,317)
    body_lines=wrap(section.get("body",""),serif,10.5,231)
    remaining=_balanced_columns(c,body_lines,48,304,298,91,serif,10.5,15,ink)
    facts=section.get("facts",[])
    inline_facts=False
    # Short entries deserve a single complete catalogue leaf, not a
    # nearly empty separate index page. Retain all evidence verbatim.
    if not remaining and len(body_lines)<=8 and 0<len(facts)<=3:
        quick=[wrap(str(item),sans,9.5,438) for item in facts]
        heights=[max(27,15*len(lines)+10) for lines in quick]
        if all(lines for lines in quick) and sum(heights)<=105:
            c.setStrokeColor(RULE);c.line(48,248,W-48,248)
            c.setFillColor(accent);c.setFont(bold,8.5)
            c.drawString(48,230,"QUICK REFERENCE  /  SOURCE-SUPPLIED")
            fy=204
            for idx,(lines,height) in enumerate(zip(quick,heights),1):
                c.setFont(bold,8.5);c.setFillColor(accent)
                c.drawString(48,fy,f"{idx:02d}")
                c.setFont(sans,9.5);c.setFillColor(ink)
                for k,line in enumerate(lines):c.drawString(80,fy-k*15,line)
                fy-=height
            inline_facts=True
    c.showPage()
    continuation=0
    while remaining:
        continuation+=1
        if continuation>100:raise ValueError("Reference commentary too long")
        base(title)
        c.setFillColor(accent);c.setFont(bold,9)
        c.drawString(48,H-101,f"REFERENCE READING    /    ENTRY {number:02d}    /    {continuation:02d}")
        c.setFillColor(ink);c.setFont(serif,26)
        for j,line in enumerate(heading):
            c.drawString(48,H-157-j*32,line)
        c.setStrokeColor(RULE);c.line(48,H-231,W-48,H-231)
        before=len(remaining)
        remaining=_balanced_columns(c,remaining,48,304,H-252,95,serif,11,15,ink,even_sheets=True)
        if len(remaining)==before:raise RuntimeError("Reference reading did not advance")
        c.showPage()
    if not inline_facts:
        _cards(c,facts,title,number,W,H,base,fonts,colors,wrap)
