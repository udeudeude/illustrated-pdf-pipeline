# Publish from a fresh ChatGPT conversation

The GitHub connector cannot dispatch Actions workflows directly. Instead, use
the connected GitHub create-file action to add a uniquely named
`requests/<subject-slug>.json`. The new `.github/workflows/request.yml`
responds to that **push**, reads the changed request rather than a hardcoded
example, obtains actual photograph bytes within its internet-enabled runner,
and delivers full PDFs, source notes, audits and rendered page PNGs in a
`finished-subject-specific-publications` artifact.

Workflow:
1. Research **subject, sources and rights**, draft an authentic fully authored
   specification; never fill it with invented or mismatched photography.
2. Commit a new lowercase request filename. Do not overwrite another
   conversation's request. Verify the exact commit and Actions run.
3. Poll the run to a final conclusion. Download its artifact using the GitHub
   connector, unpack the actual ZIP in the container, and inspect every PNG.
4. Revise **the material**, not just the checklist, where visual quality,
   typography, image selection or page flow is inferior.
5. Copy each verified PDF into /mnt/data and link directly to the PDF, not
   an HTML preview, tool log, contact sheet, or GitHub Actions page. Keep
   image-sources.txt separate by default.

**Research-led editorial report (new general-purpose shape):** `type:"editorial_report"` supports 1–16 prose sections on flowing pages with `paragraphs`, optional `points`, `summary`, `findings`, and a 2–5-column `comparison` with up to 40 rows. `assets` is an optional list of 0–6 genuine, source-checked images, independent of narrative-section count. Set `black_ink:true` for a separately typeset grayscale-only edition from the same photograph bytes.
**Contextual figure placement and long-form comparison (cycle 4):** For researched reports use `figure_placement:"in_context"` with one zero-based `figure` index in each relevant section. Every asset must be assigned to exactly one section; this links photographs to their explanatory prose instead of accumulating them all at the front. Use `comparison_position:"after_sections"` if the evidence table belongs after the report narrative (default remains before the sections). Long comparison tables are now broken into balanced, repeated-heading panels to prevent orphan last rows. Authored source URLs can be listed as `research_sources:[{title,url}]`; a separate `research-sources.txt` is delivered without appending a bibliography page. Example: `requests/the-stone-that-carries.json`, which compares real architecture with two CC0 Commons photographs. Structural page sparsity is flagged for manual review in the gateway's PDF audit; do not automatically fill intentional whitespace. These reports are still subject to photographic relevance and license checks.

**Do not insert decorative images in text-only tasks.** A report can have no images and still produce a finished PDF; a user requesting photos should receive actual source photographs. `scripts/editorial_report.py` paginates narrative and data tables without the photographic essay's one-plate-per-chapter restriction. Black-ink mode checks photo XObjects and neutral vector operators. The report-specific input `requests/from-shadow-to-specimen.json` compares two independently researched photographs from The Metropolitan Museum of Art, and intentionally includes a rejected HTML image candidate before a verified Commons fallback. Inspect actual finished PDFs, never only the research contact sheet.

Profiles: ordinary image-led `sections` produces color. Adding `black_ink`
with authored per-section paragraphs produces independently composed color
and black-ink PDF editions for **1-8 sections** (one verified photographic plate per section). The special
`type: illustrated_field_guide` uses 1-8 activities and 2+ genuine images.
Other PDF types should use the local PDF/DOCX workflow, not be forced into
these layouts.

Safety: This GitHub repository is **PUBLIC**. Never place private personal
data or confidential user documents in requests. Use a private, authorized
tool route instead. Source provenance is not legal permission.

Automation gates verify actual embedded image objects, textual content,
cross-page bounds, every rendered page, print grayscale image objects,
and separate source files. They do **not** certify semantic image
correctness, redistribution rights, human visual inspection, beauty,
accessibility or print-shop compliance.

Pilot: requests/weight-of-type-study.json is deliberately unrelated to any
HackerBox kit. It exercises Wikimedia Commons genuine letterpress and
typewriter photos with independent screen and black-ink composition.

## Longer paired proof (Dec. 21, 2026)

`requests/four-instruments-guide.json` exercises four original research subjects, four verified Wikimedia Commons photographic sources, a five-page color publication and a five-page separately designed black-ink publication. The coupled print renderer now supports 1–8 authored photographic chapters; do not quietly use this fixed-page plate design for book-length essays. Each chapter's prose must fit its photographic page. The extended test checks actual embedded photo objects, printer-only grayscale image data, one photo chapter per page, four bookmarks and independent color/black-ink layouts. These are proof parameters, not promises of exceptional editorial judgment. The color edition's short chapter text is now composed across a readable full measure rather than split into two short fragments. See `docs/UNIVERSAL_PDF_5_CYCLES.md` for run IDs, proof review and caveats.

**Installation caveat:** The current installed skill may not yet mention this gateway; installing a validated replacement in the ChatGPT workspace is a separate user-mediated action. The gateway itself is callable from a conversation using the GitHub connector, but availability and automatic skill invocation are not guaranteed in every ChatGPT mode.
