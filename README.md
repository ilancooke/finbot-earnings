# finbot-earnings

Status updated 2026-10-26: **All six milestones are complete.**
The production worker is deployed with queue consumption enabled. A genuine TSM
snapshot passed actual SQS-triggered extraction, persistence, publication and output
SQS receipt. Duplicate delivery reused the result with no additional provider call
or publication. The earlier HON smoke covered all 35 selected artifacts, including
34 images. Secret access and alarm-topic email are verified.
See [release evidence](docs/RELEASE_EVIDENCE.md),
[runbook](docs/RELEASE_RUNBOOK.md) and [checkpoint](ROADMAP.md#current-checkpoint).

This package consumes complete stored FilingReady snapshots from `finbot-filings`,
extracts reported and adjusted diluted EPS, persists all outcomes and publishes
immutable `earnings.extracted` results. Low discovery-to-reporting latency is a
priority. Discovery/acquisition belongs to `finbot-filings`; quality experiments
and golden-data review belong to `finbot-filing-evals`.


## Audit-only evidence update (prepared locally)

Current source freezes `eps-openai-luna-v7-v2`, prompt `eps-v7`, and preparation
`filing-html-text-images-v4`. Its configuration digest is
`25453494d9822242db3ab71b3fcfc782fcf6f423161e15a3bbd3d9bd0dd989d8`. This update is not deployed.

Combined reports retain the existing one-request attributed model response with
issuer identity, fiscal EPS and supporting quotes. The exact response, parsed
attributed envelope, source inventory and optional tagged facts remain available
for audits. `attribution_validation` records policy `issuer-identity-v1` and
`financial_evidence_checked: false`; supporting evidence is a model explanation,
not verified financial evidence.

Publication no longer depends on quote matching, issuer names inside quotes,
financial keywords, evidence-to-source references or tagged-EPS agreement.
Primary-source CIK conflicts/malformed identity, the model's explicit unresolved
issuer status and returned CIK conflicts still stop processing. File integrity,
formats/bounds, response schemas, unique observations and single-period
consistency remain enforced. Schema-valid missing or questionable evidence is
retained without a financial publication gate. Empty EPS still produces no event.

Financial interpretation belongs to the model; accuracy evaluation belongs to
`finbot-filing-evals`. Offline replay of the four saved CEG/NEE response envelopes
checks admission, persistence, publication and duplicate reuse on synthetic
inputs. It is not a financial accuracy assessment or a fresh inference run.

Deploy notifications compatibility for preparation v4 first, then earnings.
No filings release is needed. Preserve consumption state, cutoffs, existing work,
receipts and events. Completed review outcomes need an explicit fresh reprocess;
this release does not automatically reopen them. See the
[release runbook](docs/RELEASE_RUNBOOK.md) for the four recovery targets.

## Implemented service

| Area | Implemented now | Remaining work |
| --- | --- | --- |
| Filing processing | `FiscalConsumer`: frozen direct OpenAI `gpt-6-luna` extractor, schema/business acceptance, complete snapshot provenance; 50-case offline port parity and live queue processing verified | Monitor traffic, latency and provider usage |
| Output | `earnings.extracted` / `1.0`, immutable per snapshot/config/run, EPS arrays directly in event; actual inspection SQS receipt verified | Consumers deduplicate by event ID |
| Storage/recovery | SQLite and DynamoDB version-2 adapters, bounded receipt chunks, status queries, fenced writes, durable attempts, identical saved-payload recovery | Live smoke outcome/event inspected; preserve history on updates |
| AWS source wiring | Enabled SQS Lambda handler builds fiscal consumer; lazy dedicated Secrets Manager credential access | Preserve enabled consumption in normal releases |
| Operator commands | `earnings-ops` inspect/event/list/retry/reprocess/output | Live inspect/output verified; policies available for selected operator identities |
| Package scope | Filing consumer and `earnings-ops`; obsolete watcher/evaluator/commands removed | Historical shared-data artifacts and legacy stored records remain preserved |

**Source and deployed mapping both have consumption enabled.** Keep enabled consumption in subsequent normal updates.
The worker has no Lambda reservation; its SQS source caps concurrency at two.
The earlier deployed image-validation update (`eps-openai-luna-v6-v2`, preparation
v2) detects JPEG/PNG/GIF encoding from verified bytes despite incorrect filenames
or MIME headers, preserving original evidence. Its saved 50-filing parity replay
is historical v6 evidence. Current source adds the pending audit-only evidence policy described above;
financial accuracy for this configuration remains unmeasured.

## Start or resume a milestone

Read [the roadmap workflow and current checkpoint](ROADMAP.md#session-workflow),
the approved decisions, the latest completion record and the next milestone's
inputs. Implement only the first incomplete milestone, resume partial work there,
verify its exit criteria, update both documents and append the handoff, then stop.

| Order | Milestone | Status |
| --- | --- | --- |
| 1 | Formalize approved contracts and documentation | Complete |
| 2 | Implement tested extractor behind transition boundary | Complete |
| 3 | Integrate acceptance, filing-specific persistence, publication and CLI | Complete |
| 4 | Remove superseded NVDA POC and earnings-local evaluation paths | Complete |
| 5 | Verify production port against existing quality evidence | Complete |
| 6 | Prepare reviewed release, deploy and activate | Complete |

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
  send identical saved bytes without source reads, credential access or inference.
- New `earnings-work:v2`, `earnings-processing:v2` and `EPS2#` storage namespaces
  preserve legacy jobs/events without migration, merging or automatic republication.

Frozen `eps-openai-luna-v7-v2` bounds: 16 HTML, 64 images, 16 MiB per HTML,
64 MiB total source, 2 MiB prepared text, 8 MiB/image, 48 MiB total images,
16 million pixels/8,192 longest-side pixels per image, 96 MiB encoded request,
900,000 locally estimated tokens, 2 MiB native response and 64 KiB extraction.
Events are bounded to 240 KiB. Receipts use immutable 128-KiB byte chunks, with a
24-MiB cap per logical JSON blob. See [EXTRACTOR.md](docs/EXTRACTOR.md) for exact
settings/pins, per-bound reasons and estimate limitations. All 50 saved inputs
fit offline, including HON's 34 original images; this is not live provider proof.

At most three application attempts are durably reserved per identity before
preparation/secret/provider work, including crashes. SDK retries are zero, provider
timeout 120 seconds, lease 360 seconds. Stage failures exhaust after three.
Redrive preserves provider reservations and saved receipts/events. A crash before
response persistence can require another paid attempt; exactly-once inference or
delivery is not promised. Unknown usage remains explicit.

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
  --output-dir /tmp/finbot-earnings-fiscal-demo
```

Choose a new demo directory. It uses the real frozen extractor/SDK over mocked
HTTP: two mocked calls produce an accepted event and a separate empty run;
a duplicate is acknowledged without another read/call/send, and mixed HTML/PDF
is reviewed before inference. Inspect JSON records, `published-events.jsonl` and
`processing.sqlite3`. No credentials, provider calls or shared-data writes.
Milestone 5 verification results are recorded in the roadmap completion record.
With the saved baseline available, the read-only parity audit can also be rerun:

```bash
.venv/bin/python scripts/verify_production_parity.py \
  --run ../../data/filing-evals/runs/20261023T145725Z-9ff8c84b
```

It checks saved artifacts and replays all 50 native responses over mocked HTTP;
no credentials, provider calls, scoring or operational writes. The full offline
suite passes 180 tests. See the parity document for fingerprints and limitations.

After updating an existing checkout, reinstall with the setup command above to
refresh entry points and remove the retired `earnings` / `earnings-eval` scripts.

## Operator commands and runtime configuration

`earnings-ops` (or `python -m finbot_earnings.processing.operator`) does not load
`.env`. Without `--sqlite`, it uses AWS identity and `EARNINGS_TABLE_NAME`.

```bash
earnings-ops inspect 'earnings-work:v2:DIGEST'
earnings-ops event 'earnings.extracted:1.0:DIGEST'
earnings-ops list review_required --limit 50
earnings-ops list processing_failed --limit 50
earnings-ops list no_eps_extracted --limit 50
earnings-ops retry 'earnings-work:v2:DIGEST'
earnings-ops reprocess 'earnings-work:v2:DIGEST' --run-id manual-20261025-001
earnings-ops output --limit 10
```

Copy real IDs from listings; `DIGEST` is a placeholder. Listing supports `--cursor`
and 1–100 rows per page using strongly consistent transactional status partitions,
without scans or a new GSI. Inspection exposes complete input/config, exact saved
response, outcome/reasons, attempt/usage and timing provenance, and resolves event
processing/manifest refs. `--sqlite PATH` reads an offline version-2 database.

**`retry` resumes failed checkpoints and may incur inference charges or publish.
`reprocess` requests a fresh extraction/new event identity and can incur charges.**
It requires an unused non-`initial` run ID and reuses the complete saved manifest.
Completed accepted/empty/review outcomes require a fresh run. For review outcomes,
run `list review_required`, then `inspect WORK_ID` to read member/bound reasons.
For example, HTML plus a selected PDF yields whole-snapshot review before inference.
Resolve unsupported source acquisition upstream without discarding selected files;
a changed manifest is a new snapshot. Use `reprocess WORK_ID --run-id UNUSED_ID`
only when the saved complete snapshot is supported; repeating an unchanged
unsupported snapshot produces review again.
`output` peeks without deleting, can repeat messages, and increments receive count;
SQS send time is separate from inspection time. Direct-smoke and actual queue-triggered output receipts are verified.

The source runtime requires `EARNINGS_TABLE_NAME`, `EARNINGS_SOURCE_BUCKET`,
`FILING_READY_TOPIC_ARN`, `EARNINGS_QUEUE_ARN`, `EARNINGS_TOPIC_ARN`,
`EARNINGS_FISCAL_CONFIG_SHA256` (matching packaged configuration) and
`EARNINGS_OPENAI_SECRET_ARN` (dedicated plain SecretString project credential).
`EARNINGS_OUTPUT_QUEUE_URL` is operator-only. Provider credentials are fetched
lazily for extraction; inspection and saved publication recovery do not read them.
See [AWS_RUNTIME.md](docs/AWS_RUNTIME.md) for runtime and packaging details, and
[RELEASE_RUNBOOK.md](docs/RELEASE_RUNBOOK.md) for verified prerequisites and setup.

The installed application command is `earnings-ops`. The old `earnings`,
`earnings-eval`, top-level module command and Lambda evaluation endpoint are removed.
Experiments, corpus review and quality reports belong to
[finbot-filing-evals](../finbot-filing-evals/README.md). Historical shared-data
corpora, source artifacts, run results and old processing/event records are preserved.

## Quality and release boundaries

The [experiment report](../finbot-filing-evals/docs/MODEL_EXPERIMENT_REPORT.md)
records 83/83 fiscal targets and 50/50 exact filings for saved v6 Luna run
`20261023T145725Z-9ff8c84b`. This is the approved launch baseline on a development
sample, not held-out/unseen-filing accuracy. [Milestone 5 parity evidence](docs/PRODUCTION_PARITY.md)
verifies all 50 production requests and saved outputs, including 189 selected
members and 83 observations. Thirty-seven requests differ only in equivalent
fixed-width timestamp spelling. This remains offline compatibility evidence. Live provider access,
enabled SQS-triggered delivery and duplicate reuse are verified separately in
Milestone 6. No new 20-filing
campaign or automatic paid 50-case rerun is required.

Target release: account `559007813222`, `us-east-1`, stack `finbot-earnings-prod`,
existing producer topic/bucket, new dedicated provider secret, earnings-owned
14-day output inspection queue and alarm email `ilancooke@gmail.com`. Protected
activation Deploy **40411219737** succeeded for main commit
`3e1949bf5047862698be7c3650463f498c30993f`; fresh SQS-triggered delivery and duplicate
reuse passed. Successful CI builds the exact release artifact;
review its infrastructure diff and use protected GitHub production approval.
First deployment starts briefly disabled, then backlog checks precede activation.
Routine updates preserve consumption state. Process all retained queued messages;
no automatic historical S3 backfill. Completion requires a real enabled
queue-triggered EPS event received in inspection SQS, beyond SNS acknowledgment.

Scoped API tests share USD 5 cumulatively. HON direct and TSM queue tests used an
estimated **USD 0.008010475** with complete usage; **USD 4.991989525** estimated
allowance remains. The duplicate added no provider call.
Ongoing funding is user-managed through OpenAI's UI; no app spend cap or
spend-alert system is implemented.

## Code and document map

| Location | Responsibility |
| --- | --- |
| `processing/fiscal/`, [EXTRACTOR.md](docs/EXTRACTOR.md) | Frozen extraction/preparation/receipt boundary |
| `processing/fiscal_contract.py`, `fiscal_consumer.py` | Fiscal acceptance, identity, event construction, processing |
| `processing/fiscal_repository.py`, `fiscal_stores.py` | Shared v2 transitions, bounded blobs, SQLite/DynamoDB adapters |
| `processing/fiscal_runtime.py`, `lambda_handler.py`, `operator.py`, `demo.py` | AWS wiring, SQS handler, operator CLI and offline demo |
| `infra/cdk/`, `scripts/`, `.github/workflows/` | Fiscal Linux assets, CDK, OIDC setup templates and protected release workflow |
| [ROADMAP.md](ROADMAP.md) | Approved decisions, milestone inputs and durable checkpoint/completion records |
| [Release runbook](docs/RELEASE_RUNBOOK.md) | Observed AWS/GitHub state, secure setup, release/activation, recovery and rollback |
| [Production parity](docs/PRODUCTION_PARITY.md), `scripts/verify_production_parity.py` | Saved v6 baseline identities, compatible differences and read-only offline replay |
| [Scope](docs/FUNCTIONAL_SCOPE.md), [decisions](docs/V0_DECISIONS.md), [contracts](docs/CONTRACTS.md), [architecture](docs/ARCHITECTURE.md) | Approved fiscal semantics and implemented boundaries |
| [Producer FilingReady](../finbot-filings/docs/FILING_READY.md) | Authoritative upstream contract, owned by filings |
