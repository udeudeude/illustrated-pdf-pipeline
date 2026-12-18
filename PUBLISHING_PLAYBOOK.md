# Illustrated PDF publishing playbook

This repository now contains **two distinct builders**.

- `publish.py` is the specification-driven engine. It accepts publication JSON and supports `editorial`, `museum`, and `scientific` layouts, real online images, source credits, bookmark navigation, QA renderings, and candidate reviews.
- `build.py` is the preserved two-page early demonstration. It is not the general publishing engine. Do not adapt it for new books.

## Create a publication

1. Copy `examples/radio-star-fountain.json`, `examples/scientific-records.json`, or `examples/cross-source-review.json` to compare competing image origins. Set `title`, `subtitle`, `sections`, `edition`, `design`, and `output`. Sections include title, prose, optional facts, and an image specification.
2. Research original sources and document captions, creators, source pages and permissions. Use `image.candidates` for competing photographs. See [image sourcing](docs/IMAGE_SOURCING.md) and [focal image composition](docs/IMAGE_COMPOSITION.md). Cropping is opt-in; never truncate critical parts of a technical photograph merely to fill a box.
3. On GitHub, open **Actions → Configurable illustrated publishing → Run workflow** and pass the repository-relative JSON path as `spec`. It builds in a network-enabled GitHub runner. Or, in an environment with dependencies and access to the images, run `python publish.py path/to/spec.json`.
4. Check the Actions run and its downloadable `configurable-illustrated-pdf` artifact. Inspect the actual PDFs and **all** rendered pages, not only that the job is green. Correct badly placed content or weak editorial design, rerun, and compare.
5. Confirm each expected original image was downloaded, decoded and embedded. Check `output/manifest.json` for image hashes, origins, dimensions, permissions, section references and candidate results. Never publish a merely linked or missing image.

## Exact-image editorial approval

When a figure specifies multiple candidates, the engine writes `output/qa_candidates/section_XX_review.pdf`. Each A4 landscape sheet embeds the candidate photographs for comparison, identifies the provisional mechanical choice, links original sources and displays known rights information. The proof is **not** a rights clearance.

**Require a particular catalog photograph rather than accept a pixel-score winner:** Set `image.required_source` to the exact HTTPS source URL returned in the discovery audit, such as `https://www.loc.gov/item/2017762891/`. The publisher will download and inspect the other candidates for its source-comparison proof but must select that specific source. If the required catalog item is absent, unusable, or rejected, publication fails instead of silently substituting a different photograph. This is a *curator's identity request*, not photographic recognition: the proof labels it `EDITOR-REQUIRED / UNVERIFIED` and the manifest records `source_identity_match` separately from `visual_review_verified`. Source URL matching alone does **not** prove the photograph depicts the intended subject, identify its actual author, or establish reproduction permission. For actual release, use the digest-bound visual and rights review described next. See [the archival research specification](examples/loc-photograph-research.json).

After inspecting the candidates, copy the preferred image's `candidate_reports[].sha256` into its `reviewed_sha256`. Add `visually_reviewed: true`, a specific review note and appropriate `editorial_priority`. If the source bytes change afterward, the candidate fails instead of silently inheriting approval. A boolean without its correct image digest provides no verified-review bonus. After independently resolving copyright and license conditions, set `rights_reviewed: true` and a precise `license`; `rights_policy: reviewed_only` also requires a matching image digest. Automated ranking is never evidence of subject recognition.

The [two-host source fixture](examples/cross-source-review.json) compares a product photograph from HackerBoxes against an official tutorial photograph served by Instructables. This is deliberately an image-research stress case; neither website's copyright status should be inferred from its accessibility.

## Scientific and technical editions

Choose `"design": "scientific"` in the JSON specification for a source-faithful research style. A chapter begins with a documentary figure and its author-supplied caption, then flows interpretation across two balanced columns and numbered, non-truncated evidence registers. A short publication also receives a two-photograph figure index rather than the editorial or museum cover.

**Scientific integrity:** This engine does not calculate findings, invent data, infer measurements from photographs, or create charts that were not supplied. The `facts` input is displayed as **Documented features**, not as experimentally verified results. Panels retain the whole photograph unless the editor expressly requests `plate_fit: cover`, which must be accompanied by an appropriate focal point and reviewed source. Use [Nature's figure guidance](https://research-figure-guide.nature.com/figures/building-and-exporting-figure-panels/) as an external standard for source image legibility, appropriate panel groupings and restrained visual treatments, not as evidence that the sample satisfies a particular journal's production requirements.

The automated `tests/scientific_smoke.py` checks a real-photo screen edition and a print preflight sample with 24 independent numbered evidence records, multiple narrative sheets, text bounds, working figure source links, bookmarks and complete source image embedding. Neither sample constitutes a scientific peer review or an independently certified press master.

## Quality standards

- **Source fidelity:** Real bytes, true dimensions, corrected orientation, defensible crops, correct subject identification, complete captions, and explicit modification notices.
- **Visual judgment:** Distinct art direction for each subject; inspect page balance, captions, legibility, repetition, and weak continuations. Do not automatically accept any edition merely because it was generated.
- **Engineering:** Run offline unit tests and live workflows. Verify actual embedded PDF image objects, text bounds, bookmarks, links, source records, and all page renders.
- **Rights:** Wikimedia Commons machine-readable licensing data may be incomplete or contradictory. Editorial and legal review remain human decisions.
- **Prepress and accessibility:** Do **not** claim professional color-managed print readiness, press preflight, tagged PDF accessibility, or automatic factual verification until those gates pass independent checks.

## Development and sprint history

The [24-cycle sprint ledger](docs/SPRINT_24.md) records implementation, workflow run IDs, real visual inspection, and the incomplete acceptance gates. Continue from the most consequential demonstrated defect rather than incrementing feature counts or assuming prior success applies to unrelated subjects.

Never use Codex without explicit permission. Keep the editable JSON, Python source and rights evidence with the publication.
