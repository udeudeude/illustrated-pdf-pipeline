"""Printable, source-linked visual comparison of image candidates.

This is an editorial proof, never a substitute for subject identification,
permission, or attribution. It embeds genuine candidate bytes, not placeholders.
"""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader

W, H = 842, 595
INK = HexColor("#1D2730")
MUTED = HexColor("#52616A")
ACCENT = HexColor("#A43D2F")
PAPER = HexColor("#F4F0E8")


def _short(text, limit):
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[:max(0, limit - 1)].rstrip() + "…"


def render_candidate_proof(path, reports, images, metadata, selected, title):
    """Write an A4-landscape proof with two large image cards per page.

    reports: candidate evaluation records in source order
    images: index -> decoded PIL image for candidates successfully retrieved
    metadata: index -> origin/creator/note; all strings are provenance only
    selected: 1-based index of the engine's provisional image choice.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=(W,H), pageCompression=1)
    c.setTitle("Image candidate editorial proof | " + str(title))
    c.setAuthor("Illustrated PDF Pipeline")
    count = len(reports)
    for start in range(0, count, 2):
        page_no = start // 2 + 1
        pages = (count + 1) // 2
        c.setFillColor(PAPER)
        c.rect(0,0,W,H,stroke=0,fill=1)
        c.setFillColor(ACCENT);c.rect(39,H-48,42,3,stroke=0,fill=1)
        c.setFillColor(INK);c.setFont("Helvetica-Bold",19)
        c.drawString(39,H-79,"SOURCE COMPARISON")
        c.setFont("Helvetica",10);c.setFillColor(MUTED)
        c.drawString(40,H-101,_short(title,105))
        c.drawRightString(W-39,H-79,"EDITORIAL PROOF  /  NOT PUBLICATION CLEARANCE")
        c.setFont("Helvetica",8)
        c.drawRightString(W-39,30,f"SHEET {page_no:02d} / {pages:02d}")
        for col, report in enumerate(reports[start:start+2]):
            index = int(report["candidate"])
            x = 39 + col*390
            y = 81
            boxw, boxh = 371, 389
            c.setFillColor(HexColor("#FFFFFF"))
            c.roundRect(x,y,boxw,boxh,7,fill=1,stroke=0)
            c.setStrokeColor(HexColor("#C8CBC9"))
            c.line(x+16,y+boxh-47,x+boxw-16,y+boxh-47)
            status = ("PROVISIONAL CHOICE" if index == selected else
                      "ALTERNATE" if report["status"] != "rejected" else "REJECTED")
            c.setFillColor(ACCENT if index == selected else MUTED)
            c.setFont("Helvetica-Bold",10)
            c.drawString(x+16,y+boxh-29,f"{index:02d}  /  {status}")
            c.setFillColor(HexColor("#E7E5E0"))
            px, py, pw, ph = x+16, y+116, boxw-32, 204
            c.rect(px,py,pw,ph,stroke=0,fill=1)
            image = images.get(index)
            if image is not None:
                ratio = min(pw/image.width, ph/image.height)
                dw,dh = image.width*ratio,image.height*ratio
                c.drawImage(ImageReader(image),px+(pw-dw)/2,py+(ph-dh)/2,
                            width=dw,height=dh,mask="auto")
            else:
                c.setFillColor(MUTED);c.setFont("Helvetica",12)
                c.drawCentredString(px+pw/2,py+ph/2,"Image unavailable or rejected")
            m = metadata.get(index,{})
            c.setFillColor(INK);c.setFont("Helvetica-Bold",9.5)
            c.drawString(x+16,y+100,_short(m.get("caption") or title,59))
            c.setFont("Helvetica",8.3);c.setFillColor(MUTED)
            details = f"{report.get('width','?')} × {report.get('height','?')} px"
            if "score" in report:
                details += f"   /   Mechanical score {report['score']}"
            c.drawString(x+16,y+82,details)
            c.drawString(x+16,y+65,_short(m.get("credit","Creator not documented"),70))
            c.drawString(x+16,y+49,_short(report.get("license") or "LICENSE NOT VERIFIED",70))
            c.setFillColor(ACCENT)
            note = report.get("reason") or m.get("note") or "Inspect subject relevance and rights before release."
            duplicate = report.get("perceptual_duplicate_of")
            if duplicate:
                note = f"POSSIBLE SAME PHOTO AS {duplicate:02d} / " + note
            c.drawString(x+16,y+32,_short(note,76))
            src = m.get("source") or report.get("source") or ""
            c.setFillColor(MUTED);c.setFont("Helvetica",7.1)
            c.drawString(x+16,y+16,_short(src,83))
            if src.startswith("https://"):
                c.linkURL(src,(x+14,y+12,x+boxw-14,y+29),relative=0)
        c.setFillColor(MUTED);c.setFont("Helvetica",8)
        c.drawString(40,47,"Provisional mechanical ranking is NOT visual subject verification or copyright clearance.")
        c.showPage()
    c.save()
    return str(path)
