# Historical releases and recovery evidence

This file preserves the previous runbook and its original observations. The phase-0
inspection found discovery passthrough and v7-v3 capacity already deployed; older
"prepared" wording below is historical. Original launch, replay and subscription
procedures are completed history and must not be repeated during a routine release.
Use [the current runbook](RELEASE_RUNBOOK.md) for delivery. Existing cloud procedures
remain in force until the separately authorized pipeline migration.

# Reviewed release and initial activation

## Discovery timestamp addition (prepared)

Release notifications compatibility/formatting first, then this earnings
passthrough, then filings. Optional `FilingReady.discovered_at` is copied to
`earnings.extracted.source.discovered_at`; schemas remain 1.0 and snapshot/work/
event identities do not change. Preserve enabled consumption and existing config
pins. Use the existing exact-commit CI asset/protected release workflow and verify
each consumer before releasing its producer. No extraction configuration change,
new resource, permission, history migration, replay, reprocessing or email resend
is needed. Existing saved payloads remain unchanged; cloud execution requires
separate explicit authorization.

The CI-artifact lookup deliberately omits GitHub's server-side status filter:
it returned an empty result for a confirmed successful run during the 2026-12-05
release. `scripts/select_ci_run.py` checks the returned run's exact commit, main
branch, push event, CI workflow path, completed status and successful conclusion.
No eligible run is an error; it never falls back to another commit or skips the
existing artifact/assembly checks and production approval.

## Complete 6-K capacity release (prepared)

Deploy configuration `eps-openai-luna-v7-v3`, digest
`71755f8d4eea37b4411920336b30af2dd90f0838709b849228e5c73aaf0a8127`, before
merging/releasing finbot-filings policy `earnings-acquisition-v4`. Producer main CI
automatically deploys, so keep that merge until this Lambda release is verified.
No notifications release is needed: prompt eps-v7, preparation v4, schemas, model
and acceptance remain unchanged. Capacity increases from 16 to 32 HTML documents
and 900,000 to 1,000,000 locally estimated tokens. Other bounds remain unchanged;
no truncation, member omission, PDF support or split extraction is introduced.

Use the existing exact-commit CI artifact/deployment workflow and protected
approval. Review the Worker code/config pin diff, preserve enabled consumption,
and verify the live alias/config digest before producer rollout. Keep saved
history; do not automatically reprocess prior earnings jobs under this new config.

Check new 6-K traffic, then use the producer's stopped-service backfill preview/apply
procedure for the 33 explicitly reviewed skipped filings. Start with a known earnings
case and a non-earnings case. Nonempty accepted EPS produces normal events/emails;
empty output completes without either. Repeated events reuse saved job identity.
Different accessions covering one quarter can still produce multiple emails.
Keep model-accuracy evaluation separate from offline workflow checks.

## Audit-only evidence release procedure — 2026-12-06

Deploy notifications compatibility for prompt `eps-v7` / preparation
`filing-html-text-images-v4` first, then earnings configuration
`eps-openai-luna-v7-v2` (`25453494d9822242db3ab71b3fcfc782fcf6f423161e15a3bbd3d9bd0dd989d8`).
No filings deployment, new AWS resources, subscription change or cutoff change
is needed. Preserve enabled consumption, delivery limits and all saved history.
Review the exact CI artifact, configuration pin and infrastructure diff through
the normal protected release workflow. Local implementation does not deploy.

The model request and supporting evidence remain unchanged. Receipts now record
`issuer-identity-v1` with `financial_evidence_checked: false`. Input/source CIK
checks, explicit model issuer ambiguity/CIK conflicts, schemas and consistency
remain blockers; financial evidence is audit-only. Accuracy evaluation belongs to
`finbot-filing-evals`, separate from the offline admission regression checks.

After deployment, completed reviews require explicit fresh `earnings-ops reprocess`
runs using the new configuration; `retry` is not a fresh extraction. Target only:

