"""Printable, source-linked visual comparison of image candidates.

This is an editorial proof, never a substitute for subject identification,
permission, or attribution. It embeds genuine candidate bytes, not placeholders.
"""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics

W, H = 842, 595
INK = HexColor("#1D2730")
MUTED = HexColor("#52616A")
ACCENT = HexColor("#A43D2F")
PAPER = HexColor("#F4F0E8")


def _short(text, limit):
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[:max(0, limit - 1)].rstrip() + "…"


def _wrap_label(value, font, size, width, max_lines=2):
    words = str(value or '').split()
    lines, line = [], ''
    while words:
        word = words.pop(0)
        nextline = (line + ' ' + word).strip()
        if pdfmetrics.stringWidth(nextline, font, size) <= width:
            line = nextline
            continue
        if line:
            lines.append(line)
            line = word
        else:
            line = _short(word, 30)
        if len(lines) >= max_lines:
            break
    if line and len(lines) < max_lines:
        lines.append(line)
    if words and lines:
        tail = lines[-1]
        while tail and pdfmetrics.stringWidth(tail + '…', font, size) > width:
            tail = tail[:-1]
        lines[-1] = tail.rstrip() + '…'
    return lines[:max_lines]


def render_candidate_proof(path, reports, images, metadata, selected, title,
                           required_source=None):
    """Write an A4-landscape proof with two large image cards per page.

    reports: candidate evaluation records in source order
    images: index -> decoded PIL image for candidates successfully retrieved
    metadata: index -> origin/creator/note; all strings are provenance only
    selected: 1-based index of the engine's provisional image choice.
    required_source: optional exact editorial source URL, NOT a verification claim.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=(W,H), pageCompression=1)
    c.setTitle("Image candidate editorial proof | " + str(title))
    c.setAuthor("Illustrated PDF Pipeline")
    # Lead with photographic evidence. Rejected URLs remain documented but
    # never displace a real photograph with a half-page blank placeholder.
    ordered = ([r for r in reports if int(r["candidate"]) in images] +
               [r for r in reports if int(r["candidate"]) not in images])
    count = len(ordered)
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
        for col, report in enumerate(ordered[start:start+2]):
            index = int(report["candidate"])
            x = 39 + col*390
            y = 81
            boxw, boxh = 371, 389
            c.setFillColor(HexColor("#FFFFFF"))
            c.roundRect(x,y,boxw,boxh,7,fill=1,stroke=0)
            c.setStrokeColor(HexColor("#C8CBC9"))
            c.line(x+16,y+boxh-47,x+boxw-16,y+boxh-47)
            status = ("MATTE MATCH / UNVERIFIED"
                      if index == selected and
                      report.get("reference_match_variant") == "uniform_matte_trim"
                      else "REJECTED / HASH MISMATCH"
                      if report["status"] == "rejected" and
                      report.get("reference_dhash_matched") is False else
                      "EDITOR-REQUIRED / UNVERIFIED" if index == selected and required_source
                      else "PROVISIONAL / UNVERIFIED" if index == selected and report.get("discovery_rank")
                      else "PROVISIONAL CHOICE" if index == selected else
                      "REFERENCE CONTROL / UNVERIFIED" if report.get("comparison_control") and report["status"] != "rejected" else
                      "ALTERNATE / UNVERIFIED" if report.get("discovery_rank") and report["status"] != "rejected"
                      else "ALTERNATE" if report["status"] != "rejected" else "REJECTED")
            c.setFillColor(ACCENT if index == selected else MUTED)
            c.setFont("Helvetica-Bold",10)
            c.drawString(x+16,y+boxh-29,f"{index:02d}  /  {status}")
            c.setFillColor(HexColor("#E7E5E0"))
            px, py, pw, ph = x+16, y+143, boxw-32, 177
            c.rect(px,py,pw,ph,stroke=0,fill=1)
            image = images.get(index)
            if image is not None:
                ratio = min(pw/image.width, ph/image.height)
                dw,dh = image.width*ratio,image.height*ratio
                c.drawImage(ImageReader(image),px+(pw-dw)/2,py+(ph-dh)/2,
                            width=dw,height=dh,mask="auto")
            else:
                # A source rejection is a diagnostic record, not a photograph.
                # Make that distinction visible in the editorial hierarchy.
                c.setFillColor(HexColor("#F6EFE9"))
                c.roundRect(px,py,pw,ph,4,fill=1,stroke=0)
                c.setFillColor(ACCENT);c.setFont("Helvetica-Bold",12)
                c.drawString(px+20,py+ph-43,"SOURCE EXCLUDED")
                c.setFillColor(MUTED);c.setFont("Helvetica",9)
                for row, line in enumerate(_wrap_label(
                        report.get("reason") or "Image not usable",
                        "Helvetica",9,pw-40,3)):
                    c.drawString(px+20,py+ph-67-15*row,line)
                c.setStrokeColor(HexColor("#D6C5BA"))
                c.line(px+20,py+27,px+pw-20,py+27)
                c.setFillColor(MUTED);c.setFont("Helvetica",8)
                c.drawString(px+20,py+13,"Original source retained in audit below")
            m = metadata.get(index,{})
            c.setFillColor(INK);c.setFont("Helvetica-Bold",9.5)
            caption = str(m.get("caption") or title)
            # The source-discovery warning is already in the candidate status
            # and rights note; do not spend two title lines repeating it.
            for redundant in ("UNVERIFIED Library of Congress catalog result: ",
                              "UNVERIFIED Commons result: "):
                if report.get("discovery_rank") and caption.startswith(redundant):
                    caption = caption[len(redundant):]
                    break
            for n,line in enumerate(_wrap_label(caption,
                            "Helvetica-Bold",9.5,boxw-32,3)):
                c.drawString(x+16,y+128-12*n,line)
            c.setFont("Helvetica",8.3);c.setFillColor(MUTED)
            details = f"{report.get('width','?')} × {report.get('height','?')} px"
            if "score" in report:
                details += f"   /   Mechanical score {report['score']}"
            c.drawString(x+16,y+89,details)
            c.drawString(x+16,y+72,_short(m.get("credit","Creator not documented"),70))
            c.drawString(x+16,y+57,_short(report.get("license") or "LICENSE NOT VERIFIED",70))
            c.setFillColor(ACCENT)
            note = report.get("reason") or m.get("note") or "Inspect subject relevance and rights before release."
            if report.get("reference_match_variant") == "uniform_matte_trim":
                note = "Only hash comparison discounts uniform matte; actual pixels unchanged."
            duplicate = report.get("perceptual_duplicate_of")
            if duplicate:
                note = f"POSSIBLE SAME PHOTO AS {duplicate:02d} / " + note
            c.setFont("Helvetica",7.8)
            for n,line in enumerate(_wrap_label(note,"Helvetica",7.8,boxw-32,2)):
                c.drawString(x+16,y+40-11*n,line)
            src = m.get("source") or report.get("source") or ""
            c.setFillColor(MUTED);c.setFont("Helvetica",7.1)
            c.drawString(x+16,y+16,_short(src,83))
            if src.startswith("https://"):
                c.linkURL(src,(x+14,y+12,x+boxw-14,y+29),relative=0)
        c.setFillColor(MUTED);c.setFont("Helvetica",8)
        c.drawString(40,47,"Source selection is NOT visual subject verification or copyright clearance.")
        c.showPage()
    c.save()
    return str(path)
