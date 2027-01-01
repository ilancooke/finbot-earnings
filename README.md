# finbot-evidence

This repository owns the earnings worker. The Python distribution remains
`finbot-earnings` and the import namespace remains `finbot_earnings`.

The worker consumes complete FilingReady snapshots from discovery,
extracts reported and adjusted diluted EPS, persists all outcomes and publishes
immutable `earnings.extracted` results. Low discovery-to-reporting latency is a
priority. Discovery/acquisition belongs to `finbot-discovery`; quality experiments
and golden-data review belong to `finbot-filing-evals`.

Start with [architecture and runtime settings](docs/ARCHITECTURE.md) and
[event contracts](docs/CONTRACTS.md). The Finbot workspace root `ROADMAP.md` tracks planned work.
The production worker consumes SQS messages through the production Lambda alias.
Preserve consumption and historical records during routine releases.

## Local release preparation

The separate `finbot_earnings.preparation` API runs offline with the base
dependencies. It accepts one validated release descriptor, its verified HTML
bytes and the fixed `release-html-v1` profile. No worker, event, SDK client,
filing snapshot or provider configuration is needed.

```python
from finbot_earnings.preparation import PROFILE, prepare, reference, render, resolve

document = prepare(source, raw_bytes, PROFILE)
preview = render(document)
citation = reference(document, document["blocks"][0]["id"])
context = resolve(document, citation)
```

The caller validates issuer, chronology and selection. Supply `source_id`
(accession and original basename), `accession`, `release` (original URL), `cik`,
`exhibit`, `accepted_utc`, `sha256` and `downloaded_bytes`. The parser rechecks
size and digest. It emits a JSON-compatible record with preparation `version`
1.0, `profile`, `source`, ordered `blocks`, `images`, `coverage` and `unresolved`.
Preserve the input bytes separately. Rebuild citations when inputs or
preparation identity change.

- Prose IDs use block order. Table, row and cell IDs like `t2.r4.c3` count
  source positions from one, including blank rows and hidden cells. The
  visible grid references cell IDs across spans. Hidden placeholders have
  no visible coordinates. Images have occurrence IDs, inert references and
  availability limits. Scripts and styles do not execute.
- Read row labels, sections, symbol links and column paths as structural
  candidates. The heuristic follows contained spans through leading header
  rows. A matching "Total" row retains its section and ends it for subsequent
  rows. Matching ignores case, trailing numeric footnotes and a final colon.
  The reader preserves the original cells when it cannot associate them.
  Consult surrounding blocks for units and notes. The preview normalizes
  whitespace and shows inferred paths alongside the source IDs. Check
  `unresolved` for incomplete paths, unclear boundaries and missing assets.
  No financial measure, unit conversion or comparison is asserted.
- This is a static HTML reader with limited inline visibility detection.
  It does not simulate a browser's CSS cascade. Limits per release are 2 MiB,
  60,000 elements, depth 96, 512 columns and 200,000 expanded positions.
  Invalid encoding, unsupported embeds, nested tables, invalid spans and
  exceeded bounds raise `PreparationError` without returning a truncated result.

## Local cited fact extraction

The offline [extraction API](src/finbot_earnings/extraction/__init__.py)
consumes one prepared release. Supply a trusted local fixture function that
takes a JSON string and returns a JSON string. This module has no provider,
filesystem or delivery client. The [synthetic tests](tests/test_extraction.py)
include complete responders, adverse inputs and a no-EPS example.

```python
from finbot_earnings.extraction import extract

task = dict(issuer="Example", cik="0000000001", quarter="Q1", fiscal_year=2026,
            measures=["revenue"], periods=["FY2026-Q2", "FY2026"])
config = dict(profile="release-facts-v1", max_input_bytes=500000)
budget = dict(max_model_calls=0, max_cost_usd="0.00")
attempt = extract(document, task, config, budget, responder=fixture)
```

- The [contract](src/finbot_earnings/extraction/contract.py) defines task,
  configuration, budget and response shapes. The optional ticker can identify
  a short issuer title when corroborated by an exchange listing. Cite the
  earnings title first and supporting period locations when needed. Supply
  an ISO dateline and source location where available. SEC acceptance remains
  separate. The current reader checks English titles and dates.
- The request binds the source, preparation identity, task, instructions,
  configuration, response schema and full [reading](src/finbot_earnings/extraction/reading.py)
  by SHA-256. Echo its request ID. The reading retains ordered blocks, captions,
  row widths, nonempty cells with visible coordinates and spans, unavailable
  images, exclusions and unresolved items. Exceeding the configured UTF-8
  byte limit stops the attempt before invoking the fixture.
- Represent each requested measure with facts or explicit gaps in the allowed
  periods. Retain actuals, guidance, quoted historical guidance and statements
  separately. Give exact decimal strings, unit scale, scope, currency treatment,
  accounting and per-share basis, benchmark, assumptions and exclusions.
  Preserve quoted signs, precision and approximations. Use one record for a
  range with both bounds and any published midpoint. Cite the value first,
  with contextual IDs for labels, units, periods, symbols and relevant notes.
