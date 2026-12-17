"""Offline regression tests: no arbitrary upscaling or silent identity changes."""
import io
import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from image_choices import choose_image
from source_resolution import original_shopify_url, upgrade_raster

class Response:
    def __init__(self, data): self.content=data

def raster(size, seed=3):
    im=Image.new('RGB',size)
    pixels=im.load()
    for y in range(size[1]):
        for x in range(size[0]):
            pixels[x,y]=((x*3+y*7+seed)%256,(x*11+y)%256,(x+y*5)%256)
    return im

def encode(im):
    f=io.BytesIO();im.save(f,format='PNG');return f.getvalue()

def decode(data): return Image.open(io.BytesIO(data)).convert('RGB')

def fingerprint(im):
    pixels=list(im.convert('L').resize((9,8),Image.Resampling.LANCZOS).getdata())
    return sum(1 << (y*8+x) for y in range(8) for x in range(8)
               if pixels[y*9+x]>pixels[y*9+x+1])

class ResolutionTests(unittest.TestCase):
    def test_same_host_legacy_thumbnail_url(self):
        u='https://shop.example/cdn/shop/products/WholeBox_1024x1024.png?v=163&width=1024'
        self.assertEqual(original_shopify_url(u),
            'https://shop.example/cdn/shop/products/WholeBox.png?v=163')
        self.assertIsNone(original_shopify_url('https://other.example/images/WholeBox_1024x1024.png'))
        self.assertIsNone(original_shopify_url('http://other.example/cdn/shop/products/photo_1024x1024.png'))

    def test_larger_matching_original(self):
        big=raster((480,320)); small=big.resize((240,160),Image.Resampling.LANCZOS)
        thumb='https://shop.example/cdn/shop/products/photo_240x160.png?v=7'
        original='https://shop.example/cdn/shop/products/photo.png?v=7'
        u,_,im,audit=upgrade_raster(thumb,encode(small),small,
            lambda url:Response(encode(big)) if url==original else None,
            decode,fingerprint)
        self.assertEqual(u,original)
        self.assertEqual(im.size,(480,320))
        self.assertEqual(audit['status'],'upgraded')

    def test_unavailable_or_incompatible_original_is_rejected(self):
        small=raster((240,160))
        thumb='https://shop.example/cdn/shop/products/photo_240x160.png'
        for candidate,expected in ((small,'no_resolution_gain'),
                                   (raster((400,400)),'aspect_mismatch')):
            u,_,_,audit=upgrade_raster(thumb,encode(small),small,
                lambda _:Response(encode(candidate)),decode,fingerprint)
            self.assertEqual(u,thumb)
            self.assertEqual(audit['status'],expected)
        u,_,_,audit=upgrade_raster(thumb,encode(small),small,
            lambda _: (_ for _ in ()).throw(OSError('404')),decode,fingerprint)
        self.assertEqual(u,thumb)
        self.assertEqual(audit['status'],'original_unavailable')

    def test_publisher_selects_original_and_preserves_pinned_thumbnail(self):
        import hashlib
        big=raster((480,320))
        small=big.resize((240,160),Image.Resampling.LANCZOS)
        data1,data2=encode(small),encode(big)
        url='https://shop.example/cdn/shop/products/plate_240x160.png'
        full='https://shop.example/cdn/shop/products/plate.png'
        seen=[]
        def get(u):
            seen.append(u)
            return Response({url:data1,full:data2}[u])
        with tempfile.TemporaryDirectory() as directory:
            _,meta=choose_image({'url':url,'min_dimension':150},1,get,lambda c:c['url'],directory)
            self.assertEqual(meta['dimensions'],(480,320))
            self.assertEqual(meta['download'],full)
            self.assertEqual(meta['resolution_source']['status'],'upgraded')
            self.assertEqual(meta['sha256'],hashlib.sha256(data2).hexdigest())
            self.assertIn(full,seen)
            seen.clear()
            _,pinned=choose_image({'url':url,'min_dimension':150,'reviewed_sha256':hashlib.sha256(data1).hexdigest(),
                    'visually_reviewed':True},2,get,lambda c:c['url'],directory)
            self.assertEqual(pinned['dimensions'],(240,160))
            self.assertEqual(pinned['download'],url)
            self.assertNotIn(full,seen)
            self.assertEqual(pinned['resolution_source']['status'],'hash_pinned_original_preserved')

if __name__=='__main__': unittest.main()
