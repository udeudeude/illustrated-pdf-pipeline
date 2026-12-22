"""Real PDF structure contract checks using synthetic local documents."""
import io
import tempfile
import unittest
from pathlib import Path
import fitz
from PIL import Image
from scripts.layout_contract import inspect

class LayoutContractTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.file=Path(self.temp.name)/'sample.pdf'
        raster=io.BytesIO()
        Image.new('RGB',(240,220),(120,150,180)).save(raster,format='JPEG')
        self.raster=raster.getvalue()
        self.rules={'page_count':2,'min_distinct_images':1,'required_image_pages':[1],
                    'pages':[{'page':2,'headings':[
                      {'text':'Activity One','column':'left','light_neutral_title_band':True},
                      {'text':'Activity Two','column':'right','light_neutral_title_band':True}],
                      'bottom_label':'TERMS ON THIS PAGE','bottom_label_min_y_fraction':.82}]}
    def tearDown(self):
        self.temp.cleanup()
    def make(self,bands=True,footer_y=703):
        with fitz.open() as doc:
            front=doc.new_page()
            front.insert_text((45,70),'Illustrated field guide')
            front.insert_image(fitz.Rect(55,120,330,390),stream=self.raster)
            page=doc.new_page()
            for x,label in [(35,'Activity One'),(320,'Activity Two')]:
                if bands:
                    page.draw_rect(fitz.Rect(x,86,x+257,133),fill=(.91,.91,.92),color=None)
                page.insert_text((x+10,110),label)
            page.insert_text((35,footer_y),'TERMS ON THIS PAGE')
            doc.save(self.file)
    def test_passes_requested_layout(self):
        self.make()
        self.assertEqual(inspect(self.file,self.rules),[])
    def test_rejects_absent_title_blocks(self):
        self.make(bands=False)
        self.assertIn('title block',' '.join(inspect(self.file,self.rules)))
    def test_rejects_floating_glossary(self):
        self.make(footer_y=410)
        self.assertIn('floats too high',' '.join(inspect(self.file,self.rules)))
    def test_rejects_missing_activity_image(self):
        self.make()
        self.rules['required_image_pages']=[2]
        self.assertIn('missing requested picture',' '.join(inspect(self.file,self.rules)))

if __name__=='__main__': unittest.main()
