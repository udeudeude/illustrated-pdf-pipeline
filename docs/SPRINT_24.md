# Illustrated publishing: 24-cycle sprint ledger

## Scope and invariants

Exactly **24 scheduled executions**, beginning December 17, 2026, then stop (automation uses `RRULE:FREQ=HOURLY;COUNT=24`). Do not increment the cycle count for retries, build runs, edits or replays. Keep this ledger tied to actual scheduled run identity and dates. Report only verified outcomes. Do not use Codex without permission. Do not conflate the older fixed demonstration with the configurable engine. Preserve successful artifacts and actual screenshot inspection records.

**Primary acceptance:** Given an unrelated subject and a JSON specification, pipeline retrieves authentic, permitted image bytes, verifies and embeds them, produces useful text and good art direction, handles lengthy pagination and sources, outputs screen/print variations, passes appropriate structural checks, and its render is aesthetically acceptable after actual page inspection. Full claims for accessibility/print require independent standards-based validation.

## Fifteen capability gates, plus engine

- [ ] 01. Visual research and candidate-image selection | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 02. Professional typography, kerning, alignment, text hierarchy | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 03. Adaptive, substantially different editorial design | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 04. Image preparation, intelligent cropping, resolution and color | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 05. Adversarial visual critique with substantive revisions | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 06. Source integrity and factual/technical verification | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 07. Print prepress, bleed, crops, embedded fonts, color | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 08. Screen-reading and printer-friendly editions | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 09. Pagination, facing pages, figures/captions, widows/orphans | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 10. Navigation, contents, bookmarks and index | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 11. Accessibility, reading order and searchable/tagged text | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 12. Reusable museum, scientific, reference and experimental styles | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 13. Automated fact checking | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 14. Editable source, manifest, reproducible revisions | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] 15. Image provenance, attribution, rights and credits | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial
- [ ] Core: Spec-driven production and image acquisition across hosts | acceptance evidence: real publication + mechanical checks + visual scrutiny | status: unverified/partial

## Executions

| Cycle | Scheduled run (local ET) | Changes / source commits / workflow runs | Real page review and acceptance evidence |
|---|---|---|---|
| 01 | 2026-12-17 00:04 ET (one scheduled execution) | Commits: [b005e68](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/b005e680505c16eb52f17e86224310af3366d2c5) pagination, [f828b93](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/f828b93d4b467b896fc4587d4d8a3a6ae2b4b1e4) verifier, [8ba430f](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/8ba430f1445e3800a280d4615f96220633ec0fcd) spec dispatch, [6674ee5](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/6674ee5924120ac31047cea80a4a1fa91c29be72) illustrated cover, [d71e762](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/d71e76234d13f4dad724ab3b4323c40ed1154a70) repeated image check, [da3bfe6](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/da3bfe62043f2579c5d306717e3b0bf630c1b37f) longform integration test, [7b76b4e](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/7b76b4e2d0f070169d7c3f778343613d68a5d900) TOC balance. | [49981279743](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/49981279743) passed: genuine 4-page publication with 2 embedded images, 2 links and 2 bookmarks; 34-page offline longform fixture, 14 imaged chapters, 14 bookmarks and 14 links, 7/7 balanced TOC. Real visual inspection: sample cover + all 4 sample pages (initial and amended cover), longform TOC pages 1-2, chapter pages 3-4, facts continuation 8, credit pages 33-34. No gross overflow in text bounds. Not aesthetically final: formulaic body spreads, large blank space on fact continuations, duplicate image credits. |
| 02 | 2026-12-17 01:02 ET (one scheduled execution) | [bac1eca](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/bac1eca43b620047f2c199af30a6ee7dec995018) balanced fact spreads + source credit aggregation; [c3db527](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/c3db527216717dd05dfa3c9c633352902a814e2d) integration assertions; [cc9afad](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/cc9afad54d8da78b5ec2f3d5761786d2232dc274) fit adjustments + license passthrough; [9c00d7b](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/9c00d7b04ed624e57ab46af9f0970a379174da67) pagination regression test; [3b4ae01](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/3b4ae01dbeb352442ff5c15b7707d8662ec25cf2) tests trigger workflow; [78355bd](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/78355bd459920e088c13a2419b6ab0a8529f4e6e), [5386ece](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/5386ece72e8cd1294b41f1cb851c53ddd454b96c) audit adjustments / failed-run artifacts; [0565d26](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/0565d267e75502da3677b49945b46d935822f8c8) two-digit chapter fitting; [fdaa0ec](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/fdaa0ec9667afe511c74ca71fee23747c7d07cab) acceptance thresholds tied to observed output. | Exact-head [run 49989091341](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/49989091341) **passed**. Four-page sample: two real images, two bookmarks, four links. Offline 14-chapter longform: **33 pages**, 14 bookmarks, 16 links, 2 actual unique image objects, 27 image-bearing pages; 13 compact two-column register sheets, with the remaining chapter fitting all notes on its continuation. Credits now **two source entries rather than fourteen duplicates**, each citing seven section numbers. Every one of the 33 rendered pages reviewed on contact sheets, with close inspection of old/new page 08, longform page 06, final credits 33, and sample credits page 04. |
| 03 | Not yet executed | - | - |
| 04 | Not yet executed | - | - |
| 05 | Not yet executed | - | - |
| 06 | Not yet executed | - | - |
| 07 | Not yet executed | - | - |
| 08 | Not yet executed | - | - |
| 09 | Not yet executed | - | - |
| 10 | Not yet executed | - | - |
| 11 | Not yet executed | - | - |
| 12 | Not yet executed | - | - |
| 13 | Not yet executed | - | - |
| 14 | Not yet executed | - | - |
| 15 | Not yet executed | - | - |
| 16 | Not yet executed | - | - |
| 17 | Not yet executed | - | - |
| 18 | Not yet executed | - | - |
| 19 | Not yet executed | - | - |
| 20 | Not yet executed | - | - |
| 21 | Not yet executed | - | - |
| 22 | Not yet executed | - | - |
| 23 | Not yet executed | - | - |
| 24 | Not yet executed | - | - |

