# First-response PDF delivery: post-sprint corrective work

This is a **new regression correction following the completed five-cycle sprint**, not a sixth cycle, a scheduled retry, or a restarted automation.

## Actual user-observed failure (HackerBox 0100)

1. The first assistant reply asserted it could not retrieve a licensed technical image and delivered **no PDF at all**. This is the primary failure.
2. Only after the user said that not delivering the PDF constituted failure did the assistant create a four-page **pictureless** PDF, explicitly acknowledged as unillustrated.
3. Only after the user again demanded real images did the assistant attempt the connected publishing workflow. It wrote a detailed text report of obstacles before completing the recovery route.
4. The first remote run failed due to duplicate Open Graph photographs. The revised, direct-source remote request succeeded; image bytes were retrieved and added to the four-page Comparative Atlas. A working path existed, but the user had to press repeatedly.
5. The final 0100 PDF visually puts **two photographs on the overview page alone**, leaving activity pages unillustrated. That is a separate editorial defect. The dominant defect is requiring repeated user prompts to get any PDF and then any photographs.

## Operational correction

**The user asks once; the assistant performs recovery as part of the same request.** No technical file/runner operation proves the assistant will obey this instruction in all new conversations. It should be embedded at the top of the installed skill and applied as a delivery gate:

- Do not end a response with an explanation in lieu of a requested PDF while a distinct viable authoring or image retrieval route remains unattempted.
- If direct local downloads fail due to name resolution, switch to the connected, network-enabled repository pipeline. Do not retry identical blocked hosts.
- If a first runner attempt fails, read the specific error, repair sources or request, and retry. For 0100 the repair was choosing two distinct direct image URLs rather than two Open Graph previews that selected the same photo.
- Wait for an actual completed run during the current response, inspect logs and artifact bytes, extract the real PDF, and visually inspect every page. A run success status or text attempt log is not a PDF.
- If the content is private, **never** commit it to this public repository; use local or authorized private routes and report genuine permissions blockers.
- State a specific nonrecoverable blocker if and only if available distinct safe routes have actually been attempted. Never invent results.

## Mechanical regression improvements

- Commit [556a2d4](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/556a2d413adebb7e5a92929c6be16ebaf2f782ad) changes the publishing audit to use **images actually painted on each PDF page**, instead of inheritable resource inventories.
- Commit [69fb692](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/69fb69233e9d328cf4687f7399bb12a5f8376c44) adds a test which creates a three-page publication with a photograph only on its first page; the audit must record `illustrated_pages: [1]` and flag that all photos are on the overview.
- The revised packaged skill adds `references/finish-first-recovery.md` and `scripts/check_requested_pdf.py`: direct file checks reject **missing PDFs** and **image-free PDFs when imagery was requested**, report actually illustrated page numbers, and rasterize pages for human review. The sample 0100 PDF mechanically measures **four pages, two visibly embedded photographs, only page 1 illustrated**.
- Local skill tests: four regression cases passed for missing file, pictureless file, appropriate text-only file, and correct illustrated-page coverage.
- A regression request was initially committed as [408e761](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/408e76159bba4823e087ff8baf3e9b46102c4d0b). Its first live run [50978228842](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/50978228842) **failed**: a connector-source-edit escaped newline as literal backslash+n, raising Python SyntaxError before publishing. The repair needed two steps: [1b1a1a7](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/1b1a1a70f911dcce51db28e67e73b8dba90c735b) repaired the first malformed newline, but remaining escaped newlines and missing initializer were caught by fetching and inspecting the exact source; [349b6a56](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/349b6a562ce7d5ad48be8d2b0cee4b5433e7ab71) repaired all six and initialized the page list.

The corrected request update [20746963](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/207469634675e25db6d72d1cc4f1200d7c1a4c9e) triggered [successful publication run 50978469360](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/50978469360) and [successful smoke test run 50978469258](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/50978469258). The real [artifact 17513339637](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/50978469360/artifacts/17513339637) was downloaded and independently verified by the revised skill's `verify_delivery_bundle.py`: a three-page color PDF with **two actually displayed photographs**, and a three-page independently composed black-ink PDF with **two grayscale photographs**. The verifier confirmed hashes, all six original page proofs, all six locally re-rendered pages and source sidecar; the six-page visual montage was opened and inspected. There were no observable overlaps/clipped text; print photography is dominant and the color chapter typography is comparatively small. These are evidence of the pipeline and audit, **not evidence of successful first-request automatic skill invocation in a genuinely fresh conversation**.

## Honest acceptance boundary

A validated skill ZIP is **not an installed skill**. A successful runner is **not automatic invocation** in a fresh ChatGPT conversation. Behavioral persistence cannot be guaranteed by text instructions alone; actual product use requires user-mediated installation of the revised skill and independent first-request acceptance tests in fresh conversations. A separate supervisor skill would create an additional conditional invocation dependency, so the default design is to strengthen the existing publishing skill itself.

Evidence sources: `docs/UNIVERSAL_PDF_5_CYCLES.md` (historical five cycles), the HackerBox 0100 attempt logs and finished four-page PDF reviewed in chat, and the two regression commits linked above.
