"""Network-free tests for the real publication HTTP transport."""
import pathlib
import sys
import unittest

import requests
import socket
import urllib3
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from source_transport import (get_https, validate_source_url, secure_source_session,
                              PublicHTTPSAdapter, PublicHTTPSPool,
                              PublicHTTPSConnection)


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


    def test_real_session_installs_public_only_adapter_without_proxy_env(self):
        session = requests.Session()
        self.assertTrue(session.trust_env)
        secure_source_session(session)
        self.assertFalse(session.trust_env)
        adapter = session.get_adapter("https://example.org/image")
        self.assertIsInstance(adapter, PublicHTTPSAdapter)
        self.assertIs(adapter.poolmanager.pool_classes_by_scheme["https"], PublicHTTPSPool)
        self.assertIs(PublicHTTPSPool.ConnectionCls, PublicHTTPSConnection)
        secure_source_session(session)
        self.assertIs(adapter, session.get_adapter("https://example.org/image"))
        session.close()

    def test_proxy_configuration_is_rejected_not_silently_used(self):
        session = requests.Session()
        session.proxies["https"] = "http://127.0.0.1:8888"
        with self.assertRaisesRegex(ValueError, "Proxy"):
            secure_source_session(session)
        session.close()

    def test_resolver_answer_pinned_to_numeric_dial_without_second_hostname_lookup(self):
        connection = PublicHTTPSConnection(host="cdn.example.org", port=443, timeout=2)
        safe_answer = [(socket.AF_INET, socket.SOCK_STREAM, 6, "",
                        ("8.8.8.8", 443))]
        with patch("source_transport.socket.getaddrinfo",
                   return_value=safe_answer) as lookup, patch(
                   "source_transport.urllib3.util.connection.create_connection",
                   return_value=object()) as dial:
            connection._new_conn()
        lookup.assert_called_once_with("cdn.example.org", 443,
                                       type=socket.SOCK_STREAM)
        self.assertEqual(dial.call_args.args[0], ("8.8.8.8", 443))
        self.assertNotEqual(dial.call_args.args[0][0], connection.host)

    def test_dns_rebinding_to_private_address_fails_before_dial(self):
        connection = PublicHTTPSConnection(host="cdn.example.org", port=443)
        for addresses in (
            ["127.0.0.1"], ["10.0.0.9"],
            ["169.254.169.254"], ["192.168.1.2"],
            ["8.8.8.8", "127.0.0.1"],
            ["8.8.8.8", "169.254.169.254"],
        ):
            answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, 443))
                       for a in addresses]
            with self.subTest(addresses=addresses), patch(
                    "source_transport.socket.getaddrinfo",
                    return_value=answers), patch(
                    "source_transport.urllib3.util.connection.create_connection") as dial:
                with self.assertRaisesRegex(urllib3.exceptions.NewConnectionError,
                                            "non-public"):
                    connection._new_conn()
                dial.assert_not_called()

    def test_ipv6_global_allowed_and_ipv6_private_denied(self):
        connection = PublicHTTPSConnection(host="images.example.org", port=443)
        for address, accepted in (("2001:4860:4860::8888", True),
                                  ("::1", False), ("fd00::5", False),
                                  ("fe80::1", False)):
            answers = [(socket.AF_INET6, socket.SOCK_STREAM, 6, "",
                        (address, 443, 0, 0))]
            with self.subTest(address=address), patch(
                    "source_transport.socket.getaddrinfo",
                    return_value=answers), patch(
                    "source_transport.urllib3.util.connection.create_connection",
                    return_value=object()) as dial:
                if accepted:
                    connection._new_conn()
                    self.assertEqual(dial.call_args.args[0], (address, 443))
                else:
                    with self.assertRaises(urllib3.exceptions.NewConnectionError):
                        connection._new_conn()
                    dial.assert_not_called()

    def test_empty_and_failed_dns_fail_closed(self):
        connection = PublicHTTPSConnection(host="cdn.example.org", port=443)
        for answer in ([], OSError("DNS unavailable")):
            with patch("source_transport.socket.getaddrinfo",
                       side_effect=answer if isinstance(answer, Exception) else None,
                       return_value=answer if isinstance(answer, list) else None), patch(
                       "source_transport.urllib3.util.connection.create_connection") as dial:
                with self.assertRaises(urllib3.exceptions.NewConnectionError):
                    connection._new_conn()
                dial.assert_not_called()

    def test_safe_ip_failover_preserves_pin_and_original_host(self):
        connection = PublicHTTPSConnection(host="images.example.org", port=443)
        answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))
                   for ip in ("8.8.8.8", "1.1.1.1")]
        with patch("source_transport.socket.getaddrinfo",
                   return_value=answers), patch(
                   "source_transport.urllib3.util.connection.create_connection",
                   side_effect=[OSError("first failed"), "second socket"]) as dial:
            self.assertEqual(connection._new_conn(), "second socket")
        self.assertEqual([c.args[0][0] for c in dial.call_args_list],
                         ["8.8.8.8", "1.1.1.1"])
        self.assertEqual(connection.host, "images.example.org")

