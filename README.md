# Illustrated PDF Pipeline

GitHub Actions downloads an actual HackerBox 0066 product photograph and the public-domain 1917 Stieglitz photograph of Duchamp's *Fountain*, builds an illustrated PDF, checks that at least two distinct images are embedded, renders every page, and uploads the PDF, images, and manifest as a workflow artifact.

See [Actions](../../actions/workflows/build.yml). A successful run publishes an `illustrated-pdf` artifact. Failed downloads or missing embedded images fail the run rather than producing a misleading PDF.

Run locally with `pip install -r requirements.txt && python build.py`.

Source information is in `output/manifest.json` in the workflow artifact.
