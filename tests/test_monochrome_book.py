"""Grayscale and printer-safe edition tests independent of live image hosts."""
import json
import tempfile
import unittest
from pathlib import Path

import fitz
from PIL import Image, ImageDraw

from monochrome_book import publish, preprocess_image


class BlackInkEditionTests(unittest.TestCase):
    def prepare(self, folder):
        root = Path(folder)
        # Test-only raster fixtures, not purported documentary source photos.
        for name, size, color in [
            ("portrait.png", (540, 680), (30, 100, 170)),
            ("landscape.png", (680, 510), (190, 70, 30)),
        ]:
            im = Image.new("RGB", size, color)
            draw = ImageDraw.Draw(im)
            draw.ellipse((30, 35, size[0] - 35, size[1] - 40),
                         fill=(238, 229, 198))
            draw.rectangle((90, 100, size[0] - 90, size[1] - 100),
                           fill=(10, 45, 90))
            im.save(root / name)
        spec = {
            "title":"The shape of an image",
            "series":"MONOCHROME STUDIES / 01",
            "subtitle":"A deliberately composed black-ink editorial proof",
            "introduction":"Images and prose deserve different relationships on the page. The layout must remain legible in pure grayscale.",
            "colophon":"Demonstration source images generated inside the automated tests.",
            "print_note":"Only black and white printing; test raster images are synthetic and do not represent an archive.",
            "sections":[
                {"title":"A portrait study","kicker":"01 / PORTRAIT",
                 "image_path":"portrait.png",
                 "caption":"First test photograph, a portrait-format color fixture.",
                 "credit":"Synthetic test fixture","source":"https://example.org/archive/photo1",
                 "paragraphs":[
                     "The portrait orientation determines the typographic space available beside it.",
                     "A second paragraph tests the quiet secondary column of the visual system."
                 ],
                 "short_note":"A model test picture must never be labeled a historical original."},
                {"title":"A landscape study","kicker":"02 / LANDSCAPE",
                 "image_path":"landscape.png",
                 "caption":"Second test photograph, a landscape-format color fixture.",
                 "credit":"Synthetic test fixture","source":"https://example.org/archive/photo2",
                 "paragraphs":[
                     "A wide frame needs a different arrangement from a portrait. A horizontal photographic plate commands the center of the page.",
                     "Both reading columns remain within the printer's safe margins."
                 ]}
            ]
        }
        path=root/"spec.json"
        path.write_text(json.dumps(spec),encoding="utf-8")
        return path

    def test_color_sources_become_single_channel_without_rgb_pdf_content(self):
        with tempfile.TemporaryDirectory() as folder:
            spec=self.prepare(folder)
            out=Path(folder)/"edition.pdf"
            audit=publish(spec,out)
            self.assertEqual(audit["pages"],3)
            self.assertEqual(audit["images"],2)
            self.assertEqual(audit["image_modes"],["DeviceGray","DeviceGray"])
            self.assertEqual(audit["inks"],["black"])
            self.assertEqual(audit["links"],0)
            self.assertTrue((Path(folder)/"edition-image-sources.txt").is_file())
            with fitz.open(out) as doc:
                self.assertEqual(len(doc.get_toc()),2)
                self.assertTrue(all(tuple(round(v) for v in p.rect[2:])
                                    ==(612,792) for p in doc))
                self.assertIn("A landscape study",doc[2].get_text())
                letterspaced = doc[2].get_text().replace(" ", "")
                self.assertIn("SOURCEPHOTOGRAPH",letterspaced)
                self.assertNotIn("ARCHIVALPHOTOGRAPH",letterspaced)
                self.assertFalse(any("Where the images came from" in p.get_text() for p in doc))
                source_text=(Path(folder)/"edition-image-sources.txt").read_text()
                self.assertIn("https://example.org/archive/photo1",source_text)
                self.assertIn("https://example.org/archive/photo2",source_text)
                images={x[0] for p in doc for x in p.get_images(full=True)}
                self.assertEqual(len(images),2)
                for xref in images:
                    self.assertIn("/DeviceGray",doc.xref_object(xref))
                    self.assertNotIn("/DeviceRGB",doc.xref_object(xref))
                for p in doc:
                    for d in p.get_drawings():
                        for key in ("fill", "color"):
                            val=d.get(key)
                            if isinstance(val, (tuple,list)) and len(val)>=3:
                                self.assertLess(max(val)-min(val),0.01)

    def test_explicit_source_page_remains_available_only_on_request(self):
        with tempfile.TemporaryDirectory() as folder:
            spec_path = self.prepare(folder)
            spec = json.loads(spec_path.read_text())
            spec["include_source_page"] = True
            spec_path.write_text(json.dumps(spec))
            out = Path(folder)/"requested-register.pdf"
            audit = publish(spec_path,out)
            self.assertEqual(audit["pages"],4)
            with fitz.open(out) as pdf:
                self.assertIn("Where the images came from", pdf[-1].get_text())
                self.assertEqual(len(pdf.get_toc()),3)

    def test_too_small_source_fails_without_artificial_upscaling(self):
        with tempfile.TemporaryDirectory() as folder:
            im=Image.new("RGB",(120,170),(80,140,220))
            path=Path(folder)/"small.png";im.save(path)
            with self.assertRaisesRegex(ValueError,"supported print bounds"):
                preprocess_image(path,Path(folder)/"prepared.jpg")

    def test_overfull_text_is_rejected_instead_of_printing_over_other_content(self):
        with tempfile.TemporaryDirectory() as folder:
            spec_path=self.prepare(folder)
            spec=json.loads(spec_path.read_text())
            spec["sections"][0]["paragraphs"]=["A very long note. "*400]
            spec_path.write_text(json.dumps(spec))
            with self.assertRaisesRegex(ValueError,"does not fit"):
                publish(spec_path,Path(folder)/"overflow.pdf")


if __name__=="__main__":
    unittest.main()
