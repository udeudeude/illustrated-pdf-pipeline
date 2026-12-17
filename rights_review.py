"""Conservative, deterministic checks of EDITOR-ASSERTED image rights evidence.

This module validates the completeness and internal consistency of a source
record; it cannot determine ownership, truth of a license assertion, or legal
clearance. Missing/contradictory declarations fail publication's strict mode.
"""
import re
from urllib.parse import urlsplit

from source_transport import validate_source_url

_CCL = re.compile(r'^CC (BY|BY-SA) (4\.0)$', re.IGNORECASE)


def _https_url(url):
    try:
        validate_source_url(url)
        return True
    except (TypeError, ValueError):
        return False


def assess_image_rights(candidate, metadata, digest, visually_verified):
    """Return explainable evidence audit, not an automated legal verdict.

    Supports only CC0 1.0, CC BY 4.0, CC BY-SA 4.0, documented public
    domain, and explicit rights-holder permission. Other licenses require a
    manual legal pathway rather than being silently treated as equivalent.
    """
    declared = str(candidate.get('license') or metadata.get('LicenseShortName') or '').strip()
    license_url = str(candidate.get('license_url') or metadata.get('LicenseUrl') or '').strip()
    source = candidate.get('source') or candidate.get('url') or ''
    credit = candidate.get('credit') or metadata.get('Artist') or metadata.get('Credit') or ''
    evidence_url = candidate.get('rights_evidence_url') or ''
    errors = []
    cautions = []
    if candidate.get('rights_reviewed') is not True:
        errors.append('Independent rights_reviewed attestation missing')
    if not visually_verified or candidate.get('reviewed_sha256', '').lower() != digest.lower():
        errors.append('Visual review is not pinned to the exact downloaded image bytes')
    if not _https_url(source):
        errors.append('Public HTTPS source landing page is required')
    if not isinstance(credit, str) or not credit.strip():
        errors.append('Specific creator or rightsholder credit is required')
    if not isinstance(candidate.get('review_note'), str) or len(candidate.get('review_note', '').strip()) < 12:
        errors.append('Editorial review_note of at least 12 characters is required')
    license_kind = 'unverified'
    key = re.sub(r'\s+', ' ', declared).strip().upper()
    if key in ('CC0', 'CC0 1.0'):
        license_kind = 'CC0-1.0'
        if not _https_url(license_url) or urlsplit(license_url).hostname not in ('creativecommons.org', 'www.creativecommons.org') or not urlsplit(license_url).path.rstrip('/').startswith('/publicdomain/zero/1.0'):
            errors.append('CC0 declaration needs its canonical Creative Commons license URL')
    else:
        match = _CCL.fullmatch(key)
        if match:
            license_kind = 'CC-' + match.group(1).upper() + '-4.0'
            expected_path = '/licenses/' + match.group(1).lower() + '/4.0'
            if not _https_url(license_url) or urlsplit(license_url).hostname not in ('creativecommons.org', 'www.creativecommons.org') or urlsplit(license_url).path.rstrip('/') != expected_path:
                errors.append('Creative Commons license declaration/URL mismatch')
            if match.group(1).upper() == 'BY-SA':
                cautions.append('Share-alike obligations and modifications still require human compliance review')
        elif key in ('PUBLIC DOMAIN', 'PD'):
            license_kind = 'public-domain-asserted'
            if not _https_url(evidence_url) or len(str(candidate.get('public_domain_basis') or '').strip()) < 20:
                errors.append('Public-domain claim needs a cited HTTPS evidence page and substantive basis')
        elif key in ('RIGHTSHOLDER PERMISSION', 'RIGHTS-HOLDER PERMISSION'):
            license_kind = 'permission-asserted'
            if not _https_url(evidence_url):
                errors.append('Rights-holder permission needs a cited HTTPS grant record')
            if candidate.get('permission_scope') not in ('print_and_digital', 'all_media'):
                errors.append('Permission must expressly cover print and digital distribution')
            if len(str(candidate.get('permission_grantor') or '').strip()) < 3:
                errors.append('Permission grantor must be identified')
        else:
            errors.append('License is unsupported, ambiguous or explicitly restricted')
    declared_from_host = str(metadata.get('LicenseShortName') or '').strip().upper()
    if candidate.get('license') and declared_from_host and key != re.sub(r'\s+', ' ', declared_from_host):
        errors.append('Declared license conflicts with source host metadata; manual reconciliation required')
    return {
        'evidence_record_complete': not errors,
        'legal_clearance_certified': False,
        'license_kind': license_kind,
        'license': declared,
        'license_url': license_url,
        'source': source,
        'image_sha256': digest,
        'errors': errors,
        'cautions': cautions,
        'reviewed_attestation': candidate.get('rights_reviewed') is True,
    }
