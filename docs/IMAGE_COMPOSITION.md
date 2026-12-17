# Focal-point-aware editorial image placement

The publisher supports **explicit** focal cropping on documentary chapter plates
and on decorative cover photographs. Ordinary publications preserve the entire
source photograph without distortion. Crop the **cover** rather than the
evidence plate when the original photograph contains multiple scientific parts
or historically important borders.

Example section:

```json
{
  "title": "An object study",
  "body": "Interpretation...",
  "image": {
    "url": "https://example.org/verified-source.jpg",
    "resolve": "direct",
    "caption": "Caption and creator",
    "credit": "Original photographer",
    "plate_fit": "cover",
    "plate_focal": [0.46, 0.37]
  }
}
```

- `plate_fit: "contain"` (default) fits the whole chapter photograph in its frame.
- `cover_fit: "cover"` with optional `cover_focal: [x,y]` controls only
  decorative cover panels, leaving chapter evidence untouched.
- `plate_fit: "cover"` proportionally enlarges the original to fill the frame,
  then clips its excess **in the PDF graphics state**. No source pixels are
  fabricated, resampled, stretched, or permanently discarded.
- `plate_focal` locates the subject in original image coordinates:
  `[0,0]` means upper left; `[1,1]` means lower right. Focus is positioned
  near the frame center where possible and clamped at the actual image edges.
  Omitted focus is `[0.5,0.5]`. Bad and non-finite inputs are rejected.
- The metadata manifest records each applied chapter crop, while the chapter
  itself and its source credit visibly say **editorial crop**. The original
  source stays available through the linked citation and the chosen image
  digest remains the original downloaded source's digest.

**Do not enable cover crops automatically**, especially for historical
artworks, diagrams, technical parts inventories or documentary evidence
whose full edges convey meaning. Editorial cropping is a human decision,
and the image needs visual inspection at publication size. The subject
cannot be located reliably from focal coordinates alone.

**Print resolution:** A requested cover frame requires more native pixels
than a contain fit. For an explicitly configured press proof, any crop that
cannot meet `press.min_effective_ppi` raises an error rather than silently
producing an inferior enlargement. The preview tests also measure real
source-image clipping and prevent drawing outside its window. PDF/X
certification, output profiles and accessible PDF tagging remain separate
unfinished requirements.

Run `python -m unittest tests.test_image_composition -v` to test placement,
pixel resolution and rendering. The online publishing workflow builds
`output/qa_focal/editorial-focal-study.pdf` (cover-only crop) and
`output/qa_focal/museum-focal-study.pdf` with genuine source photographs and
stores manifest files and all rendered pages for editorial comparison.