## Cycle 01: entry state and targeted failure

- Prior configurable run [49972109756](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/49972109756) failed at `publish.py:141` with `ValueError: Facts overflow page`, after image acquisition. The older fixed proof-of-concept run [49972114388](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/49972114388) passed, but does not validate the configurable engine.
- Immediate substantive goal: eliminate one-page-content assumption through proper page continuation, verify embedded photographs, inspect all rendered pages, fix any visible failures. Keep editorial quality as separate criterion.
- Deferred work: all other acceptance gates in the table, prioritized by user-visible impact. Do not mark a gate complete merely because a code path exists.

## Cycle 01 critical assessment and acceptance detail

**Confirmed:** The original fatal `Facts overflow page` error from [49972109756](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/49972109756) has been replaced by genuine flowing continuations. Real online images from HackerBoxes and Wikimedia Commons were retrieved, decoded, embedded and verified on the current engine. Image bytes and source URLs appear in `manifest.json`. Workflow dispatch now accepts an example specification path. Long-form tests exercise deliberate text and list page breaks, sections, duplicate source images, contents overflow and credit overflow, and save the sample PDF plus all rendered pages as artifacts.

**Aesthetic critique based on actual inspected pages:**
- Successful improvement: the initially vacant lower half of the sample cover is now a restrained dark diptych of the two real photographs, with the contents still readable. The final 14-section TOC now balances 7 and 7 entries rather than leaving a visually abandoned four-entry second page.
- Serious remaining defect: text-only continuations use one wide column and often occupy only the upper third of the page, for example the 11-bullet continuation of chapter 02. Long-form layout remains visually generic.
- Technical limits: some accessibility features, optical typography, print bleed/profiles, source-rights metadata, intelligent image selection, and semantic source verification remain unimplemented. Do not mark those gates complete.
- Image credit duplication: reused photographs generate repeated bibliography entries rather than aggregated attributions; fix.
- Nothing has yet been independently checked against historical printing presses, assistive readers, or physical devices.

**Next highest-value development (cycle 02):** rethink long-form information architecture to reduce sparse continuation pages, aggregate duplicate sources, and add materially different museum/scientific/experimental layouts, while preserving the known-good sample and 34-page regression test. Then improve image candidate selection and license verification.

## Cycle 02: evidence-led editorial repair

**Initial defects and honest failed attempts:** Cycle 01's longform page 08 was a one-column 11-bullet remnant occupying only the upper half of the page. Duplicated photographs generated 14 separate credits for two actual source images. The first two-column implementation at [49988712989](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/49988712989) produced **46 pages** because long factual items overflowed a two-column grid and the old test still demanded two credit pages. Intermediate [49988871182](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/49988871182) produced 38 pages but legitimately failed a stricter pagination threshold. [49989011315](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/49989011315) produced 33 pages; its assertion incorrectly required a *separate* register page for every chapter even when an entire list fits on a chapter continuation. Each failure was diagnosed from full job logs, not ignored.

**Finished and structurally verified:** Revised chapter pagination routes lists that cannot fit to an intentionally composed spread with two equally weighted columns, numbered entries, visual separator, section metadata, and small contextual photograph. The journal test now asserts that a 14-chapter fixture produces at most 34 pages and at most one additional register page per chapter. The real result was 33 pages vs the preceding 34-page baseline. Identical image bytes are now grouped by digest in the credits and publication manifest, listing each image's chapter references, *all* distinct credits and original sources, and any explicitly supplied license text. Source links on credits are clickable. Unknown rights are explicitly marked for verification rather than guessed. The publishing workflow also runs on test changes and retains failure artifacts for diagnosis.

**Actual visual criticism:** Reviewed all 33 final pages on three contact sheets plus enlarged pages 06, 08, 33 and the 4-page example, comparing page 08 against its original one-column predecessor. The two-column evidence layout is markedly more balanced, especially with 14 factual entries; image registration and margins look coherent, no obvious clipping. The editorial system is still repetitive over the 14-section synthetic fixture; chapter 01 has multiple wall-of-text continuations, and page 06 remains a conventional single-column paragraph plus short bullet list. The smaller 9.5-point register font is serviceable but may not satisfy high-end accessible print. No fact-checking, independent rights clearance, accessibility tagging or press-ready preflight is claimed.

**Sources investigated:** PyMuPDF's current [text-block extraction guidance](https://pymupdf.readthedocs.io/en/latest/classes/page/text.html) supports verifying positional text bounds. The [Wikimedia Commons file page for Stieglitz's 1917 *Fountain* photograph](https://commons.wikimedia.org/wiki/File:Marcel_Duchamp,_1917,_Fountain,_photograph_by_Alfred_Stieglitz.jpg) reports United States public-domain status, while inherited Associated Press metadata contains an agency reuse warning. This tension supports the explicit rights-review field rather than inferred permission for all jurisdictions. HackerBoxes product imagery has not been independently cleared for broad redistribution.

**Cycle 03 priority:** Build a trustworthy image-candidate research/selection and license provenance workflow, with tests across independent sources and content-based rejection. Then deliver truly different museum and scientific layouts, revisiting typographic accessibility and long-prose continuations. Do not generalize sample success to all arbitrary subjects.

## Cycle 24 finish requirement

Pause automatically after 24 scheduled executions, produce a final comparison against every gate above, link tested PDF artifacts and renders, identify incomplete functionality explicitly. Never claim universal reliability or beauty from one specimen.
