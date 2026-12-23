# 0101 fresh-chat acceptance failure and layout-faithful publishing correction

**Date:** 2026-12-22. This is corrective work after the completed five-cycle sprint, not another hourly development cycle or a restart.

## The actual acceptance evidence

The user tested four separate ChatGPT attempts on HackerBox 0101, then had to ask again for the illustrated edition on the last attempt. The five supplied PDF files were examined as real PDFs with PyMuPDF, not judged from titles or claims.

| Supplied file | Page count | Drawn photographs by page | Approved Comparative Atlas structure |
| --- | ---: | --- | --- |
| Archives_Field_Guide.pdf | 4 | 0,0,0,0 | No |
| Archives_Field_Guide 2.pdf | 4 | 0,0,0,0 | Yes, substantially |
| Archives_Field_Guide 3.pdf | 6 | 0,0,0,0,0,0 | No |
| Archives_Field_Guide_Baseline.pdf | 5 | 0,0,0,0,0 | No |
| Archives_Illustrated.pdf | 4 | 1,1,1,1 | No; generic research report |

**None** combines the explicitly established layout and actual illustrations. More importantly, **none of the four independent first responses included the illustrated field guide**. The user had to prompt again; that is the primary acceptance failure.

A combined PDF layout-and-image contract was derived from the actual approved 0101 two-column version and the canonical `udeudeude/hackerbox-Ude/COMPARATIVE-ATLAS-TEMPLATE.md`, without changing the agreed whitespace rhythm. It rejected all five supplied PDFs for the reasons above. This test is local and preserves the user's uploads; the user PDFs were **not** committed into the public repository.

## Substantive correction: preserve authored HTML while fetching real photographs

The previous working publisher could acquire images but selected a general narrative renderer when a specialized approved HTML design was required. The pipeline now supports a **new general-purpose** `type: html_publication` route:

- [2cf7ba9](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/2cf7ba9a876a038f30c91d1cad6f83f56552838c) introduced `scripts/html_publication.py`, a controlled HTML/CSS rendering route that replaces `{{photo_01}}` etc. with actual authenticated-from-source raster bytes acquired by the network-enabled Actions runner.
- [b80d293](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/b80d29397fb25b18db8a4584b0240d962a5b6448) connected that profile to the same commit-triggered publishing gateway used for unrelated editorial reports.
- [e0167aa](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/e0167aa0f565508614485a172cf07b2869239226) created source-to-PDF tests, and [1c1d201](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/1c1d2017cd8cc077dea134190022df9b6b73d321) made the request workflow run those tests.
- [fe7fc23](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/fe7fc2351fb0a5eafb6c15e6c53b3d25f7c512d6) rejects any colored text/vector ink in a claimed black-ink edition; [be362b6](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/be362b60bd64d3412ac49fe47bc3dd57e0610960) added a negative test.
- The first live run [51215094853](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/51215094853) failed at the new regression test due to a removed WeasyPrint top-level import. The second run [51215338712](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/51215338712) caught that version 70 requires `URLFetcherResponse` instead of an older dictionary return. Both failures were diagnosed from real job logs, and neither is counted as a publishing success.
- [fe6557d](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/fe6557d28906cd08bbeeef642bd92cb95c75e920) used the supported `URLFetcher` interface, with network and local-file access disabled during HTML-to-PDF composition. Only embedded vetted JPEG data URIs are allowed.
- [Successful live run 51215546124](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/51215546124) exercised a two-page Mechanical Writing Comparative Atlas in both **color** and **independently authored black ink**, not a HackerBox-specific fixed example. Artifact [17611899657](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/51215546124/artifacts/17611899657) was retrieved, extracted, byte-hash verified and freshly rendered.

## Actual file verification

The downloaded PDFs and all four raster page proofs were opened, with no clipping, orphaned headings or missing labels observed. The same authored HTML architecture contains a comparison table on page 1, two activity columns with genuine relevant photographs on page 2, neutral title bands and bottom glossary on both editions.

| Actual artifact | Pages | Distinct visible images | Verified PDF SHA-256 |
| --- | ---: | ---: | --- |
| Physical_Writing_HTML_Atlas.pdf | 2 | 2, page 2 | `3f6e9c31e7fc079ef7b0023687c094bde659b1b09dd4e50ad25d755b4352cffd` |
| Physical_Writing_HTML_Atlas-black-ink.pdf | 2 | 2 grayscale, page 2 | `6a87a6758e363e73e4f980d3ab0a3e3f9ecc37ec61abb3ea61f2e7fc87412c71` |

Both returned `contract_passed: true` using the actual page structure, pale title panels and bottom glossary. All four pages were visibly inspected. There is intentional open space on the first page of this unusually short two-method comparison; it was not mistaken for a missing third activity.

The validated replacement skill's frontmatter now explains that **a standing illustrated-PDF project deliverable is still a PDF request even if the prompt contains only its kit number**. Its core workflow now prefers the layout-faithful HTML route whenever a previously approved design exists, instead of degrading to a generic report. A fresh-chat test remains mandatory before universal invocation claims.

## Boundaries

1. **A validated ZIP is not an installed skill.** Only the user can install/update that skill in ChatGPT.
2. **Automatic invocation from arbitrary fresh conversations is still unproved.** A runner test cannot simulate product skill selection or reliably recreate project context across chats.
3. **Image relevance and rights require editorial judgment.** Source-provenance text is separate; no routine bibliography page.
4. **The public GitHub runner must not receive confidential content.** Use a local/private path instead.
5. **Device delivery remains independent.** The byte-verified PDFs are real, but the iPhone client's file attachment/download behavior may still fail.

The prior five-cycle schedule remains stopped. No Codex was used.
