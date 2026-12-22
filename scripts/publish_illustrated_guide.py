"""Publish a real illustrated field guide entirely on the network-enabled runner.

The browser never needs to load images and the ChatGPT Python sandbox never
needs network access.  Asset acquisition and PDF composition share one process.
The final PDF is rejected unless every requested photograph is truly embedded.
"""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fitz
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.lib.enums import TA_LEFT

from scripts.acquire_assets import acquire

PAGE_W, PAGE_H = 612, 792
INK = HexColor("#193039")
ACCENT = HexColor("#32616b")
LIGHT = HexColor("#e9eef0")
MARGIN = 38


def paragraph(c, text, x, top, width, size=9, leading=13, bold=False,
              color=INK):
    style = ParagraphStyle(
        "entry", fontName="Helvetica-Bold" if bold else "Helvetica",
        fontSize=size, leading=leading, textColor=color,
        spaceBefore=0, spaceAfter=0, alignment=TA_LEFT)
    p = Paragraph(text, style)
    _, height = p.wrap(width, 1000)
    p.drawOn(c, x, top - height)
    return top - height


def header(c, title, subtitle, number):
    c.setFillColor(INK)
    c.rect(0, PAGE_H - 43, PAGE_W, 43, fill=1, stroke=0)
    c.setFillColor(HexColor("#ffffff"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(MARGIN, PAGE_H - 26, title[:70].upper())
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(MARGIN, PAGE_H - 77, subtitle)
    c.setStrokeColor(HexColor("#b6c4c7"))
    c.line(MARGIN, PAGE_H - 86, PAGE_W - MARGIN, PAGE_H - 86)
    c.setFont("Helvetica", 8)
    c.drawRightString(PAGE_W - MARGIN, 24, str(number))


def activity(c, data, x, top, width, index, *, photo=None, photo_dir=None):
    c.setFillColor(LIGHT)
    c.roundRect(x, top - 37, width, 37, 5, fill=1, stroke=0)
    paragraph(c, f"{index:02d}  {data['title']}", x + 9, top - 8,
              width - 18, size=10, leading=12, bold=True)
    y = top - 49
    for heading, key in [
        ("RESULT", "result"), ("KIT PARTS", "parts"), ("BRING", "bring"),
        ("SOLDERING", "soldering"), ("START", "start"),
        ("SUCCESS", "success"), ("IF IT FAILS", "failure"),
        ("TRY NEXT", "extension")]:
        value = data.get(key)
        if not value:
            continue
        y = paragraph(c, heading, x, y, width, size=8, leading=10,
                      bold=True, color=ACCENT) - 3
        entries = value if isinstance(value, list) else [value]
        for line in entries:
            y = paragraph(c, "&#8226; " + str(line), x + 3, y, width - 5,
                          size=8.4, leading=11.7) - 2
        y -= 4
    if y < 45:
        raise ValueError(f"Activity {index} overflows its column by {45-y:.1f} points")
    if photo is not None:
        # An in-context figure must fit BELOW the activity text and ABOVE the
        # footer, not appear only on the opening image gallery.
        available = y - 72
        if available < 90:
            raise ValueError(
                f"Activity {index} has too little space ({available:.0f}pt)"
                " for its requested photo; shorten text or redesign the spread")
        figure_height = min(150, available)
        figure_bottom = max(62, y - 15 - figure_height)
        draw_photo(c, photo_dir / photo["file"], x, figure_bottom, width, figure_height)
        c.setFont("Helvetica", 7)
        c.setFillColor(INK)
        c.drawString(x + 3, figure_bottom - 10, ("FIGURE / " + photo["label"])[:63])
    return y


def draw_photo(c, filename, x, y, width, height):
    with Image.open(filename) as img:
        w, h = img.size
        if min(w, h) < 200:
            raise ValueError("Photograph resolution inadequate")
    scale = min(width / w, height / h)
    dw, dh = w * scale, h * scale
    c.drawImage(str(filename), x + (width - dw) / 2,
                y + (height - dh) / 2, width=dw, height=dh,
                preserveAspectRatio=True, mask="auto")


def publish(spec_path, outdir=Path("output/illustrated_guide")):
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    if spec.get("type") != "illustrated_field_guide":
        raise ValueError("Expected type=illustrated_field_guide")
    activities = spec.get("activities")
    if not isinstance(activities, list) or not 1 <= len(activities) <= 8:
        raise ValueError("Require 1-8 real activities for the one-page comparison")
    photos = acquire(spec_path, outdir)
    if len(photos) < 2:
        raise ValueError("The illustrated guide needs at least two authentic photographs")
    figure_map = {}
    for index, entry in enumerate(activities, 1):
        figure = entry.get("figure")
        if figure is not None:
            if (isinstance(figure, bool) or not isinstance(figure, int)
                    or not 0 <= figure < len(photos)):
                raise ValueError(f"Activity {index} references an invalid photographic figure")
            figure_map[index] = figure
    out = outdir / spec.get("output", "illustrated-field-guide.pdf")
    c = canvas.Canvas(str(out), pagesize=(PAGE_W, PAGE_H))
    c.setTitle(spec["title"])
    header(c, spec["title"], "Activity comparison / source photographs", 1)
    table_top = 679
    col = [MARGIN, MARGIN + 182, MARGIN + 390, MARGIN + 485]
    c.setFillColor(INK)
    c.rect(MARGIN, table_top - 24, PAGE_W - 2*MARGIN, 24, fill=1, stroke=0)
    c.setFillColor(HexColor("#ffffff"))
    for x, t in zip(col, ["ACTIVITY", "RESULT / CONTEXT", "SOLDERING", "TIME"]):
        c.setFont("Helvetica-Bold", 7)
        c.drawString(x+5, table_top - 16, t)
    y = table_top - 24
    for idx, a in enumerate(activities, 1):
        h = 43
        if idx % 2 == 0:
            c.setFillColor(LIGHT)
            c.rect(MARGIN, y-h, PAGE_W-2*MARGIN, h, fill=1, stroke=0)
        paragraph(c, f"{idx:02d} {a['title']}", col[0]+5, y-6, 171,
                  size=8.2, leading=10, bold=True)
        paragraph(c, a.get("result", ""), col[1]+5, y-6, 198,
                  size=8, leading=10)
        paragraph(c, str(a.get("soldering", "")), col[2]+5, y-6, 89,
                  size=7.5, leading=9.5)
        paragraph(c, str(a.get("time", "")), col[3]+5, y-6, 44,
                  size=7.5, leading=9.5)
        y -= h
    if y < 282:
        raise ValueError("Too many activities for one-page comparison")
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(ACCENT)
    c.drawString(MARGIN, y-23, "AUTHENTIC SUBJECT PHOTOGRAPHS")
    photo_h = min(245, y - 140)
    photo_y = y - 64 - photo_h
    gap = 12
    photo_w = (PAGE_W-2*MARGIN-gap)/2
    for i, photo in enumerate(photos[:2]):
        x = MARGIN + i*(photo_w+gap)
        draw_photo(c, outdir/photo["file"], x, photo_y, photo_w, photo_h)
        paragraph(c, photo["label"], x, photo_y-5, photo_w,
                  size=7.5, leading=9, bold=True)
    c.showPage()
    # A stable two-column architecture: odd-numbered final activity leaves
    # the second column intentionally empty. Never auto-fill that slot.
    for pair in range(0, len(activities), 2):
        page_no = pair//2+2
        header(c, spec["title"], "Activity reference", page_no)
        width = (PAGE_W-2*MARGIN-14)/2
        for offset in (0, 1):
            if pair+offset >= len(activities):
                continue
            x = MARGIN + offset*(width+14)
            number = pair + offset + 1
            photo = photos[figure_map[number]] if number in figure_map else None
            activity(c, activities[pair+offset], x, PAGE_H-105,
                     width, number, photo=photo, photo_dir=outdir)
        c.showPage()
    c.save()
    with fitz.open(out) as doc:
        embedded = {image[0] for page in doc for image in page.get_images(full=True)}
        if len(embedded) < 2:
            raise RuntimeError("Broken illustration: fewer than two real embedded images")
        expected = 1 + (len(activities)+1)//2
        if len(doc) != expected:
            raise RuntimeError("Unexpected page count")
        for page_no, page in enumerate(doc, 1):
            if "ACTIVITY" not in page.get_text().upper():
                raise RuntimeError("Missing activity content on page "+str(page_no))
            page.get_pixmap(matrix=fitz.Matrix(1.4,1.4), alpha=False).save(
                str(outdir / f"final-page-{page_no:02d}.png"))
        activity_photo_pages = []
        for activity_number in figure_map:
            page_number = (activity_number-1)//2 + 2
            if not doc[page_number-1].get_image_info():
                raise RuntimeError(
                    f"Missing visibly rendered photo for activity {activity_number}")
            activity_photo_pages.append(page_number)
        audit = {"pages":len(doc), "embedded_photographs":len(embedded),
                 "activities_with_photos":sorted(figure_map),
                 "illustrated_activity_pages":sorted(set(activity_photo_pages)),
                 "actual_photo_sources":[p["source"] for p in photos],
                 "pdf":out.name, "source_page_in_pdf":False}
    (outdir/"publication-audit.json").write_text(json.dumps(audit,indent=2))
    print(json.dumps(audit,indent=2))
    return audit


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--output",default="output/illustrated_guide")
    args=ap.parse_args()
    publish(args.spec, Path(args.output))
