"""Optional live Library of Congress retrieval and visibly rendered source proof.

Not a release test: archive APIs may rate-limit or omit public raster derivatives.
Failures are recorded, never misrepresented as photographs being acquired.
Offline tests enforce the actual parsing/security/source-integrity contract.
"""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fitz
from image_choices import choose_image
from publish import get

REQUIRED = "https://www.loc.gov/item/2017762891/"
OUTPUT = Path("output/qa_archive")
OUTPUT.mkdir(parents=True, exist_ok=True)
report = {
    "provider": "loc", "query": "Dorothea Lange Migrant Mother 1936",
    "status": "unavailable", "rights_clearance_certified": False,
    "semantic_match_verified": False,
    "required_editorial_source": REQUIRED,
    "source_authority": "https://www.loc.gov/apis/json-and-yaml/requests/",
}
try:
    image_path, meta = choose_image(
        {"discover": {"provider": "loc",
                       "query": report["query"], "limit": 4},
         "caption": "Archive photographic comparison, review required",
         "proof_title": "Dorothea Lange / Migrant Mother archival source research",
         "required_source": REQUIRED,
         # Signature inspected from the accepted visual proof, not the record URL.
         # Accept resized and recompressed archival renditions, but reject other scenes.
         "reference_dhash": "f1cbba76da1351c1",
         "max_dhash_distance": 6,
         "min_dimension": 250},
        27, get, lambda item: item["url"], OUTPUT)
    if meta["reference_dhash_matched"] is not True or (
            meta["reference_dhash_distance_bits"] > 6):
        raise AssertionError("Archive pixels differ from inspected reference photo")
    if meta["source"] != REQUIRED or not meta["source_identity_match"]:
        raise AssertionError("Publisher ignored the specified archival record")
    proof_name = meta.get("review_proof", "")
    reports = meta["candidate_reports"]
    report.update(
        status="retrieved", manifest=meta, selected_image=str(image_path),
        visual_reference_distance_bits=meta["reference_dhash_distance_bits"],
        visual_reference_match=meta["reference_dhash_matched"],
        qualified_candidates=sum(x.get("status") in ("selected", "not_selected")
                                 for x in reports),
        archive_records=meta["source_discovery"].get("records", []))
    if proof_name:
        proof = OUTPUT / proof_name
        with fitz.open(proof) as pdf:
            report["proof_pages"] = pdf.page_count
            report["proof_embedded_images"] = len({x[0] for page in pdf
                                                  for x in page.get_images(full=True)})
            report["proof_links"] = sum(len(page.get_links()) for page in pdf)
            for number, page in enumerate(pdf, 1):
                page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5)).save(
                    OUTPUT / ("loc_proof_page_%02d.png" % number))
        report["proof_sha256"] = hashlib.sha256(proof.read_bytes()).hexdigest()
        report["proof_path"] = str(proof)
    else:
        report["status"] = "partial"
        report["reason"] = "Only one eligible photograph, comparison not generated"
except Exception as error:
    report["error"] = "%s: %s" % (type(error).__name__, str(error)[:420])
    # This exploratory live probe is deliberately nonblocking. A host outage
    # is not evidence that online-source acquisition or archive clearance works.

(OUTPUT / "loc_source_audit.json").write_text(json.dumps(report, indent=2),
                                               encoding="utf-8")
print(json.dumps({k: report.get(k) for k in (
    "provider", "query", "status", "qualified_candidates",
    "proof_pages", "proof_embedded_images", "proof_links", "error")}, indent=2))
