"""Live editorial proof: compare two genuinely retrieved Radio Star image hosts.

Fails when a supposed competing photograph is inaccessible or a duplicate byte
stream. The proof is only a review aid; neither source is rights-cleared.
"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fitz
import publish

spec_path=Path("examples/cross-source-review.json")
spec=json.loads(spec_path.read_text())
publish.publication(spec)
root=Path("output")
manifest=json.loads((root/"manifest.json").read_text())
image=manifest["images"][0]
reports=image["candidate_reports"]
assert len(reports)==2, reports
assert all(x["status"] in ("selected","not_selected") for x in reports), reports
assert len({x["sha256"] for x in reports})==2, "Two hosts returned identical source bytes"
assert not any(x.get("perceptual_duplicate_of") for x in reports), "Hosts supplied perceptually duplicated photograph"
assert image["review_proof"], "Missing candidate proof path"
proof=root/image["review_proof"]
assert proof.is_file(), proof
doc=fitz.open(proof)
assert len(doc)==1, f"Expected one double candidate plate, got {len(doc)}"
assert len(doc[0].get_images(full=True))>=2, "Two image candidates not embedded in proof"
assert len(doc[0].get_links())>=2, "Proof missing source hyperlinks"
assert not image["visual_review_verified"], "Automated selection cannot self-approve"
assert image["rights_review_required"], "Rights require independent clearance"
(root/"qa_cross_source").mkdir(exist_ok=True)
(root/"qa_cross_source"/"manifest.json").write_text(json.dumps(manifest,indent=2))
print("LIVE CROSS-HOST PROOF VERIFIED",proof,"source hashes",
      [r["sha256"][:12] for r in reports])
