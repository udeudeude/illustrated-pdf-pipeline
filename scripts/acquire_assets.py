"""Network-enabled image-byte bridge for ChatGPT PDF authoring.

Usage:
    python scripts/acquire_assets.py examples/hackerbox-0066-assets.json

Runs in GitHub Actions (or any network-enabled Python environment), downloads
actual photographic bytes, validates them through the publisher's existing
secure acquisition path, and packages usable local JPEGs, a source text file,
a manifest, and a contact-sheet PDF. This is NOT a final publication.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
import sys

# Allow direct execution from scripts/ without requiring PYTHONPATH setup.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fitz
from PIL import Image

def image_fingerprint(image):
    sample = image.convert("L").resize((9,8), Image.Resampling.LANCZOS)
    pixels = list(sample.getdata())
    return sum(1 << (y*8+x) for y in range(8) for x in range(8)
               if pixels[y*9+x] > pixels[y*9+x+1])

from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from publish import get, source_url
from image_choices import choose_image


def acquire(spec_file, output_root=Path("output/asset_bridge")):
    spec_file = Path(spec_file)
    spec = json.loads(spec_file.read_text(encoding="utf-8"))
    assets = spec.get("assets")
    if not isinstance(assets, list) or not 1 <= len(assets) <= 8:
        raise ValueError("Specify between one and eight photographic assets")
    output_root = Path(output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    results = []
    fingerprints = []
    for number, entry in enumerate(assets, 1):
        if not isinstance(entry, dict) or not entry.get("label"):
            raise ValueError("Each asset needs a descriptive label")
        if not isinstance(entry.get("image"), dict):
            raise ValueError("Each asset needs an image source specification")
        path, meta = choose_image(entry["image"], number, get, source_url, output_root)
        if not path.is_file():
            raise RuntimeError("Image acquisition did not write actual raster bytes")
        filename = "photo-%02d.jpg" % number
        dest = output_root / filename
        if path.resolve() != dest.resolve():
            shutil.copyfile(path, dest)
        with Image.open(dest) as img:
            img.load()
            if img.mode != "RGB" or min(img.size) < 200:
                raise ValueError("Asset is not a usable photographic JPEG")
            dimensions = list(img.size)
            fingerprint = image_fingerprint(img)
            if any((fingerprint ^ prior).bit_count() <= 4 for prior in fingerprints):
                raise ValueError("Duplicate photographic subject under different asset labels")
            fingerprints.append(fingerprint)
        results.append({
            "number": number, "label": entry["label"], "file": filename,
            "pixels": dimensions, "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
            "source": meta.get("source", ""), "credit": meta.get("credit", ""),
            "license": meta.get("license", ""), "license_url": meta.get("license_url", ""),
            "rights_review_required": meta.get("rights_review_required", True),
            "original_sha256": meta.get("sha256"),
            "candidate_reports": meta.get("candidate_reports", []),
        })
    if len({x["sha256"] for x in results}) != len(results):
        raise RuntimeError("Different labels resolved to the same photograph")
    (output_root / "manifest.json").write_text(
        json.dumps({"title":spec.get("title","Acquired photographic assets"),
                    "photos":results},indent=2), encoding="utf-8")
    lines = [spec.get("title","Photographic sources"), "",
             "Image provenance. Editorial review and reuse permissions are not certified.", ""]
    for item in results:
        lines += [item["label"], "File: "+item["file"],
                  "Source: "+item["source"], "Credit: "+item["credit"],
                  "License: "+item["license"], "License link: "+item["license_url"],
                  "Reproduction note: Original raster normalized for embedding; print editions may convert it to grayscale.",
                  "SHA-256: "+item["sha256"], ""]
    (output_root / "image-sources.txt").write_text("\n".join(lines),encoding="utf-8")
    # Review-only proof: no claim of polished final editorial composition.
    proof = output_root / "contact-sheet.pdf"
    c = canvas.Canvas(str(proof),pagesize=(612,792))
    c.setTitle(spec.get("title","Photographic assets"))
    for number,item in enumerate(results,1):
        if (number-1)%2 == 0:
            if number>1:
                c.showPage()
            c.setFont("Helvetica-Bold",17)
            c.drawString(46,745,spec.get("title","Photographic assets")[:55])
            c.setFont("Helvetica",9)
            c.drawString(46,725,"REAL DOWNLOADED PHOTOGRAPHS / EDITORIAL REVIEW")
        row=(number-1)%2
        top=699-row*332
        c.setFont("Helvetica-Bold",11)
        c.drawString(46,top,item["label"][:75])
        with Image.open(output_root/item["file"]) as img:
            w,h=img.size
        scale=min(515/w,258/h)
        dw,dh=w*scale,h*scale
        c.drawImage(str(output_root/item["file"]),46+(515-dw)/2,
                    top-18-258+(258-dh)/2,width=dw,height=dh,
                    preserveAspectRatio=True)
        c.setFont("Helvetica",8)
        c.drawString(46,top-293,("SOURCE: "+item["source"])[:100])
        if item["source"].startswith("https://"):
            c.linkURL(item["source"],(46,top-304,565,top-280),relative=0)
    c.save()
    with fitz.open(proof) as doc:
        images={x[0] for page in doc for x in page.get_images(full=True)}
        if len(images)<len(results):
            raise RuntimeError("Contact sheet does not embed all actual image objects")
        for i,page in enumerate(doc,1):
            page.get_pixmap(matrix=fitz.Matrix(1.3,1.3),alpha=False).save(
                str(output_root/("proof-page-%02d.png"%i)))
    print(json.dumps({"photos":len(results),"proof_pages":(len(results)+1)//2,
                      "proof_images":len(images),
                      "files":[x["file"] for x in results]},indent=2))
    return results


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--output",default="output/asset_bridge")
    args=ap.parse_args()
    acquire(args.spec,Path(args.output))
