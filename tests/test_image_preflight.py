"""Offline color, crop and print-preflight regressions."""
import io
import json
import math
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageCms
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from image_preparation import prepare_raster, SRGB_ICC
from publication_preflight import analyze_pdf, save_report


class ImagePreparationTests(unittest.TestCase):
    def test_embedded_srgb_profile_is_transformed_and_recorded(self):
        image = Image.new("RGB", (600, 400), (22, 100, 190))
        image.info["icc_profile"] = SRGB_ICC
        prepared, report = prepare_raster(image)
        self.assertEqual(prepared.size, image.size)
        self.assertTrue(report["source_icc_present"])
        self.assertIn("embedded ICC", report["color_handling"])
        self.assertLess(max(abs(a-b) for a,b in zip(prepared.getpixel((1,1)),(22,100,190))), 3)

    def test_invalid_icc_fails_closed(self):
        image = Image.new("RGB", (600, 400), (20, 30, 40))
        image.info["icc_profile"] = b"not an ICC profile"
        with self.assertRaisesRegex(ValueError, "Unusable source ICC"):
            prepare_raster(image)

    def test_untagged_cmyk_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "Untagged CMYK"):
            prepare_raster(Image.new("CMYK", (600, 400)))

    def test_alpha_white_composite(self):
        image = Image.new("RGBA", (400, 300), (220, 10, 50, 0))
        image.putpixel((1,1), (0, 100, 200, 255))
        prepared, report = prepare_raster(image)
        self.assertEqual(prepared.getpixel((0,0)), (255,255,255))
        self.assertEqual(prepared.getpixel((1,1)), (0,100,200))
        self.assertTrue(report["alpha_composited_white"])

    def test_focal_crop_and_provenance(self):
        image = Image.new("RGB", (800, 400), "red")
        cropped, report = prepare_raster(image, {"aspect":1, "focus":[1,0.5]})
        self.assertEqual(cropped.size, (400,400))
        self.assertEqual(report["crop_box_pixels"], [400,0,800,400])
        self.assertTrue(report["crop_applied"])
        self.assertEqual(report["source_dimensions_oriented"], [800,400])
        self.assertEqual(report["final_dimensions"], [400,400])

    def test_zoom_crop_keeps_requested_ratio(self):
        image = Image.new("RGB", (800,600), "blue")
        cropped, report = prepare_raster(image, {"aspect":1.5, "focus":[0.25,0.5],"zoom":2})
        self.assertAlmostEqual(cropped.width/cropped.height, 1.5, delta=0.01)
        self.assertLess(cropped.width, image.width)
        self.assertLess(cropped.height, image.height)

    def test_invalid_crop_rejected(self):
        image = Image.new("RGB",(800,600))
        for bad in ({"aspect":0}, {"aspect":3,"focus":[2,0.5]},
                    {"aspect":1,"zoom":float("nan")}, {"aspect":1,"focus":[0.5]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                prepare_raster(image, bad)


class PreflightTests(unittest.TestCase):
    def make_pdf(self, folder, pixels=100, width_pts=400):
        path=Path(folder)/"fixture.pdf"
        img=Image.new("RGB", (pixels,pixels), (52,82,99))
        c=canvas.Canvas(str(path), pagesize=(595,842))
        c.setFont("Helvetica", 12)
        c.drawString(30,700,"Preflight test")
        c.drawImage(ImageReader(img),20,100,width=width_pts,height=width_pts)
        c.save()
        return path

    def test_measured_resolution_and_font_warning(self):
        with tempfile.TemporaryDirectory() as folder:
            pdf=self.make_pdf(folder,100,400)
            result=analyze_pdf(pdf,300)
            self.assertEqual(len(result["raster_placements"]),1)
            self.assertAlmostEqual(result["lowest_effective_dpi"],18,delta=1)
            self.assertEqual(len(result["low_resolution_placements"]),1)
            self.assertFalse(result["pdf_x_certified"])
            self.assertFalse(result["accessibility_certified"])
            self.assertTrue(any("font" in w.lower() for w in result["warnings"]))

    def test_explicit_resolution_gate_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            pdf=self.make_pdf(folder)
            with self.assertRaisesRegex(ValueError, "enforced minimum"):
                analyze_pdf(pdf,300,enforce=True)

    def test_high_resolution_passes_and_serializes(self):
        with tempfile.TemporaryDirectory() as folder:
            pdf=self.make_pdf(folder,1200,72)
            report=save_report(pdf, Path(folder)/"preflight.json",300,True)
            self.assertEqual(report["low_resolution_placements"],[])
            self.assertGreater(report["lowest_effective_dpi"],300)
            self.assertEqual(json.loads((Path(folder)/"preflight.json").read_text())["pages"],1)


if __name__ == "__main__":
    unittest.main()
