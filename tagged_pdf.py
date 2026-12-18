"""A second, semantically tagged reading PDF from the reviewed offline HTML.

This is not a retroactive repair to the art-directed ReportLab PDF. WeasyPrint
adds real document tags and image alternatives to this separate edition.
Local structural checks are NOT an independent PDF/UA conformance certificate.
No untrusted network URLs may be fetched while rendering this PDF.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote, urlsplit
import fitz

# The HTML reader is produced by our own escaped, offline writer.
# CSS is deliberately restrained for legibility and pagination.
PRINT_CSS = """
@page {
    size: A4;
    margin: 15mm 17mm 17mm;
    @bottom-right {
        content: counter(page);
        font-family: sans-serif;
        font-size: 8pt;
        color: #666;
    }
}
@media print {
    body { background: white !important; }
    .skip { display: none !important; }
    .page { max-width: none !important; padding: 0 !important; }
    .mast { padding: 14mm 0 7mm !important; }
    .entry { padding: 9mm 0 7mm !important; }
    .sources { padding: 9mm 0 7mm !important; }
    nav a::after, .sources a::after { content: none !important; }
    a { text-decoration-thickness: .5pt; }
    .plate { gap: 6mm; }
    .prose { font-size: 10.8pt; }
    figure img { max-height: 65mm !important; }
    /* Keep portrait documentary plates complete but prevent a tall margin
       image from creating a mostly blank extra evidence folio. */
    .plate figure img.portrait { max-height: 45mm !important; }

    figcaption { font-size: 8pt; line-height: 1.35; }
    /* A section title must not be abandoned before its photograph. */
    .entry-head { break-inside: avoid; break-after: avoid; }
    .entry-head h2 { break-after: avoid; }
    /* Real tagged reading pages use a single flowing text measure: the source
       photograph floats left, then prose can reclaim its full width. The
       original two-track grid stranded half the page on short chapters. */
    .entry .plate { display: block !important; }
    .entry .plate figure { float: left; width: 38%; margin: 0 8mm 5mm 0; }
    .entry .plate .prose { max-width: none; }
    .entry .facts { clear: both; }
    /* For book-length prose, the reading line extends to full measure once
       the introductory photograph's float ends. Otherwise each additional
       page has an empty first column, as our 37-page regression exposed. */
    .long-entry .plate { display: block !important; }
    .long-entry figure { float: left; width: 42%; margin: 0 8mm 6mm 0; }
    .long-entry .prose { max-width: none; font-size: 10.6pt; }
    /* A long essay may run over several pages; keep its source register as a
       complete, intentional unit rather than leave two stray facts on a folio. */
    .long-entry .facts { break-inside: avoid; }
    /* Actual columns rather than grid tracks: 14 short references belong
       with their chapter, not orphaned in a second mostly blank page. */
    .facts ol { display: block !important; columns: 2; column-gap: 8mm; padding-left: 5mm; }
    .facts li { break-inside: avoid; padding: 0 0 0.8mm 0; font-size: 9.2pt; line-height: 1.25; }
    .facts { break-inside: auto; margin: 4mm 0 0 !important; padding: 3mm 0 0 !important; }
    .facts h3 { break-after: avoid; margin-bottom: 3mm; }

}
"""


def _reader_asset_fetcher(reader_dir):
    """Return a WeasyPrint 70 fetcher limited to prepared local photographs.

    No caller-controlled URI can reach the filesystem outside reader-assets,
    or a network host. Fail closed instead of silently omitting unsafe assets.
    """
    from weasyprint.urls import URLFetcher, URLFetcherResponse, FatalURLFetchingError

    class ApprovedImages(URLFetcher):
        def __init__(self, root):
            super().__init__(allowed_protocols={"file"}, fail_on_errors=True)
            self.allowed_root = (Path(root) / "reader-assets").resolve()

        def fetch(self, url, headers=None):
            parts = urlsplit(url)
            if parts.scheme != "file" or parts.netloc not in ("", "localhost"):
                raise FatalURLFetchingError("Network resources forbidden in tagged PDF")
            asset = Path(unquote(parts.path)).resolve()
            if not asset.is_relative_to(self.allowed_root) or asset.suffix.lower() != ".jpg":
                raise FatalURLFetchingError("Reader asset outside approved photo directory")
            if not asset.is_file():
                raise FatalURLFetchingError("Tagged PDF photograph is missing")
            return URLFetcherResponse(url, asset.read_bytes(), {"Content-Type": "image/jpeg"})

    return ApprovedImages(reader_dir)

def audit_tagged_reading_pdf(path, expected_alternatives, language, include_source_page=False):
    """Check actual structure elements, figure alternatives and source images."""
    with fitz.open(str(path)) as doc:
        if not doc.page_count:
            raise RuntimeError("Tagged reader PDF has no pages")
        lang = doc.xref_get_key(doc.pdf_catalog(), "Lang")
        structure = doc.xref_get_key(doc.pdf_catalog(), "StructTreeRoot")
        mark = doc.xref_get_key(doc.pdf_catalog(), "MarkInfo")
        if lang != ("string", language):
            raise RuntimeError("Tagged PDF language does not match publication language")
        if structure[0] != "xref" or mark[0] != "dict" or not re.search(
            r"/Marked\s+true\b", mark[1]
        ):
            raise RuntimeError("Missing tagged-PDF structure root or marked-content declaration")
        objects = [(i, doc.xref_object(i)) for i in range(1, doc.xref_length())]
        elements = [(i, o) for i, o in objects if "/Type /StructElem" in o]
        figures = [i for i, o in elements if re.search(r"/S\s*/Figure\b", o)]
        alternatives = []
        for figure in figures:
            kind, alternative = doc.xref_get_key(figure, "Alt")
            if kind == "string" and alternative.strip():
                alternatives.append(alternative)
        headings = sum(bool(re.search(r"/S\s*/H[1-6]\b", o)) for _, o in elements)
        if len(figures) != len(expected_alternatives):
            raise RuntimeError(
                f"Expected {len(expected_alternatives)} semantic figures, found {len(figures)}")
        if len(alternatives) != len(expected_alternatives):
            raise RuntimeError("One or more PDF figures lack alternative descriptions")
        if sorted(alternatives) != sorted(expected_alternatives):
            raise RuntimeError("PDF figure alternatives differ from authored source descriptions")
        if headings < len(expected_alternatives) + 1 + int(include_source_page):
            raise RuntimeError("Tagged PDF has too few semantic headings")
        if not include_source_page and any(
                "Image sources and rights" in page.get_text() for page in doc):
            raise RuntimeError("Unrequested image-source appendix in tagged reading PDF")
        image_xrefs = {im[0] for page in doc for im in page.get_images(full=True)}
        if len(image_xrefs) < 1:
            raise RuntimeError("Tagged reading PDF contains no source image bytes")
        if not all(any(s.strip() for s in page.get_text().splitlines()) for page in doc):
            raise RuntimeError("Tagged reader contains a page with no searchable text")
        return {
            "file": Path(path).name,
            "pages": doc.page_count,
            "document_language": language,
            "structurally_tagged": True,
            "heading_elements": headings,
            "semantic_figures": len(figures),
            "figure_alternatives": len(alternatives),
            "authored_alternative_count": len(expected_alternatives),
            "distinct_embedded_image_objects": len(image_xrefs),
            "bookmarks": len(doc.get_toc()),
            "pdf_ua_certified": False,
            "pdf_ua_candidate": True,
            "reading_order_independently_validated": False,
            "status": "local_structure_checks_passed_independent_pdfua_validation_pending",
            "limitations": [
                "Local PDF object inspection verifies tag presence, not assistive reading behavior.",
                "PDF/UA conformance has not been established by an independent validator.",
                "The separate art-directed PDF remains untagged and unchanged.",
            ],
        }


def write_tagged_reading_pdf(reader_html, destination, authored_alternatives, language, include_source_page=False):
    """Write a second accessible-structure PDF using only offline approved assets."""
    from weasyprint import CSS, HTML
    reader_html = Path(reader_html).resolve()
    destination = Path(destination)
    if not reader_html.is_file():
        raise ValueError("Semantic reader HTML is missing")
    if not authored_alternatives or any(
        not isinstance(alt, str) or not alt.strip() for alt in authored_alternatives
    ):
        raise ValueError("Every meaningful figure needs authored image alternative text")
    destination.parent.mkdir(parents=True, exist_ok=True)
    from weasyprint.urls import FatalURLFetchingError
    try:
        HTML(filename=str(reader_html), url_fetcher=_reader_asset_fetcher(reader_html.parent)
             ).write_pdf(str(destination), stylesheets=[
                 CSS(string=PRINT_CSS),
                 CSS(string="" if include_source_page else
                     "@media print { .sources { display: none !important; } }")
             ], pdf_tags=True, pdf_variant="pdf/ua-1")
    except FatalURLFetchingError as exception:
        raise RuntimeError("Tagged PDF contains an unapproved or missing image resource") from exception
    return audit_tagged_reading_pdf(destination, authored_alternatives, language,
                                    include_source_page=include_source_page)
