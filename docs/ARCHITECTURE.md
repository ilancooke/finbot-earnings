# Evidence processing architecture

The earnings worker consumes complete snapshots and publishes accepted diluted
EPS. See [contracts](CONTRACTS.md) for identity and [decisions](DECISIONS.md)
for acceptance. [Deployment](DEPLOYMENT.md) covers releases and recovery.

## Production flow

```mermaid
flowchart LR
    Filings[finbot-discovery SNS: filing.ready] --> Queue[Earnings SQS]
    Queue --> Worker[Python Lambda: production alias]
    Sources[Existing producer S3 bucket] --> Worker
    Secret[Dedicated OpenAI Secrets Manager secret] --> Worker
    Worker --> Model[Direct OpenAI: gpt-6-luna]
    Worker --> Store[DynamoDB: runs and immutable events]
    Worker --> Output[SNS: earnings.extracted]
    Output --> Inspect[Inspection SQS: 14-day retention]
    Queue --> DLQ[Processing DLQ]
    Worker --> Ops[Timing/usage logs and operational alarms]
```

## Complete input and extractor boundary

Validate the producer's immutable selected [FilingReady](../../finbot-discovery/docs/FILING_READY.md)
manifest, then load every member with bounded I/O. No S3 readiness scan, extra
acquisition or waiting for later reports. Check supported formats and complete
bounds before inference. HTML becomes tested plain text; all original JPEG/PNG/GIF
supporting images enter one request with identity/context/ordering retained.
TXT/PDF or other unsupported members send the whole snapshot to review, including
mixed HTML/PDF. No attachment omissions, text truncation or multiple-call split.
The isolated extractor's [frozen bounds](EXTRACTOR.md#frozen-bounds-and-unsupported-inputs)
cover the HON 34-image case and now apply to the fiscal consumer.

A small injected extractor returns the fiscal v2 object, native response, usage
and timing/request provenance. The worker calls
`processing.fiscal.OpenAIFiscalExtractor.extract(filing, source, run_id=..., attempt=...)`
returning a serializable receipt. Schema-valid `extracted` is distinct from
business acceptance; `FiscalConsumer` now commits acceptance and publication.
Use tested prompt/schema/preparation/settings in DECISIONS, traceably ported
from evals without sibling imports or evaluation-app dependency. No invented
classifier/evidence fields to fit old interfaces.

## Identity, history and concurrency

Work includes new namespace, filing ID, snapshot ID, configuration version/content
digest and explicit run ID; CONTRACTS defines encoding. Transport IDs/times do not
identify extraction. Changed snapshots/amendments/new runs are independent work.
Duplicates resume checkpoints or reuse completion. No cross-filing merge/value
conflict gate delays another filing's accepted event.

Claims expire; every owned checkpoint checks token/expiry. Preserve SQLite
transactions and equivalent DynamoDB conditional/transactional guarantees. Save
response before acceptance. Commit outcome, immutable event and publication intent
atomically. No target company-period HEAD/revision. The repository uses `EPS2#` work/event/blob/config/status partitions and
SQLite `fiscal_v2_items`, preserving legacy jobs/events. Strong status queries
need no GSI or scan; bounded immutable blobs avoid oversized transactions.

One accepted work identity produces one event with both EPS arrays, issuer, one
source filing/snapshot and model/configuration/run/acceptance provenance. No
revision counter, required period-end date or per-fact citation. Full manifest and
response are reachable through processing references.

## Completion and recovery

| Condition | Behavior |
| --- | --- |
| Nonempty valid single-period response | `accepted`; persist, publish saved event immediately, save acknowledgment, then acknowledge input |
| Empty arrays | Complete `no_eps_extracted`; acknowledge, no event/automatic inference retry |
| Unsupported/oversized input or business conflict | Complete `review_required`; retain artifact/bound/row reasons, acknowledge, no event/automatic inference retry |
| Temporary read/provider/storage/publication failure | Persist stage failure and bounded retry/resume |
| Invalid model JSON/schema or permanent technical failure | `processing_failed`; no automatic new inference; retain checkpoint for explicit recovery |
| Exhausted technical failure | Remain unacknowledged for SQS redrive/DLQ, with durable reasons |

Retry saved publication intent with identical serialized bytes/ID, no source reads
or inference. Save actual acknowledgment/time separately. Lost acknowledgments can
repeat delivery; consumers deduplicate by event ID. A crash before saving response
may repeat inference. Neither inference nor delivery is promised exactly once.

Retry/rearm uses existing checkpoints; fresh extraction requests a new run/config.
Review/empty outcomes require explicit new-run processing following inspection.
Never mutate or automatically republish legacy canonical events. New accepted
runs publish even if EPS is unchanged.

See [storage and recovery](OFFLINE_PROCESSING.md) for durable chunking and limits.

## Implemented fiscal entry point

`finbot_earnings.processing.lambda_handler.handler` validates the expected SQS
queue and wrapped SNS FilingReady origin, checks remaining invocation time, and
returns partial batch failures. Cached `runtime()` builds `FiscalConsumer`,
`DynamoDBFiscalRepository`, `FiscalS3Documents`, `SecretFiscalExtractor` and
`SNSPublisher`. Clients use connect/read timeouts of 3/10 seconds and two total
AWS SDK attempts. The frozen provider client uses 120 seconds and zero SDK retries.
No clients, `.env` or credentials are resolved at import time.

