"""Offline deterministic geometry, print-resolution and actual PDF clipping tests."""
import tempfile
import unittest
from pathlib import Path
import fitz
from PIL import Image
from reportlab.pdfgen import canvas
from image_composition import placement, draw_image

class ImageCompositionTests(unittest.TestCase):
    def test_contain_preserves_whole_source(self):
        g=placement((1000,500),(10,20,200,200))
        self.assertEqual(g["draw_rect"],[10.,70.,200.,100.])
        self.assertFalse(g["editorially_cropped"])

    def test_cover_preserves_ratio_without_resampling(self):
        g=placement((1000,500),(10,20,200,200),"cover")
        self.assertEqual(g["draw_rect"],[-90.,20.,400.,200.])
        self.assertTrue(g["editorially_cropped"])
        self.assertEqual(g["source_fraction_visible"],[.25,0.,.75,1.])

    def test_focal_changes_crop_and_respects_edges(self):
        left=placement((1000,500),(10,20,200,200),"cover",(0,0))
        right=placement((1000,500),(10,20,200,200),"cover",(1,1))
        self.assertEqual(left["draw_rect"][0],10)
        self.assertEqual(right["draw_rect"][0],-190)
        self.assertEqual(left["source_fraction_visible"],[0.,0.,.5,1.])
        self.assertEqual(right["source_fraction_visible"],[.5,0.,1.,1.])

    def test_invalid_and_low_resolution_fail_closed(self):
        for focal in ((-0.1,0.5),(1.1,0.5),(float("nan"),.5),("a",.5)):
            with self.subTest(focal=focal),self.assertRaises(ValueError):
                placement((1000,500),(0,0,200,200),"cover",focal)
        with self.assertRaises(ValueError):
            placement((1000,500),(0,0,200,200),"cover",(.5,.5),240)
        with self.assertRaises(ValueError):
            placement((1000,500),(0,0,200,200),"stretch")

    def test_pdf_clips_without_painting_outside_frame(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"source.png"
            im=Image.new("RGB",(600,300),(255,0,0))
            for xx in range(300,600):
                for yy in range(300): im.putpixel((xx,yy),(0,0,255))
            im.save(path)
            proof=Path(d)/"proof.pdf"
            c=canvas.Canvas(str(proof),pagesize=(400,400))
            c.setFillColorRGB(1,1,1); c.rect(0,0,400,400,fill=1,stroke=0)
            draw_image(c,path,(100,100,100,100),"cover",(0,.5))
            c.showPage();c.save()
            pdf=fitz.open(proof)
            self.assertEqual(len(pdf[0].get_images(full=True)),1)
            pix=pdf[0].get_pixmap(alpha=False)
            def color(x,y):
                i=(y*pix.width+x)*pix.n
                return tuple(pix.samples[i:i+3])
            self.assertEqual(color(80,250),(255,255,255))
            self.assertEqual(color(120,250),(255,0,0))
            self.assertEqual(color(180,250),(255,0,0))
            self.assertEqual(color(220,250),(255,255,255))
            pdf.close()
