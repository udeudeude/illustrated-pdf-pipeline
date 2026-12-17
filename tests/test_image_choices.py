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


if __name__=='__main__':
    unittest.main()
