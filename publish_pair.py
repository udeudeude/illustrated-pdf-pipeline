"""One-spec, two-art-directions illustrated publishing: color + black ink.

Run: python publish_pair.py examples/ink-and-type-pair.json

The color edition is produced with the existing network-aware publisher. Its
genuine acquired photographs are then reused as *local bytes* by an independently
composed Letter-sized monochrome booklet. Neither edition is the grayscale
conversion of the other. Image acquisition is not duplicated.
"""
import argparse
import hashlib
import json
from pathlib import Path

import fitz

import monochrome_book
import publish


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def monochrome_spec(spec, manifests, output_dir):
    """Adapt the shared publication spec to the monochrome editorial renderer."""
    if not 1 <= len(spec["sections"]) <= 3:
        raise ValueError("Paired monochrome photo essay supports 1-3 illustrated chapters")
    config = spec.get("black_ink")
    if not isinstance(config, dict):
        raise ValueError("Paired publication requires authored black_ink editorial direction")
    for field in ("introduction", "subtitle"):
        if not isinstance(config.get(field), str) or not config[field].strip():
            raise ValueError("black_ink." + field + " must contain authored editorial text")
    if len(manifests) != len(spec["sections"]):
        raise ValueError("Source manifest and chapter count disagree")
    chapters = []
    for i, (section, asset) in enumerate(zip(spec["sections"], manifests), 1):
        notes = section.get("black_ink")
        if not isinstance(notes, dict) or not isinstance(notes.get("paragraphs"), list):
            raise ValueError("Each section requires authored black_ink.paragraphs")
        if not 1 <= len(notes["paragraphs"]) <= 2 or not all(
                isinstance(t,str) and t.strip() for t in notes["paragraphs"]):
            raise ValueError("black_ink.paragraphs must contain one or two nonempty paragraphs")
        photograph = output_dir / ("image_%02d.jpg" % i)
        if not photograph.is_file():
            raise FileNotFoundError("Missing acquired source photograph " + str(photograph))
        chapter = dict(notes)
        chapter.update(
            title=section["title"],
            image_path=photograph.name,
            caption=asset.get("caption", ""),
            credit=asset.get("credit", ""),
            source=asset.get("source", ""),
            kicker=notes.get("kicker", section.get("eyebrow", "DOCUMENTARY / SOURCE")),
        )
        chapters.append(chapter)
    return {
        "title": spec["title"],
        "subtitle": config["subtitle"],
        "series": config.get("series", "SOURCE IMAGES / PRINTED MATTER"),
        "masthead": config.get("masthead", "PHOTOGRAPHIC / FIELD NOTES"),
        "introduction": config["introduction"],
        "colophon": config.get("colophon",
                               "Black ink on white Letter paper. Source photographs reproduced in gray."),
        "source_descriptor": config.get("source_descriptor",
                                       "DOCUMENTARY PHOTOGRAPHS / ORIGINAL SOURCE LINKS"),
        "print_note": config.get("print_note",
                                 "Monochrome photographs are tonal adaptations. Reproduction rights remain subject to verification."),
        "sections": chapters,
        "include_source_page": spec.get("include_source_page", False),
        "write_sources_txt": False  # Color and black-ink editions share one source text file.
    }


def paired_publication(spec_path):
    spec_path = Path(spec_path)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if spec.get("edition", "screen") != "screen":
        raise ValueError("Paired color output requires edition=screen; black-ink print is generated separately")
    if len(spec.get("sections", [])) not in (1, 2, 3):
        raise ValueError("Paired output supports one to three image-led chapters")
    if not isinstance(spec.get("black_ink"), dict):
        raise ValueError("Specify black_ink editorial direction; do not auto-grayscale the color design")
    original = spec.get("output", "color-edition.pdf")
    color_filename = Path(original).name
    if color_filename == "manifest.json":
        raise ValueError("Invalid output name")
    black_filename = Path(color_filename).stem + "-black-ink.pdf"
    if color_filename == black_filename:
        raise ValueError("Color and black-ink files collide")
    output_dir = publish.ROOT
    # The existing producer saves the actual acquired JPEGs, exact-byte source
    # digests and the color publication. It may use GitHub Actions for networking.
    publish.publication(spec)
    color_pdf = output_dir / color_filename
    color_manifest = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
    source_meta = color_manifest["images"]
    mono_spec = monochrome_spec(spec, source_meta, output_dir)
    spec_file = output_dir / (Path(color_filename).stem + "-black-ink-source.json")
    spec_file.write_text(json.dumps(mono_spec, indent=2), encoding="utf-8")
    mono_pdf = output_dir / black_filename
    mono_audit = monochrome_book.publish(spec_file, mono_pdf)
    if mono_audit["inks"] != ["black"] or set(mono_audit["image_modes"]) != {"DeviceGray"}:
        raise RuntimeError("Monochrome printing is not exclusively black-ink")
    with fitz.open(color_pdf) as original_pdf, fitz.open(mono_pdf) as black_pdf:
        if not all(any(page.get_images(full=True) for page in pdf) for pdf in
                   (original_pdf, black_pdf)):
            raise RuntimeError("Missing genuine image objects")
        record = {
            "kind": "matched_color_and_black_ink",
            "subject": spec["title"],
            "color": {"file": color_pdf.name, "sha256": _hash(color_pdf),
                      "pages": len(original_pdf), "embedded_images":
                      len({p[0] for page in original_pdf for p in page.get_images(full=True)})},
            "black_ink": {"file": mono_pdf.name, "sha256": _hash(mono_pdf),
                          "pages": len(black_pdf), "embedded_images":
                          len({p[0] for page in black_pdf for p in page.get_images(full=True)}),
                          "image_colorspace": "DeviceGray",
                          "vector_ink": "DeviceGray only", "page_size": "US Letter"},
            "same_source_sha256": [img["sha256"] for img in source_meta],
            "photo_rights_independently_cleared": False,
            "layout_independence": "two distinct renderers, not grayscale PDF conversion",
            "sources": [img.get("source") for img in source_meta],
            "image_sources_txt":color_manifest["image_sources_txt"],
            "dedicated_source_pages": bool(spec.get("include_source_page", False)),
        }
    (output_dir / (Path(color_filename).stem + "-paired-audit.json")).write_text(
        json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, indent=2))
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("spec", help="Repository-relative JSON with shared and black_ink sections")
    args = parser.parse_args()
    paired_publication(args.spec)
