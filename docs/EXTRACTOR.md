# Isolated fiscal EPS extractor — Milestone 2

Implemented 2026-10-25 in `finbot_earnings.processing.fiscal`. Milestone 3
now integrates this frozen boundary through `FiscalConsumer`, version-2 stores,
the demo and `earnings-ops`. Legacy runtime modules are removed in Milestone 4. The extractor does
not publish events, claim work, load `.env`, fetch web resources or write files.

## API and receipt

`load_config()` returns a fresh copy of the frozen `eps-openai-luna-v7-v3`
configuration. It checks packaged implementation hashes, prompt/schema hashes,
compiled transport schema and installed dependency versions before use. Resources
live in `src/finbot_earnings/processing/fiscal/resources/` and ship in the wheel.
Changing behavior requires a new configuration version and digest; do not rewrite
the initial version after it has identified persisted work.

The 2026-12-05 v2 preparation update replaces the raster filename/header agreement
rule with verified byte-format detection. Its preparation identity is
`filing-html-text-images-v2`; model, prompt, schema, dependencies and limits remain
unchanged. Canonical config SHA-256:
`ba337b17db0f07d329632ac99048ae514c6012a0013f5ce4cf2982678312928f`.
The original v1 identity and saved results remain historical evidence. New
configuration identities produce distinct work/events; this change does not
automatically replay prior results or clear upstream terminal checkpoints.

`make_client(api_key, http_client=None)` requires explicit credential injection.
`OpenAIFiscalExtractor(client).extract(filing, source, run_id="initial", attempt=1)`
takes a validated `FilingReady` and a bounded `DocumentSource.read(ref, max_bytes=...)`
implementation. For admitted snapshots it validates the complete manifest, loads every selected member,
and sends one Responses request. Source reads must enforce their bound themselves;
the extractor independently checks each returned size against the manifest.

The JSON-compatible receipt contains:

- The full input manifest, run ID and attempt ordinal; complete extraction config
  and canonical SHA-256; operational retry policy separately.
- Ordered document identities, byte counts and SHA-256 digests; canonical prepared
  request digest, encoded size, text bytes, image count and token admission estimate.
- Exact native HTTP response bytes as `response_body_base64`, decoded `response`,
  schema-valid `extraction`, normalized usage plus original provider usage, and
  `usage_unknown`. Missing/invalid usage and failed requests never imply free usage.
- UTC extraction start/completion and integer preparation/extraction/total
  milliseconds; `provider_called`, outcome, safe reasons and retryability.

`extracted` means **schema-valid output only**, including empty arrays. The adapter
does not call that result accepted or non-earnings. `FiscalConsumer` persists the
receipt, applies single-period/unique-observation business rules, produces
`accepted`/`no_eps_extracted` and commits events/publication intent. Never adapt this
object by fabricating v0 classification, evidence or calendar dates.

Input review returns `review_required` with no provider call. Refusal/incomplete
output also returns review without inference retry. Invalid envelopes, JSON,
duplicate JSON keys, nonfinite numbers, types or fiscal schema return terminal
`processing_failed / invalid_model_response`, retaining the original response.
Oversized native responses are stopped while streaming: no prefix is retained as
a complete response; the bound/observed byte count and unknown usage are explicit.
Responses within the bound, including invalid/non-UTF-8 bodies, retain exact bytes.

Diagnostics never copy SDK error messages/bodies, headers or credentials. Technical
source failures use safe artifact-specific codes. Provider timeouts, connectivity,
408/409/429 and 5xx are transient; access/request/billing/quota-configuration
failures are terminal. `insufficient_quota` is terminal even with HTTP 429.

## Issuer identity admission and audit-only evidence

Current source uses `eps-v7`, `filing-html-text-images-v4`, and
`openai-luna-fiscal-v3`, frozen as `eps-openai-luna-v7-v2`. Preparation and model
requests are unchanged from v7-v1: before hidden inline-XBRL metadata is removed,
preparation collects registrant identity, bounded visible cover signals and
supported unsegmented target-company tagged EPS facts. These facts remain model
context and audit metadata; they are not independent publication checks.
Primary-report CIK conflicts or malformed identity remain input review outcomes.
Multiple registrants alone never cause review.

Combined-source signals still select the `issuer-eps-attribution-v1` envelope,
using the unchanged `issuer-attribution-v1.txt` instructions and response schema.
The model returns issuer CIK, resolved/ambiguous status, fiscal EPS and supporting
issuer/value/basis quotes. Original selected images and the complete source set
remain in the one Responses request. Ordinary single-issuer filings retain the
existing bare fiscal EPS response. No extra model or OCR call is added.

