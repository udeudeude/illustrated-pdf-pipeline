# Tagged PDF reading edition (optional)

Set `"accessible_reader": true`, `"tagged_pdf": true`, and supply a meaningful, human-authored `image.alt_text` for **every** section. The publisher now produces:

- The original, art-directed `publication.pdf`, still **untagged**.
- An offline semantic `publication.html`, plus local `reader-assets/` JPEG files.
- A separately composed `publication-tagged.pdf`: real PDF structural tags for headings, lists and `Figure` elements, with alternatives from the authored HTML, bookmarks, searchable text and local embedded photographs.
- `tagged_pdf_report.json`: observed language, tag structure, figure alternatives, heading counts and image objects. Both variants are represented separately in `manifest.json`.

The new PDF is a **reading edition**, not the original visually art-directed PDF with tags added. It uses a narrower, accessible reading arrangement. Page breaks and visual styling can differ from the editorial PDF.

## Verification versus conformance

The converter uses WeasyPrint (tagging supported since version 66) with `pdf_tags=True`. It deliberately does **not** request a PDF/UA variant, because local checks cannot certify compliance. The verifier examines the output PDF itself for the structure tree, MarkInfo, language, figure tags with alternatives, structural headings, actual embedded image objects, text and navigation. PDF/UA conformance, screen-reader behavior and logical reading order **have not been independently validated**. Tags and alternative text are evidence of progress, not certification.

Only locally prepared JPEGs in the corresponding `reader-assets/` directory are eligible resources. The PDF converter refuses network and path-escaping image fetches. It does not clear photograph rights; the existing legal and editorial review gates still apply.

## Test

Run `python -m unittest discover -s tests -p 'test_*.py' -v`, followed by `python tests/accessible_reader_smoke.py` after the two-photo source publication. The regression suite includes deliberately damaged PDF figure alternatives and a remotely referenced image to ensure both are rejected. The integration test checks a PDF compiled from two genuine online source photographs and preserves all final-page raster previews.

## Remaining acceptance

Run an independent PDF/UA validation profile and assistive-technology reading-order evaluation; correct any violations before describing this edition as PDF/UA compliant. The original ReportLab edition is still untagged and should not be marketed as accessible PDF.
