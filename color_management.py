"""Color-manage source photographs before insertion into a PDF.

Prepared photographs are sRGB JPEGs carrying an embedded sRGB ICC profile.
Valid source ICC profiles are transformed through Pillow/LittleCMS; untagged
RGB is explicitly assumed, never misrepresented as verified. Untagged CMYK
and broken ICC are rejected rather than silently reinterpreted.

This does NOT convert PDF vector colors or provide a press output intent,
and must not be advertised as PDF/X compliance.
"""
from io import BytesIO
import hashlib

from PIL import Image, ImageCms

SRGB_PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB'))
SRGB_BYTES = SRGB_PROFILE.tobytes()


def normalize_raster(image):
    """Return (sRGB image, audit), compositing alpha over white paper."""
    original_mode = image.mode
    icc = image.info.get('icc_profile')
    if icc and not isinstance(icc, bytes):
        raise ValueError('Embedded ICC profile must contain binary profile data')
    if image.info.get('transparency') is not None or 'A' in image.getbands():
        rgba = image.convert('RGBA')
        white = Image.new('RGBA', rgba.size, (255, 255, 255, 255))
        image = Image.alpha_composite(white, rgba).convert('RGB')
    elif image.mode == 'P':
        image = image.convert('RGB')
    if icc:
        try:
            source = ImageCms.ImageCmsProfile(BytesIO(icc))
            name = ImageCms.getProfileName(source).strip()[:120]
            normalized = ImageCms.profileToProfile(
                image, source, SRGB_PROFILE, renderingIntent=0, outputMode='RGB')
        except (ImageCms.PyCMSError, ValueError, OSError, TypeError) as exc:
            raise ValueError(f'Embedded ICC profile cannot be transformed to sRGB: {exc}') from exc
        audit = {'source_mode': original_mode,
                 'source_profile': name or 'Unnamed embedded ICC',
                 'source_icc_sha256': hashlib.sha256(icc).hexdigest(),
                 'operation': 'embedded_icc_transformed_to_srgb',
                 'output_profile': 'sRGB IEC61966-2.1'}
    else:
        if original_mode in ('CMYK', 'LAB'):
            raise ValueError(f'Untagged {original_mode} image: conversion requires its source ICC profile')
        normalized = image.convert('RGB')
        audit = {'source_mode': original_mode,
                 'source_profile': None, 'source_icc_sha256': None,
                 'operation': 'untagged_rgb_assumed_srgb',
                 'output_profile': 'sRGB IEC61966-2.1'}
    normalized.info['color_management'] = audit
    return normalized, audit
