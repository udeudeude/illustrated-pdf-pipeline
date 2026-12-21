"""Experimental editorial folios with typographic scale and image-first composition.

The experimental design is deliberately unlike gallery/scientific/reference:
a large oblique visual index, asymmetrical uncropped plates, restrained
two-column text, and high-contrast archival note folios. All factual text is
copied from the specification; photographs and captions are not fabricated.
"""
import math
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from image_composition import draw_image

RULE = HexColor("#BDB3A7")
LIGHT = HexColor("#EAE2D6")
PALE = HexColor("#F0ECE5")


def _title(text, font, width):
    words = str(text).split()
    if not words:
        raise ValueError("Experimental title must not be blank")
    for size in range(39, 21, -1):
        if any(pdfmetrics.stringWidth(word, font, size) > width for word in words):
            continue
        lines = []
        current = ""
        for word in words:
            trial = (current + " " + word).strip()
            if current and pdfmetrics.stringWidth(trial, font, size) > width:
                lines.append(current)
                current = word
            else:
                current = trial
        if current:
            lines.append(current)
        if len(lines) <= 2:
            return size, lines
    raise ValueError("Experimental title requires a shorter word-safe heading")


def _spread(c, lines, top, bottom, font, size, leading, ink, balance=True):
    capacity = int((top-bottom) / leading)+1
    if capacity < 2:
        raise ValueError("Experimental text has no space")
    if not lines:
        return []
    taken = min(len(lines), capacity*2)
    if len(lines)-taken == 1 and taken > 3:
        taken -= 1
    first = min(capacity, math.ceil(taken/2)) if balance else min(capacity, taken)
    c.setFillColor(ink)
    c.setFont(font, size)
    for i, line in enumerate(lines[:taken]):
        col, row = (0, i) if i < first else (1, i-first)
        c.drawString(48 if col == 0 else 305, top-row*leading, line)
    return lines[taken:]


def _notes(c, facts, chapter, title, W, H, base, fonts, colors, wrap, edition):
    if not facts:
        return
    sans, bold, serif = fonts
    ink, accent, muted, paper = colors
    records = []
    for number, raw in enumerate(facts, 1):
        lines = wrap(str(raw), sans, 10, 198)
        if not lines:
            raise ValueError("Experimental source note must not be blank")
        height = 47 + 15*len(lines)
        if height > 480:
            raise ValueError(f"Experimental note {number} too long; subdivide source record")
        records.append((number, lines, height))
    at, sheet = 0, 0
    while at < len(records):
        candidates = []
        for end in range(at+1, len(records)+1):
            for mid in range(at, end+1):
                lh = sum(r[2] for r in records[at:mid])
                rh = sum(r[2] for r in records[mid:end])
                if lh <= 480 and rh <= 480:
                    candidates.append((end, abs(lh-rh), mid))
        if not candidates:
            raise ValueError("Experimental note spread cannot fit")
        end = max(c[0] for c in candidates)
        _, _, middle = min((row for row in candidates if row[0] == end),
                           key=lambda row: row[1])
        sheet += 1
        base(title)
        c.setFillColor(accent)
        c.rect(48, H-109, 7, 42, fill=1, stroke=0)
        c.setFont(bold, 9)
        c.drawString(68, H-86, f"FIELD NOTES  /  CHAPTER {chapter:02d}  /  FOLIO {sheet:02d}")
        c.setFillColor(ink)
        c.setFont(serif, 33)
        c.drawString(48, H-159, "The source register")
        c.setStrokeColor(RULE)
        c.line(48,H-182,W-48,H-182)
        c.setFont(sans, 8)
        c.setFillColor(muted)
        c.drawString(48,H-208,f"{len(records)} SOURCE-SUPPLIED OBSERVATIONS  /  TEXT NOT INDEPENDENTLY VERIFIED")
        for col,group in enumerate((records[at:middle],records[middle:end])):
            x = 48 if col == 0 else 305
            y = H-246
            for number, lines, height in group:
                c.setFillColor(LIGHT if edition=="screen" else PALE)
                c.rect(x,y-height+12,238,height-21,fill=1,stroke=0)
                c.setFillColor(accent)
                c.setFont(bold,11)
                c.drawString(x+11,y-19,f"{number:02d}")
                c.setStrokeColor(accent)
                c.line(x+43,y-17,x+225,y-17)
                c.setFont(sans,10)
                c.setFillColor(ink)
                for row, line in enumerate(lines):
                    c.drawString(x+11,y-41-15*row,line)
                y -= height
            if y < H-246-480-1:
                raise AssertionError("Experimental note page overflow")
        c.showPage()
        at = end


