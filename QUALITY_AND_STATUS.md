# Publishing quality gates and feature status

The publishing engine is intentionally separate from the original two-image smoke test.

## Implemented in publish.py
- JSON-based document specifications with arbitrary sections and image sources
- Direct HTTPS, Open Graph, and Wikimedia Commons image acquisition
- Retries, byte-size limits, image decoding, minimum resolution, SHA-256 provenance
- Proportional image placement; original dimensions retained in manifest
- Editorial, field-guide, and museum design choices (museum title typography differs; further visual variation needed)
- Screen and printer-friendly paper/accent variants
- Page-level contents, PDF outline bookmarks, credits and PDF metadata
- Local embedded fonts when present, paragraph wrapping and explicit overflow rejection
- PDF image-count verification, page rasterization, image manifest, editable JSON and source
- Fail-closed publishing if any required image cannot be downloaded or embedded

## Not yet implemented or not fully verified
- Independent visual judgment and iterative redesign: page renders exist, but human/agent inspection is still required
- Semantic image selection across several researched candidates
- Automatic historical and technical fact checking
- Bleed/crop marks, color profiles, professional print standards
- PDF tagging, complete reading order and accessibility validation
- Multi-page indexes and flowing long-form sections
- Sophisticated widows/orphans and facing-page balancing
- Fully automated design vocabulary with substantial compositional variation
- Fine-grained color correction and smart focal-point cropping
- Automated font licensing and embedding audit
- A generalized dispatch interface accepting a new specification without committing it first

These items must not be described as finished until tested. The engine is a foundation for them.
