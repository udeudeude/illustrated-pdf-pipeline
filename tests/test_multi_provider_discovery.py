"""Two independent photo-catalog searches with no silent source substitution.

These tests use actual decoded raster bytes and inspect generated review PDFs.
Provider outages are simulated deliberately; no outside network is required.
"""
import io
import random
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import fitz
from PIL import Image

from image_choices import choose_image


class Response:
    def __init__(self, data=None, content=b""):
        self.data, self.content = data, content
    def json(self):
        return self.data


def photograph(seed):
    rng = random.Random(seed)
    image = Image.new("RGB", (390, 355))
    image.putdata([(rng.randrange(256), rng.randrange(256), rng.randrange(256))
                   for _ in range(390 * 355)])
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


class MultiProviderTests(unittest.TestCase):
    curated = "https://curated.example/examined.png"
    catalog = "https://www.loc.gov/item/2026000001/"
    archive_bytes = "https://cdn.loc.gov/service/pnp/test/full/pict.jpg"
    commons_title = "File:An archival study photograph.jpg"
    commons_bytes = "https://upload.wikimedia.org/archive.png"

    def setUp(self):
        self.calls = []
        self.assets = {self.curated: photograph(17),
                       self.archive_bytes: photograph(33),
                       self.commons_bytes: photograph(71)}

    def get(self, url):
        self.calls.append(url)
        params = parse_qs(urlsplit(url).query)
        if "commons.wikimedia.org/w/api.php" in url:
            if params.get("list") == ["search"]:
                return Response({"query":{"search":[{"title":self.commons_title}]}})
            if params.get("prop") == ["imageinfo"]:
                return Response({"query":{"pages":{"5":{"imageinfo":[{
                    "url":self.commons_bytes,
                    "extmetadata":{"Artist":{"value":"A named author"}}}]}}}})
        if "www.loc.gov/photos/" in url:
            return Response({"results":[{
                "id":self.catalog,
                "title":"An archival photograph",
                "original_format":["photograph"],
                "image_url":[self.archive_bytes],
                "creator":["A catalog photographer"],
                "rights_advisory":"Undetermined rights",
                "date":"1936"
            }]})
        if url in self.assets:
            return Response(content=self.assets[url])
        raise AssertionError("Unexpected remote URL " + url)

    def spec(self, curated=True):
        image = {"discover":[
            {"provider":"commons","query":"historic archival photography","limit":2},
            {"provider":"loc","query":"historic archival photography","limit":2}]}
        if curated:
            image["candidates"] = [
                {"resolve":"direct","url":self.curated, "source":self.curated,
                 "editorial_priority":5, "credit":"Curator",
                 "caption":"A separately inspected photograph"}]
        return image

    def test_two_providers_yield_distinct_real_photographs_and_provenance(self):
        with tempfile.TemporaryDirectory() as folder:
            path, result = choose_image(self.spec(), 1, self.get,
                                        lambda c:c["url"], folder)
            self.assertTrue(path.is_file())
            audit = result["source_discovery"]
            self.assertEqual(audit["provider"], "multi")
            self.assertEqual(audit["status"], "shortlist")
            self.assertEqual(audit["added_after_deduplication"], 2)
            self.assertEqual([x["provider"] for x in audit["providers"]],
                             ["commons", "loc"])
            self.assertEqual([x["status"] for x in audit["providers"]],
                             ["shortlist", "shortlist"])
            self.assertEqual(result["selected_candidate"], 1)
            self.assertEqual(result["source"], self.curated)
            self.assertEqual([x.get("discovery_provider") for x in
                              result["candidate_reports"]], [None,"commons","loc"])
            with fitz.open(Path(folder)/result["review_proof"]) as proof:
                images = {im[0] for page in proof for im in page.get_images(full=True)}
                links = [l.get("uri") for page in proof for l in page.get_links()]
                self.assertGreaterEqual(len(images), 3)
                self.assertIn(self.catalog, links)
                self.assertTrue(any("commons.wikimedia.org" in (s or "") for s in links))

    def test_outage_is_logged_without_hiding_second_provider(self):
        def partial(url):
            if "commons.wikimedia.org/w/api.php" in url and "list=search" in url:
                raise RuntimeError("HTTP 429 during Commons search")
            return self.get(url)
        with tempfile.TemporaryDirectory() as folder:
            _, result = choose_image(self.spec(), 1, partial, lambda c:c["url"], folder)
            audit = result["source_discovery"]
            self.assertEqual(audit["status"], "partial")
            self.assertEqual([x["status"] for x in audit["providers"]],
                             ["unavailable","shortlist"])
            self.assertIn("429",audit["providers"][0]["error"])
            self.assertEqual(audit["added_after_deduplication"],1)
            self.assertEqual(result["selected_candidate"],1)

    def test_both_outages_require_curated_fallback(self):
        def unavailable(url):
            if "commons.wikimedia.org/w/api.php" in url or "www.loc.gov/photos/" in url:
                raise RuntimeError("provider inaccessible")
            return self.get(url)
        with tempfile.TemporaryDirectory() as folder:
            _, result = choose_image(self.spec(), 1, unavailable,
                                     lambda c:c["url"], folder)
            self.assertEqual(result["source_discovery"]["status"],"unavailable")
            self.assertEqual(len(result["candidate_reports"]),1)
            self.assertEqual(result["source"],self.curated)
            with self.assertRaisesRegex(RuntimeError,
                                         "discovery unavailable with no curated fallback"):
                choose_image(self.spec(curated=False), 2, unavailable,
                             lambda c:c["url"], folder)

    def test_invalid_second_provider_is_rejected_before_any_network(self):
        for invalid in (
            {"provider":"not-a-provider","query":"historic archive"},
            {"provider":"loc","query":"x"},
            {"provider":"loc","query":"historic archive","limit":100},
            {"provider":"commons","query":"duplicate archive"}
        ):
            spec = self.spec()
            spec["discover"][1] = invalid
            self.calls.clear()
            with self.assertRaises(ValueError):
                choose_image(spec,1,self.get,lambda c:c["url"],".")
            self.assertEqual(self.calls, [])

    def test_search_cannot_displace_curated_figure_without_review(self):
        spec = self.spec()
        spec["candidates"][0]["editorial_priority"] = -5
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(RuntimeError,"refusing silent substitution"):
                choose_image(spec,1,self.get,lambda c:c["url"],folder)


    def test_empty_search_and_outage_do_not_claim_partially_successful_discovery(self):
        def empty_or_down(url):
            if "commons.wikimedia.org/w/api.php" in url and "list=search" in url:
                raise RuntimeError("Malformed Commons provider reply")
            if "www.loc.gov/photos/" in url:
                return Response({"results":[]})
            return self.get(url)
        with tempfile.TemporaryDirectory() as folder:
            _, result = choose_image(self.spec(), 1, empty_or_down,
                                     lambda c:c["url"], folder)
            audit = result["source_discovery"]
            self.assertEqual(audit["status"], "no_supported_raster_results")
            self.assertEqual(audit["added_after_deduplication"], 0)
            self.assertEqual([x["status"] for x in audit["providers"]],
                             ["unavailable","no_supported_raster_results"])
            self.assertEqual(result["source"], self.curated)



if __name__ == "__main__":
    unittest.main()
