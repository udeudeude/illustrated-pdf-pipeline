"""Deterministic image-candidate evaluation with verifiable file and rights provenance.

No computer vision or rights clearance is implied by a mechanical score. The
publisher records which candidate was selected and why, so a human editor can
inspect and veto the choice before distribution.
"""
import hashlib
import math
import re
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode, urlsplit, parse_qsl, urlunsplit

from bs4 import BeautifulSoup
from PIL import Image, ImageOps, ImageStat
from source_resolution import upgrade_raster
from color_management import normalize_raster, SRGB_BYTES
from rights_review import assess_image_rights
from image_discovery import discover_images

MAX_CANDIDATES = 12


def _clean_html(value):
    if isinstance(value, dict):
        value = value.get('value', '')
    if isinstance(value, list):
        return ', '.join(_clean_html(x) for x in value)
    text = str(value or '')
    if '<' not in text:
        return text.strip()
    return BeautifulSoup(text, 'html.parser').get_text(' ', strip=True)


def _metadata(info):
    src = info.get('extmetadata', {})
    fields = ('LicenseShortName', 'LicenseUrl', 'Artist', 'Credit',
              'AttributionRequired', 'UsageTerms', 'Restrictions', 'Copyrighted')
    return {key: _clean_html(src[key]) for key in fields if key in src}


def _normalize(url):
    if url.startswith('//'):
        url = 'https:' + url
    if url.startswith('http://'):
        url = 'https://' + url[7:]
    if not url.startswith('https://'):
        raise ValueError('Image URL is not HTTPS')
    return url


def _commons(candidate, get):
    title = candidate['commons_title']
    query = urlencode({
        'action': 'query', 'format': 'json', 'prop': 'imageinfo',
        'iiprop': 'url|size|extmetadata', 'iiurlwidth': 1600,
        'iiextmetadatafilter': '|'.join((
            'LicenseShortName', 'LicenseUrl', 'Artist', 'Credit',
            'AttributionRequired', 'UsageTerms', 'Restrictions', 'Copyrighted')),
        'titles': title,
    })
    data = get('https://commons.wikimedia.org/w/api.php?' + query).json()
    pages = list(data.get('query', {}).get('pages', {}).values())
    if not pages or 'imageinfo' not in pages[0]:
        raise ValueError('Commons file has no imageinfo: ' + title)
    details = pages[0]['imageinfo'][0]
    # Wikimedia may append referral/tracking arguments to otherwise stable
    # upload URLs. Preserve transformation parameters such as width; only
    # discard explicit UTM tracking. Retain the original as a verified fallback
    # if a transient thumbnail CDN route fails.
    def clean(link):
        parsed = urlsplit(_normalize(link))
        kept = [(k,v) for k,v in parse_qsl(parsed.query,keep_blank_values=True)
                if not k.lower().startswith('utm_')]
        return urlunsplit((parsed.scheme,parsed.netloc,parsed.path,
                           urlencode(kept),parsed.fragment))
    primary = clean(details.get('thumburl') or details['url'])
    alternate = clean(details['url'])
    metadata = _metadata(details)
    metadata['_fallback_download_urls'] = ([alternate] if alternate != primary else [])
    return primary, metadata


def _candidate_image(candidate, get, source_url):
    if candidate.get('resolve') == 'commons':
        return _commons(candidate, get)
    return _normalize(source_url(candidate)), {}


def _decode(data, allow_flat=False):
    if len(data) < 256:
        raise ValueError('Candidate image is suspiciously small')
    image = Image.open(BytesIO(data))
    original_format = image.format
    image.verify()
    image = ImageOps.exif_transpose(Image.open(BytesIO(data)))
    if original_format not in ('JPEG', 'PNG', 'WEBP', 'TIFF'):
        raise ValueError('Unsupported raster format')
    if image.width * image.height > 65_000_000:
        raise ValueError('Image pixel count exceeds safe bound')
    image, color_audit = normalize_raster(image)
    # Reject blank 1x1 tracking pixels and large single-color placeholders.
    # Editors can override for genuinely minimal monochrome artworks.
    sample = image.resize((64, 64))
    variability = max(ImageStat.Stat(sample).stddev)
    if variability < 1.25 and not allow_flat:
        raise ValueError('Flat-color or empty image; allow_flat for intentional art')
    return image


