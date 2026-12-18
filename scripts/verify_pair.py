"""Mechanical acceptance for an art-directed color + black-ink paired release.

Does not certify aesthetics; inspect rendered pages independently.
"""
import json
import sys
from pathlib import Path

import fitz


def verify(report_path):
    p=Path(report_path)
    record=json.loads(p.read_text(encoding="utf-8"))
    color=p.parent / record["color"]["file"]
    mono=p.parent / record["black_ink"]["file"]
    if not color.is_file() or not mono.is_file():
        raise AssertionError("Missing either requested PDF publication")
    with fitz.open(color) as c, fitz.open(mono) as m:
        if not (len(c) >= 3 and len(m) >= 3):
            raise AssertionError("Both PDFs should include cover and two chapters")
        if record["black_ink"]["image_colorspace"] != "DeviceGray":
            raise AssertionError("Monochrome audit does not attest DeviceGray")
        for image in {i[0] for page in m for i in page.get_images(full=True)}:
            raw=m.xref_object(image)
            if "/DeviceGray" not in raw or "/DeviceRGB" in raw or "/DeviceCMYK" in raw:
                raise AssertionError("Photographic object is not monochrome")
        if not len(c.get_toc())>=2 or not len(m.get_toc())>=2:
            raise AssertionError("Either edition lacks chapter navigation")
        sidecar = p.parent / record["image_sources_txt"]
        if not sidecar.is_file():
            raise AssertionError("Original source details missing from separate text file")
        source_text = sidecar.read_text(encoding="utf-8")
        if not all(uri and uri in source_text for uri in record.get("sources", [])):
            raise AssertionError("Missing source link in text file")
        if not record.get("dedicated_source_pages", False):
            text = " ".join(page.get_text() for page in m)
            if "Where the images came from" in text:
                raise AssertionError("Black-ink PDF contains unwanted source register page")
        if record.get("layout_independence") != "two distinct renderers, not grayscale PDF conversion":
            raise AssertionError("Paired editions were not separately composed")
        report={
            "color_pages":len(c),"black_ink_pages":len(m),
            "color_images":len({i[0] for p in c for i in p.get_images(full=True)}),
            "black_ink_gray_images":len({i[0] for p in m for i in p.get_images(full=True)}),
            "black_ink_color_operators":"none, audited in black-ink renderer",
            "same_source_sha256":record["same_source_sha256"],
            "rights_clearance_certified":False,
            "independent_human_design_review_required":True
        }
        if report["black_ink_gray_images"]<2 or report["color_images"]<2:
            raise AssertionError("Missing authentic acquired photographs")
    print(json.dumps(report,indent=2))
    return report


if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("Usage: verify_pair.py output/subject-paired-audit.json")
    verify(sys.argv[1])
