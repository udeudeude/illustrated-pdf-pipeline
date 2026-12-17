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