- `validated` returns scoped citations, facts, conflicts, limitations and gaps.
  Only consider `operand_candidate` facts for later comparisons. The
  [mechanical checks](src/finbot_earnings/extraction/validation.py) flag uncertain
  context and conflicting numbers. They cannot determine whether every cited
  passage supports its interpretation. Review qualifiers and definitions
  independently. Scope absence claims to the examined material.
- `failed` and `stopped` return no evidence. Keep the receipt on every path.
  It contains exact available JSON, coverage, error stage, local nanosecond
  timings, budget outcome, fixture calls and zero live spend. Supplied content
  does not measure model attention. Preserve prepared documents for resolution.

For an investigation, use the pure functions in the same module.
`build_request(document, task, config)` returns the full JSON reading.
`validate_response(document, task, config, raw_request, answer)` reconstructs
and checks that exact reading, then validates the JSON answer and returns
evidence or raises `InvalidExtraction`. The runner binds the model's tool
arguments to the supplied reading and retains the exact request, answer and
provider receipt. Neither function invokes a model or estimates usage.

## Extraction and validation

The deployed extractor uses configuration `eps-openai-luna-v7-v3`, prompt
`eps-v7` and preparation `filing-html-text-images-v4`. See
[extractor details](docs/EXTRACTOR.md) for configuration and validation rules.

Combined reports are processed in one model request. Supporting quotes, the exact
model response and source metadata are retained for audits. Financial evidence
is marked unchecked and does not control publication. Input integrity, format
and size limits, company-ID checks, response schemas, unique observations and
single-period consistency remain enforced. Explicit unresolved issuer status
still stops publication; empty EPS results produce no event.

Financial interpretation belongs to the model; accuracy evaluation belongs to
`finbot-filing-evals`. Schema acceptance and saved evidence do not establish
financial correctness. Deployment verification and recovery history belong in
the [release runbook](docs/DEPLOYMENT.md).

## Processing and limitations

`processing.fiscal_consumer.FiscalConsumer` validates complete FilingReady 1.0,
reserves work/attempts, calls the frozen `processing.fiscal.OpenAIFiscalExtractor`,
saves its exact native response/receipt, applies `fiscal-eps-acceptance-v1`, and
commits outcome plus event/publication intent atomically. The new contract is
[CONTRACTS.md](docs/CONTRACTS.md); storage/CLI details are in
[OFFLINE_PROCESSING.md](docs/OFFLINE_PROCESSING.md).

- Preserve reported/adjusted diluted EPS arrays, decimal strings/trailing zeroes,
  signs, disclosed currencies and issuer fiscal identity. Select one current
  period; prefer Q4 over full-year when both appear. Exclude YTD/comparisons/guidance.
  Share denomination is unspecified; no conversion or independent fact verification.
- Nonempty valid single-period output publishes immediately after persistence.
  Empty arrays complete `no_eps_extracted` without event or automatic inference
  retry; this is not a definitive non-earnings classification. Duplicate observation
  keys or multiple periods send the whole output to review; no row salvage.
- **HTML plus original JPEG/PNG/non-animated GIF images** is supported. **TXT/PDF
  and other formats are deferred.** Any unsupported selected member sends the
  whole snapshot to review before inference, including mixed HTML/PDF.
- Raster suffixes select bounded image handling; verified bytes determine model
  media type. Original filename and content type remain in the input receipt.
  HTML still requires a compatible HTML content type when one is supplied.
- Oversized complete snapshots go to review with member/bound diagnostics. Never
  truncate documents, transform images, omit selected attachments or split extraction.
- Different filings/snapshots/configurations/fresh runs publish independently even
  with equal EPS. Repeated delivery reuses saved result/event ID. Publication retries
  send identical saved bytes without further inference.

## Local setup and offline verification

Use this repository's environment. Python 3.11+ is required; CI/Lambda uses 3.13,
and CDK tooling uses Node 24. Lambda ZIP assets are built without Docker.
CI verifies asset-only imports and image decoders natively on Linux x86_64/Python
3.13; local development uses the repo environment.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m compileall -q src tests infra scripts
.venv/bin/python -m pytest
git diff --check
.venv/bin/python -m finbot_earnings.processing.demo \
  --output-dir /tmp/finbot-evidence-fiscal-demo
```

Choose a new demo directory. It uses the real frozen extractor/SDK over mocked
HTTP: two mocked calls produce an accepted event and a separate empty run;
a duplicate is acknowledged without another read/call/send, and mixed HTML/PDF
is reviewed before inference. Inspect JSON records, `published-events.jsonl` and
`processing.sqlite3`. No credentials, provider calls or shared-data writes.

See [offline processing](docs/OFFLINE_PROCESSING.md) for checkpoint recovery,
operator commands and the SQLite demo. Use a fresh directory for every run.
The historical v6 parity audit cannot validate v7. Accuracy requires a separately
reviewed evaluation in finbot-filing-evals.

## Operations

Use the [deployment runbook](docs/DEPLOYMENT.md) for main pushes, approvals,
retry and rollback. Compatible application changes deploy automatically after CI.
Review supported infrastructure and settings changes against the private plan.
Operator retries and reprocessing can incur charges and publish new events.
Consult the [decisions](docs/DECISIONS.md) before changing acceptance or identity.
