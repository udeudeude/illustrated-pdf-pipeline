"""Offline tests for image-candidate selection and source-rights provenance."""
import io
import random
import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from image_choices import choose_image


def png(w,h,flat=False,alpha=False):
    im=Image.new('RGBA' if alpha else 'RGB',(w,h))
    px=im.load()
    rng=random.Random(11)
    for y in range(h):
        for x in range(w):
            v=255 if flat else rng.randrange(0,255)
            px[x,y]=(v,v,v,0 if alpha else 255) if alpha else ((v,v,v) if flat else (v,120,(x+y)%255))
    stream=io.BytesIO()
    im.save(stream,format='PNG')
    return stream.getvalue()


class FakeResponse:
    def __init__(self,content=None,data=None):
        self.content=content
        self.data=data
    def json(self):
        return self.data


class CandidateTests(unittest.TestCase):
    def test_bad_candidate_then_high_resolution_wins(self):
        responses={'https://small':png(300,300),'https://large':png(680,720)}
        def get(url):
            if url not in responses: raise RuntimeError('404')
            return FakeResponse(responses[url])
        with tempfile.TemporaryDirectory() as tmp:
            path,meta=choose_image({'caption':'Detail','candidates':[
                {'url':'https://bad'}, {'url':'https://small'}, {'url':'https://large'}]},
                1,get,lambda c:c['url'],tmp)
            self.assertEqual(meta['selected_candidate'],3)
            self.assertEqual(meta['dimensions'],(680,720))
            self.assertEqual(len(meta['candidate_reports']),3)
            self.assertEqual(meta['candidate_reports'][0]['status'],'rejected')
            self.assertTrue(path.is_file())

    def test_explicit_editor_priority_trumps_pixel_count(self):
        responses={'https://a':png(750,750),'https://b':png(500,500)}
        with tempfile.TemporaryDirectory() as tmp:
            _,meta=choose_image({'candidates':[
                {'url':'https://a'},
                {'url':'https://b','editorial_priority':4,'visually_reviewed':True}]},
                1,lambda url:FakeResponse(responses[url]),lambda c:c['url'],tmp)
            self.assertEqual(meta['selected_candidate'],2)

    def test_rights_review_strict_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError,'reviewed license'):
                choose_image({'url':'https://x','license':'CC BY 4.0'},1,
                             lambda url:FakeResponse(png(300,300)),
                             lambda c:c['url'],tmp,'reviewed_only')

    def test_commons_metadata_not_equated_with_clearance(self):
        api={'query':{'pages':{'3':{'imageinfo':[{'url':'https://commons-file',
            'extmetadata':{
                'Artist':{'value':'<b>Photographer</b>'},
                'LicenseShortName':{'value':'CC BY-SA 4.0'},
                'LicenseUrl':{'value':'https://creativecommons.org/licenses/by-sa/4.0/'},
                'Copyrighted':{'value':'True'}}}]}}}}
        def get(url):
            return FakeResponse(data=api) if 'api.php?' in url else FakeResponse(png(400,500))
        with tempfile.TemporaryDirectory() as tmp:
            _,meta=choose_image({'resolve':'commons','commons_title':'File:X.jpg',
                     'source':'https://commons.wikimedia.org/wiki/File:X.jpg'},1,
                     get,lambda c:None,tmp)
            self.assertEqual(meta['credit'],'Photographer')
            self.assertEqual(meta['license'],'CC BY-SA 4.0')
            self.assertTrue(meta['rights_review_required'])
            self.assertIn('creativecommons.org',meta['license_url'])

    def test_commons_tracking_is_stripped_and_original_used_on_thumb_failure(self):
        api={'query':{'pages':{'3':{'imageinfo':[{
            'url':'https://upload.wikimedia.org/full.jpg?utm_source=commons',
            'thumburl':'https://upload.wikimedia.org/thumb.jpg?width=1600&utm_campaign=foo',
            'extmetadata':{'Artist':{'value':'Archive author'}}
        }]}}}}
        called=[]
        def get(url):
            called.append(url)
            if 'api.php?' in url:return FakeResponse(data=api)
            if url=='https://upload.wikimedia.org/thumb.jpg?width=1600':
                raise RuntimeError('thumbnail temporary outage')
            if url=='https://upload.wikimedia.org/full.jpg':
                return FakeResponse(content=png(500,600))
            raise RuntimeError('Unexpected host or image route: '+url)
        with tempfile.TemporaryDirectory() as tmp:
            _,meta=choose_image({'resolve':'commons','commons_title':'File:X.jpg'},1,
                                get,lambda c:None,tmp)
            self.assertEqual(meta['download'],'https://upload.wikimedia.org/full.jpg')
            self.assertEqual(meta['credit'],'Archive author')
            self.assertEqual(meta['candidate_reports'][0]['download_fallback']['successful_url'],
                             'https://upload.wikimedia.org/full.jpg')
            self.assertEqual(len(called),3)
            self.assertFalse(any('utm_' in u for u in called))

    def test_blank_placeholder_requires_explicit_override(self):
        data=png(300,310,flat=True)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError,'Flat-color'):
                choose_image({'url':'https://flat'},1,
                    lambda url:FakeResponse(data),lambda c:c['url'],tmp)
            _,meta=choose_image({'url':'https://flat','allow_flat':True},1,
                    lambda url:FakeResponse(data),lambda c:c['url'],tmp)
            self.assertEqual(meta['selected_candidate'],1)

    def test_transparency_composites_onto_white_paper(self):
        data=png(300,310,alpha=True)
        with tempfile.TemporaryDirectory() as tmp:
            _,meta=choose_image({'url':'https://alpha','allow_flat':True},1,
                  lambda url:FakeResponse(data),lambda c:c['url'],tmp)
            self.assertEqual(meta['dimensions'],(300,310))
            self.assertEqual(Image.open(Path(tmp)/'image_01.jpg').getpixel((30,30)),
                             (255,255,255))


    def test_candidate_proof_contains_distinct_real_images_and_sources(self):
        import fitz
        responses={'https://one.example/photo':png(500,560),
                   'https://two.example/photo':png(660,620)}
        with tempfile.TemporaryDirectory() as tmp:
            _, meta = choose_image({'caption':'Comparison',
                'candidates':[
                    {'url':'https://one.example/photo','source':'https://one.example/photo',
                     'credit':'Archive One','review_note':'Inspect background'},
                    {'url':'https://two.example/photo','source':'https://two.example/photo',
                     'credit':'Archive Two','review_note':'Inspect composition'}]},
                1,lambda url:FakeResponse(responses[url]),lambda c:c['url'],tmp)
            self.assertEqual(meta['selected_candidate'],2)
            self.assertEqual(len(meta['candidate_reports']),2)
            path=Path(tmp)/meta['review_proof']
            self.assertTrue(path.is_file(),path)
            doc=fitz.open(path)
            self.assertEqual(len(doc),1)
            self.assertGreaterEqual(len(doc[0].get_images(full=True)),2)
            self.assertGreaterEqual(len(doc[0].get_links()),2)
            report_text=doc[0].get_text()
            self.assertIn('SOURCE COMPARISON',report_text)
            self.assertIn('PROVISIONAL CHOICE',report_text)
            self.assertIn('Archive One',report_text)
            self.assertIn('Archive Two',report_text)

    def test_reviewed_image_requires_unchanged_digest(self):
        import hashlib
        a=png(470,470)
        digest=hashlib.sha256(a).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            _,meta=choose_image({'url':'https://images.example.org/stable','visually_reviewed':True,
                'source':'https://archive.example.org/stable',
                'credit':'Archive Photographer',
                'review_note':'Original photograph and rights record manually inspected.',
                'reviewed_sha256':digest,'rights_reviewed':True,
                'license':'CC BY 4.0',
                'license_url':'https://creativecommons.org/licenses/by/4.0/'},
                1,lambda url:FakeResponse(a),lambda c:c['url'],tmp,'reviewed_only')
            self.assertTrue(meta['visual_review_verified'])
            self.assertTrue(meta['rights_reviewed'])
            self.assertFalse(meta['rights_review_required'])
            self.assertTrue(meta['rights_evidence']['evidence_record_complete'])
            self.assertFalse(meta['rights_evidence']['legal_clearance_certified'])
            self.assertEqual(meta['reviewed_sha256'],digest)
            with self.assertRaisesRegex(RuntimeError,'Source bytes changed'):
                choose_image({'url':'https://changed','visually_reviewed':True,
                    'reviewed_sha256':digest,'rights_reviewed':True,'license':'CC BY 4.0'},
                    2,lambda url:FakeResponse(png(480,450)),
                    lambda c:c['url'],tmp,'reviewed_only')

    def test_false_rights_claim_remains_flagged_in_preview_and_rejected_in_release(self):
        import hashlib
        photo=png(340,360)
        assertion={'url':'https://images.example.org/restricted.png',
                   'source':'https://archive.example.org/restricted',
                   'credit':'Original Photographer',
                   'review_note':'Confirmed image subject with archive landing page.',
                   'reviewed_sha256':hashlib.sha256(photo).hexdigest(),
                   'rights_reviewed':True,'visually_reviewed':True,
                   'license':'All rights reserved'}
        with tempfile.TemporaryDirectory() as tmp:
            get=lambda _:FakeResponse(photo)
            _,meta=choose_image(assertion,1,get,lambda c:c['url'],tmp,'review')
            self.assertTrue(meta['rights_review_required'])
            self.assertTrue(meta['rights_review_asserted'])
            self.assertFalse(meta['rights_reviewed'])
            self.assertIn('License is unsupported',
                          ' '.join(meta['rights_evidence']['errors']))
            with self.assertRaisesRegex(RuntimeError,'Rights policy requires'):
                choose_image(assertion,2,get,lambda c:c['url'],tmp,'reviewed_only')

    def test_boolean_review_without_digest_cannot_claim_verified_image(self):
        a=png(450,500)
        with tempfile.TemporaryDirectory() as tmp:
            _,meta=choose_image({'url':'https://unverified',
               'visually_reviewed':True,'rights_reviewed':True,'license':'CC BY 4.0'},
               1,lambda url:FakeResponse(a),lambda c:c['url'],tmp)
            self.assertFalse(meta['visual_review_verified'])
            with self.assertRaisesRegex(RuntimeError,'reviewed license and image digest'):
                choose_image({'url':'https://unverified',
                  'visually_reviewed':True,'rights_reviewed':True,'license':'CC BY 4.0'},
                  2,lambda url:FakeResponse(a),lambda c:c['url'],tmp,'reviewed_only')

    def test_stale_pinned_candidate_falls_back_and_proof_records_reason(self):
        import hashlib
        good=png(450,500)
        changed=png(490,490)
        old_digest=hashlib.sha256(good).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            _,meta=choose_image({'candidates':[
                  {'url':'https://stale','visually_reviewed':True,
                   'reviewed_sha256':old_digest},
                  {'url':'https://fresh'}]},
                  1,lambda url:FakeResponse(changed),
                  lambda c:c['url'],tmp)
            self.assertEqual(meta['selected_candidate'],2)
            self.assertEqual(meta['candidate_reports'][0]['status'],'rejected')
            self.assertIn('Source bytes changed',meta['candidate_reports'][0]['reason'])
            self.assertTrue((Path(tmp)/meta['review_proof']).is_file())



    def test_rescaled_same_photo_flagged_despite_different_bytes(self):
        original=png(700,600)
        resized=Image.open(io.BytesIO(original)).resize((420,360),
                    Image.Resampling.LANCZOS)
        buf=io.BytesIO()
        resized.save(buf,format='JPEG',quality=87)
        other=buf.getvalue()
        self.assertNotEqual(original,other)
        with tempfile.TemporaryDirectory() as tmp:
            _,meta=choose_image({'candidates':[
                {'url':'https://large'},
                {'url':'https://resized'}]},
                1,lambda url:FakeResponse(original if url.endswith('large') else other),
                lambda c:c['url'],tmp)
            self.assertEqual(meta['candidate_reports'][1]['perceptual_duplicate_of'],1)
            self.assertLessEqual(meta['candidate_reports'][1]['perceptual_distance_bits'],4)
            import fitz
            text=fitz.open(Path(tmp)/meta['review_proof'])[0].get_text()
            self.assertIn('POSSIBLE SAME PHOTO',text)




    def test_embedded_icc_is_applied_and_output_jpeg_is_srgb_tagged(self):
        from PIL import ImageCms
        from color_management import SRGB_BYTES
        import hashlib
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
        image = Image.new('RGB', (310, 340), (120, 130, 160))
        image.paste((195, 106, 127), (40, 70, 190, 220))
        stream = io.BytesIO()
        image.save(stream, format='PNG', icc_profile=profile)
        source_bytes = stream.getvalue()
        with tempfile.TemporaryDirectory() as tmp:
            path, meta = choose_image(
                {'url':'https://example.org/color-managed.png','allow_flat':True},
                1, lambda _:FakeResponse(source_bytes), lambda c:c['url'], tmp)
            audit = meta['color_management']
            self.assertEqual(audit['source_mode'], 'RGB')
            self.assertEqual(audit['operation'], 'embedded_icc_transformed_to_srgb')
            self.assertEqual(audit['source_icc_sha256'], hashlib.sha256(profile).hexdigest())
            self.assertIn('sRGB', audit['output_profile'])
            saved = Image.open(path)
            self.assertEqual(saved.mode, 'RGB')
            self.assertEqual(saved.info.get('icc_profile'), SRGB_BYTES)
            self.assertEqual(meta['sha256'], hashlib.sha256(source_bytes).hexdigest())
            # The embedded ICC is actually processed, without mutating the
            # approved source bytes, and JPEG output retains sRGB values.
            transformed = ImageCms.profileToProfile(image,
                ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')),
                ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')),
                renderingIntent=0, outputMode='RGB')
            expected = transformed.getpixel((85,115))
            observed = saved.getpixel((85,115))
            self.assertLess(max(abs(a-b) for a,b in zip(observed,expected)), 14)

    def test_untagged_cmyk_and_invalid_icc_are_rejected_with_fallback(self):
        cmyk = Image.new('CMYK', (320, 320), (10, 45, 80, 4))
        cmyk_data = io.BytesIO()
        cmyk.save(cmyk_data, format='TIFF')
        rgb = Image.new('RGB',(320,320), (110, 130, 200))
        bad_data = io.BytesIO()
        rgb.save(bad_data,format='PNG',icc_profile=b'not a real ICC profile')
        good_data = png(350,370)
        responses = {'https://cmyk':cmyk_data.getvalue(),
                     'https://broken':bad_data.getvalue(),
                     'https://good':good_data}
        with tempfile.TemporaryDirectory() as tmp:
            _, meta = choose_image({'candidates':[
                {'url':'https://cmyk','allow_flat':True},
                {'url':'https://broken','allow_flat':True},
                {'url':'https://good'}]},
                1,lambda url:FakeResponse(responses[url]),lambda c:c['url'],tmp)
            self.assertEqual(meta['selected_candidate'],3)
            self.assertIn('Untagged CMYK',meta['candidate_reports'][0]['reason'])
            self.assertIn('ICC',meta['candidate_reports'][1]['reason'])
            self.assertEqual(meta['color_management']['operation'],'untagged_rgb_assumed_srgb')
            self.assertTrue((Path(tmp)/meta['review_proof']).exists())


    def test_visual_reference_accepts_recompressed_and_resized_photo(self):
        # Same inspected pixels, different archive encoding and dimensions.
        from image_choices import _dhash, _decode
        source = png(700, 600)
        reference = f'{_dhash(_decode(source)):016x}'
        resized = Image.open(io.BytesIO(source)).resize(
            (420, 360), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        resized.save(out, format='JPEG', quality=87)
        derivative = out.getvalue()
        self.assertNotEqual(source, derivative)
        with tempfile.TemporaryDirectory() as tmp:
            _, meta = choose_image({
                'url':'https://archive.example/alternate-size.jpg',
                'source':'https://archive.example/item/42',
                'reference_dhash':reference,
                'max_dhash_distance':6,
                'prefer_original_resolution':False,
                'visually_reviewed':True,
            }, 1, lambda url:FakeResponse(derivative),
            lambda c:c['url'], tmp)
            self.assertTrue(meta['reference_dhash_matched'])
            self.assertLessEqual(meta['reference_dhash_distance_bits'], 6)
            self.assertEqual(meta['reference_dhash'], reference)
            self.assertEqual(meta['max_dhash_distance'], 6)
            self.assertFalse(meta['reference_dhash_is_subject_verification'])
            self.assertFalse(meta['visual_review_verified'])
            self.assertTrue(meta['rights_review_required'])
            self.assertEqual(meta['candidate_reports'][0]['reference_dhash_matched'], True)

    def test_visual_reference_rejects_wrong_photo_despite_catalog_url_and_priority(self):
        from image_choices import _dhash, _decode
        reference = f'{_dhash(_decode(png(700,600))):016x}'
        wrong = png(500, 550)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, 'Candidate pixels differ from curator'):
                choose_image({
                    'required_source':'https://archive.example/item/42',
                    'reference_dhash':reference,
                    'max_dhash_distance':2,
                    'candidates':[{
                        'url':'https://archive.example/pixels.jpg',
                        'source':'https://archive.example/item/42',
                        'editorial_priority':5,
                        'prefer_original_resolution':False
                    }]
                }, 1, lambda _:FakeResponse(wrong),
                lambda c:c['url'], tmp)

    def test_visual_reference_filters_wrong_high_priority_source_and_preserves_evidence(self):
        from image_choices import _dhash, _decode
        good = png(700,600)
        wrong = png(500,550)
        reference = f'{_dhash(_decode(good)):016x}'
        with tempfile.TemporaryDirectory() as tmp:
            _, meta = choose_image({
                'reference_dhash':reference, 'max_dhash_distance':0,
                'candidates':[
                    {'url':'https://archive.example/wrong','editorial_priority':5,
                     'prefer_original_resolution':False},
                    {'url':'https://archive.example/correct','editorial_priority':-5,
                     'prefer_original_resolution':False}
                ]}, 1, lambda url:FakeResponse(wrong if url.endswith('wrong') else good),
                lambda c:c['url'], tmp)
            self.assertEqual(meta['selected_candidate'],2)
            self.assertIn('Candidate pixels differ',meta['candidate_reports'][0]['reason'])
            self.assertTrue(meta['candidate_reports'][1]['reference_dhash_matched'])
            self.assertEqual(meta['reference_dhash_distance_bits'],0)
            proof_path = Path(tmp)/meta['review_proof']
            self.assertTrue(proof_path.exists())
            # Rejected but safe raster pixels appear in a clearly labeled
            # research proof, never in the selected publication JPEG.
            import fitz
            with fitz.open(proof_path) as proof:
                self.assertEqual(len(proof),1)
                self.assertEqual(len(proof[0].get_images(full=True)),2)
                proof_text = proof[0].get_text()
                self.assertIn('REJECTED / HASH MISMATCH', proof_text)
                self.assertIn('500', proof_text)  # rejected source size disclosed
                self.assertIn('550', proof_text)



    def test_comparison_control_cannot_conceal_rejected_download(self):
        import fitz
        good = png(510, 570)
        with tempfile.TemporaryDirectory() as tmp:
            _,meta = choose_image({'candidates':[
                {'url':'https://archive.invalid/unavailable',
                 'comparison_control':True},
                {'url':'https://archive.invalid/genuine'}
            ]}, 1,
              lambda url:FakeResponse(good) if url.endswith('genuine')
                         else (_ for _ in ()).throw(RuntimeError('not found')),
              lambda c:c['url'],tmp)
            self.assertEqual(meta['candidate_reports'][0]['status'],'rejected')
            with fitz.open(Path(tmp)/meta['review_proof']) as pdf:
                text = pdf[0].get_text()
                self.assertIn('01  /  REJECTED', text)
                self.assertNotIn('REFERENCE CONTROL / UNVERIFIED', text)

    def test_uniform_matte_reference_is_opt_in_and_does_not_crop_output(self):
        from image_choices import _dhash, _decode
        original = png(700, 600)
        inner = Image.open(io.BytesIO(original))
        framed = Image.new('RGB', (840, 720), 'white')
        framed.paste(inner, (70, 60))
        stream = io.BytesIO()
        framed.save(stream, format='JPEG', quality=93)
        framed_bytes = stream.getvalue()
        reference = f'{_dhash(_decode(original)):016x}'
        args = {'url':'https://archive.example/matted-reproduction',
                'source':'https://archive.example/item/42',
                'reference_dhash':reference, 'max_dhash_distance':6,
                'prefer_original_resolution':False}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, 'Candidate pixels differ'):
                choose_image(args, 1, lambda _:FakeResponse(framed_bytes),
                             lambda c:c['url'],tmp)
            path, meta = choose_image(
                dict(args, allow_reference_border_trim=True), 1,
                lambda _:FakeResponse(framed_bytes),lambda c:c['url'],tmp)
            self.assertTrue(meta['reference_dhash_matched'])
            self.assertTrue(meta['reference_border_trim_used'])
            self.assertEqual(meta['reference_match_variant'], 'uniform_matte_trim')
            self.assertGreater(meta['reference_raw_distance_bits'], 6)
            self.assertLessEqual(meta['reference_dhash_distance_bits'], 6)
            self.assertEqual(meta['dimensions'], framed.size)
            self.assertEqual(Image.open(path).size, framed.size)
            box = meta['reference_border_trim_box']
            self.assertEqual(len(box), 4)
            self.assertTrue(40 < box[0] < 100)
            self.assertFalse(meta['reference_dhash_is_subject_verification'])
            self.assertTrue(meta['rights_review_required'])

    def test_matted_unrelated_photo_fails_closed_even_with_curated_source(self):
        from image_choices import _dhash, _decode
        original = png(700,600)
        wrong = Image.open(io.BytesIO(png(500,550)))
        framed = Image.new('RGB',(640,670),'white')
        framed.paste(wrong,(70,60))
        stream = io.BytesIO()
        framed.save(stream,format='PNG')
        reference = f'{_dhash(_decode(original)):016x}'
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, 'Candidate pixels differ'):
                choose_image({
                    'required_source':'https://archive.example/item/42',
                    'reference_dhash':reference,
                    'max_dhash_distance':6,
                    'allow_reference_border_trim':True,
                    'candidates':[{'url':'https://archive.example/matted-wrong',
                                   'source':'https://archive.example/item/42',
                                   'editorial_priority':5,
                                   'prefer_original_resolution':False}]
                }, 1, lambda _:FakeResponse(stream.getvalue()),
                lambda c:c['url'],tmp)

    def test_visual_reference_inputs_fail_before_network(self):
        called = []
        def getter(url):
            called.append(url)
            raise AssertionError('Must reject specification before download')
        bad = [
            {'reference_dhash':'nothex!'},
            {'reference_dhash':'ABCDEF1234567890'},
            {'reference_dhash':'f'*15},
            {'reference_dhash':'f'*17},
            {'reference_dhash':'0'*16,'max_dhash_distance':True},
            {'reference_dhash':'0'*16,'max_dhash_distance':2.5},
            {'reference_dhash':'0'*16,'max_dhash_distance':-1},
            {'reference_dhash':'0'*16,'max_dhash_distance':9},
            {'max_dhash_distance':6},
            {'allow_reference_border_trim':True},
            {'reference_dhash':'0'*16,'allow_reference_border_trim':'yes'}
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for entry in bad:
                with self.subTest(entry=entry), self.assertRaises(ValueError):
                    choose_image({'url':'https://archive.example/a.jpg', **entry},
                                 1, getter, lambda c:c['url'], tmp)
        self.assertEqual(called, [])

if __name__=='__main__':
    unittest.main()