def render_experimental_chapter(c, section, path, meta, index, W, H, base,
                                fonts, colors, wrap, edition="screen", press_opts=None):
    sans, bold, serif = fonts
    ink, accent, muted, paper = colors
    title = section["title"]
    chapter = index+1
    base(title)
    c.bookmarkPage(f"section{chapter}")
    c.addOutlineEntry(title,f"section{chapter}",level=0)
    c.setFillColor(accent)
    c.setFont(bold, 9)
    c.drawString(48,H-101,f"OBJECT / IMAGE   {chapter:02d}     EXPERIMENTAL INDEX")
    size, headings = _title(title, serif, W-96)
    c.setFillColor(ink)
    c.setFont(serif, size)
    for i, line in enumerate(headings):
        c.drawString(48,H-157-i*(size+7),line)
    c.setStrokeColor(accent)
    c.setLineWidth(1.5)
    c.line(48,H-259,W-48,H-259)

    # An oversized typographic index with generous negative space. Nothing
    # is converted to a decorative fake asset; the plate is the real JPEG.
    c.setFillColor(LIGHT if edition=="screen" else PALE)
    c.setFont(bold,105)
    c.drawString(38,465,f"{chapter:02d}")
    c.setFillColor(accent)
    c.setFont(bold,8.5)
    c.drawString(48,435,"ORIGINAL / SOURCE PLATE")
    c.setFillColor(muted)
    c.setFont(sans,8)
    c.drawString(48,414,"DOCUMENTARY IMAGE")
    c.drawString(48,402,"NO AUTOMATIC CROP")

    px,py,pw,ph = 207,291,340,280
    c.setFillColor(HexColor("#DBD1C4") if edition=="screen" else HexColor("#F1F1EE"))
    c.rect(px-8,py-8,pw+8,ph+16,fill=1,stroke=0)
    image_spec=section.get("image",{})
    if image_spec.get("plate_fit","contain") != "contain":
        raise ValueError("Experimental object plates must remain uncropped")
    iw,ih=Image.open(path).size
    frame=(px+9,py+8,pw-18,ph-16)
    if edition=="print" and press_opts:
        ppi=int(press_opts.get("min_effective_ppi",240))
        if not 36<=ppi<=1200:
            raise ValueError("Invalid print resolution threshold")
        scale=min(frame[2]/iw,frame[3]/ih,72/ppi)
        dw,dh=iw*scale,ih*scale
        frame=(px+(pw-dw)/2,py+(ph-dh)/2,dw,dh)
    draw_image(c,path,frame,fit="contain")
    caption=wrap(meta.get("caption",""),sans,8.5,pw)
    if len(caption)>2:
        raise ValueError("Experimental figure caption needs editorial shortening")
    c.setFillColor(muted)
    c.setFont(sans,8.5)
    # Keep the last ascenders visibly below the photograph mount, while
    # reserving clearance above the reading/context divider for two lines.
    for n,line in enumerate(caption):
        c.drawString(px,269-12*n,line)
    c.setFillColor(accent)
    c.setFont(bold,8)
    source=meta.get("source","")
    if isinstance(source,str) and source.startswith("https://"):
        c.drawString(48,359,"VIEW SOURCE")
        c.linkURL(source,(48,344,165,371),relative=0,thickness=0)
    credit_lines=wrap(meta.get("credit",""),sans,8,136)
    if len(credit_lines)>4:
        raise ValueError("Experimental credit too long for colophon")
    c.setFillColor(muted);c.setFont(sans,8)
    for n,line in enumerate(credit_lines):
        c.drawString(48,337-n*12,line)

    c.setStrokeColor(RULE)
    c.setLineWidth(.7)
    c.line(48,248,W-48,248)
    c.setFillColor(accent)
    c.setFont(bold,8.5)
    c.drawString(48,235,"READING / CONTEXT")
    # For a concise observational paragraph, a full measure is substantially
    # more legible than two fragments with only a handful of words per line.
    # Preserve the balanced two-column/continuation system for longer essays.
    full_measure = wrap(section.get("body",""),serif,12, W-96)
    if 1 <= len(full_measure) <= 3:
        c.setFillColor(ink)
        c.setFont(serif,12)
        for row,line in enumerate(full_measure):
            c.drawString(48,211-row*18,line)
        remains=[]
    else:
        body = wrap(section.get("body",""),serif,10.5,232)
        remains = _spread(c,body,211,92,serif,10.5,15,ink)
    # Compact one-line records belong on the same subject leaf instead of
    # generating a nearly empty dedicated register. One column serves up to
    # three notes; four to six use two genuinely measured columns, with each
    # complete record only once. Longer records keep the separate folios.
    facts=section.get("facts",[])
    inline_notes=False
    if not remains and 0<len(facts)<=6 and len(full_measure)<=8:
        cols=1 if len(facts)<=3 else 2
        note_width=447 if cols==1 else 194
        quick=[wrap(str(value),sans,8.5,note_width) for value in facts]
        if all(len(lines)==1 for lines in quick):
            c.setStrokeColor(RULE)
            c.line(48,152,W-48,152)
            c.setFillColor(accent)
            c.setFont(bold,8)
            c.drawString(48,138,"OBJECT NOTES / SOURCE-SUPPLIED")
            per_col=math.ceil(len(quick)/cols)
            for number,lines in enumerate(quick,1):
                column=(number-1)//per_col
                row=(number-1)%per_col
                x=48 if column==0 else 305
                y=119-row*19
                c.setFillColor(accent)
                c.setFont(bold,8.5)
                c.drawString(x,y,f"{number:02d}")
                c.setFillColor(ink)
                c.setFont(sans,8.5)
                c.drawString(x+34,y,lines[0])
            inline_notes=True
    c.showPage()
    folio=0
    while remains:
        folio+=1
        if folio>150:
            raise ValueError("Excessive experimental continuation")
        base(title)
        c.setFillColor(accent)
        c.setFont(bold,9)
        c.drawString(48,H-99,f"ESSAY / CONTINUED    {chapter:02d}.{folio:02d}")
        c.setFont(serif,30)
        c.setFillColor(ink)
        c.drawString(48,H-154,"Reading the object")
        c.setStrokeColor(RULE)
        c.line(48,H-180,W-48,H-180)
        before=len(remains)
        remains=_spread(c,remains,H-217,100,serif,11,16,ink)
        if len(remains)>=before:
            raise ValueError("Experimental essay continuation did not advance")
        # A last, short continuation is not left as an accidental half-empty
        # sheet. Repeat the original documentary plate as a small visual
        # anchor, below the text, with its traceable source label.
        if not remains and before<=38:
            c.setStrokeColor(RULE)
            c.line(48,254,W-48,254)
            c.setFillColor(muted)
            c.setFont(bold,9)
            c.drawString(48,224,"PLATE / REVISITED")
            c.setFont(sans,8.5)
            c.drawString(48,205,"The same original, uncropped source image.")
            c.setFillColor(accent)
            c.setFont(bold,8)
            c.drawString(48,176,"SOURCE / OPEN ORIGINAL")
            if isinstance(source,str) and source.startswith("https://"):
                c.linkURL(source,(48,165,180,186),relative=0,thickness=0)
            c.setFillColor(LIGHT if edition=="screen" else PALE)
            c.rect(330,97,216,142,fill=1,stroke=0)
            draw_image(c,path,(336,103,204,130),fit="contain")
        c.showPage()
    if not inline_notes:
        _notes(c,facts,chapter,title,W,H,base,fonts,colors,wrap,edition)
