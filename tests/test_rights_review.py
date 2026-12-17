"""Audits of rights evidence never masquerade as legal clearance."""
import hashlib
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rights_review import assess_image_rights

HASH = hashlib.sha256(b'actual verified photograph bytes').hexdigest()
BASE = {
    'url': 'https://images.example.org/object.jpg',
    'source': 'https://archive.example.org/object',
    'credit': 'Archive Photographer',
    'caption': 'Documentary object photograph',
    'review_note': 'Compared the original object and image with provenance.',
    'visually_reviewed': True,
    'reviewed_sha256': HASH,
    'rights_reviewed': True,
    'license': 'CC BY 4.0',
    'license_url': 'https://creativecommons.org/licenses/by/4.0/',
}


def audit(**changes):
    a = dict(BASE)
    a.update(changes)
    return assess_image_rights(a, {}, HASH, bool(a.get('visually_reviewed')))


class EvidenceTests(unittest.TestCase):
    def test_bona_fide_editor_claim_can_pass_but_never_be_certified(self):
        record = audit()
        self.assertTrue(record['evidence_record_complete'])
        self.assertFalse(record['legal_clearance_certified'])
        self.assertEqual(record['license_kind'], 'CC-BY-4.0')
        self.assertEqual(record['image_sha256'], HASH)

    def test_boolean_review_and_forged_or_stale_digest_are_insufficient(self):
        for fields in ({'rights_reviewed': False}, {'reviewed_sha256': 'f'*64},
                       {'visually_reviewed': False}, {'reviewed_sha256': ''}):
            with self.subTest(fields=fields):
                self.assertFalse(audit(**fields)['evidence_record_complete'])

    def test_ambiguous_and_restricted_licenses_rejected(self):
        for value in ('unknown', 'All rights reserved', 'CC BY-NC 4.0',
                      'CC BY-ND 4.0', '', 'Usage permitted'):
            with self.subTest(value=value):
                result = audit(license=value)
                self.assertFalse(result['evidence_record_complete'])
                self.assertIn('License is unsupported', ' '.join(result['errors']))

    def test_license_url_must_match_exact_variant_and_version(self):
        for bad in ('https://creativecommons.org/licenses/by-sa/4.0/',
                    'https://creativecommons.org/licenses/by/3.0/',
                    'https://elsewhere.example.org/licenses/by/4.0/', '',
                    'http://creativecommons.org/licenses/by/4.0/'):
            with self.subTest(url=bad):
                self.assertFalse(audit(license_url=bad)['evidence_record_complete'])

    def test_cc0_is_supported_only_with_matching_deed(self):
        self.assertTrue(audit(license='CC0 1.0',
            license_url='https://creativecommons.org/publicdomain/zero/1.0/')
                        ['evidence_record_complete'])
        self.assertFalse(audit(license='CC0',
            license_url='https://creativecommons.org/licenses/by/4.0/')
                         ['evidence_record_complete'])

    def test_share_alike_is_not_silently_inferred_compliant(self):
        out = audit(license='CC BY-SA 4.0',
                    license_url='https://creativecommons.org/licenses/by-sa/4.0/')
        self.assertTrue(out['evidence_record_complete'])
        self.assertTrue(out['cautions'])

    def test_source_and_editorial_provenance_are_required(self):
        for fields in ({'source': 'https://localhost/object'},
                       {'source': 'http://archive.example.org/object'},
                       {'credit': ''}, {'review_note': 'ok'}):
            with self.subTest(fields=fields):
                self.assertFalse(audit(**fields)['evidence_record_complete'])

    def test_host_metadata_conflicts_cannot_be_overridden_silently(self):
        claim = dict(BASE)
        out = assess_image_rights(claim,
                                  {'LicenseShortName': 'CC BY-SA 4.0'}, HASH, True)
        self.assertFalse(out['evidence_record_complete'])
        self.assertIn('conflicts', ' '.join(out['errors']))

    def test_host_metadata_can_supply_license_and_canonical_url(self):
        claim = dict(BASE)
        claim.pop('license')
        claim.pop('license_url')
        out = assess_image_rights(claim, {'LicenseShortName': 'CC BY 4.0',
            'LicenseUrl': 'https://creativecommons.org/licenses/by/4.0/'}, HASH, True)
        self.assertTrue(out['evidence_record_complete'])

    def test_public_domain_needs_basis_and_evidence(self):
        self.assertFalse(audit(license='Public domain')['evidence_record_complete'])
        out = audit(license='Public domain', public_domain_basis=
            'Publication predates the applicable national term of protection.',
            rights_evidence_url='https://commons.wikimedia.org/wiki/File:Original.jpg')
        self.assertTrue(out['evidence_record_complete'])

    def test_permission_needs_grantor_scope_and_documentation(self):
        self.assertFalse(audit(license='rights-holder permission')['evidence_record_complete'])
        out = audit(license='rights-holder permission',
            rights_evidence_url='https://example.org/permissions/123',
            permission_grantor='Example Archive', permission_scope='print_and_digital')
        self.assertTrue(out['evidence_record_complete'])


if __name__ == '__main__':
    unittest.main()
