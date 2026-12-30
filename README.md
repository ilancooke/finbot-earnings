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
