"""Measured PDF print diagnostics, not an assertion of PDF/X compliance."""
import json
import math
from pathlib import Path

import pymupdf


def analyze_pdf(pdf_path, minimum_image_dpi=300, enforce=False):
    """Report every placed raster's effective pixels per inch.

    A PDF image reused at multiple displayed sizes is measured at each use.
    Fonts, color intent and bleed are reported separately; this tool does not
    substitute for a printer's preflight or certified PDF/X conversion.
    """
    if isinstance(minimum_image_dpi, bool) or not isinstance(minimum_image_dpi, (float, int)):
        raise ValueError("minimum_image_dpi must be a positive number")
    if not math.isfinite(minimum_image_dpi) or minimum_image_dpi <= 0:
        raise ValueError("minimum_image_dpi must be a positive number")
    doc = pymupdf.open(str(pdf_path))
    placements, fonts = [], {}
    for n, page in enumerate(doc, 1):
        for info in page.get_image_info(xrefs=True):
            rect = pymupdf.Rect(info["bbox"])
            if rect.width <= 0 or rect.height <= 0:
                continue
            dpi_x = 72 * info["width"] / rect.width
            dpi_y = 72 * info["height"] / rect.height
            record = {
                "page": n,
                "xref": info.get("xref", 0),
                "source_pixels": [info["width"], info["height"]],
                "display_inches": [round(rect.width / 72, 3), round(rect.height / 72, 3)],
                "effective_dpi": round(min(dpi_x, dpi_y), 1),
            }
            placements.append(record)
        for f in page.get_fonts(full=True):
            xref, _, _, base_name = f[:4]
            if base_name in fonts:
                continue
            embedded = False
            if xref:
                try:
                    embedded = bool(doc.extract_font(xref)[3])
                except (ValueError, RuntimeError):
                    embedded = False
            fonts[base_name] = {"embedded": embedded, "xref": xref}
    low = [p for p in placements if p["effective_dpi"] < minimum_image_dpi]
    warnings = []
    if low:
        warnings.append(
            f"{len(low)} image placement(s) below {minimum_image_dpi:g} effective dpi")
    unembedded = sorted(name for name, details in fonts.items() if not details["embedded"])
    if unembedded:
        warnings.append("Unembedded or base-14 fonts: " + ", ".join(unembedded))
    warnings.append("No automated PDF/X certification, printer ICC output intent, or tagged-PDF accessibility validation")
    result = {
        "pages": len(doc),
        "minimum_image_dpi": minimum_image_dpi,
        "lowest_effective_dpi": min((p["effective_dpi"] for p in placements), default=None),
        "raster_placements": placements,
        "low_resolution_placements": low,
        "fonts": fonts,
        "warnings": warnings,
        "pdf_x_certified": False,
        "accessibility_certified": False,
    }
    doc.close()
    if enforce and low:
        raise ValueError(
            f"{len(low)} image placement(s) below the enforced minimum {minimum_image_dpi:g} dpi")
    return result


def save_report(pdf_path, output_path, minimum_image_dpi=300, enforce=False):
    result = analyze_pdf(pdf_path, minimum_image_dpi, enforce)
    Path(output_path).write_text(json.dumps(result, indent=2))
    return result
