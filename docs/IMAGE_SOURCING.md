# Image research, selection, and rights review

Image sourcing is an *editorial decision*, not simply a URL. The publisher evaluates
up to 12 candidate sources per figure. It rejects corrupt, blank (unless intentionally
allowed), too-small, unsupported, or unreachable images; it then ranks qualified
candidates using explicit editorial priority, a digest-pinned prior visual approval,
pixel dimensions, and an optional preferred aspect ratio.

**This process does not recognize image content or automatically clear copyright.**
Editors must visually inspect actual downloaded candidate photographs and verify
the depicted object and its provenance against primary sources.

## Example publication specification

```json
{
  "title": "A Museum Object Study",
  "edition": "screen",
  "design": "museum",
  "rights_policy": "review",
  "sections": [
    {
      "title": "A Photograph",
      "body": "A short essay...",
      "image": {
        "caption": "A carefully verified caption.",
        "candidates": [
          {
            "url": "https://commons.wikimedia.org/wiki/File:Example.jpg",
            "resolve": "commons",
            "commons_title": "File:Example.jpg",
            "editorial_priority": 3,
            "preferred_aspect": 1.3
          },
          {
            "url": "https://example.org/authentic-original.jpg",
            "resolve": "direct",
            "credit": "Creator's name",
            "source": "https://example.org/photo-page",
            "license": "CC BY 4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/"
          }
        ]
      }
    }
  ]
}
```

**Resolvers:** `direct` (image bytes via HTTPS), `og:image` (publisher's
Open Graph image tag), `commons` (Commons imageinfo API plus machine-readable
metadata). In `commons` mode, supply the exact `commons_title` and inspect
both the file description and copyright claims. `Commons:Imageinfo` returns
human-authored metadata, not legal clearance.

**Higher-resolution source recovery:** Legacy Shopify `/cdn/shop/` image URLs
often expose a resized `_1024x1024` thumbnail. By default, the publisher
makes one same-host attempt to retrieve the corresponding original: it must
have *more actual pixels*, practically the same aspect ratio, and a close
difference hash to the downloaded thumbnail. If the original fails or
resembles a different photograph, the thumbnail is retained. This is
conservative filename resolution, **not semantic identification**, and is
not attempted across arbitrary hosts. Each candidate's
`resolution_source` records the attempted original URL, old and new
dimensions, similarity result, or fallback reason. Set
`prefer_original_resolution: false` to disable it. A candidate pinned with
`reviewed_sha256` is **never** automatically upgraded, even when larger
pixels are available, because the editor approved exactly those bytes.
Higher resolution does not establish copyright permission.

