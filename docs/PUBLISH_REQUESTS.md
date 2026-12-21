# Publish from a fresh ChatGPT conversation

The GitHub connector cannot dispatch Actions workflows directly. Instead, use
the connected GitHub create-file action to add a uniquely named
`requests/<subject-slug>.json`. The new `.github/workflows/request.yml`
responds to that **push**, reads the changed request rather than a hardcoded
example, obtains actual photograph bytes within its internet-enabled runner,
and delivers full PDFs, source notes, audits and rendered page PNGs in a
`finished-subject-specific-publications` artifact.

Workflow:
1. Research **subject, sources and rights**, draft an authentic fully authored
   specification; never fill it with invented or mismatched photography.
2. Commit a new lowercase request filename. Do not overwrite another
   conversation's request. Verify the exact commit and Actions run.
3. Poll the run to a final conclusion. Download its artifact using the GitHub
   connector, unpack the actual ZIP in the container, and inspect every PNG.
4. Revise **the material**, not just the checklist, where visual quality,
   typography, image selection or page flow is inferior.
5. Copy each verified PDF into /mnt/data and link directly to the PDF, not
   an HTML preview, tool log, contact sheet, or GitHub Actions page. Keep
   image-sources.txt separate by default.

Profiles: ordinary image-led `sections` produces color. Adding `black_ink`
with authored per-section paragraphs produces independently composed color
and black-ink PDF editions for **1-3 sections**. The special
`type: illustrated_field_guide` uses 1-8 activities and 2+ genuine images.
Other PDF types should use the local PDF/DOCX workflow, not be forced into
these layouts.

Safety: This GitHub repository is **PUBLIC**. Never place private personal
data or confidential user documents in requests. Use a private, authorized
tool route instead. Source provenance is not legal permission.

Automation gates verify actual embedded image objects, textual content,
cross-page bounds, every rendered page, print grayscale image objects,
and separate source files. They do **not** certify semantic image
correctness, redistribution rights, human visual inspection, beauty,
accessibility or print-shop compliance.

Pilot: requests/weight-of-type-study.json is deliberately unrelated to any
HackerBox kit. It exercises Wikimedia Commons genuine letterpress and
typewriter photos with independent screen and black-ink composition.