| Ticker | Filing | Original work suffix (`earnings-work:v2:` prefix) |
| --- | --- | --- |
| CEG | `0001868275-26-000119` | `d7dd35ceed818d6ece23c315421ef9dab20f7b26898f6f6e0e3a089aefcb7fe5` |
| NEE | `0000753308-26-000077` | `772460dabc1131eacc9c78c21ae2c75e80bc3c04982bfc2640e8c472b367eacb` |
| CEG | `0001868275-26-000116` | `d438f5010cadff5723eaab30449655de3bd467758f9d25e45cea279135722b62` |
| NEE | `0000753308-26-000081` | `13cc8f2c857520f74a253981b45ce0c7c95e76ef074107283d6ae90422ea54f4` |

Give the operator one command at a time. First inspect a target under the deployed
configuration, then use a unique non-initial run ID for its fresh processing.
Each target normally requires one paid model request and can publish a new event
and email. Validate saved evidence, audit-only receipt policy, event and delivery
before expanding to the remaining three. Do not reopen unrelated reviews,
reset attempt budgets, replay accepted filings, overwrite original receipts or
purge queues. All four recoveries have now completed; see the verified release record below.
The procedure above is retained for reference and must not be repeated blindly.

## Historical launch release

Milestone 6 is **complete**, updated 2026-10-26. Recovery/import, protected disabled
deployment and protected activation Deploy **40411219737** succeeded. Source and
deployed queue mapping have consumption enabled. Credential access, confirmed alarm
email, HON direct smoke and fresh TSM SQS-triggered EPS delivery are verified.
A second TSM SQS delivery reused the saved result with no additional provider call
or publication. The initial rollout procedures below are retained for reference;
ordinary releases preserve the enabled state.
[RELEASE_EVIDENCE.md](RELEASE_EVIDENCE.md) records exact releases/resources, smoke
usage/cost/timings, backlog and provider limits. All commands run from this package.
Keep provider credential values out of commands, chat, Git and release evidence.

## Historical image-validation release (v6-v2)

Release order: notifications with preparation v1/v2 schema support, earnings with
`eps-openai-luna-v6-v2`, then the compatible filings acquisition validator. Preserve
enabled consumption and the existing notification cutoff/preferences. Use normal
reviewed release workflows; no new resources or discovery cutoff changes are needed.
The earnings config pin is
`ba337b17db0f07d329632ac99048ae514c6012a0013f5ce4cf2982678312928f`.
Inspect that exact digest in the release manifest and Lambda environment together
with the newly built code asset. No live deployment was performed for this change.

Existing image `ACQUIRE` terminal checkpoints require separate targeted recovery;
deploying code or redriving SQS alone will not clear them. Preserve prior failure
evidence, verify the repaired versions are active, and review a complete recovered
filing through readiness/extraction/notification before expanding recovery. Recovery
can make paid extraction calls and send email. Do not purge queues, reopen unrelated
failures, replay historical accepted results or reset attempts/notification history.

## Historical failed attempt and concurrency decision — 2026-10-26

The user deployed `finbot-earnings-release-access` successfully, stack ARN
`arn:aws:cloudformation:us-east-1:559007813222:stack/finbot-earnings-release-access/243ad4e0-d145-11f1-83ab-0affd46b34d1`.
Its outputs are `arn:aws:iam::559007813222:role/finbot-earnings-github-plan` and
`arn:aws:iam::559007813222:role/finbot-earnings-github-deploy`. Both repository
variables are populated. GitHub `production` has required reviewer `ilancooke`,
self-review allowed, and exactly the main branch rule (ID `64412050`). These were
configured by the user through the step-by-step commands, not by AWS MCP mutation.

