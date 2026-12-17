"""Explicit raster color preparation and human-directed photographic cropping.

The output is sRGB *pixel data*. It is not a PDF/X, CMYK or printing
press conversion. Every transformation is recorded for editorial provenance.
"""
import math
from io import BytesIO

from PIL import Image, ImageCms

# Constructed from Pillow's color-management library, not a downloaded profile.
_SRGB_PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
SRGB_ICC = _SRGB_PROFILE.tobytes()


def _fraction(value, name):
    if isinstance(value, bool):
        raise ValueError(name + " must be a finite number between 0 and 1")
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(name + " must be a finite number between 0 and 1")
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(name + " must be a finite number between 0 and 1")
    return value


def prepare_raster(image, crop=None):
    """Convert tagged source pixels to sRGB and optionally crop by focal point.

    crop = {"aspect": 1.5, "focus": [0.5, 0.5], "zoom": 1}
    Coordinates refer to oriented original pixels, not the page or a thumbnail.
    Cropping is opt-in, never inferred from the requested layout.
    Returns RGB PIL image and an auditable preparation record.
    """
    original_size = [image.width, image.height]
    source_mode = image.mode
    profile_data = image.info.get("icc_profile")
    has_alpha = "A" in image.getbands() or image.info.get("transparency") is not None
    alpha = image.convert("RGBA").getchannel("A") if has_alpha else None

    if profile_data:
        try:
            source_profile = ImageCms.ImageCmsProfile(BytesIO(profile_data))
            in_mode = "CMYK" if source_mode == "CMYK" else "RGB"
            if in_mode == "RGB" and source_mode in ("L", "LA", "1"):
                raise ValueError("Grayscale ICC requires a separately validated transform")
            converted = ImageCms.profileToProfile(
                image.convert(in_mode), source_profile, _SRGB_PROFILE,
                outputMode="RGB")
        except (OSError, ValueError, ImageCms.PyCMSError) as err:
            raise ValueError("Unusable source ICC profile; refusing silent color shift: " + str(err))
        handling = "embedded ICC -> sRGB pixel conversion"
    elif source_mode == "CMYK":
        raise ValueError("Untagged CMYK source is ambiguous; supply a valid ICC profile")
    else:
        converted = image.convert("RGB")
        handling = "untagged source assumed sRGB"

    if alpha:
        background = Image.new("RGB", converted.size, (255, 255, 255))
        background.paste(converted, (0, 0), alpha)
        converted = background
    bounds = [0, 0, converted.width, converted.height]
    if crop is not None:
        if not isinstance(crop, dict):
            raise ValueError("crop must be an object with aspect, focus and optional zoom")
        try:
            aspect = float(crop["aspect"])
            zoom = float(crop.get("zoom", 1))
        except (KeyError, TypeError, ValueError):
            raise ValueError("crop.aspect and crop.zoom must be finite positive numbers")
        if not math.isfinite(aspect) or not 0.25 <= aspect <= 4:
            raise ValueError("crop.aspect must be between 0.25 and 4")
        if not math.isfinite(zoom) or not 1 <= zoom <= 4:
            raise ValueError("crop.zoom must be between 1 and 4")
        focus = crop.get("focus", [0.5, 0.5])
        if not isinstance(focus, (list, tuple)) or len(focus) != 2:
            raise ValueError("crop.focus must be [x, y] normalized to 0..1")
        fx, fy = (_fraction(focus[0], "crop.focus.x"),
                  _fraction(focus[1], "crop.focus.y"))
        w, h = converted.size
        cw = min(w, h * aspect) / zoom
        ch = cw / aspect
        if ch > h:
            ch = h / zoom
            cw = ch * aspect
        cw = max(1, int(round(cw)))
        ch = max(1, int(round(ch)))
        cw, ch = min(w, cw), min(h, ch)
        left = min(max(0, int(round(w * fx - cw / 2))), w - cw)
        top = min(max(0, int(round(h * fy - ch / 2))), h - ch)
        bounds = [left, top, left + cw, top + ch]
        converted = converted.crop(tuple(bounds))
    return converted, {
        "source_mode": source_mode,
        "source_dimensions_oriented": original_size,
        "source_icc_present": bool(profile_data),
        "color_handling": handling,
        "working_space": "sRGB pixel values; embedded output PDF intent not asserted",
        "alpha_composited_white": bool(alpha),
        "crop_box_pixels": bounds,
        "crop_applied": bounds != [0, 0] + original_size,
        "final_dimensions": [converted.width, converted.height],
    }
