# HackerBox 0120: recover a failed illustrated publication without another user prompt

Date: December 22, 2026. This is a corrective regression case, **not** an extra hourly sprint cycle.

## Observed user-facing failure

- Request: a second, genuinely illustrated Comparative Atlas using photographs from HackerBoxes and ideally Instructables, preserving the established four-column overview and paired activity columns.
- The assistant reported local image retrieval failures, a failed GitHub publishing workflow and delivered no illustrated PDF.
- After being urged to try again, it produced `HackerBox_0120_Illustrated_Edition_Recovery.txt` rather than recovering the still-actionable blocked workflow.
- The report identified request `requests/hackerbox-0120-illustrated-20261222.json`, commit `f2e99a512c7fb9c351dc90ea46b6300beffd2adb` and run **51109378116**, which GitHub marked failed with **zero jobs**.

## Diagnosis and fix

1. Fetching `.github/workflows/request.yml` disclosed the actual root cause: the recently added optional medieval timeline step contained **literal backslash-n characters inside YAML**, not real line breaks. The workflow was invalid **before image acquisition began**. A jobless failed run was not an image-host failure.
2. Corrected that workflow in [commit ed27c63](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/ed27c63a86bc45b1e2d0356b3c646c6f8ad311d1), preserving the existing timeline step's intended condition but restoring its YAML lines.
3. Replaced two unreliable page-level Open Graph image selectors with two direct, distinct, verified-source images in [commit 11bde45](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/11bde45fd2468df8ff226730fad6b0cd4e07dbe2): the official complete kit and Matthew Brunelle's real assembled power monitor.
4. The exact-request [workflow run 51114972860](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/51114972860) **succeeded**; artifact **17569269740** (7,603,528 bytes ZIP) was downloaded into this ChatGPT conversation and yielded two real JPEGs and the publisher's PDF.
5. The publisher's generic activity PDF was *not* used as the final design. ChatGPT authored a new four-page **Comparative Atlas** using the binding visual architecture in `udeudeude/hackerbox-Ude/COMPARATIVE-ATLAS-TEMPLATE.md` and `templates/comparative-atlas.html`: rich four-column overview, pale-gray rounded paired title blocks, real bullets and numbered procedures, and bottom-anchored per-page definitions. The six activities were retained.
6. The locally delivered file `HackerBox_0120_Current_Affairs_Illustrated_Comparative_Atlas.pdf` passed both installed-skill checkers: four pages, two distinct visible photographic objects, pages 1–3 illustrated, six activity names, required labels, three source links, aligned title bands, and bottom glossary. SHA-256: `5e1f75fcb94522c2a13e2cf65d1545635ef960e5ae9a4dcf328a051756fc51b1`. Every page was rasterized and visually inspected. The original text-only PDF was retained.
7. In [commit 4cddbbd](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/4cddbbd52e29897e853f6e5a05f31cd4685adfa6), added a workflow sanity regression to `tests/test_request_gateway.py`: it rejects accidental literal `\\n` sequences in request workflow steps before future public publication attempts. The subsequent [smoke test 51115953474](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/51115953474) succeeded.
8. An updated installable `illustrated-pdf-publishing` skill ZIP was validated; its new recovery guidance now explicitly distinguishes a failed run with no jobs from an in-job image acquisition error. **It was not installed remotely**, and automatic invocation across new conversations is not established by this test.

## Remaining limitations

- No direct Instructables image was recovered; the publication uses authentic exact-kit images from HackerBoxes and an independent photographed build. The same official kit photograph appears on the cover and sensor-reference page.
- Source pages identify the photographer but do not establish independent redistribution licenses. The separate `image-sources.txt` retains this uncertainty. This is not a public licensed image pack.
- The guide has no separate component-orientation photo for each relay activity. It is an improved informative illustrated guide, not a claim of comprehensive per-activity photographic coverage.
- A user must still install the replacement skill and test automatic invocation in a genuinely fresh chat. The recovered action path here was manually executed by ChatGPT in this turn after examining the failure evidence; there was no new user intervention during the recovery.
