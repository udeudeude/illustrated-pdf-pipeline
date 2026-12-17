"""Bounded HTTPS acquisition for publication sources.

Protect network-enabled builders against accidental oversized downloads,
URL downgrades, hostile redirects, proxy bypass and DNS rebinding. This
validates each requested URL and the resolved addresses at connection time.
It is not a substitute for an isolated publication runner.
"""
import ipaddress
import time
from urllib.parse import urljoin, urlsplit

import requests

import socket
import urllib3

class PublicHTTPSConnection(urllib3.connection.HTTPSConnection):
    """Resolve once and connect only to the validated numeric address.

    This preserves the original hostname for TLS SNI/certificate checks. Both
    IPv4 and IPv6 answers must be public; mixed answers fail closed.
    """
    def _new_conn(self):
        try:
            answers = socket.getaddrinfo(self._dns_host, self.port,
                                        type=socket.SOCK_STREAM)
        except OSError as exc:
            raise urllib3.exceptions.NewConnectionError(
                self, f"Source DNS lookup failed: {exc}") from exc
        if not answers:
            raise urllib3.exceptions.NewConnectionError(
                self, "Source DNS returned no addresses")
        for _, _, _, _, sockaddr in answers:
            address = sockaddr[0]
            try:
                public = "%" not in address and ipaddress.ip_address(address).is_global
            except ValueError:
                public = False
            if not public:
                raise urllib3.exceptions.NewConnectionError(
                    self, "Source DNS returned a non-public address")
        last_error = None
        for _, _, _, _, sockaddr in answers:
            try:
                # The lower-level client can resolve this literal IP again,
                # but cannot be redirected by a changing hostname record.
                return urllib3.util.connection.create_connection(
                    (sockaddr[0], self.port), self.timeout,
                    source_address=self.source_address,
                    socket_options=self.socket_options)
            except OSError as exc:
                last_error = exc
        raise urllib3.exceptions.NewConnectionError(
            self, f"Unable to connect to public source: {last_error}")


class PublicHTTPSPool(urllib3.connectionpool.HTTPSConnectionPool):
    ConnectionCls = PublicHTTPSConnection


class PublicHTTPSAdapter(requests.adapters.HTTPAdapter):
    """Per-session pool guard, not a process-wide urllib3 monkeypatch."""
    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = dict(
            self.poolmanager.pool_classes_by_scheme)
        self.poolmanager.pool_classes_by_scheme["https"] = PublicHTTPSPool


def secure_source_session(session):
    """Disable proxy DNS bypass and install a connect-time address guard.

    In-memory test doubles are intentionally unchanged. Real publication
    traffic uses requests.Session and is never permitted to use proxies.
    """
    if isinstance(session, requests.Session):
        if session.proxies:
            raise ValueError("Proxy-configured source sessions are forbidden")
        session.trust_env = False
        if not isinstance(session.get_adapter("https://"), PublicHTTPSAdapter):
            session.mount("https://", PublicHTTPSAdapter())


MAX_RESPONSE_BYTES = 25_000_000
MAX_REDIRECTS = 5
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}


def validate_source_url(url):
    if not isinstance(url, str) or len(url) > 8192:
        raise ValueError("Source URL must be a reasonable-length HTTPS string")
    try:
        parts = urlsplit(url)
        hostname = (parts.hostname or "").lower().rstrip(".")
        port = parts.port
    except ValueError as exc:
        raise ValueError("Malformed source URL") from exc
    if parts.scheme != "https" or not parts.netloc or not hostname:
        raise ValueError("Only absolute HTTPS sources accepted")
    if parts.username or parts.password or port not in (None, 443):
        raise ValueError("Source credentials and nonstandard ports are forbidden")
    if hostname == "localhost" or hostname.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Local source hosts are forbidden")
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        if "." not in hostname or any(not segment for segment in hostname.split(".")):
            raise ValueError("Source must have a qualified public hostname")
        # Prevent alternate numeric spellings commonly interpreted as loopback.
        if hostname.replace(".", "").isdigit():
            raise ValueError("Ambiguous numeric source host")
    else:
        if not address.is_global:
            raise ValueError("Non-public IP address source forbidden")
    return url


def get_https(session, url, *, max_bytes=MAX_RESPONSE_BYTES,
              attempts=3, sleep=time.sleep):
    """Return a buffered requests.Response; preserve .content/.text/.json().

    Requests normally follows redirects and buffers bodies automatically,
    including oversized ones. We control every redirect and stream to a hard
    decoded-byte bound. HTTP 4xx except 429 and invalid sources fail promptly.
    """
    if not isinstance(max_bytes, int) or max_bytes < 256:
        raise ValueError("max_bytes must be at least 256")
    if not isinstance(attempts, int) or attempts < 1:
        raise ValueError("attempts must be positive")
    validate_source_url(url)
    secure_source_session(session)
    last_error = None
    for attempt in range(attempts):
        current = url
        visited = set()
        try:
            for redirect_count in range(MAX_REDIRECTS + 1):
                validate_source_url(current)
                if current in visited:
                    raise ValueError("Redirect loop detected")
                visited.add(current)
                response = session.get(current, timeout=(10, 35),
                                       stream=True, allow_redirects=False)
                try:
                    if response.status_code in (301, 302, 303, 307, 308):
                        location = response.headers.get("Location")
                        if not location:
                            raise ValueError("Redirect is missing Location")
                        if redirect_count >= MAX_REDIRECTS:
                            raise ValueError("Too many source redirects")
                        next_url = urljoin(current, location)
                        validate_source_url(next_url)
                        current = next_url
                        continue
                    response.raise_for_status()
                    content_length = response.headers.get("Content-Length")
                    if content_length is not None:
                        try:
                            declared = int(content_length)
                        except (TypeError, ValueError) as exc:
                            raise ValueError("Invalid Content-Length") from exc
                        if declared < 0 or declared > max_bytes:
                            raise ValueError("Source exceeds download size limit")
                    data = bytearray()
                    for block in response.iter_content(chunk_size=65536):
                        if block:
                            if len(data) + len(block) > max_bytes:
                                raise ValueError("Source exceeds download size limit")
                            data.extend(block)
                    response._content = bytes(data)
                    response._content_consumed = True
                    return response
                finally:
                    response.close()
        except requests.HTTPError as exc:
            status = getattr(exc.response, "status_code", None)
            if status not in RETRYABLE_STATUSES or attempt == attempts - 1:
                raise RuntimeError(f"Source returned HTTP {status}: {current}") from exc
            last_error = exc
        except requests.RequestException as exc:
            if attempt == attempts - 1:
                raise RuntimeError(f"Network download failed: {current}: {exc}") from exc
            last_error = exc
        if attempt < attempts - 1:
            sleep(0.6 * (attempt + 1))
    raise RuntimeError(f"Source request did not complete: {url}: {last_error}")
