# Printing and production preflight

The project supports an **optional print proof**, not a press-certified PDF/X export. This distinction is deliberate. A file that merely contains trim and bleed boxes is not automatically press-ready.

## Specification

Set `"edition": "print"` and provide a `"press"` object:

```json
{
  "edition": "print",
  "press": {
    "bleed_mm": 3,
    "crop_marks": true,
    "min_effective_ppi": 240,
    "safe_mm": 8,
    "strict": false
  }
}
```

Run `python publish.py examples/print-radio-star-fountain.json`. Outputs:

- `output/print-study.pdf`: ordinary readable and searchable document at final trim size.
- `output/press-print-study.pdf`: larger-sheet vector-preserving print proof, with **TrimBox** at A4, **BleedBox** 3 mm beyond trim, marks outside bleed, original text/images, source hyperlinks and chapter destinations.
- `output/press_preflight.json`: per-placement effective image resolution, used font embedding status, text safe-zone findings, page/navigation counts, tagging and production limitations.
- `output/manifest.json`: references to the proof and preflight status.

The runner includes an independent test using the real previously acquired publication images: `output/qa_print/`. Tests verify trimmed dimensions, bleed, retained links, real image objects and searchable text. An earlier live sample exposed a large HackerBox photograph placed at only **194.3 pixels per inch** against a 240-pixel target. The publisher now (a) conservatively attempts to recover an actual higher-resolution original when the source is a resized Shopify thumbnail and no reviewed hash is pinned, and (b) limits the **physical chapter-plate size** to the selected print-resolution threshold. The independent print integration checks that *every placed raster* meets the specified threshold. The software never upscales pixels to manufacture a passing resolution figure; an undersized source can legitimately produce a smaller image. Editorial review must reject postage-stamp compositions and obtain better source material where necessary.

## Color-managed source photographs (cycle 08)

The image selection stage now reads the actual source ICC profile when present, uses Pillow/LittleCMS to convert pixels to **sRGB**, and saves an **ICC-tagged sRGB JPEG** for insertion into the PDF. This prevents the previous silent conversion of Adobe RGB, profiled CMYK, or other non-sRGB source photographs with `Image.convert("RGB")` while ignoring their profile. It performs *photo ingestion* color management, not commercial press conversion.

Each image candidate's evaluation and `output/manifest.json` record the source color mode, source profile name and SHA-256 fingerprint, operation performed, and output profile. The original downloaded bytes retain their original SHA-256 and digest-pinned editorial approvals. `output/press_preflight.json` also records this color provenance per chapter, identifies untagged source images, and explicitly continues to state that **press profile conversion was not performed**.

Untagged RGB/gray images are **assumed** to be sRGB and visibly identified as such. Untagged CMYK, malformed ICC profiles, or profiles that the installed color engine cannot transform are rejected with a diagnostic; the candidate selection system may use another candidate. There is no invented color accuracy claim for untagged sources.

A correct press job still needs the intended printer and paper's ICC output condition, fully color-managed vector objects and raster assets, plus an independent PDF/X validator. Setting an output intent alone does *not* convert object colors: see [Adobe's output intent documentation](https://helpx.adobe.com/acrobat/desktop/print-documents/manage-color-and-print-quality/output-intents-pdfs-acrobat-pro.html) (February 26, 2026) and [ISO 15930-7:2010 PDF/X-4](https://www.iso.org/standard/55843.html) (confirmed 2026).

## Design and limitations

1. **Effective resolution** is calculated from actual embedded raster dimensions and placed page rectangles, not source filenames or declared image metadata. One image may pass as a thumbnail and fail as a large figure. Rotation or clipped images can make simple rectangle measurements conservative.
   A print-edition chapter image is capped to its native pixel dimensions at the specified threshold, with an asymmetrical folio when the cap creates substantial blank horizontal space. This protects measurable resolution, not automatically beautiful compositions. The press proof still requires human examination at final trim size.
2. **Used fonts** are identified from visible text spans; the preflight checks whether each used font resource is embedded. Unused base fonts inserted by ReportLab are not falsely treated as failures.
3. **Safe zones** flag words outside the specified internal distance from trim. The first 20 examples appear in the machine-readable report. These are warnings; editorial review still determines whether an edge label is intentional.
4. **Strict mode** refuses to generate a press proof when a placed image falls below the threshold, a used font is not embedded, or words intrude on the specified text-safe area. Normal mode creates a proof with `review_required` status.
5. **Links and outlines** are explicitly carried across. Some source PDFs encode internal destinations as named `/Fit` pages, so converting only standard GoTo links would silently destroy chapter navigation. Unsupported link kinds fail rather than disappear.
6. **Bleed is reserved, not invented.** A 3 mm BleedBox does not mean a previously white-margin page has full-bleed art. The current book layouts keep content inside trim and do not manufacture edge pixels. Full-bleed photographs and deliberate image crops require a separate composition stage.
7. **No PDF/X claim.** There is currently no embedded press-specific ICC output intent, no device-specific CMYK conversion, no standards-certified PDF/X conformance, and no professional RIP testing. The PDF remains a print proof for verification with the chosen printer.
8. **No accessibility claim.** Normal text is selectable and searchable, but PDFs without a structure tree remain untagged; the preflight flags this.

## Source references

- [Adobe's print marks and bleed specification](https://helpx.adobe.com/illustrator/desktop/save-and-export/export-files-to-different-formats/pdf-marks-bleeds-and-color-output-options.html), updated October 25, 2026, distinguishes bleed from crop marks and output intent settings; it notes 0.125 inch (approximately 3.2 mm) as common commercial bleed.
- [Ghostscript PDF/X documentation](https://ghostscript.readthedocs.io/en/latest/VectorDevices.html) explains required page boxes and externally supplied ICC output profile. Such a profile cannot be guessed responsibly for the intended press.
- [ReportLab canvas configuration](https://docs.reportlab.com/tagref/tag_canvasconfig/) documents the separate meanings of MediaBox, TrimBox and BleedBox.

## Next production tasks

Add exact press-output-intent selection with the printer's consent and profile; convert vector and other color objects to the agreed printing condition; create truly bleeded (edge-designed) artwork rather than an enlarged page; run external print preflight and test assistive-reader tagging. Source raster ingestion now performs audited ICC-to-sRGB conversion, but that is not a press-output transform. Do not represent this proof as any of those completed tasks.
