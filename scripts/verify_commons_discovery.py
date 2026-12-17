"""Live-source acceptance check: provenance, proof image bytes, no fake clearance."""
import hashlib
import json
import sys
from pathlib import Path

import fitz


def verify(manifest_path, pdf_path, proof_path):
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if len(manifest["images"]) != 2:
        raise AssertionError("Expected two real-source illustrated chapters")
    chosen = manifest["images"][1]
    discovery = chosen.get("source_discovery") or {}
    if discovery.get("provider") != "commons" or discovery.get("status") not in (
            "shortlist", "unavailable"):
        raise AssertionError("Commons discovery was not attempted and recorded")
    search_succeeded = discovery["status"] == "shortlist"
    if not isinstance(discovery.get("query"), str) or not discovery["query"].strip():
        raise AssertionError("Commons search audit omitted its exact request query")
    if discovery.get("semantic_match_verified") is not False:
        raise AssertionError("Search ranking was falsely declared semantic verification")
    if search_succeeded:
        if discovery.get("added_after_deduplication", 0) < 1:
            raise AssertionError("Successful Commons search gave no new source candidates")
    elif not discovery.get("error"):
        raise AssertionError("Failed discovery must record the precise provider error")
    if chosen["selected_candidate"] not in (1,2) or chosen["candidate_reports"][
            chosen["selected_candidate"]-1].get("discovery_rank"):
        raise AssertionError("Unreviewed search displaced both curator-specified photographs")
    approved_sources = (
        "Fountain,_photograph_by_Alfred_Stieglitz.jpg",
        "File:Duchamp_Fountaine.jpg"
    )
    if not any(chosen["source"].endswith(suffix) for suffix in approved_sources):
        raise AssertionError("Selected image was not an expressly nominated Stieglitz photograph")
    if not chosen["rights_review_required"] or chosen.get("visual_review_verified"):
        raise AssertionError("An unreviewed image was incorrectly marked approved")
    reports = chosen["candidate_reports"]
    if len(reports) < (2 if search_succeeded else 1) or (
            search_succeeded and not any("discovery_rank" in r for r in reports)):
        raise AssertionError("Missing downloaded discovery candidate records")
    for report in reports:
        if report.get("status") in ("qualified","selected","not_selected"):
            if not report.get("sha256") or len(report["sha256"]) != 64:
                raise AssertionError("Candidate lacks original image digest")
    with fitz.open(str(pdf_path)) as pdf, fitz.open(str(proof_path)) as proof:
        original_images = {im[0] for p in pdf for im in p.get_images(full=True)}
        proof_images = {im[0] for p in proof for im in p.get_images(full=True)}
        source_links = sum(len(p.get_links()) for p in proof)
        if pdf.page_count != manifest["pages"] or len(original_images) < 2:
            raise AssertionError("Published PDF lacks genuine distinct source images")
        min_sources = 2 if search_succeeded else 1
        if len(proof_images) < min_sources or source_links < min_sources or proof.page_count < 1:
            raise AssertionError("Editorial comparison proof lacks retrieved source images or links")
        return {
            "publication_pages":pdf.page_count,
            "publication_images":len(original_images),
            "comparison_pages":proof.page_count,
            "comparison_images":len(proof_images),
            "comparison_source_links":source_links,
            "source_query":discovery.get("query"),
            "source_search_status":discovery["status"],
            "source_search_error":discovery.get("error"),
            "source_results":discovery.get("returned"),
            "discovered_alternatives":discovery.get("added_after_deduplication",0),
            "publication_sha256":hashlib.sha256(Path(pdf_path).read_bytes()).hexdigest(),
            "proof_sha256":hashlib.sha256(Path(proof_path).read_bytes()).hexdigest(),
            "rights_clearance_certified":False,
            "semantic_image_recognition":False
        }


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: verify_commons_discovery.py manifest.json publication.pdf comparison.pdf")
    print(json.dumps(verify(*map(Path, sys.argv[1:])), indent=2))