def _dhash(image):
    """64-bit difference hash, a conservative diagnostic for rescaled duplicates.

    This is NOT semantic recognition. A close perceptual match should be
    inspected by an editor, not interpreted as legal/source equivalence.
    """
    sample = image.convert('L').resize((9, 8), Image.Resampling.LANCZOS)
    pixels = list(sample.getdata())
    bits = (pixels[y * 9 + x] > pixels[y * 9 + x + 1]
            for y in range(8) for x in range(8))
    return sum(1 << pos for pos, bit in enumerate(bits) if bit)



def _trim_uniform_matte(image):
    """Return (content image, pixel box) only for a bounded four-sided matte.

    This conservative optional diagnostic does not identify a subject, match
    arbitrary crops, or change the original source bytes or output photograph.
    A matte must have four similarly colored corners and almost-uniform rows
    or columns at all four edges. At most 20 percent is probed per edge.
    """
    preview = image.convert('RGB')
    preview.thumbnail((360, 360), Image.Resampling.LANCZOS)
    w, h = preview.size
    if min(w, h) < 64:
        return None
    pixels = preview.load()
    corners = [pixels[x, y] for x, y in
               ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))]
    paper = tuple(round(sum(p[k] for p in corners) / 4) for k in range(3))

    def near_paper(pixel):
        return max(abs(pixel[k] - paper[k]) for k in range(3)) <= 23

    if not all(near_paper(p) for p in corners):
        return None

    def uniform_line(axis, position):
        total = w if axis == 'row' else h
        stride = max(1, total // 96)
        samples = [pixels[i, position] if axis == 'row' else pixels[position, i]
                   for i in range(0, total, stride)]
        return sum(near_paper(p) for p in samples) >= .97 * len(samples)

    def depth(axis, forward, total, maximum):
        n = 0
        for offset in range(maximum):
            pos = offset if forward else total - 1 - offset
            if not uniform_line(axis, pos):
                break
            n += 1
        return n

    top = depth('row', True, h, int(h * .20))
    bottom = depth('row', False, h, int(h * .20))
    left = depth('col', True, w, int(w * .20))
    right = depth('col', False, w, int(w * .20))
    if min(top, bottom, left, right) < max(2, min(w, h) // 70):
        return None
    if (w - left - right) / w < .64 or (h - top - bottom) / h < .64:
        return None
    original_w, original_h = image.size
    box = (round(left * original_w / w), round(top * original_h / h),
           round((w - right) * original_w / w),
           round((h - bottom) * original_h / h))
    if box[2] - box[0] < 40 or box[3] - box[1] < 40:
        return None
    return image.crop(box), box

def _quality(candidate, image):
    w, h = image.size
    priority = candidate.get('editorial_priority', 0)
    if not isinstance(priority, (int, float)) or not -5 <= priority <= 5:
        raise ValueError('editorial_priority must be a number between -5 and 5')
    # Explicitly vetted relevance trumps raw pixel count. No claim is made
    # that this metric understands or identifies the depicted subject.
    score = float(priority) * 12 + (30 if candidate.get('_visual_review_verified') is True else 0)
    score += 25 * min(min(w, h), 1600) / 1600
    aspect = candidate.get('preferred_aspect')
    if aspect is not None:
        aspect = float(aspect)
        if aspect <= 0:
            raise ValueError('preferred_aspect must be positive')
        score -= min(20, 14 * abs(math.log(w / h / aspect)))
    return round(score, 3)


def choose_image(item, index, get, source_url, output_dir, rights_policy='review'):
    """Return (JPEG path, manifest item) or fail closed with candidate diagnostics.

    item may be a single source (legacy format) or a list of candidate sources.
    Unknown copyright is never equated with permission. With reviewed_only,
    at least one candidate must have explicit rights_reviewed + license.
    """
    if rights_policy not in ('review', 'reviewed_only'):
        raise ValueError('Unsupported rights policy')
    # A curator may require one exact source record rather than let a slightly
    # larger but unrelated photograph win a mechanical resolution score.
    required_source = item.get('required_source')
    if required_source is not None:
        if not isinstance(required_source, str) or required_source != required_source.strip():
            raise ValueError('required_source must be an exact HTTPS catalog/source URL')
        try:
            target = urlsplit(required_source)
            valid_target = (target.scheme == 'https' and bool(target.hostname) and
                            target.username is None and target.password is None and
                            target.port in (None, 443) and not target.fragment)
        except ValueError:
            valid_target = False
        if not valid_target:
            raise ValueError('required_source must be an exact HTTPS catalog/source URL')
    # Review of a catalog URL alone does not establish that its current
    # raster is visually the same photo. Editors may supply a perceptual
    # signature from an actually inspected reference reproduction.
    # A 64-bit difference hash is a *weak diagnostic*, not identity proof:
    # different photographs may collide, while a crop can legitimately differ.
    reference_dhash = item.get('reference_dhash')
    max_dhash_distance = item.get('max_dhash_distance', 6)
    if reference_dhash is not None:
        if not isinstance(reference_dhash, str) or not re.fullmatch(
                r'[0-9a-f]{16}', reference_dhash):
            raise ValueError('reference_dhash must be exactly 16 lowercase hexadecimal digits')
        if (isinstance(max_dhash_distance, bool) or
                not isinstance(max_dhash_distance, int) or
                not 0 <= max_dhash_distance <= 8):
            raise ValueError('max_dhash_distance must be an integer from 0 to 8')
    elif 'max_dhash_distance' in item:
        raise ValueError('max_dhash_distance requires reference_dhash')
    allow_reference_border_trim = item.get('allow_reference_border_trim', False)
    if (not isinstance(allow_reference_border_trim, bool) or
            (allow_reference_border_trim and reference_dhash is None)):
        raise ValueError('allow_reference_border_trim must be a boolean and requires reference_dhash')
    options = item.get('candidates')
    if options is None:
        options = [item] if ('url' in item or 'commons_title' in item) else []
    if not isinstance(options, list) or len(options) > MAX_CANDIDATES:
        raise ValueError('Require at most 12 curated candidate images')
    options = list(options)
    curated_count = len(options)
    discovery_audit = None
    if 'discover' in item:
        requests = item['discover']
        multiple = isinstance(requests, list)
        if multiple:
            if not 1 <= len(requests) <= 2:
                raise ValueError('discover must contain one or two provider searches')
            # Validate *both* specifications before performing any network
            # request. This prevents a typo in the second provider from being
            # concealed by a successful request to the first.
            for request in requests:
                discover_images(request, get, 0)
            if len({request['provider'] for request in requests}) != len(requests):
                raise ValueError('discover providers must be distinct')
        else:
            requests = [requests]
        audits = []
        nominated_titles = {x['commons_title'].casefold()
                            for x in options if isinstance(x, dict) and
                            isinstance(x.get('commons_title'), str)}
        nominated_sources = {value for x in options if isinstance(x, dict)
                             for value in (x.get('source'), x.get('url')) if value}
        for number, request in enumerate(requests):
            # Reserve a candidate slot for each remaining provider when space
            # allows. No search can circumvent the overall 12-image bound.
            remaining = MAX_CANDIDATES - len(options)
            reserved = min(remaining, len(requests) - number - 1)
            capacity = remaining - reserved
            try:
                found, audit = discover_images(request, get, capacity)
                additions = []
                for candidate in found:
                    title = candidate.get('commons_title')
                    source = candidate.get('source')
                    url = candidate.get('url')
                    if ((title and title.casefold() in nominated_titles) or
                            source in nominated_sources or url in nominated_sources):
                        continue
                    additions.append(candidate)
                    if title:
                        nominated_titles.add(title.casefold())
                    for value in (source, url):
                        if value:
                            nominated_sources.add(value)
                options.extend(additions)
                audit['added_after_deduplication'] = len(additions)
            except (RuntimeError, OSError) as problem:
                audit = {'provider':request['provider'], 'status':'unavailable',
                         'query':request.get('query'),
                         'requested':request.get('limit', 4), 'returned':0,
                         'added_after_deduplication':0,
                         'error':str(problem)[:250],
                         'semantic_match_verified':False}
            audits.append(audit)
        if multiple:
            unavailable = sum(a['status'] == 'unavailable' for a in audits)
            discovered = sum(a['added_after_deduplication'] for a in audits)
            discovery_audit = {
                'provider':'multi',
                'status':('unavailable' if unavailable == len(audits)
                          else 'partial' if unavailable and discovered else
                          'shortlist' if discovered else
                          'capacity_exhausted' if all(
                              a['status'] == 'capacity_exhausted' for a in audits)
                          else 'no_new_candidates' if any(
                              a['returned'] for a in audits)
                          else 'no_supported_raster_results'),
                'providers':audits,
                'requested':sum(a['requested'] for a in audits),
                'returned':sum(a['returned'] for a in audits),
                'added_after_deduplication':discovered,
                'semantic_match_verified':False,
                'note':'Provider searches are independent, provisional and not rights clearance.'
            }
        else:
            discovery_audit = audits[0]
        if not options and any(a['status'] == 'unavailable' for a in audits):
            raise RuntimeError('Image discovery unavailable with no curated fallback: ' +
                               '; '.join(a['provider'] + ': ' + a.get('error', a['status'])
                                         for a in audits))
    if not 1 <= len(options) <= MAX_CANDIDATES:
        raise ValueError('Require between 1 and 12 image candidates')
    shared = {k: v for k, v in item.items() if k not in
              ('candidates','discover','required_source','reference_dhash',
               'max_dhash_distance','allow_reference_border_trim')}
    diagnostics = []
    qualified = []
    proof_images = {}
    proof_info = {}
    visual_signatures = []
    for pos, alternate in enumerate(options, 1):
        candidate = dict(shared)
        if not isinstance(alternate, dict):
            diagnostics.append({'candidate': pos, 'status': 'rejected', 'reason': 'Candidate must be an object'})
            continue
        candidate.update(alternate)
        desc = {'candidate': pos, 'status': 'rejected',
                'source': candidate.get('source', candidate.get('url', '')),
                # Editorial comparison labeling only, NOT source verification.
                'comparison_control': candidate.get('comparison_control') is True}
        if 'discovery_rank' in candidate:
            desc['discovery_rank'] = candidate['discovery_rank']
            if candidate.get('commons_title'):
                desc['commons_title'] = candidate['commons_title']
            if candidate.get('discovery_provider'):
                desc['discovery_provider'] = candidate['discovery_provider']
            if candidate.get('archive_provider'):
                desc['archive_provider'] = candidate['archive_provider']
                desc['archive_record'] = {
                    'title': candidate.get('archive_record_title',''),
                    'date': candidate.get('archive_record_date',''),
                    'rights_advisory': candidate.get('archive_rights_advisory',''),
                    'source': candidate.get('source','')
                }
        proof_info[pos] = {'source': desc['source'],
                           'caption': (candidate.get('commons_title') or
                                       candidate.get('caption', '')),
                           'credit': candidate.get('credit', ''),
                           'note': candidate.get('review_note', '')}
        try:
            url, metadata = _candidate_image(candidate, get, source_url)
            license_name = candidate.get('license') or metadata.get('LicenseShortName', '')
            license_url = candidate.get('license_url') or metadata.get('LicenseUrl', '')
            rights_reviewed = candidate.get('rights_reviewed') is True
            downloads = [url] + metadata.pop('_fallback_download_urls', [])
            errors = []
            raw = None
            for possible_url in downloads:
                try:
                    raw = get(possible_url).content
                    url = possible_url
                    break
                except (RuntimeError, ValueError, OSError) as problem:
                    errors.append(str(problem)[:110])
            if raw is None:
                raise RuntimeError('All original-host image URLs failed: '+
                                   '; '.join(errors)[:300])
            if len(errors):
                desc['download_fallback'] = {
                    'previous_errors': errors,
                    'successful_url': url,
                    'verified_bytes': True}
            digest = hashlib.sha256(raw).hexdigest()
            approved = candidate.get('reviewed_sha256', '')
            if approved and (not isinstance(approved, str) or len(approved) != 64 or
                             any(ch not in '0123456789abcdef' for ch in approved.lower())):
                raise ValueError('reviewed_sha256 must be a 64-character hexadecimal digest')
            if approved and digest.lower() != approved.lower():
                raise ValueError('Source bytes changed since editorial image review')
            visual_verified = bool(approved and candidate.get('visually_reviewed') is True)
            candidate['_visual_review_verified'] = visual_verified
            decoded = _decode(raw, bool(candidate.get('allow_flat')))
            if approved:
                resolution_audit = {'status': 'hash_pinned_original_preserved'}
            elif candidate.get('prefer_original_resolution', True):
                url, raw, decoded, resolution_audit = upgrade_raster(
                    url, raw, decoded, get,
                    lambda b: _decode(b, bool(candidate.get('allow_flat'))), _dhash)
                digest = hashlib.sha256(raw).hexdigest()
            else:
                resolution_audit = {'status': 'disabled_by_spec'}
            perceptual_hash = _dhash(decoded)
            # Even rejected, safely decoded photos need accurate dimensions
            # and a visible comparison so editors can diagnose an actual
            # alternate subject versus matting, print borders or changed crop.
            desc.update(width=decoded.width, height=decoded.height,
                        difference_hash=f'{perceptual_hash:016x}')
            if reference_dhash is not None:
                reference_bits = int(reference_dhash, 16)
                raw_distance = (perceptual_hash ^ reference_bits).bit_count()
                distance = raw_distance
                variant = 'whole_image'
                trim_box = None
                # When explicitly requested, discount only detectable, uniform
                # four-sided print mattes. Never search arbitrary image crops.
                if allow_reference_border_trim and distance > max_dhash_distance:
                    trimmed = _trim_uniform_matte(decoded)
                    if trimmed is not None:
                        content, box = trimmed
                        matte_distance = (_dhash(content) ^ reference_bits).bit_count()
                        desc['reference_matte_candidate_distance_bits'] = matte_distance
                        if matte_distance < distance:
                            distance = matte_distance
                            variant = 'uniform_matte_trim'
                            trim_box = list(box)
                desc.update(reference_dhash=reference_dhash,
                            reference_raw_distance_bits=raw_distance,
                            reference_dhash_distance_bits=distance,
                            reference_dhash_matched=distance <= max_dhash_distance,
                            reference_match_variant=variant,
                            reference_border_trim_box=trim_box,
                            reference_border_trim_used=variant == 'uniform_matte_trim',
                            reference_dhash_is_subject_verification=False)
                if distance > max_dhash_distance:
                    # Preserve the *actual rejected pixels* in the research
                    # comparison, while excluding them from the publication.
                    # Without this, the reviewer sees only a gray error card
                    # and cannot judge whether the mismatch is substantial.
                    proof_images[pos] = decoded
                    raise ValueError(
                        f'Candidate pixels differ from curator visual reference '
                        f'by {distance} dHash bits (maximum {max_dhash_distance}); '
                        'inspect border, crop and subject before publication')
            rights_audit = assess_image_rights(candidate, metadata, digest, visual_verified)
            if rights_policy == 'reviewed_only' and not rights_audit['evidence_record_complete']:
                raise ValueError('Rights policy requires a reviewed license and image digest with '
                                 'consistent evidence: ' + '; '.join(rights_audit['errors'])[:250])
            if min(decoded.size) < int(candidate.get('min_dimension', 250)):
                raise ValueError('Dimensions below required minimum')
            score = _quality(candidate, decoded)
            similar = [(prior, (perceptual_hash ^ signature).bit_count())
                       for prior, signature in visual_signatures]
            nearest = min(similar, key=lambda pair: pair[1]) if similar else None
            visual_signatures.append((pos, perceptual_hash))
            desc.update(status='qualified', score=score, sha256=digest,
                        difference_hash=f'{perceptual_hash:016x}',
                        perceptual_duplicate_of=(nearest[0] if nearest and nearest[1] <= 4 else None),
                        perceptual_distance_bits=(nearest[1] if nearest else None),
                        width=decoded.width, height=decoded.height,
                        resolution_source=resolution_audit,
                        color_management=decoded.info.get('color_management', {}),
                        license=license_name,
                        rights_reviewed=rights_audit['evidence_record_complete'],
                        rights_evidence=rights_audit,
                        visual_review_verified=visual_verified)
            proof_images[pos] = decoded
            proof_info[pos].update(source=candidate.get('source') or candidate.get('url') or url,
                                   credit=candidate.get('credit') or metadata.get('Artist') or metadata.get('Credit') or '')
            qualified.append((score, -pos, decoded, raw, candidate, url, metadata, desc))
        except (ValueError, KeyError, OSError, RuntimeError) as error:
            desc['reason'] = str(error)[:180]
        diagnostics.append(desc)
    if not qualified:
        raise RuntimeError('No suitable image candidates: ' + '; '.join(
            f"{r['candidate']}: {r.get('reason', 'rejected')}" for r in diagnostics))
    if required_source is not None:
        matches = [entry for entry in qualified
                   if (entry[4].get('source') or entry[4].get('url')) == required_source]
        if not matches:
            reason = next((r.get('reason') for r in diagnostics
                           if r.get('source') == required_source and r.get('reason')),
                          'not found among qualified search or curated candidates')
            raise RuntimeError('Required editorial source unavailable or rejected; '
                               'refusing an alternate image: ' + str(reason))
        best = max(matches, key=lambda e: (e[0], e[1]))
    else:
        best = max(qualified, key=lambda e: (e[0], e[1]))
    score, neg_pos, image, raw, candidate, url, metadata, selected = best
    if curated_count and 'discovery_rank' in candidate and not required_source and not item.get(
            'allow_unreviewed_discovery_selection', False):
        raise RuntimeError(
            'All curator-preferred images were unavailable or outranked by '
            'an unreviewed search result; refusing silent substitution. '
            'Review and explicitly nominate the discovered photograph, '
            'or set allow_unreviewed_discovery_selection for research-only proofs.')
    selected['status'] = 'selected'
    selected['selection_basis'] = ('required_source_match' if required_source
                                   else 'provisional_mechanical_score')
    for report in diagnostics:
        if report is not selected and report['status'] == 'qualified':
            report['status'] = 'not_selected'
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f'image_{index:02d}.jpg'
    image.save(path, quality=92, optimize=True, icc_profile=SRGB_BYTES)
    review_proof = ''
    if len(options) > 1:
        from candidate_proof import render_candidate_proof
        proof_path = output_dir / 'qa_candidates' / f'section_{index:02d}_review.pdf'
        render_candidate_proof(proof_path, diagnostics, proof_images, proof_info,
                               -neg_pos, item.get('proof_title') or
                               item.get('caption') or candidate.get('caption') or
                               f'Section {index}', required_source=required_source)
        review_proof = str(proof_path.relative_to(output_dir))
    license_name = candidate.get('license') or metadata.get('LicenseShortName', '')
    source = candidate.get('source') or candidate.get('url', '')
    return path, {
        'source': source, 'download': url,
        'credit': candidate.get('credit') or metadata.get('Artist') or metadata.get('Credit') or '',
        'caption': candidate.get('caption', ''), 'dimensions': image.size,
        'sha256': hashlib.sha256(raw).hexdigest(),
        'license': license_name, 'license_url': candidate.get('license_url') or metadata.get('LicenseUrl', ''),
        'rights_reviewed': selected['rights_evidence']['evidence_record_complete'],
        'rights_review_asserted': candidate.get('rights_reviewed') is True,
        'rights_review_required': not selected['rights_evidence']['evidence_record_complete'],
        'rights_evidence': selected['rights_evidence'],
        'visual_review_verified': candidate.get('_visual_review_verified') is True,
        'reviewed_sha256': candidate.get('reviewed_sha256', ''),
        'review_proof': review_proof,
        'source_discovery': discovery_audit,
        'source_metadata': metadata,
        'archive_record': selected.get('archive_record', {}),
        'selected_candidate': -neg_pos, 'candidate_reports': diagnostics,
        'required_source': required_source,
        'reference_dhash': reference_dhash,
        'max_dhash_distance': max_dhash_distance if reference_dhash else None,
        'allow_reference_border_trim': allow_reference_border_trim,
        'reference_dhash_distance_bits': selected.get('reference_dhash_distance_bits'),
        'reference_raw_distance_bits': selected.get('reference_raw_distance_bits'),
        'reference_match_variant': selected.get('reference_match_variant'),
        'reference_border_trim_box': selected.get('reference_border_trim_box'),
        'reference_border_trim_used': selected.get('reference_border_trim_used', False),
        'reference_dhash_matched': selected.get('reference_dhash_matched') if reference_dhash else None,
        'reference_dhash_is_subject_verification': False,
        'source_identity_match': (required_source is not None and
                                  (candidate.get('source') or candidate.get('url')) == required_source),
        'source_identity_is_visual_verification': False,
        'resolution_source': selected.get('resolution_source', {}),
        'color_management': selected.get('color_management', {}),
        'color_management_scope': 'source photos to sRGB only; no press-profile vector conversion',
        'selection_method': ('explicit, exact required-source match; source identity and visual depiction not automatically verified'
                             if required_source else
                             'digest-pinned visual review, editorial priority, pixel dimensions, aspect fit; search results are provisional and are not semantic image recognition'),
    }
