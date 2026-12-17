"""Offline print imposition and preflight tests; independent of image hosts."""
import sys
import tempfile
import unittest
from pathlib import Path
import fitz
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from prepress import inspect_pdf, make_print_proof, mm

FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'

class PrepressTests(unittest.TestCase):
    def make_pdf(self,path,*,weak=False,margin_text=False,font='Helvetica'):
        if font=='FixtureFont' and font not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(font,FONT))
        c=canvas.Canvas(str(path),pagesize=(595.28,841.89))
        c.setTitle('Vector Preservation Test')
        c.setFont(font,13)
        c.drawString(1 if margin_text else 55,700,'Semantic text survives imposition')
        c.bookmarkPage('intro')
        c.addOutlineEntry('Introduction','intro')
        c.linkURL('https://example.org/sources',(55,670,245,695),relative=0)
        c.linkRect('', 'other', Rect=(55,630,245,660),relative=0,thickness=0)
        pixels=64 if weak else 800
        image=Image.new('RGB',(pixels,pixels))
        for y in range(pixels):
            for x in range(pixels):
                image.putpixel((x,y),(x%255,y%255,(x+y)%255))
        image_path=path.with_suffix('.png')
        image.save(image_path)
        c.drawImage(str(image_path),100,370,width=220,height=220)
        c.showPage()
        c.setFont(font,13)
        c.drawString(55,700,'Page two retains original words and navigation')
        c.bookmarkPage('other')
        c.addOutlineEntry('Other','other')
        c.showPage()
        c.save()

    def test_vector_images_links_and_boxes(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,dst=Path(tmp)/'source.pdf',Path(tmp)/'press.pdf'
            self.make_pdf(src,font='FixtureFont')
            report=make_print_proof(src,dst,report_path=Path(tmp)/'report.json')
            a,b=fitz.open(src),fitz.open(dst)
            self.assertEqual(b.page_count,2)
            self.assertEqual(len(b.get_toc()),2)
            self.assertEqual(sum(len(x.get_links()) for x in a),sum(len(x.get_links()) for x in b))
            self.assertEqual(sum(len(x.get_images()) for x in a),sum(len(x.get_images()) for x in b))
            self.assertEqual(b[0].get_text().strip(),a[0].get_text().strip())
            self.assertAlmostEqual(b[0].trimbox.width,a[0].rect.width,places=1)
            self.assertAlmostEqual(b[0].bleedbox.width-b[0].trimbox.width,2*mm(3),places=1)
            self.assertGreater(b[0].mediabox.width,b[0].bleedbox.width)
            self.assertEqual(report['status'],'passed')
            self.assertFalse(report['pdf_x_compliant'])
            self.assertTrue((Path(tmp)/'report.json').exists())
            self.assertEqual(report['preserved_links'],2)
            self.assertTrue(any(l['kind']==fitz.LINK_GOTO for l in b[0].get_links()))

    def test_resolution_threshold_strictly_rejects(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,dst=Path(tmp)/'source.pdf',Path(tmp)/'press.pdf'
            self.make_pdf(src,weak=True,font='FixtureFont')
            data=inspect_pdf(src,min_effective_ppi=240)
            self.assertLess(data['image_placements'][0]['effective_ppi'],100)
            self.assertTrue(any(i['type']=='low_image_resolution' for i in data['issues']))
            with self.assertRaisesRegex(RuntimeError,'Print proof rejected'):
                make_print_proof(src,dst,strict=True)
            self.assertFalse(dst.exists())

    def test_used_unembedded_font_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'source.pdf'
            self.make_pdf(src,font='Helvetica')
            data=inspect_pdf(src)
            self.assertTrue(any(i['type']=='unembedded_used_font' for i in data['issues']))

    def test_safe_zone_and_input_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,dst=Path(tmp)/'source.pdf',Path(tmp)/'press.pdf'
            self.make_pdf(src,font='FixtureFont',margin_text=True)
            self.assertTrue(any(i['type']=='text_safe_zone' for i in inspect_pdf(src)['issues']))
            with self.assertRaisesRegex(RuntimeError,'Print proof rejected'):
                make_print_proof(src,dst,strict=True)
            with self.assertRaisesRegex(ValueError,'bleed_mm'):
                make_print_proof(src,dst,bleed_mm=80)
            with self.assertRaisesRegex(ValueError,'Source and output'):
                make_print_proof(src,src)

if __name__=='__main__':
    unittest.main()
