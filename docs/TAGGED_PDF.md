# Tagged PDF reading edition (optional)

Set `"accessible_reader": true`, `"tagged_pdf": true`, and supply a meaningful, human-authored `image.alt_text` for **every** section. The publisher now produces:

- The original, art-directed `publication.pdf`, still **untagged**.
- An offline semantic `publication.html`, plus local `reader-assets/` JPEG files.
- A separately composed `publication-tagged.pdf`: real PDF structural tags for headings, lists and `Figure` elements, with alternatives from the authored HTML, bookmarks, searchable text and local embedded photographs.
- `tagged_pdf_report.json`: observed language, tag structure, figure alternatives, heading counts and image objects. Both variants are represented separately in `manifest.json`.

The new PDF is a **reading edition**, not the original visually art-directed PDF with tags added. It uses a narrower, accessible reading arrangement. Page breaks and visual styling can differ from the editorial PDF.

## Verification versus conformance

The converter uses WeasyPrint (tagging supported since version 66) with `pdf_tags=True`. It now requests the **PDF/UA-1 candidate** variant, but generating the variant is not equivalent to passing its independent conformance profile. The verifier examines the output PDF itself for the structure tree, MarkInfo, language, figure tags with alternatives, structural headings, actual embedded image objects, text and navigation. The workflow separately tests PDF/UA-1 machine rules using veraPDF; screen-reader behavior and human-assessed logical reading order **have not been independently validated**. Tags and alternative text are evidence of progress, not certification.

Only locally prepared JPEGs in the corresponding `reader-assets/` directory are eligible resources. The PDF converter refuses network and path-escaping image fetches. It does not clear photograph rights; the existing legal and editorial review gates still apply.

## Test

Run `python -m unittest discover -s tests -p 'test_*.py' -v`, followed by `python tests/accessible_reader_smoke.py` after the two-photo source publication. The regression suite includes deliberately damaged PDF figure alternatives and a remotely referenced image to ensure both are rejected. The integration test checks a PDF compiled from two genuine online source photographs and preserves all final-page raster previews.

## Remaining acceptance

Inspect the veraPDF machine audit, correct any reported rule failures and require an independent assistive-technology reading-order evaluation before describing this edition as PDF/UA compliant. The original ReportLab edition is still untagged and should not be marketed as accessible PDF.

## Independent standards-based check (sprint turn 11)

The tagged reading edition is now *generated as a PDF/UA-1 candidate* using
WeasyPrint 70's `pdf_variant="pdf/ua-1"`. This supplies variant-specific
metadata and authoring checks, **not** a guarantee of conformance.

The configurable GitHub Actions job also runs the **independent veraPDF
1.30.2** PDF/UA-1 machine profile against the exact two-photograph reading
edition from `tests/accessible_reader_smoke.py`. It stores both the raw
`output/qa_accessible/verapdf_ua1.xml` and a digest-bound, parsed
`output/qa_accessible/pdfua_machine_audit.json`. The parser detects missing
reports, wrong profiles, absent validation jobs, tool failures and
contradictions between validator exit status and returned XML. An actual
nonconformant PDF is recorded with each failing rule instead of being disguised
as an unavailable validator. A violation **now fails the publication build** under the enforced
`--fail-on-noncompliance` gate, while retaining its complete raw XML and
JSON evidence in the always-uploaded workflow artifact. The verified June 2026
stable 1.30.2 validator passed the current two-photograph specimen; a pass on
this specimen is not evidence about arbitrary inputs or human assistive reading.

A machine-pass is **not** a certificate. Human reading-order, visual
inspection, assistive-technology operation, embedded image rights and the
art-directed PDF are outside this automated PDF/UA claim. See veraPDF's
validation profiles and Matterhorn human checkpoints:
https://docs.verapdf.org/validation/ .

## Source-to-tag semantic-order gate (December 17, 2026)

The pipeline now checks a second independent kind of accessibility evidence,
**in addition to** the veraPDF machine profile. It traverses the actual PDF
`/StructTreeRoot`, resolves marked-content identifiers to page glyphs, and
compares their reading sequence against the editable publication specification.
It requires one correctly ordered document title; every chapter heading in
source order; exactly one authored image alternative per chapter, associated
with the correct chapter; and every authored paragraph and factual note present
within that chapter's tagged text. The resulting JSON audit includes the PDF
SHA-256, chapter and figure page numbers, preservation counts, failures, and a
plainly false `human_screen_reader_review_passed` field. Swapped tag-tree
chapters, swapped image alternatives, removed evidence notes and untagged files
are all explicit negative tests.

The workflow exercises this on the **two-image real-host edition** and a
**14-chapter long-form source-image stress publication** with 196 individually
checked notes, a multipage tagged PDF and an independent veraPDF/UA-1 audit.
These are meaningful structural gates, not a claim that 14 synthetically
repeated images constitute a good editorial publication. The long-form QA
specification deliberately uses cached, genuinely downloaded source photos;
it is a regression fixture, not independently written subject research.

This check cannot tell whether a photograph's alternative actually describes
it, whether reading navigation is intuitive, or how VoiceOver/NVDA/JAWS
reads a document. The PDF Association distinguishes machine-deterministic
syntax tests from human-semantic assessments:
https://pdfa.org/gaad-2026-advancing-accessible-pdf/ .
Commercial distribution also still requires source rights review.
