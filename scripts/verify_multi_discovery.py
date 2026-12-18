"""Verify a real multi-provider source-search publication and its research proof."""
import json
import sys
from pathlib import Path

import fitz


def verify(manifest_path, pdf_path, comparison_path):
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    images = manifest.get("images", [])
    if len(images) != 2:
        raise AssertionError("Expected both independently sourced publication chapters")
    result = images[1]
    audit = result.get("source_discovery") or {}
    if audit.get("provider") != "multi":
        raise AssertionError("Multi-provider source research was not recorded")
    providers = audit.get("providers", [])
    if [p.get("provider") for p in providers] != ["commons", "loc"]:
        raise AssertionError("Both ordered source providers must be independently audited")
    for entry in providers:
        if entry.get("status") not in ("shortlist", "no_supported_raster_results",
                                       "unavailable", "capacity_exhausted"):
            raise AssertionError("Unrecognized provider status")
        if entry.get("status") == "unavailable" and not entry.get("error"):
            raise AssertionError("Provider failure was concealed")
        if entry.get("semantic_match_verified") is not False:
            raise AssertionError("Provisional catalog search falsely claimed content recognition")
    if audit.get("semantic_match_verified") is not False:
        raise AssertionError("Multi-provider summary claimed semantic verification")
    if result.get("selected_candidate") != 1 or result.get("source") != "https://www.loc.gov/item/2017762891/":
        raise AssertionError("Unreviewed discovery displaced the required archival portrait")
    if result.get("reference_dhash_matched") is not True:
        raise AssertionError("Selected photographic bytes failed the inspected-reference guard")
    if not result.get("rights_review_required", False):
        raise AssertionError("No independent rights clearance has been established")
    with fitz.open(str(pdf_path)) as publication, fitz.open(str(comparison_path)) as proof:
        photos = {x[0] for page in publication for x in page.get_images(full=True)}
        proof_photos = {x[0] for page in proof for x in page.get_images(full=True)}
        urls = [link.get("uri") for page in proof for link in page.get_links()]
        if len(publication) != 3:
            raise AssertionError("Two-chapter museum proof must have three content pages, with no source appendix")
        if len(photos) < 2 or len(proof_photos) < 2 or len(urls) < 2:
            raise AssertionError("Publication or comparison is missing genuine photo objects/links")
        return {"publication_pages":len(publication),
                "publication_images":len(photos),
                "proof_pages":len(proof),
                "proof_images":len(proof_photos),
                "proof_links":len(urls),
                "provider_results":providers,
                "selected_curated_candidate":result["selected_candidate"],
                "rights_cleared":False,
                "semantic_image_recognition":False}


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: verify_multi_discovery.py manifest.json pdf proof.pdf")
    print(json.dumps(verify(*map(Path,sys.argv[1:])),indent=2))
