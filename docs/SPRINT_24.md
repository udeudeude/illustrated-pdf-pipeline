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
| 01 | 2026-12-17 00:04 ET, active | Initial run at 5026aebd7; configurable build 49972109756 failed on page facts overflow, fixed example smoke run 49972114388 succeeded. | Pending verified new build/render/critique |
| 02 | Not yet executed | - | - |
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

## Cycle 24 finish requirement

Pause automatically after 24 scheduled executions, produce a final comparison against every gate above, link tested PDF artifacts and renders, identify incomplete functionality explicitly. Never claim universal reliability or beauty from one specimen.