After schema parsing the adapter saves the attributed envelope verbatim in
`receipt.attribution`. `receipt.attribution_validation` identifies policy
`issuer-identity-v1` with `financial_evidence_checked: false`. Admission checks
only resolved issuer status and an exact target CIK match. `review_required`
with `issuer_attribution_unresolved` or `attribution_issuer_mismatch` remains
non-retryable. Invalid response structure remains `invalid_model_response`.

The adapter does not match quotes against source text, verify quoted names or
numbers, inspect adjusted/diluted/basic/per-unit wording, check evidence coverage
or artifact references, or compare returned EPS against tagged source facts.
Schema-valid missing evidence, invented/unmatched quotes and unsupported
financial interpretations therefore do not block publication. Structural schema
requirements still apply to evidence entries, including integer observation
indexes. Evidence and references are model claims, not independently verified
citations; image transcriptions have no independent OCR verification.

The saved exact native response bytes, decoded response, attributed envelope,
source inventory/hashes and optional tagged facts support later audits. The
former `issuer-evidence-v1` receipt policy and
`attribution_validation.model_visual_artifact_ids` belong to historical v7-v1
records. Existing receipts are not rewritten or relabelled.

`FiscalConsumer` continues enforcing unique observations and one fiscal period,
then persists and publishes the unchanged fiscal EPS/event shapes. Empty arrays
complete without an event. Financial accuracy is evaluated in
`finbot-filing-evals`; neither schema acceptance nor saved citations establishes
correctness. The four saved production response envelopes are regression inputs,
not golden financial labels. Their automated replay uses synthetic source bytes
and mocked HTTP, with no provider requests or live AWS writes.

## Frozen bounds and unsupported inputs

These are application admission limits, intentionally below the provider maxima.
Any selected PDF/TXT/WEBP/other unsupported member, incompatible HTML MIME, bad
raster, animated image or exceeded bound rejects the **whole snapshot**. Unsupported
formats are collected before source reads. No truncation, image transformation,
attachment omission, subset extraction or multi-call split. JPEG/PNG/GIF bytes
remain original. HTML5 parsing respects BOM/declared encodings; undecodable bytes
go to `unsupported_document_encoding` review instead of silent replacement.

Raster suffixes `.jpg`/`.jpeg`/`.png`/`.gif` authorize image handling. Their MIME
headers are retained as provenance, even when missing or wrong. Only verified
JPEG/PNG/non-animated GIF byte encodings are accepted, and the model data URL uses
that detected encoding. A PNG named `.jpg` with an `image/jpeg` header is therefore
sent as `data:image/png;base64,...`, without changing its bytes or saved manifest.
Unsupported encodings hidden under a supported suffix still go to review.

| Configuration bound | Inclusive limit |
| --- | --- |
| Standalone HTML documents | 32 (`.htm`, `.html`, `.xhtml`) |
| Original JPEG/PNG/non-animated GIF images | 64 |
| Single HTML source | 16 MiB (16,777,216 bytes) |
| Total selected source bytes | 64 MiB (67,108,864 bytes) |
| Total prepared HTML text | 2 MiB (2,097,152 UTF-8 bytes) |
| Single image / total image bytes | 8 MiB / 48 MiB (8,388,608 / 50,331,648 bytes) |
| Single image pixels / longest dimension | 16,000,000 / 8,192 pixels |
| Complete encoded Responses JSON body | 96 MiB (100,663,296 bytes) |
| Input token admission estimate | 1,000,000 |
| Native response body | 2 MiB (2,097,152 bytes), streaming read bound |
| Extracted JSON text | 64 KiB (65,536 UTF-8 bytes) |
| Future output event reservation | 240 KiB (245,760 bytes); enforced by FiscalConsumer |

The token estimate is one token per UTF-8 byte of prepared text, instructions and
transport schema, plus 8,192 per image and 16,384 overhead. It is a conservative
local admission heuristic, **not a tokenizer or guaranteed provider token count**.
The provider also enforces its own context limits; a rejection is preserved as a
terminal configuration/input failure, without another inference call or truncation.

