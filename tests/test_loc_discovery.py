"""Library of Congress live-host integration contract, tested without network."""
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
from image_discovery import discover_images, loc_search, _loc_image
from image_choices import choose_image


def png(seed, size=(410, 380)):
    rng = random.Random(seed)
    image = Image.new("RGB", size)
    image.putdata([(rng.randrange(256), rng.randrange(256), rng.randrange(256))
                   for _ in range(size[0] * size[1])])
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


class Reply:
    def __init__(self, data=None, content=b""):
        self.data, self.content = data, content

    def json(self):
        return self.data


class ArchiveSearchTests(unittest.TestCase):
    API = "https://www.loc.gov/photos/"
    A = "https://www.loc.gov/item/2017654321/"
    B = "https://www.loc.gov/item/2017123456/"

    def getter(self, url):
        if url.startswith(self.API):
            query = parse_qs(urlsplit(url).query)
            assert query.get("fo") == ["json"]
            assert query.get("at") == ["results"]
            assert query.get("c") in (["2"], ["3"], ["4"], ["5"], ["6"])
            return Reply(data={"results": [
                {"id": self.A, "title": "Original bridge photographic print",
                 "original_format": ["photo, print, drawing"],
                 "creator": ["Photographer One"], "date": "1936",
                 "rights_advisory": "Rights status has NOT been verified",
                 "image_url": ["//cdn.loc.gov/bridge_150px.jpg",
                               "//cdn.loc.gov/bridge.jpg#h=900&w=1100"]},
                {"id": self.B, "title": "Portrait in a library",
                 "original_format": ["photo, print, drawing"],
                 "creator": ["Photographer Two"], "rights_and_access": "Ask archive for permission",
                 "image_url": ["https://cdn.loc.gov/portrait.jpg"]},
                {"id": "https://www.loc.gov/blog/", "title": "Web page",
                 "original_format": ["web page"],
                 "image_url": ["https://cdn.loc.gov/not-an-item.jpg"]},
                {"id": self.A, "title": "Duplicated bridge record",
                 "image_url": ["https://cdn.loc.gov/bridge.jpg"]}
            ]})
        if url == "https://cdn.loc.gov/bridge.jpg":
            return Reply(content=png(17, (440, 395)))
        if url == "https://cdn.loc.gov/portrait.jpg":
            return Reply(content=png(97, (490, 400)))
        if url == "https://curated.example/other.png":
            return Reply(content=png(200))
        raise AssertionError("Unexpected url: " + url)

    def test_archive_search_original_catalog_and_rights_are_not_a_license(self):
        found, audit = loc_search({"provider": "loc", "query": "historic bridges",
                                   "limit": 3}, self.getter, 6)
        self.assertEqual(len(found), 2)
        self.assertEqual(found[0]["url"], "https://cdn.loc.gov/bridge.jpg")
        self.assertEqual(found[0]["source"], self.A)
        self.assertEqual(found[0]["credit"], "Photographer One")
        self.assertIn("UNVERIFIED", found[0]["caption"])
        self.assertIn("NOT been verified", found[0]["archive_rights_advisory"])
        self.assertNotIn("license", found[0])
        self.assertEqual(audit["returned"], 2)
        self.assertEqual(audit["records"][1]["record_url"], self.B)
        self.assertFalse(audit["semantic_match_verified"])
        self.assertFalse(audit["rights_clearance_certified"])

    def test_real_byte_processing_comparison_and_catalog_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            path, manifest = choose_image(
                {"discover": {"provider": "loc", "query": "historic bridges",
                               "limit": 3}, "min_dimension": 300},
                1, self.getter, lambda c:c["url"], folder)
            self.assertTrue(path.is_file())
            self.assertEqual(manifest["source_discovery"]["provider"], "loc")
            self.assertEqual(manifest["source_discovery"]["returned"], 2)
            self.assertEqual(len(manifest["candidate_reports"]), 2)
            self.assertTrue(manifest["rights_review_required"])
            self.assertFalse(manifest["rights_reviewed"])
            self.assertIn("UNVERIFIED", manifest["caption"])
            self.assertIn("rights_advisory", manifest["archive_record"])
            self.assertEqual(manifest["license"], "")
            with fitz.open(Path(folder) / manifest["review_proof"]) as proof:
                self.assertGreaterEqual(len({x[0] for p in proof
                                             for x in p.get_images(full=True)}), 2)
                links = [link.get("uri") for page in proof for link in page.get_links()]
                self.assertEqual(len(links), 2)
                self.assertEqual(set(links), {self.A, self.B})
                self.assertIn("UNVERIFIED", proof[0].get_text())

    def test_archival_search_does_not_inherit_misleading_parent_creator_or_caption(self):
        with tempfile.TemporaryDirectory() as folder:
            _, meta = choose_image({
                "credit": "A person unrelated to the search",
                "caption": "This exact photo is assured to be Dorothea Lange",
                "discover": {"provider": "loc", "query": "historic bridges"}
            }, 1, self.getter, lambda c:c["url"], folder)
            self.assertTrue(meta["caption"].startswith("UNVERIFIED Library of Congress"))
            self.assertIn(meta["credit"], ("Photographer One", "Photographer Two"))
            self.assertNotIn("unrelated", meta["credit"])
            self.assertIn("rights_advisory", meta["archive_record"])
            self.assertFalse(meta["rights_evidence"]["evidence_record_complete"])

    def test_curated_source_cannot_be_silently_replaced_by_archive_hit(self):
        with tempfile.TemporaryDirectory() as folder:
            item = {"candidates": [{"url": "https://curated.example/other.png",
                                     "editorial_priority": 5}],
                    "discover": {"provider": "loc", "query": "historic bridges",
                                 "limit": 3}}
            _, meta = choose_image(item, 1, self.getter, lambda c:c["url"], folder)
            self.assertEqual(meta["source_discovery"]["added_after_deduplication"], 2)
            self.assertEqual(meta["selected_candidate"], 1)
            self.assertTrue(meta["rights_review_required"])
            self.assertEqual(len(meta["candidate_reports"]), 3)

    def test_curated_failure_rejects_unreviewed_archive_substitute(self):
        def getter(url):
            if url == "https://curated.example/other.png":
                raise RuntimeError("curated source unavailable")
            return self.getter(url)
        with tempfile.TemporaryDirectory() as folder:
            item = {"candidates": [{"url": "https://curated.example/other.png"}],
                    "discover": {"provider": "loc", "query": "historic bridges"}}
            with self.assertRaisesRegex(RuntimeError, "refusing silent substitution"):
                choose_image(item, 1, getter, lambda c:c["url"], folder)

    def test_strict_policy_never_grants_rights_from_archive_advisory(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(RuntimeError, "reviewed license"):
                choose_image({"discover": {"provider": "loc", "query": "historic bridges"}},
                             1, self.getter, lambda c:c["url"], folder, "reviewed_only")

    def test_provider_outage_remains_explicit_with_curated_fallback(self):
        def offline(url):
            if url.startswith(self.API):
                raise RuntimeError("Library archive timeout")
            return self.getter(url)
        with tempfile.TemporaryDirectory() as folder:
            _, meta = choose_image(
                {"candidates": [{"url": "https://curated.example/other.png"}],
                 "discover": {"provider": "loc", "query": "historic bridges"}},
                1, offline, lambda c:c["url"], folder)
            record = meta["source_discovery"]
            self.assertEqual(record["provider"], "loc")
            self.assertEqual(record["status"], "unavailable")
            self.assertIn("timeout", record["error"])

    def test_bad_provider_and_bad_queries_fail_before_any_download(self):
        for invalid in (
            {"provider": "loc", "query": "no"},
            {"provider": "loc", "query": "historic bridges", "limit": True},
            {"provider": "loc", "query": "historic bridges", "limit": 7},
            {"provider": "other", "query": "historic bridges"},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    discover_images(invalid, lambda url:None, 6)

    def test_malformed_response_is_outage_not_empty_success(self):
        with self.assertRaisesRegex(RuntimeError, "malformed"):
            loc_search({"provider": "loc", "query": "historic bridges"},
                       lambda url:Reply(data={"unexpected": []}), 6)

    def test_catalog_image_url_must_be_archive_hosted_raster(self):
        for invalid in ("http://cdn.loc.gov/bridge.jpg",
                        "https://example.org/stolen.jpg",
                        "//cdn.loc.gov/very-small.gif",
                        "https://cdn.loc.gov/photo.jpg.evil",
                        "https://user@cdn.loc.gov/photo.jpg",
                        "https://cdn.loc.gov:444/photo.jpg",
                        "https://cdn.loc.gov:bad/photo.jpg",
                        "https://cdn.loc.gov/photo.svg"):
            with self.subTest(url=invalid):
                self.assertEqual(_loc_image(invalid), "")
        self.assertEqual(_loc_image("//cdn.loc.gov/photo.jpg#h=900&w=1000"),
                         "https://cdn.loc.gov/photo.jpg")

    def test_visual_proof_places_real_photographs_before_rejected_placeholder(self):
        from candidate_proof import render_candidate_proof
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "proof.pdf"
            reports = [
                {"candidate": 1, "status": "rejected",
                 "reason": "Low resolution source"},
                {"candidate": 2, "status": "not_selected", "width": 400, "height": 400},
                {"candidate": 3, "status": "not_selected", "width": 450, "height": 400},
                {"candidate": 4, "status": "selected", "width": 500, "height": 400}
            ]
            images = {i: Image.open(io.BytesIO(png(i * 19))) for i in (2, 3, 4)}
            metadata = {i: {"caption": "Research candidate %s" % i,
                            "source": "https://www.loc.gov/item/100%02d/" % i}
                        for i in range(1, 5)}
            render_candidate_proof(path, reports, images, metadata, 4, "Test photos")
            with fitz.open(path) as pdf:
                self.assertEqual(pdf.page_count, 2)
                self.assertEqual(len({im[0] for im in pdf[0].get_images(full=True)}), 2)
                self.assertEqual(len({im[0] for im in pdf[1].get_images(full=True)}), 1)
                self.assertEqual(sum(len(p.get_links()) for p in pdf), 4)
                self.assertIn("SOURCE EXCLUDED", pdf[1].get_text())
                self.assertIn("Low resolution", pdf[1].get_text())
                self.assertNotIn("SOURCE EXCLUDED", pdf[0].get_text())

    def test_archive_proof_does_not_truncate_long_title_with_repeated_warning(self):
        from candidate_proof import render_candidate_proof
        title = ("Destitute pea pickers in California. Mother of seven children. "
                 "Age thirty-two. Nipomo, California")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "long_title.pdf"
            reports = [{"candidate": 1, "status": "selected", "discovery_rank": 1,
                        "width": 821, "height": 1024, "license": ""}]
            images = {1: Image.open(io.BytesIO(png(75, (410, 510))))}
            info = {1: {"source": self.A,
                        "caption": "UNVERIFIED Library of Congress catalog result: " + title,
                        "note": "Independently confirm original photograph and rights."}}
            render_candidate_proof(path, reports, images, info, 1,
                                   "Lange archive", required_source=self.A)
            with fitz.open(path) as proof:
                text = " ".join(proof[0].get_text().split())
                for fragment in ("Destitute pea pickers in California",
                                 "Mother of seven children",
                                 "Age thirty-two. Nipomo, California",
                                 "EDITOR-REQUIRED / UNVERIFIED"):
                    self.assertIn(fragment, text)
                self.assertNotIn("UNVERIFIED Library of Congress catalog result:", text)
                for block in proof[0].get_text("dict")["blocks"]:
                    for line in block.get("lines", []):
                        for span in line["spans"]:
                            self.assertGreaterEqual(span["bbox"][0], 0)
                            self.assertLessEqual(span["bbox"][2], proof[0].rect.width)

    def test_duplicate_curated_url_does_not_create_duplicate_archive_candidate(self):
        with tempfile.TemporaryDirectory() as folder:
            _, meta = choose_image(
                {"candidates": [{"url": "https://cdn.loc.gov/bridge.jpg",
                                     "editorial_priority": 5}],
                 "discover": {"provider": "loc", "query": "historic bridges", "limit": 3}},
                1, self.getter, lambda c:c["url"], folder)
            self.assertEqual(len(meta["candidate_reports"]), 2)
            self.assertEqual(meta["source_discovery"]["added_after_deduplication"], 1)


    def test_required_catalog_source_beats_larger_mechanical_alternative(self):
        # B has more pixels, but the editor explicitly requested catalog item A.
        with tempfile.TemporaryDirectory() as folder:
            _, automatic = choose_image(
                {"discover": {"provider": "loc", "query": "historic bridges"}},
                1, self.getter, lambda c: c["url"], folder)
            self.assertEqual(automatic["source"], self.B)
            _, selected = choose_image(
                {"discover": {"provider": "loc", "query": "historic bridges"},
                 "required_source": self.A},
                2, self.getter, lambda c: c["url"], folder)
            self.assertEqual(selected["selected_candidate"], 1)
            self.assertEqual(selected["source"], self.A)
            self.assertEqual(selected["required_source"], self.A)
            self.assertTrue(selected["source_identity_match"])
            self.assertFalse(selected["source_identity_is_visual_verification"])
            self.assertFalse(selected["visual_review_verified"])
            self.assertEqual(selected["candidate_reports"][0]["selection_basis"],
                             "required_source_match")
            self.assertIn("not automatically verified", selected["selection_method"])
            with fitz.open(Path(folder) / selected["review_proof"]) as proof:
                self.assertIn("EDITOR-REQUIRED / UNVERIFIED", proof[0].get_text())
                self.assertEqual({uri.get("uri") for page in proof
                                  for uri in page.get_links()}, {self.A, self.B})
                self.assertEqual(len({im[0] for page in proof
                                      for im in page.get_images(full=True)}), 2)

    def test_explicit_required_discovered_archive_source_overrides_curated_alternate(self):
        with tempfile.TemporaryDirectory() as folder:
            _, selected = choose_image({
                "candidates": [{"url": "https://curated.example/other.png",
                                "editorial_priority": 5}],
                "discover": {"provider": "loc", "query": "historic bridges"},
                "required_source": self.A
            }, 1, self.getter, lambda c: c["url"], folder)
            self.assertEqual(selected["source"], self.A)
            self.assertEqual(selected["selected_candidate"], 2)
            self.assertFalse(selected["visual_review_verified"])
            self.assertTrue(selected["rights_review_required"])
            self.assertEqual(len(selected["candidate_reports"]), 3)

    def test_required_source_missing_does_not_fall_back_to_other_photograph(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(RuntimeError,
                                        "Required editorial source unavailable"):
                choose_image(
                    {"discover": {"provider": "loc", "query": "historic bridges"},
                     "required_source": "https://www.loc.gov/item/never-returned/"},
                    1, self.getter, lambda c: c["url"], folder)

    def test_required_source_download_failure_fails_closed(self):
        def with_missing_original(url):
            if url == "https://cdn.loc.gov/bridge.jpg":
                raise RuntimeError("archive derivative inaccessible")
            return self.getter(url)
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(RuntimeError,
                                        "refusing an alternate image"):
                choose_image(
                    {"discover": {"provider": "loc", "query": "historic bridges"},
                     "required_source": self.A},
                    1, with_missing_original, lambda c: c["url"], folder)

    def test_required_source_url_rejected_before_remote_work(self):
        bad = ["http://www.loc.gov/item/2017654321/",
               "https://user@www.loc.gov/item/2017654321/",
               "https://www.loc.gov:bad/item/2017654321/",
               "https://www.loc.gov/item/2017654321/#fake",
               " https://www.loc.gov/item/2017654321/", 52]
        for source in bad:
            with self.subTest(source=source):
                with self.assertRaisesRegex(ValueError, "required_source"):
                    choose_image({"required_source": source,
                                  "discover": {"provider": "loc",
                                               "query": "historic bridges"}},
                                 1, lambda _: self.fail("should reject before network"),
                                 lambda c: c["url"], "/tmp/unused")


if __name__ == "__main__":
    unittest.main()
