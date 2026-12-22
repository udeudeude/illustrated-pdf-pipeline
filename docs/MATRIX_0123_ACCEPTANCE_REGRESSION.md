# PDF first-response and layout-fidelity regression: HackerBox 0123

Date: 2026-12-22. This is follow-up corrective work after the five-cycle sprint; it does NOT restart or extend those cycles.

## What actually happened

The user showed a browser conversation where the publishing Skill was visibly invoked, yet an unillustrated five-page PDF was delivered as a preliminary guide. After the user objected, the assistant retrieved a real kit photograph, but then produced several four-page revisions which were visibly inconsistent with the established Comparative Atlas layout. The user had to repeatedly identify deficiencies that the assistant itself described without completing repairs.

Four **user-provided** documents were inspected locally. They were not uploaded to the public repository. Programmatic checks used PyMuPDF's per-page painted image inventory rather than `page.get_images()` resource listings:

| Version | Pages | Images visibly painted per page | Detected structural defects |
| --- | ---: | --- | --- |
| Original Field Guide | 5 | 0/0/0/0/0 | No photos, wrong page count, omitted two-column title hierarchy and footer glossaries |
| Comparative Atlas Illustrated | 4 | 1/0/0/0 | No gray activity-heading blocks on pages 2-4; definitions float high on pages 3-4 |
| Comparative Atlas Rebuilt | 4 | 1/0/0/0 | Title blocks repaired, but terminology headings sit too high on pages 2-4 |
| Comparative Atlas Final | 4 | 1/0/0/1 | Meets the explicit structural contract: gray title blocks, paired activity columns, glossary at page bottom, page count. Still only kit photographs, not useful activity-by-activity images. |

This confirms two independent failures: **premature completion** when essential work remained and **loss of established layout fidelity** even when actual PDF bytes existed. Skill invocation alone is not proof of compliance.

## Implemented improvements

- A portable `check_layout_contract.py` in the replacement `illustrated-pdf-publishing` skill accepts a JSON contract authored from the user's approved reference, checks page count, required passages, specified photo pages, paired title positions, actual pale-neutral PDF title-band geometry and bottom glossary anchoring. It explicitly does NOT penalize intentional negative space or certify artistic merit.
- Nine local skill regression tests passed: the four earlier delivery tests and five new layout-contract tests.
- The real 0123 regression contract **rejected the first three PDFs**, flagging the corresponding visible defects, and **accepted the fourth only on structural requirements**.
- Publishing repository [commit 6e60335](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/6e6033504d8f08524bc7a5a8e72b7e38d10512cd) adds the server-side checker; [bd445c2](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/bd445c26857f3b825d42d86abecb0e0d8a64757d) runs it on each finished edition **when the subject-specific request includes a layout_contract object**; [2503944](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/25039447d25eb826603077cbf121ff6a2ea8d95b) adds regression tests.
- A separate subject-specific pair request [b384bdc](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/b384bdc3f7b08645767a4ed45db574332f458e3f) exercised the actual server-side contract in [successful run 50981694851](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/50981694851); [smoke test 50981694815](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/50981694815) succeeded. Artifact **17515395436** (about 8.1 MB) was downloaded and independently verified: both color and independently composed black-ink PDFs have **3 pages each**, **2 distinct embedded authentic photographs**, all six runner proofs checked against actual files, and grayscale photo objects in the black-ink version. Color SHA-256 `7e370e92fc04a03f7cf17ecaf69a35534c01e224e6f5a61a93af184630e5ef2b`; black-ink SHA-256 `4aa4770f78b34a5b3ea806804990ba22dacc74b587b665338a7c3e699d3599c6`. All six pages were rendered and visually inspected via a 2x3 montage; no obvious clipping/overlap, a modest editorial sample rather than universal aesthetic proof. The contract-required images were visible on each page of both editions.

## Genuine limitations

The runner only enforces a layout contract **when one is supplied**. A skill model may still omit it or ignore warnings. Checking visual geometry does not validate authenticity or appropriateness of photos, accurate instructions, legal rights, or editorial excellence. Do not elevate the `Comparative Atlas Final` to general quality acceptance simply because its structural contract passed; its illustrations remain insufficiently helpful. A separate user-mediated installation of the updated skill and first-request trials in new conversations are still required to test reliable invocation and persistence.
