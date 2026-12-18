"""Bounded file-title discovery on Wikimedia Commons.

This produces a *research shortlist* and source links, not visual recognition,
rights clearance, or an automatic assertion that a file depicts the query.
The publisher must still download, authenticate, and visually review the bytes.
"""
import re
from urllib.parse import quote, urlencode

API = "https://commons.wikimedia.org/w/api.php"
RASTER_TITLE = re.compile(r"^File:.+\.(?:jpe?g|png|webp|tiff?)$", re.I)


def commons_search(spec, get, capacity):
    """Return (candidate specs, structured audit), using the existing safe getter."""
    if not isinstance(spec, dict) or spec.get("provider") != "commons":
        raise ValueError("discover.provider must be 'commons'")
    query = spec.get("query")
    if not isinstance(query, str) or not 5 <= len(query.strip()) <= 180 or any(
            ord(c) < 32 for c in query):
        raise ValueError("discover.query must contain 5-180 printable characters")
    limit = spec.get("limit", 4)
    if type(limit) is not int or not 1 <= limit <= 6:
        raise ValueError("discover.limit must be an integer between 1 and 6")
    if capacity < 0:
        raise ValueError("Negative candidate capacity")
    if not capacity:
        return [], {"provider":"commons","query":query.strip(),"status":"capacity_exhausted",
                    "requested":limit,"returned":0,"titles":[],"semantic_match_verified":False}
    request_limit = min(limit, capacity)
    url = API + "?" + urlencode({
        "action":"query","format":"json","list":"search",
        "srnamespace":6,"srsearch":query.strip(),"srwhat":"text",
        "srlimit":request_limit,"srprop":""
    })
    try:
        response = get(url).json()
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Commons search returned undecodable JSON") from exc
    if not isinstance(response, dict) or not isinstance(response.get("query"), dict):
        raise RuntimeError("Commons search returned malformed JSON")
    rows = response["query"].get("search")
    if not isinstance(rows, list):
        raise RuntimeError("Commons search returned no result list")
    candidates, seen = [], set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = row.get("title","")
        if not isinstance(title, str) or not RASTER_TITLE.fullmatch(title):
            continue
        if title.casefold() in seen:
            continue
        seen.add(title.casefold())
        candidates.append({
            "resolve":"commons","commons_title":title,
            "discovery_provider":"commons",
            "source":"https://commons.wikimedia.org/wiki/" +
                     quote(title.replace(" ","_"), safe="():,"),
            "discovery_rank":len(candidates)+1,
            # Do not inherit the curated photograph's author or caption.
            # A search result might show a replica, diagram or another object.
            "credit":"",
            "caption":"UNVERIFIED Commons result: " + title[5:],
            "review_note":"Unreviewed Commons search result; verify subject and rights."
        })
    audit = {
        "provider":"commons","query":query.strip(),
        "status":"shortlist" if candidates else "no_supported_raster_results",
        "requested":limit,"returned":len(candidates),
        "titles":[x["commons_title"] for x in candidates],
        "semantic_match_verified":False,
        "search_url":url,
        "note":"Filename/full-text search only; no image understanding or rights clearance."
    }
    return candidates, audit


# The second archive has a different metadata model and no machine-readable
# license guarantee. Preserve its catalog warnings rather than converting
# "no known restrictions" to a fabricated license.
from urllib.parse import urlsplit, urlunsplit

LOC_API = "https://www.loc.gov/photos/"
LOC_RASTER = re.compile(r"\.(?:jpe?g|png|webp|tiff?)$", re.I)


def _loc_text(value):
    """Bound an archival field without pretending it has a fixed schema."""
    if isinstance(value, (list, tuple)):
        value = "; ".join(_loc_text(x) for x in value if x)
    elif isinstance(value, dict):
        value = value.get("title") or value.get("name") or ""
    return " ".join(str(value or "").split())[:400]


def _loc_image(url):
    """Accept a catalog-hosted public raster, never HTML, GIF or external URLs."""
    if not isinstance(url, str):
        return ""
    if url.startswith("//"):
        url = "https:" + url
    try:
        parsed = urlsplit(url)
        hostname = (parsed.hostname or "").lower()
        port = parsed.port
    except ValueError:
        return ""
    if parsed.scheme != "https" or parsed.username or parsed.password or port not in (None, 443):
        return ""
    if hostname not in {"cdn.loc.gov", "tile.loc.gov", "www.loc.gov", "loc.gov"}:
        return ""
    if not LOC_RASTER.search(parsed.path):
        return ""
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, parsed.query, ""))


