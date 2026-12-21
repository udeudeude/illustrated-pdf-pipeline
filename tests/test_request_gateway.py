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