Official [image input requirements](https://developers.openai.com/api/docs/guides/images-vision)
checked 2026-10-25 document 1,500 images and 512 MB payloads; the
[Luna model page](https://developers.openai.com/api/docs/models/gpt-6-luna)
documents a 1,050,000-token context. Account-specific quotas/access and live
provider acceptance remain release checks, not claims established by mock tests.

Every input-bound reason includes `snapshot_bound_exceeded`, named `bound`,
`actual`, `limit` and artifact ID/filename or contributing artifact IDs. Inspect the
whole snapshot and fix the issue before deliberately requesting a new run; do not
drop a selected PDF or oversized image. Operator CLI syntax is in OFFLINE_PROCESSING.

## Reference behavior and deliberate port differences

Source: evals commit `d105712812a3daaf0d958c0b9b180f41ca4703ce`, saved v6 run
`20261023T145725Z-9ff8c84b`. `implementation.json` records byte hashes of reference
`direct.py`, `bedrock.py`, `contracts.py`, `review/viewer.py` and every port module.
Historical v6 prompt and the local schema are byte-exact reference copies.
Current v7 adds issuer/scope instructions; the schema remains unchanged.
Transport compilation preserves the tested quarterly/annual union. HTML text keeps
the reference table separators, inline text, removed subtrees and image-alt
placeholders. Images follow the complete manifest's canonical artifact-ID order;
no natural filename sort or primary-document-first reorder is introduced.

The request retains model `gpt-6-luna`, uses v7 instructions plus local schema,
strict `earnings_eps` transport format, medium reasoning, 4,096 output tokens,
high-detail original images, `store=false`, `truncation=disabled`, default service
tier and implicit 30-minute prompt cache. Six synthetic preparation fixtures were
generated with the referenced evals helper and frozen in
`tests/fixtures/fiscal_html_parity.json`; normal tests never import a sibling repo.

Deliberate production safeguards: finite per-member/aggregate/request/text/token
bounds, strict byte decoding, HTML MIME/extension consistency, verified raster
encoding independent of source labels, bounded response streaming,
structured safe outcomes and receipts. Launch excludes WEBP under D07b even though
the reference helper supports it. No Anthropic/Bedrock branch, evaluator, pricing
engine, label UI or sibling dependency was ported.

SDK retries change from evals' one retry to **zero**. Each adapter invocation is
exactly one provider attempt. The application is responsible for durably claiming
and counting at most three attempts for transient failures; attempt 3 returns
`retryable=false`, and ordinals outside 1–3 are rejected. The adapter has no retry
loop and cannot enforce a durable budget without the version-2 store. A timeout can
have unknown charges; a crash before receipt persistence can require another call.
The client timeout remains 120 seconds. Worker/queue/lease timing must be reconciled
with this in Milestones 3/6.

Pins in `pyproject.toml` and the config: OpenAI 2.54.0, httpx 0.28.1, html5lib 1.1,
webencodings 0.6.1, six 1.17.0, Pillow 12.3.0 and jsonschema 4.26.0.
Milestone 6 pins and verifies the fiscal Linux dependency bundle; disabled rollout,
protected activation, actual queue-triggered delivery and duplicate reuse passed.
See [AWS_RUNTIME.md](AWS_RUNTIME.md). The 2-MiB response plus byte-exact body/manifest/config
**will not fit one DynamoDB item**. Milestone 3 implements bounded immutable chunk splitting and atomic pointer/
outcome/event commits in the new stores; see OFFLINE_PROCESSING. It enforces the
240-KiB event reservation before publication. Do not use the old small-item store.

## Offline verification

From the earnings repository:

```bash
.venv/bin/python -m pytest tests/test_fiscal_extractor.py
.venv/bin/python -m compileall -q src tests infra scripts
.venv/bin/python -m pytest
.venv/bin/python -m build --no-isolation --outdir /tmp/finbot-earnings-m2-dist
.venv/bin/python -m pip check
git diff --check
```

The real SDK runs over `httpx.MockTransport`, with network forbidden by the suite.
Coverage includes exact settings, 34 original images, table/multi-attachment text,
all supported image encodings, unsupported mixtures, every bound category,
malformed/native/schema output, refused/incomplete output, usage and transient/
permanent failure handling. This is software verification, not a paid quality run.

Read-only inspection of the saved 50 input packages found maxima of five HTML
documents, 34 images, 5,312,094 source bytes, 5,300,624 bytes in one HTML file,
521,300 prepared text bytes, 456,017 bytes in one image, 1,440,075 image pixels and
1,365 pixels on the longest side. Under historical v6 preparation, all 50 were prepared by this port and passed
the frozen input bounds; original file hashes were checked. See ROADMAP's
Milestone 2 completion record for request/token maxima and HON details. No labels,
predictions, scores or shared files were changed. Milestone 5 completed the broader
[production parity/recovery gate](PRODUCTION_PARITY.md): all 50 serialized SDK
requests match the independent reference after only equivalent timestamp spelling
in 37 contexts, and all saved native responses/83 observations pass unchanged.
The verified token-estimate maximum is 546,849 with canonical timestamps. Live
Linux packaging/parity pass offline; initial provider access/direct delivery are verified; enabled queue-triggered
delivery remains Milestone 6.
