"""Semantic offline reader and honest PDF accessibility diagnostics.

The HTML is an *additional* reading edition, not a claim of PDF/UA conformance.
An editor must supply alternative text for every meaningful photograph. The
reader embeds no remote scripts, style sheets or image URLs; local JPEGs are
copies of the actual prepared source photographs used by the PDF.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

import fitz
from PIL import Image

LANGUAGE = re.compile(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*\Z")

CSS = """
:root { --paper:#f4f2eb; --ink:#20292d; --muted:#4e5a5f; --accent:#8b3b30; --line:#b8b9b0; }
* { box-sizing:border-box; }
html { scroll-behavior:smooth; }
body { margin:0; background:var(--paper); color:var(--ink); font-family:Georgia,'Times New Roman',serif; line-height:1.67; }
a { color:var(--accent); text-underline-offset:.16em; }
a:focus-visible { outline:3px solid var(--accent); outline-offset:3px; }
.skip { position:absolute; left:1rem; top:-5rem; padding:.7rem 1rem; background:white; z-index:5; }
.skip:focus { top:1rem; }
.page { max-width:1160px; padding:0 clamp(20px,4.5vw,64px); margin:auto; }
.mast { padding:clamp(60px,10vw,125px) 0 36px; border-bottom:1px solid var(--line); }
.eyebrow,.folio,.source-label,.kicker { font:700 .73rem/1.45 system-ui,sans-serif; letter-spacing:.13em; text-transform:uppercase; color:var(--accent); }
h1 { font-size:clamp(2.8rem,7vw,6.5rem); font-weight:400; letter-spacing:-.035em; line-height:1.04; max-width:17ch; margin:18px 0 22px; }
.dek { font-size:clamp(1.1rem,2vw,1.5rem); max-width:56ch; margin:0 0 18px; color:var(--muted); }
nav { padding:24px 0 36px; border-bottom:1px solid var(--line); }
nav ol { display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:.6rem 2rem; padding-left:1.6rem; }
nav li { font-family:system-ui,sans-serif; font-size:.95rem; }
.entry { padding:80px 0 88px; border-bottom:1px solid var(--line); }
.entry-head { max-width:900px; }
h2 { font-size:clamp(2rem,4vw,3.6rem); line-height:1.1; letter-spacing:-.025em; font-weight:400; margin:12px 0 28px; }
.plate { display:grid; grid-template-columns:minmax(0,1.25fr) minmax(0,.75fr); gap:clamp(28px,5vw,75px); align-items:start; }
.entry:nth-of-type(even) .plate figure { order:2; }
figure { margin:0; }
figure img { display:block; width:100%; height:auto; max-height:560px; object-fit:contain; background:#e1e2dd; border:1px solid var(--line); }
figcaption { margin-top:16px; max-width:65ch; font:400 .88rem/1.6 system-ui,sans-serif; color:var(--muted); }
.prose { max-width:65ch; min-width:0; font-size:1.13rem; hyphens:auto; overflow-wrap:anywhere; }
.prose p:first-child { margin-top:0; }
.facts { margin:34px 0 0; padding:28px 0 0; border-top:1px solid var(--line); }
.facts h3 { margin:0 0 18px; font:700 .78rem system-ui,sans-serif; letter-spacing:.12em; text-transform:uppercase; }
.facts ol { display:grid; grid-template-columns:repeat(auto-fit,minmax(235px,1fr)); gap:8px 36px; margin:0; padding-left:1.55rem; }
.facts li { padding:.4rem .5rem .7rem 0; font-size:1rem; break-inside:avoid; }
.sources { padding:75px 0 90px; }
.sources h2 { margin-bottom:30px; }
.sources article { padding:18px 0; border-top:1px solid var(--line); font:400 .92rem/1.6 system-ui,sans-serif; overflow-wrap:anywhere; }
.sources article p { margin:.3rem 0; }
.warning { color:#68311e; font-weight:700; }
.small { color:var(--muted); font:400 .78rem/1.5 system-ui,sans-serif; }
@media (max-width:720px) { .plate { grid-template-columns:1fr; } .entry:nth-of-type(even) .plate figure { order:0; } .entry { padding:52px 0; } }
@media (prefers-reduced-motion: reduce) { html { scroll-behavior:auto; } }
@media print {
  :root { --paper:#fff; --ink:#111; --muted:#333; --accent:#333; --line:#777; }
  html { scroll-behavior:auto; }
  body { font-size:10pt; }
  .page { max-width:none; padding:0 12mm; }
  .mast { padding:18mm 0 8mm; }
  h1 { font-size:34pt; }
  h2 { font-size:22pt; }
  .entry { padding:10mm 0; break-before:page; }
  .plate { grid-template-columns:55% 40%; gap:5%; }
  .sources { break-before:page; }
  figure, .facts li, .sources article { break-inside:avoid; }
  a { color:inherit; }
  .skip { display:none; }
  nav a::after,.sources a::after { content:none; }
}
"""

PALETTES = {
    "editorial": ("#f4f2eb", "#20292d", "#8b3b30"),
    "field-guide": ("#f3f3ed", "#243038", "#7b4b33"),
    "museum": ("#edeae2", "#262b2d", "#70503c"),
    "scientific": ("#f2f7f7", "#20333b", "#155c69"),
    "reference": ("#f3f5ef", "#24382f", "#426b52"),
}


def _escape(value):
    return html.escape(str(value or ""), quote=True)


def _link(url, label):
    if isinstance(url, str):
        parsed = urlsplit(url)
        if parsed.scheme == "https" and parsed.hostname:
            return '<a href="' + _escape(url) + '">' + _escape(label) + "</a>"
    return _escape(label)


def validate_reader_spec(spec):
    """Reject missing human-written alternatives before any network retrieval."""
    language = spec.get("language", "en-US")
    if not isinstance(language, str) or not LANGUAGE.fullmatch(language):
        raise ValueError("language must be a valid basic BCP47 language tag")
    enabled = spec.get("accessible_reader", False)
    if not isinstance(enabled, bool):
        raise ValueError("accessible_reader must be a boolean")
    tagged_pdf = spec.get("tagged_pdf", False)
    if not isinstance(tagged_pdf, bool):
        raise ValueError("tagged_pdf must be a boolean")
    if tagged_pdf and not enabled:
        raise ValueError("tagged_pdf requires accessible_reader and authored image alternatives")
    if enabled:
        for index, section in enumerate(spec["sections"], 1):
            alt = section.get("image", {}).get("alt_text")
            if not isinstance(alt, str) or not alt.strip() or len(alt.strip()) > 500:
                raise ValueError(
                    f"Chapter {index}: accessible_reader requires authored image.alt_text (1-500 characters)"
                )
    return language


def declare_pdf_language(path, language):
    """Declare natural language; this does NOT produce structural PDF tags."""
    with fitz.open(str(path)) as document:
        document.xref_set_key(document.pdf_catalog(), "Lang", "(" + language + ")")
        document.saveIncr()


def pdf_accessibility_audit(path, reader_available=False):
    """Report observable PDF structure without confusing text with tagging."""
    with fitz.open(str(path)) as document:
        catalog = document.pdf_catalog()
        lang = document.xref_get_key(catalog, "Lang")
        tree = document.xref_get_key(catalog, "StructTreeRoot")
        marked = document.xref_get_key(catalog, "MarkInfo")
        language = lang[1] if lang[0] == "string" else None
        has_tree = tree[0] == "xref"
        marked_pdf = marked[0] == "dict" and "/Marked true" in marked[1]
        pages_with_text = sum(bool(p.get_text().strip()) for p in document)
        image_pages = sum(bool(p.get_images(full=True)) for p in document)
        return {
            "pdf_pages": document.page_count,
            "language": language,
            "selectable_text_pages": pages_with_text,
            "pages_with_photographs": image_pages,
            "bookmarks": len(document.get_toc()),
            "tagged_structure_tree": has_tree,
            "mark_info_declares_tagged": marked_pdf,
            "pdf_ua_certified": False,
            "reading_order_independently_validated": False,
            "image_alt_text_in_pdf_validated": False,
            "accessible_html_companion": bool(reader_available),
            "status": (
                "structural_tags_detected_but_not_pdfua_verified"
                if has_tree and marked_pdf else "untagged_pdf_requires_semantic_tags"
            ),
            "limitations": [
                "A language declaration, selectable text, bookmarks and links do not establish PDF/UA.",
                "The PDF's figure alternatives and structural reading order have not been independently certified.",
                "The optional HTML companion contains authored alternative text; it does not fix the PDF's missing tags."
            ],
        }


def write_accessible_reader(spec, assets, credit_records, pdf_target, output_dir):
    """Write a semantic, responsive, entirely offline illustrated HTML companion."""
    validate_reader_spec(spec)
    if not spec.get("accessible_reader"):
        return None
    output_dir = Path(output_dir)
    reader_name = Path(pdf_target).stem + ".html"
    images_dir = output_dir / "reader-assets"
    images_dir.mkdir(parents=True, exist_ok=True)
    local_images = []
    for path, meta in assets:
        path = Path(path)
        image_bytes = path.read_bytes()
        digest = hashlib.sha256(image_bytes).hexdigest()
        destination = images_dir / (digest[:20] + ".jpg")
        if destination.exists():
            if hashlib.sha256(destination.read_bytes()).hexdigest() != digest:
                raise RuntimeError("Reader asset filename collision")
        else:
            shutil.copyfile(path, destination)
        with Image.open(destination) as raster:
            raster.verify()
        with Image.open(destination) as raster:
            size = raster.size
        local_images.append((destination.relative_to(output_dir).as_posix(), size, meta))
    paper, ink, accent = PALETTES.get(spec.get("design", "editorial"), PALETTES["editorial"])
    palette = f":root{{--paper:{paper};--ink:{ink};--accent:{accent};}}\n"
    parts = [
        "<!doctype html>",
        '<html lang="' + _escape(spec.get("language", "en-US")) + '">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        "<title>" + _escape(spec["title"]) + " | Accessible reader</title>",
        "<style>" + CSS + "\n" + palette + "</style>",
        "</head>",
        "<body>",
        '<a class="skip" href="#main">Skip to publication</a>',
        '<div class="page">',
        '<header class="mast"><p class="eyebrow">Illustrated reading edition</p>',
        "<h1>" + _escape(spec["title"]) + "</h1>",
        '<p class="dek">' + _escape(spec.get("subtitle", "")) + "</p>",
        '<p class="small">Offline image edition. The PDF is separately audited for accessibility and is not certified PDF/UA.</p>',
        "</header>",
        '<nav aria-label="Chapter contents"><p class="kicker">Contents</p><ol>',
    ]
    for index, section in enumerate(spec["sections"], 1):
        parts.append(f'<li><a href="#chapter-{index}">{_escape(section["title"])}</a></li>')
    parts.extend(["</ol></nav>", '<main id="main">'])
    for index, (section, (filename, dimensions, meta)) in enumerate(
        zip(spec["sections"], local_images), 1
    ):
        chapter_id = f"chapter-{index}"
        parts.extend([
            f'<article class="entry{" long-entry" if len(str(section.get("body", ""))) > 1200 else ""}" id="{chapter_id}" aria-labelledby="{chapter_id}-title">',
            '<div class="entry-head">',
            f'<p class="folio">Chapter {index:02d} / {_escape(section.get("eyebrow", "Object study"))}</p>',
            f'<h2 id="{chapter_id}-title">{_escape(section["title"])}</h2>',
            "</div>",
            '<div class="plate">',
            '<figure>',
            f'<img class="{"portrait" if dimensions[1] > dimensions[0] else "landscape"}" src="{_escape(filename)}" width="{dimensions[0]}" height="{dimensions[1]}" '
            f'alt="{_escape(section["image"]["alt_text"].strip())}" loading="lazy">',
            '<figcaption>' + _escape(str(meta.get("caption") or "").strip().rstrip(".")) + ". "
            + _escape(str(meta.get("credit") or "").strip().rstrip(".")) + ". "
            + _link(meta.get("source"), "Source for " + str(section["title"])) + ".</figcaption>",
            "</figure>",
            '<div class="prose">',
        ])
        # Paragraph boundaries are preserved; text never truncated for a fixed page box.
        body = str(section.get("body", ""))
        for paragraph in re.split(r"\n\s*\n", body):
            if paragraph.strip():
                parts.append("<p>" + _escape(paragraph.strip()) + "</p>")
        parts.append("</div></div>")
        facts = section.get("facts", [])
        if facts:
            parts.append('<section class="facts" aria-label="Source-supplied notes">')
            parts.append("<h3>Source-supplied notes</h3><ol>")
            for item in facts:
                parts.append("<li>" + _escape(item) + "</li>")
            parts.append("</ol></section>")
        parts.append("</article>")
    parts.extend(["</main>", '<footer class="sources" id="sources">', "<h2>Image sources and rights</h2>"])
    for index, record in enumerate(credit_records, 1):
        chapters = ", ".join(str(item["number"]) for item in record["chapters"])
        rights = ("Rights review required. No redistribution permission has been inferred."
                  if record.get("rights_review_required", True)
                  else "Rights review declared in the specification; independent clearance is not asserted.")
        parts.append(
            f'<article><p class="source-label">Image {index:02d} / chapters {_escape(chapters)}</p>'
            "<p>" + _escape(record.get("caption")) + "</p>"
            "<p>Credit: " + _escape(", ".join(record.get("credits", [])) or "Not documented") + "</p>"
            '<p class="warning">' + _escape(rights) + "</p>"
            "<p>License metadata: " + _escape(", ".join(record.get("licenses", [])) or "Not documented") + "</p>"
        )
        for source in record.get("sources", []) + record.get("license_urls", []):
            parts.append("<p>" + _link(source, source) + "</p>")
        for modification in record.get("modifications", []):
            parts.append("<p>Photographic alteration: " + _escape(modification) + "</p>")
        parts.append("</article>")
    parts.extend([
        '<p class="small">The photographs are local copies of the exact prepared files embedded in the accompanying PDF.</p>',
        "</footer></div></body></html>",
    ])
    output_path = output_dir / reader_name
    output_path.write_text("\n".join(parts), encoding="utf-8")
    return output_path
