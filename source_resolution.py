"""Conservative recovery of source-resolution Shopify images.

An unsigned thumbnail is replaced only by a larger, visually matching image
from exactly the same host. Hash-pinned editorial approvals are never upgraded
because that would invalidate the approved source identity.
"""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_SIZE_SUFFIX = re.compile(
    r'_(?:pico|icon|thumb|small|compact|medium|large|grande|master|'
    r'\d{1,4}x\d{0,4}|x\d{1,4})(?:_crop_(?:center|top|bottom|left|right))?'
    r'(?=\.(?:jpe?g|png|webp|gif)$)', re.IGNORECASE)
_TRANSFORM_KEYS = {'width', 'height', 'crop', 'pad_color', 'format'}

def original_shopify_url(url):
    """Return plausible same-host original URL, or None if not applicable."""
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or not parsed.netloc or '/cdn/shop/' not in parsed.path:
        return None
    if parsed.username or parsed.password:
        return None
    path = _SIZE_SUFFIX.sub('', parsed.path)
    filtered = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
                if k.lower() not in _TRANSFORM_KEYS]
    result = urlunsplit((parsed.scheme, parsed.netloc, path,
                         urlencode(filtered), parsed.fragment))
    return result if result != url else None

def upgrade_raster(url, raw, decoded, get, decode, difference_hash):
    """Return (actual_url, actual_bytes, image, audit); never upscale pixels."""
    original_url = original_shopify_url(url)
    if not original_url:
        return url, raw, decoded, {'status': 'not_applicable'}
    audit = {'status': 'attempted', 'thumbnail_url': url,
             'original_url': original_url,
             'thumbnail_pixels': list(decoded.size)}
    try:
        candidate_raw = get(original_url).content
        candidate_image = decode(candidate_raw)
        audit['original_pixels'] = list(candidate_image.size)
        if candidate_image.width * candidate_image.height <= decoded.width * decoded.height:
            audit['status'] = 'no_resolution_gain'
        elif abs(candidate_image.width / candidate_image.height -
                 decoded.width / decoded.height) > 0.025:
            audit['status'] = 'aspect_mismatch'
        else:
            distance = (difference_hash(candidate_image) ^ difference_hash(decoded)).bit_count()
            audit['difference_hash_distance'] = distance
            if distance > 12:
                audit['status'] = 'possible_different_image'
            else:
                audit['status'] = 'upgraded'
                return original_url, candidate_raw, candidate_image, audit
    except Exception as error:
        audit['status'] = 'original_unavailable'
        audit['reason'] = str(error)[:160]
    return url, raw, decoded, audit
