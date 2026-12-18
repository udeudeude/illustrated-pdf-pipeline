"""Paired publishing: authored black-ink design, source reuse and real PDF semantics."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz
from PIL import Image

import publish_pair


def image(path, seed):
    pic=Image.new("RGB",(520,430))
    for row in range(430):
        for col in range(520):
            pic.putpixel((col,row),((col*3+seed)%256,(row*2+seed)%256,
                                    (col+row+seed)%256))
    pic.save(path,"JPEG",quality=88)


class PairedPublishingTest(unittest.TestCase):
    def spec(self):
        return {
            "title":"Mechanical Alphabet",
            "subtitle":"A color edition",
            "edition":"screen",
            "output":"sample-color.pdf",
            "black_ink":{
                "subtitle":"An independently designed printer edition",
                "introduction":"Photographs carry the physical history of two differently constructed machines."
            },
            "sections":[
                {"title":"Press","eyebrow":"THE PRESS",
                 "body":"The first machine.","image":{"url":"https://example.com/press.jpg"},
                 "black_ink":{"paragraphs":[
                     "Type transfers ink to paper when the press makes contact.",
                     "The figure preserves the full view of the machine."]}},
                {"title":"Typewriter","eyebrow":"THE MACHINE",
                 "body":"The second machine.","image":{"url":"https://example.com/typewriter.jpg"},
                 "black_ink":{"paragraphs":[
                     "A physical key moves a mechanism that marks a sheet.",
                     "The figure shows the complete photographed object."]}},
            ]
        }

    def test_shared_source_and_required_independent_print_direction(self):
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)
            for i in (1,2):
                image(dest/("image_%02d.jpg"%i),i*13)
            spec=self.spec()
            assets=[{"caption":"Source image "+str(i),"credit":"Photographer "+str(i),
                     "source":"https://example.com/"+str(i)} for i in (1,2)]
            translated=publish_pair.monochrome_spec(spec,assets,dest)
            self.assertEqual(translated["sections"][0]["image_path"],"image_01.jpg")
            self.assertEqual(translated["sections"][1]["credit"],"Photographer 2")
            self.assertEqual(translated["sections"][0]["paragraphs"],
                             spec["sections"][0]["black_ink"]["paragraphs"])
            spec_file=dest/"printer-source.json"
            spec_file.write_text(json.dumps(translated))
            audit=publish_pair.monochrome_book.publish(spec_file,dest/"print.pdf")
            self.assertEqual(audit["inks"],["black"])
            self.assertEqual(set(audit["image_modes"]),{"DeviceGray"})
            self.assertEqual(audit["pages"],3)
            with fitz.open(dest/"print.pdf") as pdf:
                self.assertEqual(len(pdf),3)
                self.assertEqual(len(pdf[-1].get_links()),0)
                self.assertEqual(len(pdf.get_toc()),2)
                self.assertFalse(any("Where the images came from" in page.get_text() for page in pdf))

    def test_requires_authored_black_ink_editorial_material(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for i in (1,2):
                image(root/("image_%02d.jpg"%i),i*23)
            spec=self.spec(); spec.pop("black_ink")
            with self.assertRaisesRegex(ValueError,"authored black_ink"):
                publish_pair.monochrome_spec(spec,[{},{}],root)
            spec=self.spec();spec["sections"][1]["black_ink"].pop("paragraphs")
            with self.assertRaisesRegex(ValueError,"black_ink.paragraphs"):
                publish_pair.monochrome_spec(spec,[{},{}],root)

    def test_narrow_print_book_does_not_pretend_to_support_long_reports(self):
        spec=self.spec()
        spec["sections"]*=2
        with self.assertRaisesRegex(ValueError,"supports 1-3"):
            publish_pair.monochrome_spec(spec,[{}]*4,Path("."))


if __name__=="__main__":
    unittest.main()
