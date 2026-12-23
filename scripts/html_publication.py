"""Publish an approved, subject-specific HTML page design with real embedded photos.

Accept explicit repository-local layout source, never arbitrary filesystem paths
or network resources. This route is for print layouts that the generic report
renderer cannot faithfully reproduce.
"""
import base64
import hashlib
import json
import re
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageOps
from bs4 import BeautifulSoup
import fitz
from weasyprint import HTML
from weasyprint.urls import URLFetcher, URLFetcherResponse
from scripts.acquire_assets import acquire

PATH_PATTERN = re.compile(r"layouts/[a-z0-9][a-z0-9_-]{1,70}\.html\Z")
MARKER = re.compile(r"\{\{photo_(\d{2})\}\}")


def safe_layout_path(value):
    if not isinstance(value, str) or not PATH_PATTERN.fullmatch(value):
        raise ValueError("HTML layout must be a repository-relative layouts/<safe-name>.html")
    root = Path(__file__).resolve().parents[1]
    path = (root / value).resolve()
    if not path.is_relative_to(root / "layouts") or not path.is_file():
        raise ValueError("HTML layout source is missing or outside layouts/")
    return path


class EmbeddedOnlyFetcher(URLFetcher):
    """A WeasyPrint 70-compatible fetcher that cannot access networks or files."""
    def __init__(self):
        super().__init__(allowed_protocols=("data",), fail_on_errors=True)

    def fetch(self, url, headers=None):
        if url.startswith("data:image/jpeg;base64,"):
            return URLFetcherResponse(
                url, base64.b64decode(url.partition(",")[2], validate=True),
                {"Content-Type": "image/jpeg"}, status=200)
        raise ValueError("External or local resource references are forbidden in this HTML layout")


deny_resources = EmbeddedOnlyFetcher()


def prepare_html(path, photos, title, monochrome=False):
    text = path.read_text(encoding="utf-8")
    soup = BeautifulSoup(text, "html.parser")
    if soup.find(["script", "iframe", "object", "embed", "video", "audio", "form"]):
        raise ValueError("HTML layout contains unsupported active/embedded content")
    if soup.find(["link", "base"]):
        raise ValueError("HTML layout cannot include external resources")
    if "@import" in text.lower():
        raise ValueError("CSS @import is not permitted")
    used = set()
    for img in soup.find_all("img"):
        value = img.get("src", "")
        match = MARKER.fullmatch(value)
        if not match:
            raise ValueError("Images must use {{photo_01}} placeholders")
        index = int(match.group(1))
        if not 1 <= index <= len(photos):
            raise ValueError(f"HTML references nonexistent photo_{index:02d}")
        used.add(index)
        # The caller supplies each photo's actual local path in _full_path.
        data = Path(photos[index-1]["_full_path"]).read_bytes()
        if monochrome:
            with Image.open(BytesIO(data)) as original:
                gray = ImageOps.autocontrast(ImageOps.grayscale(original), cutoff=.3)
                output = BytesIO()
                gray.save(output, format="JPEG", quality=90)
                data = output.getvalue()
        img["src"] = "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")
        img["alt"] = img.get("alt") or photos[index-1]["label"]
    if used != set(range(1, len(photos)+1)):
        raise ValueError("Each acquired photograph must appear in the HTML layout")
    # Images may not occur as markers in text outside <img>; placeholders
    # elsewhere indicate malformed markup or an accidental missing figure.
    if MARKER.search(soup.get_text()):
        raise ValueError("Photo marker must occur only in image source attributes")
    return str(soup)


def publish_html(spec_path, output_dir):
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    if spec.get("type") != "html_publication":
        raise ValueError("Expected type=html_publication")
    assets = spec.get("assets", [])
    if not isinstance(assets, list) or not 1 <= len(assets) <= 8:
        raise ValueError("Illustrated HTML publication requires 1-8 authentic photographs")
    source = safe_layout_path(spec.get("html_source"))
    mono_source = safe_layout_path(spec["black_ink_html_source"]) if spec.get("black_ink_html_source") else None
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    photos = acquire(spec_path, output_dir)
    for photo in photos:
        photo["_full_path"] = str((output_dir / photo["file"]).resolve())
    names = [spec["output"]]
    if mono_source:
        names.append(Path(spec["output"]).stem + "-black-ink.pdf")
    for path, name in zip([source, mono_source], names):
        html = prepare_html(path, photos, spec["title"], monochrome=bool(mono_source and path == mono_source))
        result = output_dir / name
        HTML(string=html, base_url=None, url_fetcher=deny_resources).write_pdf(str(result))
        with fitz.open(result) as doc:
            if not doc.page_count:
                raise RuntimeError("Rendered HTML contains no pages")
            images = {x["xref"] for page in doc for x in page.get_image_info(xrefs=True)
                      if x.get("xref", 0) > 0}
            if len(images) < len(photos):
                raise RuntimeError("Not all authentic photographs are visibly embedded")
            if mono_source and name == names[-1]:
                for xref in images:
                    obj = doc.xref_object(xref)
                    if "/DeviceGray" not in obj or "/DeviceRGB" in obj:
                        raise RuntimeError("Black-ink HTML edition contains color photographs")
                # A grayscale photograph surrounded by colored CSS is not a
                # black-ink publication. Inspect painted vector and text ink.
                for page in doc:
                    for drawing in page.get_drawings():
                        for key in ("fill", "color"):
                            value = drawing.get(key)
                            if value is not None and len(value) >= 3 and max(value[:3])-min(value[:3]) > .012:
                                raise RuntimeError("Black-ink HTML edition contains colored vector ink")
                    for block in page.get_text("dict")["blocks"]:
                        for line in block.get("lines", []):
                            for span in line.get("spans", []):
                                color = span.get("color", 0)
                                rgb = ((color >> 16) & 255, (color >> 8) & 255, color & 255)
                                if max(rgb)-min(rgb) > 2:
                                    raise RuntimeError("Black-ink HTML edition contains colored text")
    return {"publications": names, "sources": "image-sources.txt",
            "layout_sources": [str(source.relative_to(source.parents[1]))] +
                              ([str(mono_source.relative_to(mono_source.parents[1]))] if mono_source else [])}
