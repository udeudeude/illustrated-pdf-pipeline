# Accessible reading edition and PDF semantics

## What is genuinely provided

Set `"accessible_reader": true` and add human-authored `image.alt_text` for **every** chapter image. See [the complete example](../examples/accessible-editorial.json).

The publisher produces both the original PDF and a standalone **semantic HTML reader** named after that PDF, alongside a `reader-assets/` directory of real JPEG copies of the exact source photographs prepared for the PDF. The reader is offline-capable when the HTML and its images are kept together, with no remote fonts, scripts, CSS or image fetches. It includes a skip link, a hierarchical heading structure, working chapter navigation, a distinct `<figure>` with accessible alternative text and an attributable caption for each photo, complete source-supplied notes, and source/rights records. Layout accommodates narrow screens, high contrast focus, reduced motion and black-and-white printing.

**Alternative text is editorial judgment, not something derived automatically from a caption or filename.** Missing or overlong descriptive alternatives fail before any source-network download. The actual chosen image must still be visually reviewed, as a candidate change can make previously authored text inaccurate. HTML escaping prevents source titles, captions and image credits from injecting markup.

## What is *not* provided

**The original art-directed PDF remains untagged.** The generator sets a catalog-level document language and writes `accessibility_report.json` recording the searchable text, bookmarks, photographs, tagging-related catalog keys and language actually observed.

A second, *opt-in* tagged reading PDF can be made by setting `"tagged_pdf": true` alongside `"accessible_reader": true`. This independent PDF preserves authored chapter structure, figure alternative descriptions, local photographs, and searchable text, but changes the page composition. The tagging engine records structural evidence in `tagged_pdf_report.json`. See [tagged PDF workflow](TAGGED_PDF.md). **Neither edition is independently certified PDF/UA-compliant.** The reading PDF's assistive-technology order, tag correctness and compatibility require independent validation. The HTML companion and local structural checks are not substitutes for that validation.

Photograph licenses are not automatically cleared. The HTML preserves original-source hyperlinks, copyright warnings, license metadata, editorial crop disclosures and creator credits, without claiming that a rights declaration is permission. Users should still confirm jurisdiction, licensing and visual relevance before distribution.

## Reproducible verification

1. `python -m unittest discover -s tests -p "test_*.py" -v` checks explicit alt requirements, hostile markup escaping, link safety, exact JPEG byte retention, duplicate-image reuse, offline references, and the untagged PDF audit.
2. `python publish.py examples/accessible-editorial.json` downloads two genuine online photographs and builds `output/accessible-editorial.pdf`, `output/accessible-editorial.html`, `output/reader-assets/`, `output/accessibility_report.json` and `output/manifest.json`.
3. `python tests/accessible_reader_smoke.py`, after the main sample build, runs a separate real-image integration with the cached source bytes and places its proof in `output/qa_accessible/`, including page renders. The Actions publishing workflow executes this after the other regression suites.

For distribution, keep the HTML **and** its `reader-assets` subdirectory at the relative paths stored in `src`. A PDF alone does not include the semantic reader. All image assets are actual verified bytes, not linked placeholders.

## Next acceptance gate

Use an independent PDF/UA checker (such as veraPDF with the appropriate profile), examine heading/list/figure tag semantics, and test actual screen-reader reading order on the second PDF. Correct failures before making compliance claims. Separately, investigate whether the original art-directed PDF itself can receive equivalent tags without sacrificing its composition. Do not treat the structural audit alone as certification.
