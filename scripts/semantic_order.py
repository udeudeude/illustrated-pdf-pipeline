"""Structural reading-order preflight for tagged, source-authored PDFs.

Read actual /StructTreeRoot order, resolve MCID glyphs in the actual PDF and
compare with authored chapters, figures, prose and notes. This is not a human
screen-reader test or PDF/UA certification.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

import fitz
import pdfplumber

K_TOKEN = re.compile(r"\d+\s+\d+\s+R|\d+")


def compact(value):
    text = unicodedata.normalize("NFKD", str(value or "")).casefold()
    return "".join(c for c in text if c.isalnum())


def _kids(doc, xref):
    kind, value = doc.xref_get_key(xref, "K")
    if kind == "xref":
        return [("ref", int(value.split()[0]))]
    if kind == "int":
        return [("mcid", int(value))]
    if kind != "array":
        return []
    return [
        ("ref", int(token.split()[0])) if "R" in token else ("mcid", int(token))
        for token in K_TOKEN.findall(value)
    ]


def _tree_events(doc, glyphs):
    kind, value = doc.xref_get_key(doc.pdf_catalog(), "StructTreeRoot")
    if kind != "xref":
        raise ValueError("PDF has no real structure tree")
    root = int(value.split()[0])
    visited = set()
    events = []

    def page_of(xref, inherited):
        kind, value = doc.xref_get_key(xref, "Pg")
        return int(value.split()[0]) if kind == "xref" else inherited

    def text_under(xref, page, path=()):
        if xref in path:
            raise ValueError("Cyclic PDF structure tree")
        page = page_of(xref, page)
        parts = []
        for kind, value in _kids(doc, xref):
            if kind == "ref":
                parts.append(text_under(value, page, path + (xref,)))
            elif page is not None:
                parts.append(glyphs.get((page, value), ""))
        return "".join(parts)

    def walk(xref, page=None):
        if xref in visited:
            raise ValueError("Duplicate or cyclic structure element")
        visited.add(xref)
        page = page_of(xref, page)
        kind, name = doc.xref_get_key(xref, "S")
        role = name.lstrip("/") if kind == "name" else ""
        if re.fullmatch(r"H[1-6]", role):
            events.append({
                "kind": "heading", "role": role,
                "text": text_under(xref, page),
                "page_xref": page, "structure_xref": xref,
            })
            return
        if role == "Figure":
            kind, alt = doc.xref_get_key(xref, "Alt")
            events.append({
                "kind": "figure", "alt": alt if kind == "string" else "",
                "page_xref": page, "structure_xref": xref,
            })
            return
        for kind, value in _kids(doc, xref):
            if kind == "ref":
                walk(value, page)
            elif page is not None:
                events.append({
                    "kind": "text", "text": glyphs.get((page, value), ""),
                    "page_xref": page, "structure_xref": xref,
                })

    for kind, value in _kids(doc, root):
        if kind == "ref":
            walk(value)
    if not events:
        raise ValueError("No semantic events in PDF structure tree")
    return events


def audit_reading_order(pdf_path, spec):
    """Check *tag* sequence and source fidelity, not human comprehension."""
    pdf_path = Path(pdf_path)
    with fitz.open(pdf_path) as doc, pdfplumber.open(pdf_path) as pdf:
        page_xrefs = [page.xref for page in doc]
        glyphs = {}
        for index, page in enumerate(pdf.pages):
            for char in page.chars:
                if isinstance(char.get("mcid"), int):
                    key = (page_xrefs[index], char["mcid"])
                    glyphs[key] = glyphs.get(key, "") + char["text"]
        events = _tree_events(doc, glyphs)
        positions = {xref: index + 1 for index, xref in enumerate(page_xrefs)}
        titles = [
            (index, event) for index, event in enumerate(events)
            if event["kind"] == "heading" and event["role"] == "H1"
        ]
        if len(titles) != 1 or compact(titles[0][1]["text"]) != compact(spec["title"]):
            raise ValueError("PDF title heading missing, duplicated or malformed")
        chapters = [
            (index, event) for index, event in enumerate(events)
            if event["kind"] == "heading" and event["role"] == "H2"
        ]
        has_source_page = spec.get("include_source_page", False) is True
        expected = [section["title"] for section in spec["sections"]]
        if has_source_page:
            expected.append("Image sources and rights")
        if [compact(event["text"]) for _, event in chapters] != [compact(x) for x in expected]:
            raise ValueError("Chapter headings missing, malformed or out of structure-tree order")
        findings = []
        for index, section in enumerate(spec["sections"]):
            start = chapters[index][0]
            end = chapters[index + 1][0] if index + 1 < len(chapters) else len(events)
            block = events[start:end]
            figures = [event for event in block if event["kind"] == "figure"]
            alt = section["image"]["alt_text"].strip()
            if len(figures) != 1 or figures[0]["alt"] != alt:
                raise ValueError(f"Chapter {index + 1}: missing, substituted or reordered figure")
            text = compact("".join(event.get("text", "") for event in block))
            paragraphs = [p for p in re.split(r"\n\s*\n", section.get("body", "")) if compact(p)]
            for paragraph in paragraphs:
                if compact(paragraph) not in text:
                    raise ValueError(f"Chapter {index + 1}: authored paragraph missing from tag text")
            for note in section.get("facts", []):
                if compact(note) not in text:
                    raise ValueError(f"Chapter {index + 1}: authored note missing from tag text")
            findings.append({
                "chapter": index + 1, "title": section["title"],
                "heading_page": positions.get(chapters[index][1]["page_xref"]),
                "figure_page": positions.get(figures[0]["page_xref"]),
                "authored_paragraphs_checked": len(paragraphs),
                "authored_notes_checked": len(section.get("facts", [])),
                "figure_alt_matches_authored_text": True,
            })
        if sum(event["kind"] == "figure" for event in events) != len(spec["sections"]):
            raise ValueError("Unexpected semantic figure outside chapters")
        return {
            "pdf_sha256": hashlib.sha256(pdf_path.read_bytes()).hexdigest(),
            "pages": doc.page_count, "chapter_count": len(findings),
            "chapters": findings,
            "source_register_heading_page": (positions.get(chapters[-1][1]["page_xref"])
                if has_source_page else None),
            "semantic_tag_order_passed": True, "authored_text_preservation_passed": True,
            "human_screen_reader_review_passed": False,
            "limitations": [
                "Structure-tree sequencing is not the same as actual assistive reading behavior.",
                "Human review must assess logical order, figure alternative quality and pronunciation.",
            ],
        }


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--spec", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    report = audit_reading_order(args.pdf, json.loads(Path(args.spec).read_text()))
    dest = Path(args.output)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("SEMANTIC ORDER VERIFIED", report["chapter_count"], "chapters,", report["pages"], "pages")


if __name__ == "__main__":
    main()
