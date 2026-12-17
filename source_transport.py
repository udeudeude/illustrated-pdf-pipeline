"""Bounded HTTPS acquisition for publication sources.

Protect network-enabled builders against accidental oversized downloads,
URL downgrades and redirects to non-public endpoints. This validates each
URL supplied by a specification or by an external host; it does not claim
DNS-pinning or provide a complete sandbox against DNS rebinding.
"""
import ipaddress
import time
from urllib.parse import urljoin, urlsplit

import requests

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
