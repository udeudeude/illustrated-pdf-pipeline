"""Opt-in, focal-point-aware PDF image framing with the original raster intact.

A 'cover' frame clips the placed source in PDF graphics state: it does not
resample, stretch, or permanently alter source bytes. Focal [x,y] is measured
from the source's top-left, normalized to [0,1].
"""
import math
from PIL import Image


def placement(image_size, frame, fit="contain", focal=(0.5, 0.5),
              min_effective_ppi=None):
    """Return testable framing and source-visible-fraction diagnostics."""
    try:
        iw, ih = map(float, image_size)
        x, y, w, h = map(float, frame)
        fx, fy = map(float, focal)
    except (ValueError, TypeError) as error:
        raise ValueError("Image geometry and focal point must be numeric") from error
    if fit not in ("contain", "cover"):
        raise ValueError("Image fit must be 'contain' or 'cover'")
    if not all(math.isfinite(n) for n in (iw, ih, x, y, w, h, fx, fy)):
        raise ValueError("Non-finite image geometry or focal point")
    if min(iw, ih, w, h) <= 0 or not 0 <= fx <= 1 or not 0 <= fy <= 1:
        raise ValueError("Image/frame must be positive and focal coordinates within [0,1]")
    scale = (max if fit == "cover" else min)(w / iw, h / ih)
    dw, dh = iw * scale, ih * scale
    if fit == "cover":
        dx = min(x, max(x + w - dw, x + w / 2 - fx * dw))
        dy = min(y, max(y + h - dh, y + h / 2 - (1 - fy) * dh))
    else:
        dx = x + (w - dw) / 2
        dy = y + (h - dh) / 2
    ppi = 72 / scale
    if min_effective_ppi is not None:
        if not 36 <= float(min_effective_ppi) <= 1200:
            raise ValueError("min_effective_ppi must be between 36 and 1200")
        if ppi + 0.00001 < float(min_effective_ppi):
            raise ValueError("Focal crop would violate minimum effective image resolution")
    return {
        "fit": fit,
        "focal": [fx, fy],
        "draw_rect": [dx, dy, dw, dh],
        "frame": [x, y, w, h],
        "effective_ppi": round(ppi, 2),
        "source_fraction_visible": [
            round(max(0., (x-dx)/dw), 5),
            round(max(0., (dy+dh-(y+h))/dh), 5),
            round(min(1., (x+w-dx)/dw), 5),
            round(min(1., (dy+dh-y)/dh), 5),
        ],
        "editorially_cropped": fit == "cover" and (dw > w + .01 or dh > h + .01),
    }


def draw_image(c, path, frame, fit="contain", focal=(0.5, 0.5),
               min_effective_ppi=None):
    """Draw a source image through a clipping viewport when explicitly requested."""
    with Image.open(path) as im:
        geometry = placement(im.size, frame, fit, focal, min_effective_ppi)
    x, y, w, h = geometry["frame"]
    dx, dy, dw, dh = geometry["draw_rect"]
    if fit == "cover":
        c.saveState()
        clip = c.beginPath()
        clip.rect(x, y, w, h)
        c.clipPath(clip, stroke=0, fill=0)
    try:
        c.drawImage(str(path), dx, dy, width=dw, height=dh)
    finally:
        if fit == "cover":
            c.restoreState()
    return geometry