Reference: [Shopify image URL transformation documentation](https://shopify.dev/docs/api/liquid/filters/image_url)
says that transformations cannot enlarge beyond the uploaded image's
native pixels; the [older `img_url` syntax](https://shopify.dev/docs/api/liquid/filters/img_url)
documents the legacy filename-size convention. Source URLs and version
strings must still be reviewed against the official hosting page.

**Editorial ranking fields:** `editorial_priority` is -5 to +5 (default 0);
`visually_reviewed: true` is only rewarded when accompanied by
`reviewed_sha256`, the exact lowercase or uppercase hexadecimal SHA-256 digest
of the original downloaded image bytes. Set this after comparing the actual
candidate images in the generated editorial proof. If a website silently
replaces the image, a stale digest rejects that candidate, rather than
silently substituting a different picture. A bare boolean receives no approval
bonus. `review_note` records an editor's reason for preferring a source; `preferred_aspect` is width/height; `min_dimension`
defaults to 250 pixels; and `allow_flat` allows intentionally uniform artwork.
The score *cannot* detect wrong subject matter, misleading crops, provenance
problems, forgery, or compromised references. A conservative 64-bit difference
hash marks candidates that might be rescaled copies of the **same photograph**
(`perceptual_duplicate_of`, `perceptual_distance_bits` in the manifest and
an explicit proof warning). Matching or nonmatching hashes alone cannot decide
whether two photographs depict the same subject; editorial examination remains
mandatory.

**Rights policy:** `review` (default) publishes with prominent RIGHTS REVIEW
REQUIRED notices for unreviewed sources. `reviewed_only` fails the build unless
a selected candidate includes `rights_reviewed: true`, an identified
`license`, and a *matching* `reviewed_sha256` paired with
`visually_reviewed: true`. This ensures both permission review and visual
identification refer to the exact downloaded bytes. This flag is an editor assertion, not an automatic legal judgment.
Wikimedia Commons metadata alone never sets it.

**Rights evidence hardening (sprint milestone 15):** The original strict gate
accepted any nonempty `license` string, even `unknown` or `All rights reserved`,
once the editor set `rights_reviewed: true`. That is no longer sufficient.
The `reviewed_only` gate now demands *all* of:

1. An exact-byte `reviewed_sha256`, `visually_reviewed: true`,
   `rights_reviewed: true`, a substantive `review_note`, an identifiable
   `credit`, and a public HTTPS `source` page.
2. A supported, coherent license declaration: `CC0 1.0`, `CC BY 4.0`,
   `CC BY-SA 4.0` with the matching canonical Creative Commons license URL;
   or `Public domain` plus `rights_evidence_url` and a substantive
   `public_domain_basis`; or `rights-holder permission` with
   `rights_evidence_url`, `permission_grantor`, and `permission_scope`
   of `print_and_digital` or `all_media`. Restricted, unknown and ambiguous
   licenses fail rather than being considered release-ready.
3. No contradiction between the explicitly declared license and available
   machine-readable source license metadata.

Each image records `rights_evidence` with explicit errors, cautions, its
actual source-byte digest, and `legal_clearance_certified: false`.
The manifest's `rights_review_summary` lists pending chapters and
evidence-complete counts. Importantly, an evidence-complete record is **only
an internally consistent human declaration**, never proof that the declaring
editor actually possesses rights, that source metadata is true, or that share-alike
and attribution obligations were fulfilled. Licenses not in the conservative
allowlist require a different manual approval procedure. By default `review`
still builds proofs with clearly visible unresolved rights warnings.

**Editorial proof:** If more than one candidate is supplied, the builder creates
`output/qa_candidates/section_XX_review.pdf`. This is a landscape sheet with
large authentic candidate photographs side by side, provisional selection,
score, image dimensions, credit, license warning, source hyperlinks and
rejection reasons. The selected section's manifest entry contains
`review_proof` and `visual_review_verified`. Inspect the proof before
claiming content relevance. The proof itself may contain uncleared images;
it is an internal research artifact, not a licensed publication.

**Review sequence:** (1) Run with `rights_policy: "review"` and several
candidate sources; (2) inspect the proof images and linked original pages;
(3) check captions, object identity, creator, license requirements and
restrictions; (4) copy the chosen candidate's `sha256` from
`candidate_reports` into `reviewed_sha256`, add `visually_reviewed: true`,
and document `review_note`; (5) only after actual rights clearance, record
`rights_reviewed: true` and a specific license; (6) rerun with
`rights_policy: "reviewed_only"` to reject image changes or incomplete
approvals. This is a human attestation workflow, not computerized semantic
recognition or a legal finding.

**Evidence:** `output/manifest.json` contains original download URL, source
landing page, raw-content SHA-256, image dimensions, license name and URL when
reported, structured Commons metadata, all candidates (including failed reasons
and scores), selected candidate number, and rights-review status. The PDF credits
give source links and explicit rights-review warnings. The pipeline transcodes
accepted image bytes to JPEG with white background for transparency; the raw
source hash is retained. Keep original source provenance and attribution terms,
including required notices of modification and share-alike requirements.

## Sources and limitations

- [MediaWiki API Imageinfo](https://www.mediawiki.org/wiki/API:Imageinfo) documents `imageinfo` and `extmetadata`, including the caveat that metadata retrieval is comparatively expensive.
- [CommonsMetadata extension](https://www.mediawiki.org/wiki/Extension:CommonsMetadata) documents `LicenseShortName`, `LicenseUrl`, `Artist`, `Restrictions`, and other fields; it cautions that licensing information on multiply licensed works can be unreliable.
- [Wikimedia Commons machine-readable data](https://commons.wikimedia.org/wiki/Commons:Machine-readable_data) acknowledges gaps in machine-readable metadata.
- [Wikimedia attribution guidance](https://attribution.wikimedia.org/attribution-signals/license.html) advises indicating rights status even when attribution is not legally required.

Do not replace substantive image research, visual inspection, or legal review with
a high mechanical candidate score. Future work: independent human examination of proofs and permissions,
source-specific rights restrictions, systematic subject-relevance research,
and richer source/provider integrations beyond the current resolvers.


## Bounded Commons search discovery (sprint)

A section may supply `"discover":{"provider":"commons","query":"Marcel Duchamp Fountain Stieglitz","limit":3}`.
The publisher calls the official Commons MediaWiki file-search interface and turns up
to six search hits into candidates, with each original file page, Commons imageinfo
metadata, original bytes, digest, and comparison sheet preserved. Only PNG, JPEG,
WebP or TIFF file-title results are shortlisted. The remaining candidates may be
hand-picked via `"candidates":[...]`; curated candidates retain first positions,
and repeated exact Commons file titles are deduplicated.

**Curated source outage and fail-closed preview:** If `candidates` supplies one or
more explicitly nominated sources, the publisher normally **refuses to
replace them silently** with a text-search hit, even when every curated
download fails with HTTP 429 or a higher-scoring search image appears.
The error preserves the original failure rather than miscaptioning an
unrelated photograph. Only a consciously authored research-only specification
may set `"allow_unreviewed_discovery_selection":true` to see a provisional
search result, which remains subject to full visual/rights review and to the
strict release policy. The live example deliberately lists **two independently
checked representations of Alfred Stieglitz's original 1917 photograph**,
because a Commons upload endpoint can return a temporary HTTP 429 on one file.
Both retain separately identified Commons source pages and creators. This
is source *redundancy with visual identity review*, not a license to substitute
any vaguely related title.

**No semantic image recognition is performed.** Full-text or title matches can
depict the wrong object or a later replica. Search photographs are provisional
until a human opens the generated review proof, checks each file's subject,
accuracy, creator and license, and pins a selected image using `reviewed_sha256`.
Invalid `discover` specifications (unknown provider, malformed query or invalid
limit) always raise an error, even if curated images are available; only
genuine transport/provider failures permit the documented fallback. Its
manifest audit preserves the failed query and error without pretending that
search results existed.

If discovery fails while curated candidates exist, the publisher retains the
curated options and records `source_discovery.status: "unavailable"`; with no
fallback it fails closed. The strict `reviewed_only` policy rejects unreviewed
discovery hits. The manifest includes the query, search URL, proposed file
titles, de-duplicated count, fallback errors and `semantic_match_verified:false`.

Live example: `examples/commons-query-discovery.json` intentionally gives its
historical photograph a high curated editorial priority while searching for
possible alternatives. The **selected photograph is not determined by a
Commons text-match alone**. Treat the alternative comparison pages as internal
research proofs, not permission to distribute or factual identity verification.

## Transport safety and resource bounds (sprint hardening)

Source retrieval now uses source_transport.get_https for direct images,
Open Graph HTML, Commons metadata, original-photo recovery, and failover:

- Require a qualified HTTPS hostname with no embedded credentials; deny local
  hostnames, non-global IP literals, nonstandard ports, and HTTP downgrades.
- Inspect every redirect target, follow at most five redirects, and reject
  loops. Private redirect targets fail before another network request.
- Stream and cap all response bodies at **25,000,000 decoded bytes**, even
  when Content-Length is absent; reject impossible declared lengths early.
- Retry network exceptions and transient HTTP 429/500/502/503/504 failures.
  Permanent HTTP failures fail immediately rather than being retried.
- Retain the normal JSON/text interface needed by Commons and Open Graph.
  Continue retaining source content hashes and image-verification evidence.

Offline tests exercise redirect controls, streamed oversize bodies, transient
failure recovery, and real Response JSON compatibility. GitHub Actions
publishing verifies real online source hosts. The transport **does** validate all resolved public IPv4/IPv6 addresses
and connects to the approved numeric address with the original TLS hostname.
It disables environmental proxies and rejects mixed private/public answers;
these protections were introduced in the DNS-rebinding hardening milestone.
It is still not a substitute for isolated runner egress rules, and third-party
websites remain untrusted.

## Library of Congress archive discovery (second independent host)

A publication may now request an archival research shortlist instead of a fixed
image URL:

```json
"image": {
  "discover": {
    "provider": "loc",
    "query": "Dorothea Lange Migrant Mother 1936",
    "limit": 4
  }
}
```

The provider queries the [Library of Congress photographs JSON API](https://www.loc.gov/apis/json-and-yaml/requests/)
using `fo=json&at=results`, with a maximum of six candidates. It keeps
only valid photographic item records under `www.loc.gov/item/` and HTTPS
raster image derivatives hosted by `cdn.loc.gov`, `tile.loc.gov` or
`loc.gov`. Collection pages, GIF previews, foreign image hosts and
unusable responses are filtered out. Each candidate retains the **catalog
record URL, title, credited creator, date, raw image URL and rights advisory**.
The selected image and candidates are decoded and verified as in Commons
search, with original-byte hashes, page-linked comparison proofs, and explicit
`semantic_match_verified:false` in the discovery audit.

**Critical distinction:** a catalog rights advisory such as "no known
restrictions" is evidence worth checking, **not** a verified copyright license.
Archive candidates are provisionally captioned `UNVERIFIED`, are not given
preapproved figure descriptions, and cannot pass the strict rights gate
without independent exact-byte approval and legally coherent evidence.
If explicitly curated images exist, no archive search result may silently
substitute for them. A provider outage remains recorded with the requested
query and precise error.

Use [the archive example](../examples/loc-photograph-research.json) for a
single-subject research proof. The publishing workflow also runs
`tests/loc_live_source_demo.py`, which attempts actual archive search,
downloads and a linked photographic comparison, emitting
`output/qa_archive/loc_source_audit.json` and rendered proof pages.
Because the public archive API may be unavailable, that *exploratory* network
probe reports an outage rather than fabricating a passed download; deterministic
unit tests enforce all selection, provenance, rights, image-byte and PDF-proof
invariants. Do not call the new provider universally available based on an
offline test.

The [Library of Congress guide to downloadable images](https://libraryofcongress.github.io/data-exploration/loc.gov%20JSON%20API/Accessing%20images%20for%20analysis.html)
documents that the final `image_url` array entry is **usually**, not always,
the largest public derivative. The source dimensions and effective print
resolution must still be measured for every actual download.


## Opt-in curator visual fingerprint (reproducible raster comparison)

When a photograph has been visually inspected, a specification can add `image.reference_dhash` (exactly sixteen lowercase hexadecimal digits) and optionally `image.max_dhash_distance` (integer 0–8, default 6). The fingerprint is a 64-bit difference hash of a grayscale 9x8 Lanczos-resized rendition, comparing each pixel with the next pixel to its right, with bit position `y*8+x` set when the left pixel is brighter. Generate it from the **actually inspected reference photograph**, not its title or archive metadata. This is independent from `required_source`: catalog identity alone cannot establish raster identity.

Example from a visually examined original-negative reproduction of Dorothea Lange's *Migrant Mother*:

```json
"image": {
  "required_source": "https://www.loc.gov/item/2017762891/",
  "reference_dhash": "f1cbba76da1351c1",
  "max_dhash_distance": 6,
  "discover": {"provider":"loc","query":"Dorothea Lange Migrant Mother 1936","limit":4}
}
```

On acquisition the pipeline hashes **decoded, color-normalized raster pixels after optional original-resolution recovery**. A source whose Hamming distance exceeds the limit is rejected even if its catalog URL, priority and metadata otherwise qualify. Matching sources publish measured `reference_dhash_distance_bits` and `reference_dhash_matched` in the candidate report and manifest, with `reference_dhash_is_subject_verification: false`. Resized/recompressed derivatives can pass; different crops or prints may legitimately fail, requiring another visual review rather than silently lowering the threshold.

**Critical limit:** A 64-bit dHash is not unique, not cryptographically secure, and cannot recognize subjects, detect misleading captions, establish reproduction rights, or grant human visual approval. A visually similar but different source can collide; use a byte-pinned `reviewed_sha256` when an exact rendition is required. Human source, caption, license and visual inspection remain necessary before release.


### Optional uniform-matte tolerance for an inspected reference

When a catalog returns both an original photograph and a copy surrounded by
a white or nearly uniform physical mat, an unmodified 64-bit difference hash
may disagree even though the depicted photograph is the same. A curator who
has **already** inspected a reference may explicitly opt into
`allow_reference_border_trim: true` alongside
`reference_dhash` and `max_dhash_distance`. This probes **only
four-sided, almost-uniform outer mattes** with consistent corner colors and at
most 20 percent inset per edge. It compares both the original and the bounded
matte-trimmed diagnostic, selecting the smaller distance; the published image,
source bytes, exact digest, full-frame preview, and archive citation **remain
unchanged**. It does not find arbitrary subject crops, identify objects, prove
that the scene is correct, establish image rights, or replace a human's
visual comparison. The default is **disabled**, and an unrelated matted image
must still fail the visual-reference gate.

The manifest reports `reference_raw_distance_bits`,
`reference_dhash_distance_bits`, `reference_match_variant` (either
`whole_image` or `uniform_matte_trim`) and, when used,
`reference_border_trim_box` in source-image pixel coordinates. Do not hide
the full photograph from the comparison proof or treat a matte-adjusted
visual hash as a rights/identity certificate.


## Independent multi-provider research (manual post-sprint cycle, December 18)

A single figure may request independent bounded searches of Wikimedia Commons
and the Library of Congress without claiming that either catalog understands
what its photograph actually depicts:

```json
"discover": [
  {"provider":"commons","query":"Marcel Duchamp Fountain Stieglitz","limit":3},
  {"provider":"loc","query":"Marcel Duchamp Fountain 1917 artwork","limit":3}
]
```

The two providers must be distinct, and **both configurations are validated
before any network request**. At most 12 candidates (including curated
photographs) may be evaluated; candidate slots are reserved for later providers
when space allows. A failed or malformed provider response is recorded
separately as `source_discovery.providers[].status="unavailable"`, with
its error and the successful provider's audit preserved. The summary reports
`shortlist`, `partial` or `unavailable` without falsely equating partial
results with both providers succeeding. An image from a search hit carries
`discovery_provider` in its candidate report.

**Editorial integrity:** Both searches produce *unreviewed research candidates*.
If any curator-specified candidates exist, a discovered result cannot silently
replace them without explicit research-only permission. If all searches fail
and no curated candidate exists, the publisher fails rather than producing a
fake illustration. Unknown rights, factual relevance and visual identity
remain unverified. See `examples/multi-provider-source-review.json` and
`tests/test_multi_provider_discovery.py` for a live-host example and decoded
raster-backed positive/negative checks.

The earlier single-object `discover` format and its manifest structure are
unchanged.
