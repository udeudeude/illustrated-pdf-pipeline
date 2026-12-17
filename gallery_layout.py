"""Museum/gallery art direction for the configurable publisher.

Uses an asymmetrical, uncropped object plate and a narrow curatorial
text column rather than the main engine's centered chapter layout.
All excess material flows into two-column reading-room sheets.
"""
from PIL import Image
from image_composition import draw_image
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics

def render_gallery_chapter(c, section, path, meta, index, W, H, base,
                           fonts, colors, wrap):
    sans, bold, serif = fonts
    ink, accent, muted, paper = colors
    title = section["title"]
    base(title)
    c.bookmarkPage(f"section{index+1}")
    c.addOutlineEntry(title, f"section{index+1}", level=0)
    # A museum object plate: no aspect-ratio deformation and no arbitrary crop.
    px, py, pw, ph = 48, 310, 307, 431
    c.setFillColor(HexColor("#E4E0D7") if paper.hexval() != "0xffffff" else HexColor("#F3F3F1"))
    c.rect(px,py,pw,ph,fill=1,stroke=0)
    # Museum object photographs are uncropped by default. An editor may
    # explicitly request a focal crop on photographs, never automatically
    # on artworks or technical images that depend on full-frame context.
    image_spec=section.get("image",{})
    fit=image_spec.get("plate_fit","contain")
    focal=image_spec.get("plate_focal",[.5,.5])
    geometry=draw_image(c,path,(px+14,py+14,pw-28,ph-28),
                        fit=fit,focal=focal)
    if geometry["editorially_cropped"]:
        meta.setdefault("image_modifications",[]).append(
            f"Chapter {index+1:02d} museum plate: editorial crop "
            f"at focal {geometry['focal']}; original source retained.")
    cx, cw = 380, W-428
    c.setFillColor(accent); c.setFont(bold,9)
    c.drawString(cx,H-98,f"GALLERY  /  {index+1:02d}")
    y=H-154
    # Museum labels must NEVER break a word letter-by-letter.
    # Adapt the optical display size instead of creating orphan glyphs.
    for title_size in range(30,20,-1):
        head_lines=[]
        line=""
        for word in title.split():
            if pdfmetrics.stringWidth(word,serif,title_size)>cw:
                head_lines=[]
                break
            proposal=(line+" "+word).strip()
            if line and pdfmetrics.stringWidth(proposal,serif,title_size)>cw:
                head_lines.append(line)
                line=word
            else:
                line=proposal
        if line and (head_lines or pdfmetrics.stringWidth(line,serif,title_size)<=cw):
            head_lines.append(line)
        if head_lines and len(head_lines)<=3 and " ".join(head_lines)==title:
            break
    else:
        raise ValueError("Museum display title requires editorial shortening")
    c.setFillColor(ink);c.setFont(serif,title_size)
    for line in head_lines:
        c.drawString(cx,y,line)
        y-=title_size+7
    c.setStrokeColor(accent);c.setLineWidth(.8)
    c.line(cx,y-7,W-48,y-7)
    y-=42
    c.setFillColor(muted);c.setFont(bold,8)
    c.drawString(cx,y,"OBJECT / CONTEXT")
    y-=22
    # The essay occupies a curated narrow column beside the picture.
    text_lines=wrap(section.get("body",""),serif,11,cw)
    space=max(0,int((y-312)/16))
    take=min(len(text_lines),space)
    if take==len(text_lines)-1 and take>2:
        take-=1
    c.setFillColor(ink);c.setFont(serif,11)
    for line in text_lines[:take]:
        c.drawString(cx,y,line)
        y-=16
    remaining_body=" ".join(text_lines[take:])
    c.setFillColor(muted);c.setFont(sans,8)
    caption_lines=wrap(meta.get("caption",""),sans,8.2,pw)
    if len(caption_lines)>2:
        raise ValueError("Museum caption too long for plate footer")
    cy=292
    for line in caption_lines:
        c.drawString(48,cy,line)
        cy-=12
    if geometry["editorially_cropped"]:
        c.setFillColor(accent);c.setFont(sans,7.5)
        c.drawString(48,261,"EDITORIAL CROP  /  ORIGINAL SOURCE RETAINED")

    facts=list(section.get("facts",[]))
    # If the essay continues, preserve reading order: observations follow it.
    # Brief complete essays can place their evidence on this first plate.
    fits=False
    if not remaining_body and facts:
        columns=[[],[]]
        heights=[0,0]
        for pos,fact in enumerate(facts):
            lines=wrap(fact,serif,9.5,204)
            h=16+len(lines)*14+8
            which=0 if heights[0]<=heights[1] else 1
            columns[which].append((pos,lines,h))
            heights[which]+=h
        fits=max(heights)<=116
    if fits:
        c.setStrokeColor(accent);c.line(48,250,W-48,250)
        c.setFillColor(accent);c.setFont(bold,8)
        c.drawString(48,235,"OBSERVATIONS")
        for col in range(2):
            left=49 if col==0 else 307
            fy=216
            for pos,lines,h in columns[col]:
                c.setFillColor(accent);c.setFont(bold,8)
                c.drawString(left,fy,f"{pos+1:02d}")
                c.setFillColor(ink);c.setFont(serif,9.5)
                for line in lines:
                    c.drawString(left+27,fy,line)
                    fy-=14
                fy-=16
        facts=[]
    elif remaining_body or facts:
        c.setStrokeColor(accent);c.line(48,250,W-48,250)
        c.setFillColor(ink);c.setFont(serif,19)
        c.drawString(48,218,"Reading room")
        c.setFillColor(muted);c.setFont(sans,10)
        c.drawString(48,195,"Additional interpretation and object notes follow.")
    c.showPage()

    # Reflow at the wider reading-room width instead of leaving an ever-narrow
    # column of text on every continuation page. Preserve item boundaries.
    rest=wrap(remaining_body,serif,11,212) if remaining_body else []
    items=[]
    if rest:
        items.extend(("essay",line) for line in rest)
    for j,fact in enumerate(facts,1):
        lines=wrap(fact,serif,10,204)
        if len(lines)>30: raise ValueError("Museum note exceeds page column")
        items.append(("note",j,lines))
    seq=0
    while items:
        seq+=1
        if seq>500:raise ValueError("Excessive museum continuation pages")
        base(title)
        c.setFillColor(accent);c.setFont(bold,9)
        mode="READING ROOM" if items[0][0]=="essay" else "OBJECT REGISTER"
        c.drawString(48,H-101,f"GALLERY  /  {index+1:02d}   /   {mode}")
        c.setFillColor(ink);c.setFont(serif,31)
        c.drawString(48,H-155,"Notes on "+title[:29])
        c.setStrokeColor(accent);c.line(48,H-175,W-48,H-175)
        c.setFillColor(muted);c.setFont(sans,9)
        c.drawString(48,H-195, f"OBJECT {index+1:02d}    /    SHEET {seq:02d}")
        before=len(items)
        page_had_essay=False
        defer_notes=False
        for col in range(2):
            x=48 if col==0 else 308
            y=H-238
            bottom=95
            while items:
                entry=items[0]
                if entry[0]=="essay":
                    if y-16<bottom:break
                    c.setFillColor(ink);c.setFont(serif,11)
                    c.drawString(x,y,entry[1]);y-=16
                    items.pop(0)
                    page_had_essay=True
                else:
                    if page_had_essay:
                        # No isolated evidence item tacked onto the end of an essay.
                        defer_notes=True
                        break
                    _,num,lines=entry
                    needed=19+len(lines)*15+13
                    if y-needed<bottom:
                        break
                    c.setFillColor(accent);c.setFont(bold,9)
                    c.drawString(x,y,f"NOTE {num:02d}")
                    y-=21
                    c.setFillColor(ink);c.setFont(serif,10)
                    for line in lines:
                        c.drawString(x,y,line);y-=15
                    y-=13
                    items.pop(0)
            if defer_notes:
                break
        if len(items)==before:
            raise ValueError("Museum content cannot fit a continuation sheet")
        c.showPage()
