# Image research, selection, and rights review

Image sourcing is an *editorial decision*, not simply a URL. The publisher evaluates
up to 12 candidate sources per figure. It rejects corrupt, blank (unless intentionally
allowed), too-small, unsupported, or unreachable images; it then ranks qualified
candidates using explicit editorial priority, an optional prior visual-review flag,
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

**Editorial ranking fields:** `editorial_priority` is -5 to +5 (default 0);
`visually_reviewed` is set `true` only after an editor has examined actual
downloaded imagery; `preferred_aspect` is width/height; `min_dimension`
defaults to 250 pixels; and `allow_flat` allows intentionally uniform artwork.
The score *cannot* detect wrong subject matter, misleading crops, provenance
problems, forgery, or compromised references.

**Rights policy:** `review` (default) publishes with prominent RIGHTS REVIEW
REQUIRED notices for unreviewed sources. `reviewed_only` fails the build unless
a selected candidate includes both `rights_reviewed: true` and an identified
`license`. This flag is an editor assertion, not an automatic legal judgment.
Wikimedia Commons metadata alone never sets it.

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
a high mechanical candidate score. Future work: real visual contact sheets of
all candidates before approving the selected image; source-specific rights
restrictions and editor sign-off; cross-host live integration fixtures.
