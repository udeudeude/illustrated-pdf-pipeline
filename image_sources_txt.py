"""A compact, optional-to-share text sidecar for photographic provenance.

Keep bookkeeping outside editorial PDFs unless a source register is explicitly
requested as part of the content. The same images can serve color and black ink.
"""
from pathlib import Path


def write_image_sources(destination, title, chapters):
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [str(title), "Image sources (separate from the publication)", ""]
    for index, record in enumerate(chapters, 1):
        lines.append(f"{index}. {record.get('title') or 'Photograph'}")
        for key, label in (("caption", "Caption"), ("credit", "Creator / credit"),
                           ("source", "Original source"), ("license", "Reported license"),
                           ("license_url", "Reported license URL"),
                           ("sha256", "Downloaded source SHA-256")):
            value = str(record.get(key) or "").strip()
            if value:
                lines.append(f"   {label}: {value}")
        for modification in record.get("image_modifications", []):
            lines.append("   EDITORIAL CROP / " + str(modification))
        if record.get("rights_review_required", True):
            lines.append("   Reproduction permission has not been independently verified.")
        lines.append("")
    lines.extend([
        "Source descriptions and license labels are supplied by source records or",
        "the editor; they are not independent factual or legal certification.",
        ""
    ])
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
