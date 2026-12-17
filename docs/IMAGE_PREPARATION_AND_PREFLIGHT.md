# Image preparation and print preflight

The source file, not a screenshot or thumbnail, is the unit of editorial approval. The publisher records the raw SHA-256 digest, the oriented source dimensions, the source color mode, the color transform, the final crop rectangle and a digest of the prepared pixel buffer. Both approval stages can therefore be audited.

## Explicit focal-point crop

The crop is **never automatic**; an editor must request it:

```json
{
  "image": {
    "url": "https://example.org/photo.jpg",
    "source": "https://example.org/photograph/source-record",
    "caption": "Photograph caption",
    "crop": {
      "aspect": 1.5,
      "focus": [0.7, 0.35],
      "zoom": 1.2
    }
  }
}
```

- `aspect`: ratio of final width to height, 0.25 to 4.
- `focus`: normalized original-image position from [0,0] (top left) to [1,1] (bottom right).
- `zoom`: 1 to 4. Zooming reduces effective raster resolution. Crop origin is clamped to retain the requested image aspect.
- The manifest records `image_preparation.crop_box_pixels`, `final_dimensions`, the source mode, and color handling.
- `reviewed_sha256` pins original bytes, but **a crop needs separate approval**: copy the candidate's `prepared_sha256` to `reviewed_preparation_sha256` after inspecting the proposed crop. Changing its focal point or resulting pixels invalidates the approval. Under `rights_policy: reviewed_only`, the engine rejects cropped images without both reviewed hashes, the visual review and a reviewed license.
- Crop changes the image presented to readers and must not imply unmodified documentary evidence. Describe consequential crops in captions or image notes.

## Color handling

- Images with valid embedded ICC profiles are converted to sRGB pixels via Pillow's LittleCMS interface, and the JPEG derivative is saved with an sRGB ICC profile.
- Untagged RGB images are **assumed** sRGB, not proven to have been photographed in sRGB. Untagged CMYK and malformed profiles are refused rather than silently converted.
- Transparency is flattened onto white after color conversion; EXIF orientation is corrected before determining the crop rectangle.
- This step does **not** convert the final PDF to CMYK, add an output intent, prove PDF/X conformance, or guarantee that all PDF viewer/printer pipelines reproduce the colors identically.
- Adobe documentation: [PDF output intents](https://helpx.adobe.com/acrobat/desktop/print-documents/manage-color-and-print-quality/output-intents-pdfs-acrobat-pro.html) (February 26, 2026). Pillow reference: [ImageCms](https://pillow.readthedocs.io/en/stable/reference/ImageCms.html).

## Print-resolution audit

Each build now produces `output/<document-stem>_preflight.json` and includes a summary in the manifest. The report measures the **effective pixels per inch for every placed raster on every PDF page**, rather than mistaking original pixel dimensions for printed detail. Image reuse at multiple sizes yields separate measurements. It also flags known unembedded fonts.

For an optional hard gate:

```json
{
  "edition": "print",
  "preflight": {
    "minimum_image_dpi": 300,
    "enforce_minimum_image_dpi": true
  }
}
```

An enforce failure is intentional: enlarge the genuine source image, reduce its page placement or choose a better source, not an upscale marketed as new information. Standard builds produce diagnostics without treating 300 dpi as a universal absolute requirement, since line art and different print processes have different needs.

**Not yet qualified as press ready:** printer-specific ICC output intent, PDF/X certification, trim bleed and crop marks, full font-license audit, overprint checks, printer proofs, or independently verified accessible tagged reading order. Don't identify the result as press-certified because the resolution report passed.

## Acceptance evidence

Automated tests include: tagged RGB conversion, malformed ICC refusal, untagged CMYK refusal, transparency against white, exact focal crop and zoom, invalid coordinates, exact final-pixel review, resolution diagnostics, enforced low-resolution refusal and high-resolution success. GitHub workflow artifacts include the PDF, rendered pages, manifest, candidate proofs and preflight report.

Editorial review must still inspect the actual chosen image, crop framing, caption, and resulting pages. None of these automated measurements can decide whether the photograph is relevant or visually excellent.
