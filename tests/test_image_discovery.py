"""Offline Commons discovery: source-bytes, proofs, fallbacks, and fail-closed behavior."""
import io
import random
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import fitz
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from image_choices import choose_image
from image_discovery import commons_search


def png(seed, size=(350, 380)):
    rng = random.Random(seed)
    im = Image.new("RGB", size)
    data = [(rng.randrange(256), rng.randrange(256), rng.randrange(256))
            for _ in range(size[0] * size[1])]
    im.putdata(data)
    out = io.BytesIO()
    im.save(out, format="PNG")
    return out.getvalue()


class Response:
    def __init__(self, content=None, data=None):
        self.content, self.data = content, data
    def json(self):
        return self.data


class CommonsDiscoveryTests(unittest.TestCase):
    A = "File:Marcel Duchamp, 1917, Fountain.jpg"
    B = "File:Portrait of Stieglitz.png"

    def source(self, url):
        query = parse_qs(urlsplit(url).query)
        if query.get("list") == ["search"]:
            return Response(data={"query":{"search":[
                {"title":self.A}, {"title":"File:vector.svg"}, {"title":self.B},
                {"title":self.A}]}})
        if query.get("prop") == ["imageinfo"]:
            title = query["titles"][0]
            return Response(data={"query":{"pages":{"1":{"imageinfo":[{
                "url":"https://upload.wikimedia.org/" + ("one.png" if title == self.A else "two.png"),
                "extmetadata":{"Artist":{"value":"Museum collection"}}}]}}}})
        if url == "https://upload.wikimedia.org/one.png":
            return Response(content=png(11))
        if url == "https://upload.wikimedia.org/two.png":
            return Response(content=png(17, (420, 430)))
        if url == "https://curated.example/photograph.png":
            return Response(content=png(29, (500, 550)))
        raise AssertionError(url)

    def test_search_filters_non_raster_and_deduplicates(self):
        options, audit = commons_search({"provider":"commons","query":"Fountain Duchamp",
                                         "limit":4},self.source,12)
        self.assertEqual([c["commons_title"] for c in options],[self.A,self.B])
        self.assertEqual(audit["returned"],2)
        self.assertFalse(audit["semantic_match_verified"])
        self.assertIn("srnamespace=6",audit["search_url"])
        self.assertTrue(all(c["source"].startswith("https://commons.wikimedia.org/wiki/File:")
                            for c in options))

    def test_search_expansion_downloads_genuine_bytes_and_makes_proof(self):
        with tempfile.TemporaryDirectory() as folder:
            path, manifest = choose_image({
                "discover":{"provider":"commons","query":"Fountain Duchamp","limit":4},
                "caption":"Photographs to assess", "min_dimension":300
            }, 1, self.source, lambda c:c["url"], folder)
            self.assertTrue(path.is_file())
            self.assertEqual(manifest["source_discovery"]["returned"],2)
            self.assertEqual(len(manifest["candidate_reports"]),2)
            self.assertTrue(manifest["rights_review_required"])
            self.assertFalse(manifest["source_discovery"]["semantic_match_verified"])
            self.assertTrue(manifest["source"].startswith("https://commons.wikimedia.org/wiki/File:"))
            proof = fitz.open(Path(folder) / manifest["review_proof"])
            self.assertEqual(len(proof),1)
            self.assertEqual(len(proof[0].get_links()),2)
            self.assertGreaterEqual(len(proof[0].get_images(full=True)),2)

    def test_unreviewed_discovery_never_inherits_curated_caption_or_credit(self):
        with tempfile.TemporaryDirectory() as folder:
            _, m = choose_image({
                "discover":{"provider":"commons","query":"Duchamp Fountain"},
                "credit":"Not the discovered photographer",
                "caption":"Not a description of all search results"
            },1,self.source,lambda c:None,folder)
            self.assertTrue(m["caption"].startswith("UNVERIFIED Commons result:"))
            self.assertEqual(m["credit"],"Museum collection")
            self.assertNotIn("Not the discovered photographer",m["credit"])

    def test_curated_fallback_survives_discovery_outage(self):
        def offline(url):
            if "list=search" in url:
                raise RuntimeError("provider timed out")
            return self.source(url)
        with tempfile.TemporaryDirectory() as folder:
            _, manifest = choose_image({
                "candidates":[{"url":"https://curated.example/photograph.png"}],
                "discover":{"provider":"commons","query":"Duchamp Fountain"}
            }, 1, offline, lambda c:c["url"], folder)
            self.assertEqual(manifest["selected_candidate"],1)
            self.assertEqual(manifest["source_discovery"]["status"],"unavailable")
            self.assertIn("timed out",manifest["source_discovery"]["error"])

    def test_curated_duplicate_title_not_fetched_twice(self):
        calls=[]
        def getter(url):
            calls.append(url)
            return self.source(url)
        with tempfile.TemporaryDirectory() as folder:
            _, manifest = choose_image({
                "candidates":[{"resolve":"commons","commons_title":self.A,
                               "editorial_priority":5}],
                "discover":{"provider":"commons","query":"Duchamp Fountain","limit":4}
            }, 1, getter, lambda c:None, folder)
            self.assertEqual(len(manifest["candidate_reports"]),2)
            self.assertEqual(manifest["source_discovery"]["added_after_deduplication"],1)
            self.assertEqual(len([url for url in calls if "titles=" in url]),2)

    def test_strict_policy_cannot_approve_search_results_automatically(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(RuntimeError,"reviewed license"):
                choose_image({"discover":{"provider":"commons","query":"Duchamp Fountain"}},
                             1,self.source,lambda c:None,folder,"reviewed_only")

    def test_unreviewed_discovery_cannot_silently_replace_failed_curated_source(self):
        def missing_curated(url):
            if url=="https://curated.example/photograph.png":
                raise RuntimeError("HTTP 429 from curated image host")
            return self.source(url)
        with tempfile.TemporaryDirectory() as folder:
            spec={"candidates":[{"url":"https://curated.example/photograph.png",
                                 "editorial_priority":5}],
                  "discover":{"provider":"commons","query":"Duchamp Fountain","limit":2}}
            with self.assertRaisesRegex(RuntimeError,"refusing silent substitution"):
                choose_image(spec,1,missing_curated,lambda c:c["url"],folder)
            spec["allow_unreviewed_discovery_selection"]=True
            _,meta=choose_image(spec,1,missing_curated,lambda c:c["url"],folder)
            chosen = meta["selected_candidate"] - 1
            self.assertIn(chosen,(1,2))
            self.assertIn("discovery_rank",meta["candidate_reports"][chosen])
            self.assertTrue(meta["rights_review_required"])

    def test_accessible_reader_rejects_unreviewed_discovery_alt_mismatch(self):
        from unittest.mock import patch
        from publish import publication
        meta={"candidate_reports":[{"status":"selected","discovery_rank":1}],
              "source_discovery":{"provider":"commons"},
              "visual_review_verified":False}
        spec={"title":"Unverified reading edition", "accessible_reader":True,
              "sections":[{"title":"Plate","body":"An object.",
                "image":{"alt_text":"An authored description of an unchecked image."}}]}
        with patch("publish.acquire",return_value=(Path("/unused.jpg"),meta)):
            with self.assertRaisesRegex(ValueError,"search-discovered photograph"):
                publication(spec)

    def test_live_verifier_accepts_explicit_logged_search_outage_with_curated_photos(self):
        # The real Commons API can rate-limit text search while a curator's
        # known, safely acquired photograph remains available. The production
        # verifier must reject *undisclosed* outages, but not suppress a valid
        # publication just because the optional shortlist request failed.
        import json
        from unittest.mock import patch
        from scripts.verify_commons_discovery import verify
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pub = root / "edition.pdf"
            proof = root / "proof.pdf"
            import fitz
            def sample_pdf(path, count):
                d=fitz.open()
                p=d.new_page()
                for i in range(count):
                    pix=fitz.Pixmap(fitz.csRGB, fitz.IRect(0,0,20+i,20+i),False)
                    pix.clear_with(127+i)
                    p.insert_image(fitz.Rect(10+i*30,10,30+i*30,30),pixmap=pix)
                    p.insert_link({"kind":fitz.LINK_URI,
                                   "from":fitz.Rect(10+i*30,40,30+i*30,50),
                                   "uri":"https://commons.wikimedia.org/wiki/File:X.jpg"})
                d.save(path)
            sample_pdf(pub,2);sample_pdf(proof,1)
            manifest={"pages":1,"images":[{},{
                "source":"https://commons.wikimedia.org/wiki/File:Duchamp_Fountaine.jpg",
                "selected_candidate":1,
                "rights_review_required":True,"visual_review_verified":False,
                "source_discovery":{"provider":"commons","query":"Duchamp Fountain",
                   "status":"unavailable","semantic_match_verified":False,"error":"HTTP 429"},
                "candidate_reports":[{"status":"selected","sha256":"a"*64}]
            }]}
            mpath=root/"manifest.json"
            mpath.write_text(json.dumps(manifest))
            report=verify(mpath,pub,proof)
            self.assertEqual(report["source_search_status"],"unavailable")
            self.assertEqual(report["source_search_error"],"HTTP 429")
            manifest["images"][1]["source_discovery"].pop("error")
            mpath.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(AssertionError,"provider error"):
                verify(mpath,pub,proof)

    def test_invalid_search_spec_never_silently_ignored_for_curated_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            for bad in ({"provider":"commons","query":"bad"},
                        {"provider":"commons","query":"A long enough query","limit":0},
                        {"provider":"unrecognized","query":"Duchamp Fountain"}):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    choose_image({
                        "candidates":[{"url":"https://curated.example/photograph.png"}],
                        "discover":bad
                    },1,self.source,lambda c:c["url"],folder)

    def test_malformed_search_provider_json_is_a_logged_outage(self):
        def malformed(url):
            if "list=search" in url:return Response(data={"query":{"unexpected":[]}})
            return self.source(url)
        with tempfile.TemporaryDirectory() as folder:
            _,meta=choose_image({
                "candidates":[{"url":"https://curated.example/photograph.png"}],
                "discover":{"provider":"commons","query":"Duchamp Fountain","limit":3}
            },1,malformed,lambda c:c["url"],folder)
            discovery=meta["source_discovery"]
            self.assertEqual(discovery["status"],"unavailable")
            self.assertEqual(discovery["query"],"Duchamp Fountain")
            self.assertEqual(discovery["requested"],3)
            self.assertEqual(discovery["returned"],0)

    def test_bad_search_query_and_empty_provider_are_rejected(self):
        for spec in [{"provider":"commons","query":"no","limit":4},
                     {"provider":"commons","query":"Duchamp Fountain","limit":99},
                     {"provider":"commons","query":"Duchamp Fountain","limit":True},
                     {"provider":"other","query":"Duchamp Fountain"}]:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                commons_search(spec,self.source,5)
        with self.assertRaisesRegex(RuntimeError,"no curated fallback"):
            choose_image({"discover":{"provider":"commons","query":"Duchamp Fountain"}},
                         1,lambda url: (_ for _ in ()).throw(RuntimeError("outage")),
                         lambda c:None,tempfile.mkdtemp())


if __name__=="__main__":
    unittest.main()
