"""Safety and generality checks for network-enabled PDF request entrypoint."""
import sys,unittest
from pathlib import Path
from unittest.mock import MagicMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.publish_request import request_path,changed_requests,profile

class RequestGatewayTest(unittest.TestCase):
    def test_accepts_ordinary_subjects(self):
        self.assertEqual(str(request_path("requests/stone-bridge-taxonomy.json")),
                         "requests/stone-bridge-taxonomy.json")
        spec={"title":"Stone Bridges","output":"bridges.pdf",
              "sections":[{"title":"Arch","image":{"url":"https://example.org/image.jpg"}}]}
        self.assertEqual(profile(spec),"color")
        spec["black_ink"]={"introduction":"Print direction"}
        self.assertEqual(profile(spec),"paired")
    def test_general_report_is_not_forced_into_one_photo_per_chapter(self):
        from scripts.editorial_report import validate
        report={"type":"editorial_report","title":"Historical Images",
                "output":"observations.pdf","black_ink":True,
                "summary":"Two approaches to botanical photography",
                "assets":[{"label":"first"},{"label":"second"}],
                "sections":[{"title":"Technique","paragraphs":["Early experiments in photography"]},
                            {"title":"Material","paragraphs":["Historic silver print practices"]}],
                "comparison":{"columns":["Object","Technique"],"rows":[["First","Salted paper"]]}}
        self.assertEqual(profile(report),"editorial_report")
        self.assertIsNone(validate(report))
        report["sections"][0]["paragraphs"]=[]
        with self.assertRaises(ValueError):profile(report)
    def test_text_only_report_renders_offline_and_has_no_source_appendix(self):
        import json
        import tempfile
        from pathlib import Path
        import fitz
        from scripts.editorial_report import publish_report
        spec={"type":"editorial_report","title":"On Measurement",
              "output":"measurement.pdf","black_ink":True,
              "summary":"A compact report assembled without decorative images.",
              "sections":[{"title":"Method",
                           "paragraphs":["Measurement translates observations to quantities."]}]}
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"spec.json"
            path.write_text(json.dumps(spec),encoding="utf-8")
            result=publish_report(path,Path(root)/"out")
            self.assertEqual(len(result["publications"]),2)
            for edition in result["publications"]:
                with fitz.open(Path(root)/"out"/edition["file"]) as pdf:
                    self.assertGreaterEqual(pdf.page_count,1)
                    self.assertEqual(sum(len(p.get_images()) for p in pdf),0)
                    self.assertNotIn("Where the images came from",pdf[0].get_text())
    def test_contextual_photo_mapping_and_validation(self):
        from scripts.editorial_report import validate
        base={"type":"editorial_report","title":"Masonry: structure and use",
              "output":"structure.pdf","figure_placement":"in_context",
              "assets":[{"label":"An aqueduct"},{"label":"A medieval bridge"}],
              "sections":[{"title":"The aqueduct","paragraphs":["Gravity in masonry"],"figure":0},
                          {"title":"The bridge","paragraphs":["Span and trade"],"figure":1}]}
        self.assertIsNone(validate(base))
        invalid=[
            {**base,"sections":[dict(base["sections"][0]),dict(base["sections"][1],figure=0)]},
            {**base,"sections":[dict(base["sections"][0]),dict(base["sections"][1],figure=True)]},
            {**base,"sections":[dict(base["sections"][0]),{"title":"Unillustrated","paragraphs":["Body"]}]},
            {**base,"figure_placement":"unknown"},
            {**base,"figure_placement":"opening_gallery"},
        ]
        for case in invalid:
            with self.subTest(case=repr(case)[:100]),self.assertRaises(ValueError):
                validate(case)

    def test_long_report_and_dense_comparison_flow_across_pages(self):
        import json,tempfile,fitz
        from scripts.editorial_report import publish_report
        # Fixture text is for pagination only: it makes no source claims.
        paragraph=("The record separates an observation from an interpretation. "
                   "A value without its context cannot establish a measurement. ")*4
        spec={"type":"editorial_report","title":"Method and Evidence",
              "output":"methods.pdf","black_ink":True,
              "comparison_position":"after_sections",
              "research_sources":[{"title":"Synthetic test reference","url":"https://example.org/research"}],
              "comparison":{"title":"A repeated-heading table",
                  "columns":["Record","Observation","Context","Decision"],
                  "rows":[[f"Entry {n:02d}","Measured sequence",paragraph[:65],"Review required"] for n in range(19)]},
              "sections":[{"title":f"Chapter {i:02d}",
                           "paragraphs":[paragraph]*5} for i in range(1,9)]}
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"spec.json"
            path.write_text(json.dumps(spec),encoding="utf-8")
            result=publish_report(path,Path(root)/"out")
            self.assertEqual(len(result["publications"]),2)
            self.assertIn("https://example.org/research",(Path(root)/"out"/"research-sources.txt").read_text())
            for item in result["publications"]:
                with fitz.open(Path(root)/"out"/item["file"]) as pdf:
                    self.assertGreaterEqual(pdf.page_count,5)
                    self.assertEqual(len(pdf.get_toc()),8)
                    self.assertTrue(any("A repeated-heading table" in p.get_text() for p in pdf))
                    self.assertEqual(sum(len(page.get_images()) for page in pdf),0)
                    self.assertEqual(sum("Chapter 08" in page.get_text() for page in pdf),1)
                    for page in pdf:
                        self.assertGreater(len(page.get_text().strip()),90)

    def test_sparse_last_page_is_flagged_but_not_rejected(self):
        import tempfile,fitz
        from scripts.publish_request import inspect_pdf
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"two-pages.pdf"
            with fitz.open() as doc:
                first=doc.new_page(); first.insert_text((55,90),"First page text")
                last=doc.new_page(); last.insert_text((55,90),"Short second page")
                doc.save(path)
            record=inspect_pdf(path,Path(tmp),expected_images=0)
            self.assertEqual(record["pages"],2)
            self.assertEqual(record["embedded_images"],0)
            self.assertTrue(any("Last page has low body coverage" in warning["reason"]
                                for warning in record["editorial_review_flags"]))

    def test_visible_image_pages_not_resource_assumptions(self):
        import io,tempfile,fitz
        from PIL import Image
        from scripts.publish_request import inspect_pdf
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"overview-only.pdf"
            raster=io.BytesIO()
            Image.new("RGB",(240,220),(130,160,185)).save(raster,format="PNG")
            with fitz.open() as doc:
                page=doc.new_page()
                page.insert_text((60,88),"Overview with a real embedded picture")
                page.insert_image(fitz.Rect(70,150,350,420),stream=raster.getvalue())
                for n in range(2):
                    page=doc.new_page()
                    page.insert_text((60,88),"Activity page %d without photos" % (n+1))
                doc.save(path)
            audit=inspect_pdf(path,Path(tmp),expected_images=1)
            self.assertEqual(audit["embedded_images"],1)
            self.assertEqual(audit["illustrated_pages"],[1])
            self.assertTrue(any("only on overview page" in f["reason"]
                                for f in audit["editorial_review_flags"]))
            for n in range(1,4):
                self.assertTrue((Path(tmp)/f"overview-only-page-{n:02d}.png").is_file())

    def test_request_workflow_yaml_parses_and_has_live_publication_job(self):
        # Catch malformed YAML before a push generates a failed run with no jobs.
        import yaml
        path = Path(__file__).resolve().parents[1] / ".github/workflows/request.yml"
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertIsInstance(doc, dict)
        events = doc.get("on", doc.get(True, {}))  # PyYAML YAML-1.1 on/True alias
        self.assertIsInstance(events, dict)
        self.assertIn("push", events)
        self.assertIn("workflow_dispatch", events)
        publish = doc.get("jobs", {}).get("publish")
        self.assertIsInstance(publish, dict)
        steps = publish.get("steps", [])
        self.assertTrue(any(step.get("name") == "Publish requested subject"
                            for step in steps if isinstance(step, dict)))
        self.assertTrue(any(step.get("name") == "Return PDFs, source notes, and all rendered page proofs"
                            for step in steps if isinstance(step, dict)))

    def test_publishing_workflow_is_not_corrupted_by_literal_newline_escapes(self):
        # A Dec 2026 edit embedded backslash-n inside YAML step keys, making the
        # publish workflow invalid. GitHub recorded a failure with zero jobs.
        # Detect that regression before another user's PDF request is stranded.
        path = Path(__file__).resolve().parents[1] / ".github/workflows/request.yml"
        content = path.read_text(encoding="utf-8")
        self.assertNotIn(chr(92) + "n", content,
                         "Workflow has escaped newlines instead of real YAML lines")
        for token in ("name: Publish new illustrated PDF requests",
                      "  push:", "    paths:", "  publish:",
                      "      - name: Publish requested subject",
                      "      - name: Return PDFs, source notes, and all rendered page proofs"):
            self.assertIn(token, content)

    def test_rejects_traversal(self):
        for name in ("../requests/a.json","requests/../bad.json",
                     "/tmp/something.json","examples/good.json",
                     "requests/folder/file.json","requests/Aaa.json","requests/a.json"):
            with self.subTest(name=name),self.assertRaises(ValueError):
                request_path(name)
    def test_guide_not_forced_to_essay(self):
        doc={"type":"illustrated_field_guide","title":"Lenses",
             "output":"lenses.pdf","activities":[{"title":"Test"}],
             "assets":[{"label":"a"},{"label":"b"}]}
        self.assertEqual(profile(doc),"field_guide")
    def test_rejects_path_output_and_unsupported_pair_length(self):
        spec={"title":"Lenses","sections":[{"title":"Test","image":{}}],
              "output":"../../bad.pdf"}
        with self.assertRaises(ValueError):profile(spec)
        spec["output"]="good.pdf"
        spec["black_ink"]={}
        spec["sections"]=[{"title":str(i),"image":{}} for i in range(8)]
        self.assertEqual(profile(spec),"paired")
        spec["sections"].append({"title":"ninth","image":{}})
        with self.assertRaises(ValueError):profile(spec)
    @patch("scripts.publish_request.subprocess.run")
    def test_only_changed_requests(self,run):
        run.return_value=MagicMock(stdout="requests/stone-bridge.json\nrequests/letterpress.json\n")
        self.assertEqual(changed_requests("a"*40,"b"*40),
                         ["requests/letterpress.json","requests/stone-bridge.json"])
        self.assertEqual(run.call_args.args[0][:3],["git","diff","--name-only"])
    @patch("scripts.publish_request.subprocess.run")
    def test_invalid_sha_not_executed(self,run):
        with self.assertRaises(ValueError):changed_requests("bad; command")
        run.assert_not_called()

if __name__=="__main__":unittest.main()
