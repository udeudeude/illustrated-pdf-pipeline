"""Real-source, synthetic-matte editorial regression proof.

Requires a previously downloaded Library of Congress raster from the live
optional test. The matte is generated locally and is NOT an archival print;
its presence demonstrates the bounded, opt-in reference-hash comparison while
the publication image retains all its framed pixels.
"""
import hashlib
import io
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fitz
from PIL import Image
from image_choices import choose_image, _decode, _dhash

OUTPUT = Path("output/qa_archive")
ORIGINAL = OUTPUT / "image_27.jpg"
SOURCE = "https://www.loc.gov/item/2017762891/"
AUDIT = OUTPUT / "matte_reference_audit.json"
report = {
    "purpose": "synthetic white matte around genuine online-source pixels",
    "matted_archive_reproduction": False,
    "source": SOURCE,
    "photograph_permission_verified": False,
    "semantic_subject_verified": False,
    "status": "skipped",
}
if ORIGINAL.exists():
    source_bytes = ORIGINAL.read_bytes()
    actual = _decode(source_bytes)
    reference = f"{_dhash(actual):016x}"
    inset_w = round(actual.width * .095)
    inset_h = round(actual.height * .095)
    framed = Image.new("RGB", (actual.width + 2*inset_w,
                               actual.height + 2*inset_h), (252, 252, 252))
    framed.paste(actual, (inset_w, inset_h))
    stream = io.BytesIO()
    framed.save(stream, format="JPEG", quality=92)
    framed_bytes = stream.getvalue()
    responses = {
        "https://qa.invalid/synthetically-matted.jpg": framed_bytes,
        "https://qa.invalid/source-original.jpg": source_bytes,
    }

    class Response:
        def __init__(self, content):
            self.content = content

    def get(url):
        return Response(responses[url])

    path, manifest = choose_image({
        "reference_dhash": reference,
        "max_dhash_distance": 6,
        "allow_reference_border_trim": True,
        "min_dimension": 250,
        "proof_title": "Same archive photo | original pixels vs synthetic mat (NOT an archive print)",
        "candidates": [
            {"url":"https://qa.invalid/synthetically-matted.jpg",
             "source":SOURCE,
             "editorial_priority":4,
             "prefer_original_resolution":False,
             "caption":"QA SIMULATION: real archive photo with a digitally added white mat",
             "credit":"Dorothea Lange / Library of Congress; simulated border by publisher",
             "review_note":"Synthetic white border is NOT part of the archived record"},
            {"url":"https://qa.invalid/source-original.jpg",
             "source":SOURCE,
             "editorial_priority":0,
             "comparison_control":True,
             "prefer_original_resolution":False,
             "caption":"Original online-source pixels, before adding a synthetic border",
             "credit":"Dorothea Lange / Library of Congress",
             "review_note":"Actual downloaded image; archive rights not cleared"},
        ]
    }, 28, get, lambda candidate: candidate["url"], OUTPUT)
    if manifest["selected_candidate"] != 1:
        raise AssertionError("The synthetically matted source did not qualify")
    if manifest["reference_match_variant"] != "uniform_matte_trim":
        raise AssertionError("The synthetic matte was not detected")
    if not manifest["reference_dhash_matched"]:
        raise AssertionError("Source photo failed adjusted optical check")
    if manifest["reference_raw_distance_bits"] <= 6:
        raise AssertionError("Fixture did not exercise a real false negative")
    if Image.open(path).size != framed.size:
        raise AssertionError("Published source pixels were silently cropped")
    proof = OUTPUT / manifest["review_proof"]
    with fitz.open(proof) as pdf:
        if pdf.page_count != 1 or len(pdf[0].get_images(full=True)) < 2:
            raise AssertionError("Missing one of the real-photo proof images")
        visible_text = pdf[0].get_text()
        if ("MATTE MATCH / UNVERIFIED" not in visible_text or
                "REFERENCE CONTROL / UNVERIFIED" not in visible_text or
                "QA SIMULATION" not in visible_text):
            raise AssertionError("Comparison does not disclose simulated matte")
        pdf[0].get_pixmap(matrix=fitz.Matrix(1.5, 1.5)).save(
            OUTPUT / "matte_reference_page_01.png")
        image_count = len(pdf[0].get_images(full=True))
    report.update(
        status="verified_synthetic_matte_comparison",
        source_sha256=hashlib.sha256(source_bytes).hexdigest(),
        original_dimensions=list(actual.size),
        framed_dimensions=list(framed.size),
        selected_dimensions=list(Image.open(path).size),
        raw_reference_distance=manifest["reference_raw_distance_bits"],
        matte_reference_distance=manifest["reference_dhash_distance_bits"],
        reference_match_variant=manifest["reference_match_variant"],
        comparison_pdf=str(proof),
        proof_page_count=1,
        embedded_raster_objects=image_count,
        reference_is_subject_or_rights_verification=False)
else:
    report["reason"] = "Live LoC host unavailable, no source image retrieved"
AUDIT.write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
