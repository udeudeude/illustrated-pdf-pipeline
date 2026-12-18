# Illustrated PDF Publishing Pipeline

A configurable, source-audited illustrated PDF publisher. GitHub Actions retrieves **actual online image bytes**, builds PDF publications, verifies embedded images and links, rasterizes every page, and preserves the editable JSON specification, code and source manifest.

## Produce a publication

Use **Actions → Configurable illustrated publishing → Run workflow**. Set the `spec` input to a repository-relative JSON file:

- `examples/radio-star-fountain.json` for the standard editorial edition.
- `examples/museum-radio-star-fountain.json` for an asymmetrical gallery edition.
- `examples/scientific-records.json` for a figure-led technical edition.
- `examples/reference-atlas.json` for a reference atlas with source-linked uncropped plates, numbered record cards, and integrated short-entry summaries.
- `examples/experimental-dossier.json` for an asymmetrical typographic object dossier, photographic plates, balanced observation registers and a semantic offline reading companion.
- `examples/loc-photograph-research.json` for a Library of Congress archive search proof (live availability not guaranteed).
- `examples/accessible-editorial.json` for an offline semantic HTML reading companion with authored photograph alternatives, alongside the PDF.
- `examples/multi-provider-source-review.json` for parallel, independently audited Commons and Library of Congress image-source research.

Or from a network-enabled environment:

```sh
python -m pip install -r requirements.txt
python publish.py examples/museum-radio-star-fountain.json
python scripts/verify_publication.py output/museum-radio-star-fountain.pdf examples/museum-radio-star-fountain.json output/manifest.json
```

The original hard-coded `build.py` remains as a historical image-acquisition smoke test, **not** as the primary publishing interface.

## What is implemented

- JSON specifications for text, sections, image sources, captions, credit and design preferences.
- Direct HTTPS, Open Graph, Wikimedia Commons and Library of Congress photograph sources; bounded independent multi-provider catalog searches, candidate evaluation and explicit per-provider diagnostics.
- Decoded image validation, hashes of original bytes, JPEG normalization, attribution metadata and unknown-rights warnings.
- Separate `editorial`, `field-guide`, `museum`, `scientific`, `reference`, and `experimental` chapter styles, with distinct visual hierarchy and print variants.
- Gallery display titles with whole-word wrapping, uncropped art plates, two-column continuation sheets, and grouped object notes.
- Contents links, PDF bookmarks, aggregated credit references, navigable sources, and rendered page PNGs.
- Optional accessible HTML reader with local source photographs, explicit alternative descriptions, headings, notes, source and licensing warnings; a PDF accessibility audit distinguishes a language declaration from real PDF/UA tagging. See [accessibility guidance](docs/ACCESSIBILITY.md).
- Repeated-source, long-document and museum-layout integration tests (including real online images).

The publishing run produces `output/*.pdf`, `output/manifest.json`, and page images. Its downloadable artifact also includes gallery and long-form quality-assurance editions.

## Important limits

- Image ranking **does not understand the subject**; an editor must inspect candidates.
- Commons metadata is evidence for attribution, **not legal clearance**. Unknown rights are flagged; a declaration of review cannot substitute for permission.
- The art-directed PDF remains untagged. A **separate tagged reading edition** supports authored photograph alternatives and passes independent veraPDF PDF/UA-1 **machine checks on tested specimens**, including a 14-chapter fixture. These checks do not establish human screen-reader accessibility, validated reading order in assistive technology or general PDF/UA certification.
- A print preflight and trim/bleed proof are available. Source photographs are normalized into sRGB, but printer-specific color, true full-bleed graphics and PDF/X certification remain outstanding.
- Visual quality requires examining the actual rendered pages. Automated success proves mechanical properties, not beauty.

Track the numbered effort and unresolved issues in [docs/SPRINT_24.md](docs/SPRINT_24.md). See [docs/IMAGE_SOURCING.md](docs/IMAGE_SOURCING.md) for source-selection options.

## Black-ink-only editorial printing

The repository includes a **separately art-directed monochrome renderer**, `monochrome_book.py`, for letter-size home printing, plus the source-driven [two-photo regression specification](examples/black-ink-radio-star.json). It uses true DeviceGray photographic objects and gray/black vector marks, not merely a grayscale print preference. The automated publishing workflow first acquires the authentic web images, then builds and checks a four-page monochrome booklet. Long documents and other content structures still require independent art direction rather than forcing them into the compact photo-essay layout.

The [validated replacement publishing skill](dist/skill.zip) contains the black-ink renderer and fuller editorial guidance for both color and monochrome PDFs. **Installing it into ChatGPT is a separate user action**; a GitHub merge does not update account-installed skills automatically. No font files are included in the archive.