Merged source `43b7aab673bed212b9283bcf6eae35b59ed384bd` passed
[main CI 40330825407](https://github.com/ilancooke/finbot-earnings/actions/runs/40330825407).
The user approved [Deploy 40393601425](https://github.com/ilancooke/finbot-earnings/actions/runs/40393601425)
after its prepare job validated the exact clean CI artifact. Release asset SHA-256
was `e8e970ffa074829acd9b61e13610d01c9341d22728a049bbf14252ec66da7201`;
assembly SHA-256 was `7d1559a53318b8334a0b0bce84e214b8ed3b58de79f1ff8ca757c42857a11bed`.
Consumption was false and the frozen fiscal digest matched. The diff's lookup-role
warning fell back to the plan identity and did not cause the deployment failure.

The worker failed with: reserving two executions would decrease the account's
unreserved concurrency below its required minimum of 10. User-provided
`get-account-settings` output confirms regional total/unreserved concurrency
**10 / 10**. `describe-stacks` confirms **ROLLBACK_COMPLETE**, termination
protection **true**. The worker never became available; no live extraction test
was dispatched and the USD 5 allowance is unchanged.

The user chose **no function reservation**, retaining SQS maximum concurrency two.
Omit ReservedConcurrentExecutions entirely; zero would disable invocation. The
queue source still starts at most two simultaneous invocations, but shares account
capacity with other Lambda workloads. Direct Lambda invocation has no function-level
two-execution cap; other invocation paths must be deliberate. Extraction behavior,
provider attempts and output identities are unchanged. No quota increase is needed
for the reservation after this source change.

Rollback logs show DELETE_SKIPPED for the table, all five queues, dedicated secret
and log group; policies/subscriptions/topics were rolled back. A pending alarm email
subscription was detached during rollback. Inventory actual state before recovery;
retain original records, messages and any securely populated credential. A retry of
the old artifact would repeat the reservation error. The ROLLBACK_COMPLETE stack
and retained named resources also need an explicit recovery/import plan before a
new protected release can succeed. Do not silently delete retained resources to
avoid name collisions. Reconfirm the final alarm subscription after successful
recovery rather than relying on the first attempt's email.

The subsequent reviewed import and protected disabled deployment completed this
recovery. See RELEASE_EVIDENCE for the recovered stack, artifact and output IDs.
The following initial inspection/setup notes are historical reference.

## Observed prerequisites

The following records the initial 2026-10-25 inspection. The deployment-attempt
section above supersedes its earnings/GitHub state; producer observations remain
historical evidence and should be rechecked before activation.

Read-only AWS MCP checks used account `559007813222`, principal `codex-readonly`,
region `us-east-1`. `DescribeStacks` reports `finbot-earnings-prod` does not exist.
No earnings table, queues, dedicated secret or earnings GitHub roles were found.
There is consequently no earnings backlog to measure yet; measure again after the
disabled deployment creates the subscribed queue.

The producer topic `arn:aws:sns:us-east-1:559007813222:finbot-prod-filing-ready`
exists, with zero confirmed/pending subscriptions at inspection. The source bucket
`finbot-prod-state-artifacts82dd59a1-8gt63rcgmaua` exists in us-east-1 and uses
AES256 server-side encryption. Its objects are under ticker prefixes, not `filings/`.
Producer task definition `finbot-prod-ingestion:32` references that topic and image
`sha256:b9882885cb763add9f0ddf5524ed6e51f95681d6adf778f6b656bd434ea007d2`.
This is a task-definition observation, not proof of a running task version.

A real immutable FilingReady 1.0 is available in producer table `finbot-prod-filings`:
filing `0000773840-26-000143`, HON, snapshot
`5e2356665a6b6d326eb81852e4d53fca331430c67ddfdfeb53be502d9cf9193e`.
Its reserved `accession_number` is
`__filing_ready__/0000773840-26-000143/5e2356665a6b6d326eb81852e4d53fca331430c67ddfdfeb53be502d9cf9193e`.
Its `event_json` retains readiness `2026-10-22T14:35:47.681581Z` and a complete
35-member manifest: one HTML plus 34 JPEGs. All 35 S3 HeadObject results match
manifest byte lengths/content types and use AES256. No source objects were changed.
A real worker GetObject/inference check remains required after deployment.

GitHub API inspection found public repository ID `1350331204`, owner ID `8453151`,
OIDC `use_default=true`, `use_immutable_subject=true`, prefix
`repo:ilancooke@8453151/finbot-earnings@1350331204`. Production environment lookup
returned HTTP 404; repository Actions variables are empty. Existing main CI
[40267303486](https://github.com/ilancooke/finbot-earnings/actions/runs/40267303486)
succeeded at `abc33ca2fd6b120f044fc0ce02b985353a439be5` before these changes;
it is **not** a release artifact for this work.

## External setup before release

The user completed this procedure on 2026-10-26; retain it as the setup reference.

The AWS owner reviews `infra/cdk/access_app.py` and its separate synthesized assembly
`build/release-access`. It imports the existing GitHub OIDC provider and creates
only earnings plan/deploy roles and policies. Do not change producer roles/trust.
Reproduce the review artifact without AWS calls:

```bash
JSII_RUNTIME_PACKAGE_CACHE=/tmp/finbot-earnings-jsii \
  node_modules/.bin/cdk synth --app '.venv/bin/python -m infra.cdk.access_app' \
  --output build/release-access --strict --no-lookups
```

After explicit bootstrap approval, an authorized AWS administrator can apply that
assembly. It is deliberately separate from the protected application release:
missing release roles cannot create themselves. Review its template/diff before
that action. The plan role allows template/stack inspection only; the deploy role
can assume the account's existing CDK deploy/file-publishing roles. Existing
`CDKToolkit` is version 32 and uses an AdministratorAccess CloudFormation execution
role. This inherits that bootstrap authority; it does not narrow the account's
existing execution role or provision another administrator policy.

The repository owner creates GitHub environment `production` with a required
reviewer and exactly one allowed deployment branch rule: branch `main`. Set
repository variables `EARNINGS_PLAN_ROLE_ARN` and `EARNINGS_DEPLOY_ROLE_ARN` from
the access-stack outputs. Deploy preflight reads these environment rules before
assuming AWS credentials. The deploy OIDC subject ends `:environment:production`;
the plan subject ends `:ref:refs/heads/main`, using the immutable prefix above.
Recheck OIDC customization if ownership or repository settings change.

For subsequent source fixes, review and commit/push when authorized. Wait for
successful push CI on that exact main commit.
It must build the fiscal bundle, pass the native Linux/Python 3.13 target check and upload
`earnings-release-<full SHA>`. Local dirty-source artifacts are review previews;
`verify_release` intentionally refuses them for deployment.

## Build and review

```bash
.venv/bin/python -m compileall -q src tests infra scripts
.venv/bin/python -m pytest
.venv/bin/python -m build
# Local macOS/other development hosts build without target verification:
.venv/bin/python scripts/build_lambda.py
# Hosted Linux x86_64/Python 3.13 CI adds --verify-target.
JSII_RUNTIME_PACKAGE_CACHE=/tmp/finbot-earnings-jsii npm run synth
.venv/bin/python -m scripts.release_manifest
git diff --check
```

The builder installs the fully pinned binary closure for Python 3.13 Linux x86_64.
The target check runs natively on Linux x86_64/Python 3.13 with isolated asset-only
imports and a network guard. It validates the deployment config pin, dependency
versions and JPEG/PNG/GIF decoding without Docker. Other local hosts can build the
asset but must rely on CI for target verification. Changes to frozen
extraction behavior require new attributable evaluation; dependency/platform work
must preserve [parity](PRODUCTION_PARITY.md).

Manually dispatch Deploy for the exact successful-CI main SHA. Its prepare job
verifies commit, clean source, assembly and Lambda asset checksums, packaged fiscal
digest and consumption state, then shows the read-only template diff and manifest.
The GitHub production reviewer approves that concrete release. Apply uses that
assembly without rebuilding. Retain workflow URL, manifest, diff, outputs and
Lambda alias/version. First release must have `consumption_enabled=false`.

## Disabled deployment and secure provider setup

After protected deployment, record actual stack outputs and verify the event source
mapping is disabled. The dedicated secret is named
`finbot-earnings-prod/openai-project-key`; its full ARN is `OpenAISecretArn`.
The AWS owner opens that exact secret in Secrets Manager, chooses a new secret
value in **plaintext**, and securely supplies the dedicated OpenAI project key as
the entire SecretString, without JSON or wrapping quotes. No random key is generated
by CloudFormation. Verify AWSCURRENT exists via DescribeSecret metadata; do not
retrieve or print it for inspection. Runtime GetSecretValue access is tested through
the controlled worker check. Use the same secure console flow for rotation.

The provider owner verifies project model access, funding and rate limits in the
OpenAI UI. SQS concurrency starts at two. The user reports 2M TPM, 5,000 RPM and 50,000 IPM
for gpt-6-luna; the measured direct smoke fits these limits. Monitor actual issuer
traffic and shared organization/project usage as described in RELEASE_EVIDENCE.
Funding is user-managed. API tests share **USD 5 cumulatively**; the HON direct and
TSM queue tests used an estimated USD 0.008010475, leaving USD 4.991989525 estimated
allowance and no unknown usage. Before each test reserve a conservative cost estimate including image
input/output and any remaining retry attempts. Inspect exact usage and reconcile
unknown attempts before further dispatch; stop conservatively within the allowance.
No application spend cap or spend alerts exist.

The user confirms the SNS email to `ilancooke@gmail.com`. Verify the subscription
ARN is confirmed, then test the alarm notification path with an authorized SNS
publish and record receipt. The current subscription and successful topic-test receipt are recorded in RELEASE_EVIDENCE.

Use actual outputs to set the operator environment: `AWS_REGION=us-east-1`,
`EARNINGS_TABLE_NAME`, `EARNINGS_SOURCE_BUCKET`, `EARNINGS_TOPIC_ARN`,
`EARNINGS_QUEUE_ARN`, `FILING_READY_TOPIC_ARN`, `EARNINGS_FISCAL_CONFIG_SHA256`,
`EARNINGS_OPENAI_SECRET_ARN`, and `EARNINGS_OUTPUT_QUEUE_URL`.
Attach `OperatorInspectionPolicyArn` to a deliberately selected operator identity
for GetItem/Query and non-deleting output peeks. Attach `OperatorRecoveryPolicyArn`
only to identities authorized for charged inference/publication. Policies are
unattached at creation. Provisioning secret values, replaying input, invoking the
worker, reading upstream notification records and SQS redrive require separate
explicit operator access; neither policy grants these administrative operations.

## Controlled genuine-snapshot replay

With approved live-test allowance and first-release prerequisites satisfied, fetch
the immutable producer notification named above using strongly consistent GetItem,
extract its `event_json` unchanged into a local `filing-ready.json`, and validate
it with `FilingReady.parse`. Preserve the entire original manifest, snapshot and
readiness. Do not synthesize a subset, change its source identity or publish a new
notification to the shared producer topic.

Wrap that payload for the earnings worker and save it for the explicit replay:

```bash
jq -c --arg topic "$FILING_READY_TOPIC_ARN" \
  '{Type:"Notification",TopicArn:$topic,Message:(tojson)}' \
  filing-ready.json > earnings-notification.json
```

A controlled disabled-worker smoke invocation uses an SQS-shaped `Records` envelope
around this saved wrapper, the actual earnings input queue ARN, and a unique
message ID. The handler intentionally rejects raw FilingReady/direct evaluate
requests. Record the invocation as an explicit operator replay, not a naturally
received producer notification. Inspect persisted acceptance/event/SNS acknowledgment
and output receipt. This does **not** prove the SQS trigger.

Before activation inspect input SQS visible/in-flight/delayed counts and oldest
message age. Use CloudWatch for age; a ReceiveMessage inspection changes receive
counts/visibility. Estimate backlog catch-up from observed extraction duration,
input size/usage, two concurrent workers and provider quotas; separate catch-up
latency from normal traffic. Process every retained message. Do not purge, silently
skip, or enumerate historical S3 to backfill. Resolve incompatible inputs and
funding concerns before enabling.

Change only the intended release configuration to `consumption_enabled=true`,
commit/push when authorized, wait for exact successful CI and use the same protected
Deploy review. Keep true for subsequent normal releases. To prove fresh extraction
via the trigger after the direct smoke, choose another genuine producer snapshot
whose work does not already exist; resending the direct-smoke snapshot only proves
deduplication. An authorized operator may submit its saved wrapper to the earnings
input queue explicitly:

```bash
aws sqs send-message --region us-east-1 --queue-url "$EARNINGS_INPUT_QUEUE_URL" \
  --message-body file://earnings-notification.json
```

Record the submission ID/time as operator replay. Confirm an actual event-source
mapping invocation and accepted EPS-bearing event received by inspection SQS.
Use `earnings-ops output --limit 10` and `event EVENT_ID` / `inspect WORK_ID`.
Record filing/snapshot/work/event IDs, config, persisted response/usage, publication
ack/time, queue message ID/SentTimestamp, receive metadata and inspection time.
SQS SentTimestamp is enqueue time; inspection time is not initial receipt time.
Resubmit the same wrapper and verify the saved work/event ID is reused without
another provider attempt. Do not run paid failure experiments to duplicate the
offline saved-publication-recovery evidence.

This sequence completed on 2026-10-26. TSM input message
`e589ffd3-5126-43d9-b102-93adb75548cb` produced output message
`609ffba9-a7a5-4172-b1d0-cacadad94b69` in 12.547 seconds from input enqueue to output
enqueue. Its duplicate was handled in 49 ms; durable provider/publication counts
remained one. Exact identities, raw evidence locations, receipt-based cost and
timing definitions are in [RELEASE_EVIDENCE.md](RELEASE_EVIDENCE.md).

## Routine operations, pause and rollback

```bash
earnings-ops list review_required --limit 50
earnings-ops list processing_failed --limit 50
earnings-ops list no_eps_extracted --limit 50
earnings-ops inspect WORK_ID
earnings-ops retry WORK_ID
earnings-ops reprocess WORK_ID --run-id UNUSED_NON_INITIAL_ID
earnings-ops output --limit 10
```

Use real IDs from listings. `retry` can charge/publish; it preserves provider attempt
reservations and resumes failed checkpoints. `reprocess` makes a fresh paid run and
new event identity. Unsupported selected formats/bounds require upstream resolution
or a new supported snapshot, never dropping attachments. DLQ redrive is deliberate:
inspect/fix the cause, rearm failed work if appropriate, then use SQS console redrive
from FailedWork to the input queue. Redrive does not reset provider reservations.
For SNS delivery DLQs, distinguish upstream wrapped FilingReady from output raw
`earnings.extracted`; never redrive output into the input queue. Recover output
subscriber delivery using the saved immutable event, without new extraction.

A deliberate pause releases `consumption_enabled=false` through the same protected
workflow. For urgent incident pause, an authorized operator may disable the mapping
in AWS and record/reconcile that drift before the next release. Leave queues and
storage intact. Roll back through a reviewed successful-CI artifact with compatible
fiscal v2 storage and the desired consumption state. Pre-fiscal Nova artifacts are
incompatible. An older disabled artifact pauses consumption: review that field
explicitly. Normal updates have no forced disable/enable cycle.

Handler logs include work/event/outcome, queue-to-invocation delay, invocation time
and processing duration without source/secret/provider error bodies. Persisted
receipts retain preparation/extraction times and token usage/unknown flags; work
state retains first claim, outcome/publish times and readiness-to-publication delay.
Use these with Lambda duration/queue age and downstream receipt metadata. Nine
alarms cover input/output delivery DLQs, failed SNS output delivery, input age
(900 seconds), worker errors/throttles and partial-batch processing failures. Review
and empty results remain CLI-visible. No numeric latency SLA is claimed.

Milestone 6 remains incomplete until the enabled queue-triggered event and actual
inspection receipt are recorded with deployed identities and the live-test ledger.

## Verified audit-only release and recovery — 2026-12-06 Phoenix

Notifications commit `a475476e9ea069c6cf03790e309e4031d8791c38` passed
CI **47713508126**. The user built, synthesized, reviewed the Lambda-only diff
and deployed the private production assembly. Read-only inspection confirmed
`finbot-notifications-prod` UPDATE_COMPLETE, Lambda Active/update Successful,
and asset `bb504866d77816dcfaff5a58e2460313f9e0ea5d56485deb8f4020ab788994e7.zip`.

Earnings commit `a8da69a8815a2301bfbb4779c55c094adae13da2` passed CI
**47713317776**. Protected Deploy **47714727645** verified the exact artifact
and assembly checksum; its reviewed diff changed only Lambda code/configuration,
version and production alias. After user approval it succeeded. AWS inspection
confirmed UPDATE_COMPLETE, production alias **version 4**, Active/update
Successful, configuration digest
`25453494d9822242db3ab71b3fcfc782fcf6f423161e15a3bbd3d9bd0dd989d8`, and
asset `72e932ae29fe6d5dfde5af05ca60cce0b322fe3f77b7fdf32361eb639f099483.zip`.
The existing SQS mapping remained Enabled on the production alias, batch one,
maximum concurrency two. No filings deployment or new resources were needed.

The user then ran four targeted `reprocess` commands under fresh
`audit-only-20261206-*` run IDs. Every new work item was accepted, with one
provider attempt and one publication attempt. Read-only receipt inspection
verified saved native responses, retained supporting evidence, configuration
`eps-openai-luna-v7-v2`, policy `issuer-identity-v1` and
`financial_evidence_checked: false`. Exact-event-ID Gmail searches confirmed
all four messages. No independent financial accuracy assessment is claimed.

| Ticker | Filing | Event suffix (`earnings.extracted:1.0:` prefix) | Published at (UTC) |
| --- | --- | --- | --- |
| CEG | `0001868275-26-000119` (10-Q) | `ae1481fd0b2731570c197585daeaf1e7e55ecfa863ffcd633f1c5f96282e9e58` | `2026-12-06T23:20:37.437420Z` |
| NEE | `0000753308-26-000077` (8-K) | `db51c5490158a32b2416bce1b34003ca076419e9d642f8100d6139007a330162` | `2026-12-07T02:10:12.191981Z` |
| CEG | `0001868275-26-000116` (8-K) | `fb8e2603aaa823752c65e926720daace5ee9689bbef53d636d5a132e9f6f8c74` | `2026-12-07T03:04:27.485675Z` |
| NEE | `0000753308-26-000081` (10-Q) | `215241fc7c53784dbb8f6e5cb9d5554dcf5fd1fed6e6ce3003cbfb8d909c1127` | `2026-12-07T03:07:01.545751Z` |

Returned Q3 FY2026 EPS (USD): CEG 10-Q and 8-K reported 5.19 / adjusted 5.06;
NEE 8-K reported 2.28 / adjusted 1.24; NEE 10-Q reported 2.28 / adjusted empty.
These are observed model outputs, not independently verified golden labels.
The initial four review records remain historical; fresh work/event identities
record recovery. Original reviews must not be repeatedly reprocessed to clear an
old status listing. Monitor future traffic and evaluate accuracy separately in
`finbot-filing-evals`.

All production mutations, provider extraction calls and resulting email sends
were initiated by the user's deployment/reprocess commands. Assistant tools were
read-only for AWS and Gmail. This documentation update changes no runtime code.
