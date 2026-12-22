# General-purpose illustrated-PDF reliability: consolidated publishing gateway

**Date:** 2026-12-22. This work is post-sprint remediation, not a sixth hourly development cycle or extension of the stopped automation.

## User requirement, not a HackerBox-specific target

An arbitrary future conversation should respond to a plain illustrated-PDF request with the real finished PDF and authentic embedded images **in the first completed answer**, despite blocked local network/image hosts, without user uploading pictures or manually using GitHub. Correct subject matter, an existing layout contract, independent black-ink editions and all-page visual inspection are separate acceptance criteria. User intervention to say "try harder" is failure.

## Architectural choice

A skill ZIP cannot create a brand-new, installed single-tool connector or force implicit invocation. A genuine Model Context Protocol publishing plugin would require an authenticated deployed server and a user-mediated plugin connection; adding an unauthenticated public endpoint risks abuse, and adding a paid service would be an unnecessary new dependency. The currently executable improvement is **one deterministic Code Mode publishing coordinator over the already-connected GitHub actions**, with a finite, resumable transaction.

The complete coordinator source is packaged in the replacement `illustrated-pdf-publishing` skill as `references/connected-publication-coordinator.js`, with instructions in `references/connected-publication-gateway.md`. The coordinator submits one subject-specific request and records the exact commit, selects that commit's publisher rather than a smoke test, checks real jobs/logs, fetches the verified PDF artifact, and returns a file ID. It returns `pending` with a checkpoint if it reaches the tool budget. A follow-up Code Mode call resumes **the same job** without another commit. This addresses the observed case where 58 nested connector calls exhausted the Code Mode call budget **after creating a real request**. Mock tests cover success, failure diagnostics, pending/resume, missing artifact, invalid slug, and invalid output name (7 tests). This is not an external installed single-tool service; fresh-chat implicit skill invocation still requires independent product acceptance testing.

## Substantial publishing engine change

- [5e142f8](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/5e142f824e654870c41a846611552f03ebe84d36): `illustrated_field_guide.activities[].figure` selects a genuine asset by zero-based index; its photograph is now actually rendered below that activity's text on the **activity page**, not just the overview. It rejects invalid image indices and refuses to squeeze images into columns where text leaves insufficient room.
- [0db3571](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/0db357143e7d0ffb664c9c0640134e3977284ad0) added unit tests; the first workflow [51120389491](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/51120389491) correctly failed because the supposed oversized test activity did not actually exceed the column. This was a test defect, not a publishing defect.
- [064bd0c](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/064bd0cb48f4c64af4b2b20112d108893a758b17) strengthened the negative test. The [successful rerun 51120589338](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/51120589338) produced artifact 17571449554: a two-page real letterpress/typewriter study. Image audit verified two photographic objects and the figures visibly painted on page 2; both pages were opened and inspected.
- [5b0dedb](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/5b0dedb741406ad096b7b4aa2f2cb781ecae6829): corrected kit-specific headings in the general field-guide renderer and moved photos nearer to relevant text instead of leaving an unexplained gap.
- [0098eff](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/0098eff5ec53f4e4e2f92b241fc6eee6df2c5d85) triggered [successful visual revision run 51121185932](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/51121185932), artifact 17573372135. The final, verified PDF had two pages, two authentic source photographs, and subject-neutral headings. SHA-256 `fd6c02790bab9b19c1bbf8a71b899798c1ee76033eac2d482dc9149573bf4347`; every page was rendered and inspected. Comparison: both photographs are now adjacent to their corresponding activity text rather than stuck to the bottom; a sparse first page remains an editorial limitation, not a missing asset.

## Unrelated scientific research test

A Code Mode orchestrated request at [d14ecb5](https://github.com/udeudeude/illustrated-pdf-pipeline/commit/d14ecb56dea19f17544584306e3f6d9774b1e93e) requested a separate subject: rain-gauge and barometer measurements. The initial single tool call hit the host's maximum nested call limit, but the request **was actually committed**. It was recovered via the exact commit rather than recreated. [Successful run 51120725897](https://github.com/udeudeude/illustrated-pdf-pipeline/actions/runs/51120725897) produced artifact 17571669874. Its three-page color PDF SHA-256 is `70862b47778bc8df242448ee164d370aef96a1d8fa7d96c3e3c8c9cf66a555a5`; independently composed three-page black-ink edition SHA-256 is `790e7b2c36458e27d28affa0f28410eb9404dfaa0e52e33e7f3bc893491f3b9b`. Each embeds the two authentic photographic objects; true grayscale objects were confirmed for monochrome. All six page proofs matched a fresh render, and the 2 x 3 contact sheet was visually reviewed. Neither edition includes an unnecessary source appendix; source details remain separate.

## Replacement skill readiness

The skill package contains the new coordinator and gateway guide, two independent PDF validation scripts, layout-contract validator and the recovery references. The skill was validated with `quick_validate.py`; nine Python tests passed. The coordinator passed seven local simulated transport tests. Packaging with `package_skill.py` produced a single validated `skill.zip`, but **only the user can install it**. No claim is made that the new ZIP is already installed.

## Persistent limitations

- **Not yet a registered single-tool service:** Code Mode composes multiple GitHub connector calls. It is made more deterministic and resumable, but is still not one newly installed remote plugin; adding a new hosted authenticated app would entail extra connection/setup.
- **Fresh-conversation acceptance is unverified:** These runs were initiated inside the project conversation, using the tool connection visible here. Automatic skill invocation across arbitrary future chats depends on installation, connection availability and product selection.
- **Private content cannot be sent to the public GitHub repository.** Use local/authorized private routes.
- **Images may be unavailable or have unclear reuse rights.** A photo appearing on a website is not proof of redistribution license; the user still deserves candid evidence.
- **Editorial excellence is not mechanized:** PDF structure, image embedding, grayscale and page geometry checks cannot determine semantic relevance, licensing or taste. Keep inspecting and revising real outputs.
- **Device delivery is still uncertain:** A byte-verified artifact does not prove an iPhone sandbox link will download. Fresh-attachment or supported external file delivery remains a device-specific fallback.