def loc_search(spec, get, capacity):
    """Library of Congress Prints & Photographs results: provisional file shortlist."""
    if not isinstance(spec, dict) or spec.get("provider") != "loc":
        raise ValueError("discover.provider must be 'loc'")
    query = spec.get("query")
    if not isinstance(query, str) or not 5 <= len(query.strip()) <= 180 or any(
            ord(ch) < 32 for ch in query):
        raise ValueError("discover.query must contain 5-180 printable characters")
    limit = spec.get("limit", 4)
    if type(limit) is not int or not 1 <= limit <= 6:
        raise ValueError("discover.limit must be an integer between 1 and 6")
    if capacity < 0:
        raise ValueError("Negative candidate capacity")
    if not capacity:
        return [], {"provider": "loc", "query": query.strip(),
                    "status": "capacity_exhausted", "requested": limit,
                    "returned": 0, "records": [], "semantic_match_verified": False}
    url = LOC_API + "?" + urlencode({
        "fo": "json", "at": "results", "q": query.strip(),
        "c": min(limit, capacity),
    })
    try:
        data = get(url).json()
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Library of Congress returned undecodable JSON") from exc
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise RuntimeError("Library of Congress returned malformed search results")
    candidates, records, seen = [], [], set()
    for row in data["results"]:
        if not isinstance(row, dict):
            continue
        kinds = _loc_text(row.get("original_format")).lower()
        if "web page" in kinds or "collection" in kinds:
            continue
        record = row.get("id")
        if not isinstance(record, str):
            continue
        parsed = urlsplit(record)
        if (parsed.scheme not in ("https", "http") or
                (parsed.hostname or "").lower() not in ("loc.gov", "www.loc.gov") or
                not parsed.path.startswith("/item/")):
            continue
        record_url = urlunsplit(("https", "www.loc.gov", parsed.path, "", ""))
        if record_url in seen:
            continue
        images = row.get("image_url")
        if not isinstance(images, list):
            continue
        # LoC image_url sizes normally ascend; use largest supported raster.
        valid = [_loc_image(image) for image in images]
        valid = [image for image in valid if image]
        if not valid:
            continue
        seen.add(record_url)
        title = _loc_text(row.get("title")) or "Untitled catalog record"
        creator = _loc_text(row.get("creator") or row.get("contributor"))
        advisory = _loc_text(row.get("rights_advisory") or row.get("rights_and_access"))
        date = _loc_text(row.get("date"))
        entry = {
            "resolve": "direct", "url": valid[-1],
            "discovery_provider": "loc",
            "source": record_url, "credit": creator,
            "caption": "UNVERIFIED Library of Congress catalog result: " + title[:220],
            "discovery_rank": len(candidates) + 1,
            "archive_provider": "loc",
            "archive_record_title": title,
            "archive_record_date": date,
            "archive_rights_advisory": advisory,
            "review_note": "Unreviewed Library of Congress photograph; "
                           "verify depiction and reproduction rights."
        }
        candidates.append(entry)
        records.append({"record_url": record_url, "title": title,
                        "image_url": valid[-1], "date": date,
                        "rights_advisory": advisory})
        if len(candidates) >= min(limit, capacity):
            break
    return candidates, {
        "provider": "loc", "query": query.strip(),
        "status": "shortlist" if candidates else "no_supported_raster_results",
        "requested": limit, "returned": len(candidates),
        "records": records, "search_url": url,
        "semantic_match_verified": False,
        "rights_clearance_certified": False,
        "note": "Archive metadata is provisional. No content recognition "
                "or reproduction permission is inferred."
    }


def discover_images(spec, get, capacity):
    """Dispatch bounded discovery without changing existing Commons semantics."""
    if not isinstance(spec, dict):
        raise ValueError("discover must be an object")
    provider = spec.get("provider")
    if provider == "commons":
        return commons_search(spec, get, capacity)
    if provider == "loc":
        return loc_search(spec, get, capacity)
    raise ValueError("discover.provider must be 'commons' or 'loc'")
