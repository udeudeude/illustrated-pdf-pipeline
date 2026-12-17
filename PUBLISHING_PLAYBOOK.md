# Illustrated PDF publishing playbook

This repository is the reusable network-enabled image acquisition and PDF-building system for HackerBox guides, art publications, and other illustrated PDFs.

## Proven result

GitHub Actions run 49957949201 successfully downloaded and embedded two genuine online images: HackerBox 0066 product photography and Alfred Stieglitz's 1917 photograph of Duchamp's *Fountain*. Its artifact contained a verified PDF and rendered pages.

## Reuse for a new document

1. Research authentic source photographs/artwork and verify provenance and rights.
2. Adapt `build.py` to the new images, contents, and captions. The current builder is a fixed example, **not** a generic arbitrary-subject engine.
3. Run `.github/workflows/build.yml` using GitHub Actions, which has network access. Do not rely on local ChatGPT Python internet access.
4. Require real image bytes and reject missing, tiny, corrupted, or invalid images.
5. Verify the finished PDF has at least as many distinct embedded images as required.
6. Render every page, review legibility and composition, and iterate until the document is editorially polished.
7. Download the workflow artifact, extract the PDF, and deliver the PDF directly.

## Aesthetic precedent

The two-page `Radio Star / Fountain` editorial PDF uses dark charcoal and warm paper, large typographic hierarchy, restrained vermilion, asymmetric compositions, and authentic photographs. Its original design source is preserved in the separately packaged Illustrated PDF Publishing skill. Adapt the principles to the subject, not the literal page layout.

## Constraints

Never substitute links for images. Never claim an illustrated PDF is complete until its embedded images are verified. Never use Codex without explicit user permission.