The dedicated secret is resolved only for a reserved extraction attempt through
`GetSecretValue(SecretId=<ARN>, VersionStage="AWSCURRENT")`. Its **SecretString is
the plain OpenAI project credential**, not JSON. The provider client is scoped to
that attempt, so redrive sees a rotated key. Credential values never enter config,
receipts, errors or logs. Inspection/duplicate/publication recovery does not fetch
the secret. CDK scopes runtime permission to that exact secret ARN; secure population and runtime retrieval are verified by the direct smoke.

| Environment variable | Fiscal source runtime contract |
| --- | --- |
| `EARNINGS_TABLE_NAME` | Existing earnings table with `pk`/`sk`; new `EPS2#` namespace |
| `EARNINGS_SOURCE_BUCKET` | Only allowed source bucket |
| `FILING_READY_TOPIC_ARN` | Required wrapped-notification SNS origin |
| `EARNINGS_QUEUE_ARN` | Required SQS event-source ARN |
| `EARNINGS_TOPIC_ARN` | Output topic for `earnings.extracted` |
| `EARNINGS_FISCAL_CONFIG_SHA256` | Must equal packaged frozen configuration digest; fail closed on mismatch/missing value |
| `EARNINGS_OPENAI_SECRET_ARN` | Complete dedicated Secrets Manager secret ARN |
| `EARNINGS_OUTPUT_QUEUE_URL` | Operator output peeking only; optional for worker |

Lease is 360 seconds; durably reserve at most three application attempts before
preparation/secret/provider work, including crashes. SDK retries are zero. Per-stage
persistence/publication failures exhaust after three; explicit `retry` rearms stage
recovery without resetting provider reservations. Saved-response recovery avoids
S3/provider work; saved-event publication resends identical bytes without inference.
Accepted/empty/review completion acknowledges normally; failed/busy/stale processing
remains unacknowledged for the input queue's eventual DLQ. Invalid notifications
have no valid work identity: safe handler diagnostics and the queue/DLQ retain them.

Read-only `earnings-ops inspect/event/list` uses table access without provider secret
access. `retry` and `reprocess --run-id ...` can incur charges/publish; `output` peeks
SQS without deletion. See exact commands and caveats in OFFLINE_PROCESSING. Output
inspection retains queue send time separately from view time. The output queue/operator policies are deployed and direct-smoke receipt is verified. Timing records include receipt stages, first-claim
and outcome checkpoints, publication attempt count/start/ack, readiness-to-ack and
last publication duration. Handler logs additionally record queue delay and invocation/processing timing;
alarms cover queue and processing failures. Separate catch-up delay from fresh steady-state latency; do not infer
discovery time from SEC `filed_at`.

## Runtime resources

Retain producer SNS → earnings SQS → Python Lambda → earnings SNS → inspection SQS.
Region `us-east-1`, stack `finbot-earnings-prod`; source
bucket/topic remain producer-owned. Existing table/queue/topic construct IDs stay
stable. `ValidatedEarnings` / `finbot-earnings-prod-validated` remains the physical
output topic name for infrastructure compatibility; its payload is `earnings.extracted`.
No old EPS records are migrated or republished.

`Settings` rejects legacy model overrides and requires the packaged fiscal digest,
earnings-owned secret name and a valid configured alarm email (changes require review). `OpenAIProjectKey` creates a retained
empty secret, with no SecretString/random value in the template. It uses the service
managed key; the worker only gets GetSecretValue for its exact ARN. Optional source
KMS decrypt remains scoped to the configured key and S3 service. Bedrock access is
removed. Worker table access includes Query and transactional DeleteItem needed to
remove old status rows; it has no Scan or source writes.

OutputInspection retains raw EPS events for 14 days, with an SNS subscription,
source-topic/account-scoped send policies and separate output delivery DLQ. The
unattached OperatorInspection/OperatorRecovery managed policies distinguish table
and output inspection from charged inference/publication access. The runbook lists
separate administrative permissions needed for live replay and redrive.

Lambda remains Python 3.13/x86_64, 1024 MiB, 300 seconds, batch one, partial batch
responses, 1800-second input visibility and five receives before DLQ. The SQS
event-source mapping caps queue-driven concurrency at two. The function has no
reserved concurrency and shares the regional account pool; other Lambda workloads
can delay processing when that pool is exhausted. Other invocation paths do not
inherit the SQS cap. Removing the reservation does not mean setting it to zero,
which would throttle all worker invocations.
The 360-second work lease exceeds invocation timeout. These are initial bounded
settings. The user reports 2M TPM and 5,000 RPM for the chosen model; the
observed complete smoke is within these limits. Real traffic will guide tuning. Do not
claim a verified throughput estimate. Alarms cover work/input-delivery/output-delivery
DLQs, SNS output delivery failure, input age, worker errors/throttles and caught
processing failures. The email subscription is confirmed and its controlled topic test was received.
No spending alarms, caps or application funding automation are implemented.
