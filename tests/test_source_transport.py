"""Network-free tests for the real publication HTTP transport."""
import pathlib
import sys
import unittest

import requests

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from source_transport import get_https, validate_source_url


class FakeResponse:
    def __init__(self, status=200, parts=(), headers=None):
        self.status_code = status
        self.headers = headers or {}
        self.parts = list(parts)
        self.closed = False
    def iter_content(self, chunk_size=65536):
        yield from self.parts
    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)
    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if not self.responses:
            raise AssertionError("unexpected network request")
        reply = self.responses.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class TransportTests(unittest.TestCase):
    def test_public_source_accepted(self):
        url = "https://commons.wikimedia.org/w/api.php?action=query&format=json"
        self.assertEqual(validate_source_url(url), url)
        self.assertEqual(validate_source_url("https://upload.wikimedia.org/abc.jpg"), "https://upload.wikimedia.org/abc.jpg")

    def test_unsafe_sources_rejected_before_network(self):
        urls = ["http://example.org/image.jpg", "file:///etc/passwd",
                "https://localhost/a", "https://printer.local/a",
                "https://192.168.0.1/image.jpg", "https://127.0.0.1/a",
                "https://[::1]/a", "https://169.254.169.254/metadata",
                "https://public.example.org:8443/a",
                "https://user:password@example.org/a", "https://singlelabel/a"]
        for url in urls:
            with self.subTest(url=url):
                session = FakeSession([])
                with self.assertRaises(ValueError):
                    get_https(session, url)
                self.assertEqual(session.calls, [])

    def test_normal_download_returns_buffered_request(self):
        response = FakeResponse(parts=[b"first", b"second"])
        session = FakeSession([response])
        actual = get_https(session, "https://images.example.org/a.png")
        self.assertEqual(actual._content, b"firstsecond")
        self.assertTrue(actual._content_consumed)
        self.assertTrue(response.closed)
        self.assertFalse(session.calls[0][1]["allow_redirects"])
        self.assertTrue(session.calls[0][1]["stream"])

    def test_real_requests_response_remains_json_and_text_compatible(self):
        response = requests.Response()
        response.status_code = 200
        response.headers["Content-Type"] = "application/json"
        response.iter_content = lambda chunk_size: iter([b'{"ok":true,"n":2}'])
        response.close = lambda: None
        out = get_https(FakeSession([response]), "https://api.example.org/data")
        self.assertEqual(out.json(), {"ok": True, "n": 2})
        self.assertIn('"n":2', out.text)

    def test_relative_redirect_works_and_is_checked(self):
        first = FakeResponse(status=302, headers={"Location": "/full.jpg"})
        second = FakeResponse(parts=[b"photo"])
        session = FakeSession([first, second])
        result = get_https(session, "https://host.example.org/thumb.jpg")
        self.assertEqual(result._content, b"photo")
        self.assertEqual([x[0] for x in session.calls],
                         ["https://host.example.org/thumb.jpg",
                          "https://host.example.org/full.jpg"])
        self.assertTrue(first.closed and second.closed)

    def test_redirect_to_private_or_http_is_never_fetched(self):
        for destination in ("http://host.example.org/a",
                            "https://127.0.0.1/a",
                            "https://localhost/a"):
            with self.subTest(destination=destination):
                session = FakeSession([FakeResponse(302, headers={"Location": destination})])
                with self.assertRaises(ValueError):
                    get_https(session, "https://public.example.org/a")
                self.assertEqual(len(session.calls), 1)

    def test_redirect_loop_and_limit_fail_closed(self):
        s = FakeSession([FakeResponse(301, headers={"Location": "/a"})])
        with self.assertRaisesRegex(ValueError, "loop"):
            get_https(s, "https://public.example.org/a")
        self.assertEqual(len(s.calls), 1)
        s = FakeSession([FakeResponse(302, headers={"Location": f"/{i+1}"}) for i in range(6)])
        with self.assertRaisesRegex(ValueError, "Too many"):
            get_https(s, "https://public.example.org/0")
        self.assertEqual(len(s.calls), 6)

    def test_oversized_declared_and_streamed_bodies_rejected(self):
        for response in (
            FakeResponse(parts=[b"x"], headers={"Content-Length": "999999"}),
            FakeResponse(parts=[b"a" * 160, b"b" * 160]),
        ):
            session = FakeSession([response])
            with self.assertRaisesRegex(ValueError, "size limit"):
                get_https(session, "https://public.example.org/oversized", max_bytes=256)
            self.assertTrue(response.closed)
            self.assertEqual(len(session.calls), 1)

    def test_404_does_not_retry_503_does(self):
        s = FakeSession([FakeResponse(status=404)])
        with self.assertRaisesRegex(RuntimeError, "HTTP 404"):
            get_https(s, "https://public.example.org/nope", attempts=3, sleep=lambda _: None)
        self.assertEqual(len(s.calls), 1)
        s = FakeSession([FakeResponse(status=503), FakeResponse(parts=[b"restored"])])
        result = get_https(s, "https://public.example.org/retry", sleep=lambda _: None)
        self.assertEqual(result._content, b"restored")
        self.assertEqual(len(s.calls), 2)

    def test_transport_error_retries_only_up_to_limit(self):
        s = FakeSession([requests.Timeout("timeout"), FakeResponse(parts=[b"ok"])])
        self.assertEqual(get_https(s, "https://public.example.org/a",
                                   sleep=lambda _: None)._content, b"ok")
        self.assertEqual(len(s.calls), 2)
