# Earnings delivery implementation and installation boundary

**Deploy Guard retirement — 2026-12-28:** all three service cutovers are complete.
The GitHub App, two dedicated AWS stacks, webhook table and pinned host ZIP version
are removed; App-only source was retired from workspace tooling. The dedicated
secret has 30-day recovery until 2027-01-27 17:13:51.395 UTC; restoring it cannot
restore the App. Audit logs retain 30-day event retention, owner `ilancooke`, group
review 2027-01-27; group deletion requires separate authorization. Service resources,
shared release storage/tooling, historical authorization/qualification objects and
release receipts remain. Current proof validation still needs those old evidence
objects. Routine delivery and recovery use the installed owner-reviewed-main policy.

**Delivery enabled after the [repository rename](REPOSITORY_RENAME.md).**
The identity pin now selects `ilancooke/finbot-evidence`. The historical v2 proof
belongs to the former identity. The installed v3 proof links that authorization
to the new access fingerprint and fresh qualification. Keep the original proof intact.

Routine main pushes deploy their exact native-tested CI ZIP through the
restricted application executor. Infrastructure/settings changes retain owner
review. The original production ZIP is privately archived, the legacy deployment
identities are retired with explicit deny policies, and all three main-only
environments retain administrator bypass off. Step 4 replaced earnings' App rules
with schema-2 `owner-reviewed-main-v1` authorization; owner-reviewed main is trusted,
including deployment code. Supported infrastructure/settings still require owner
review; tooling paths alone do not. See the [cutover record](CICD_POLICY_TRANSITION.md).
Fresh installations still default off; the original phase-0 setup specification
remains a historical proposal, not standing cloud authorization.

## Completed rollout evidence

Reviewed migration
[52182285962](https://github.com/ilancooke/finbot-evidence/actions/runs/52182285962),
actual restricted-role qualification
[52182808002](https://github.com/ilancooke/finbot-evidence/actions/runs/52182808002)
and normal main-push acceptance
[52183326785](https://github.com/ilancooke/finbot-evidence/actions/runs/52183326785)
passed. The application acceptance required no manual deployment approval and
preserved enabled consumption and fiscal/runtime settings. Repository flag
`EARNINGS_DELIVERY_ENABLED` and automatic mode were enabled at that checkpoint. One-time installation,
seed and qualification instructions below are not routine release steps.

## Phase-0 baseline and preserved behavior

Phase 0 found the production alias on version 6, enabled SQS consumption, Python
3.13/x86_64, matching latest/alias ZIP checksums and all 28 application files matching
main. The fiscal pin matched current `eps-openai-luna-v7-v3`; capacity/discovery
passthrough were already deployed. Exact private identities and checksums remain
in the workspace inventory outside Git. Revalidate actual state before rollout.

This work preserves source/output event contracts, model/provider/configuration,
secret references, enabled consumption, saved jobs/events/attempts and operator
recovery semantics. It performs no paid model calls, Lambda invocation, queue read,
redrive, replay or email send. Deployment health is not a financial-quality test.

## Implemented path

- `ci.yml`: credential-free PR/main checks, build one deterministic ZIP, isolated
  native Linux x86_64/Python 3.13 verification of that ZIP, frozen fiscal identity,
  schema/HTML/image decoders, synthetic application/access synthesis, pinned actions
  and workflow lint. Public artifacts contain only ZIP and attributable manifest.
- `deploy.yml`: reusable trusted-main coordinator, also manually dispatchable for
  retry. One lock covers private planning, approval, apply and verification. Normal
  delivery starts from its successful CI check without choosing a run or SHA.
- `rollback.yml`: current main code, same coordinator/lock, retained compatible ZIP
  and successful S3 receipt, independent of GitHub artifact retention.
- `release_core.py`: artifact/checksum/ZIP security, strict code-only classification,
  conservative compatibility, unchanged-version reuse, typed version references
  including the existing version output, sanitized public summaries.
- `release_aws.py`/`release.py`: scoped metadata reads, drift/baseline/current-main
  rechecks, private reviewed assembly, explicit executor, actual alias/configuration/
  SQS health, immutable successful archive and private failure diagnostics.
- `delivery_access.py`: separately administered archive, three exact environment
  OIDC identities, two scoped CloudFormation executors and a maximum runtime boundary.
  `access_app.py` delegates to the offline setup entry point; it no longer proposes
  bootstrap-assuming roles. Legacy access definitions remain for audit; both old
  delivery identities have explicit deny policies and cannot serve as a bypass.

See [the operator runbook](RELEASE_RUNBOOK.md) for routine release, pause, retry,
rollback and failure handling. Existing release/launch evidence is retained in
[RELEASE_HISTORY.md](RELEASE_HISTORY.md).

## CloudFormation and runtime permissions

Each apply uses direct `UpdateStack` on the exact earnings stack and **explicitly**
selects its scoped executor. Role conditions deny omitted/wrong execution roles,
including reuse of the stack's old administrator association. PassRole permits only
the selected executor to CloudFormation. The private-asset template removes the legacy bootstrap-version parameter/rule.
Baseline inspection recognizes only that exact numeric CDK bootstrap metadata
parameter while migrating; other resolved runtime parameters block release.
No generic bootstrap-role assumption,
change-set execution, access-stack update, CDK deploy or hotswap is available.
[Service-role reuse](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-iam-servicerole.html)
means restricting PassRole alone would not close the old privileged path.

The application executor allows only owned function code/version/alias operations
and necessary reads. It explicitly denies function configuration/deletion and IAM
mutation. Versions retain both deletion/replacement policies. Infrastructure has
bounded update authority over existing earnings resources and the worker role's
inline policy, with only the exact worker role passable to Lambda. It cannot change
trust, remove/replace the runtime boundary, edit operator managed policies, modify
its own roles/access stack, create subscriptions, read credentials, send messages,
write business records or delete data resources. Larger migrations need separately
reviewed administrative access; approval cannot make unsupported changes executable.

The separately administered runtime maximum preserves the worker's existing table
Get/Put/Update/Delete/ConditionCheck/Query, producer S3 reads, exact project-secret
read, output SNS publish, input SQS consumer permissions and log writes. Optional
source KMS decrypt is restricted to the exact key through regional S3. These are
**worker** capabilities; no delivery identity receives them. An administrator must
attach this boundary before enabling infrastructure credentials. The pipeline
verifies it and the service template preserves it. If attachment causes drift,
reconcile that exact reviewed change administratively before seeding/planning.

AWS's Lambda CloudFormation update handler lists both configuration and code APIs.
Phase 4 proved actual code-only success through the restricted provider path and
the required permission denials. The application executor still denies configuration
updates. Installed bindings enable automatic mode with immutable proof; fresh setup
bindings default false until qualification succeeds. If later provider/access
changes invalidate that proof, block releases and requalify rather than broadening
the routine executor. See
[Lambda provider behavior](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-lambda-function.html)
and [CloudFormation condition keys](https://docs.aws.amazon.com/service-authorization/latest/reference/list_cloudformation.html).

### Drift without provider credential access

AWS's current `AWS::SecretsManager::Secret` read handler lists `GetSecretValue`.
Delivery must never receive it. `DetectStackDrift` therefore passes an explicit list
of owned resource logical IDs **excluding the secret** (bounded to 100). Snapshot
verification separately describes the exact secret's non-secret metadata and rejects
deletion, rotation, replication, a changed name or customer key. Its template remains
immutable under ordinary release classification; secret value administration is a
separate operation. No `GetSecretValue` grant is added to planning or either executor.
This is an explicit coverage limit, not a claim to detect secret-value changes.

Other provider reads cover own roles/operator policy metadata, three exact existing
subscriptions, queues, table, topics, function/alias/mapping, logs and alarms. They
are granted to both caller identities and possible associated executors, so the next
drift check still works after executor association changes. They include no queue
messages, log events, stored business records, source documents or secret values.
CloudFormation type-configuration lookup and Logs group/resource-policy describes
require wildcard resource scope. Review account-wide metadata/extension-configuration
visibility during installation. Drift support is property/resource dependent;
`IN_SYNC` alone is not universal verification. Explicit runtime checks supplement it.
See [drift prerequisites](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-cfn-stack-drift.html).

Workflow SDK actions were generated with IAM Policy Autopilot 0.5.0 into a private
baseline. `sdk-actions.json` is an analysis catalogue, not a deployable policy. The
access stack selects only the reviewed capability subset and scopes its resources/
conditions. It excludes extraneous inferred permissions such as S3 ACLs, generic
stack listings, stack-policy updates and secret values. Provider capabilities were
also checked against AWS's read-only `DescribeType` handler schemas. Regenerate the
baseline when SDK calls change, using protected account/region and private output:

```bash
DISABLE_IAM_POLICY_AUTOPILOT_TELEMETRY=true uvx iam-policy-autopilot@0.5.0 generate-policies \
  "$PWD/scripts/release_aws.py" "$PWD/scripts/release.py" "$PWD/scripts/release_history.py" \
  --account "$AWS_ACCOUNT_ID" --region "$AWS_REGION" \
  --service-hints cloudformation lambda s3 sts iam secretsmanager --pretty \
  > "$PRIVATE_REVIEW/sdk-baseline.local.json"
```

## One-time private setup preparation

Create an ignored `*.local.json` copy of `infra/delivery/setup.example.json` with
revalidated account/region, archive bucket, existing runtime-role/mapping identities,
exact original bootstrap ZIP ARN, exact three existing subscription ARNs, producer
bucket, provider secret ARN (never value), two existing operator policy ARNs and
optional source KMS key. The legacy asset grant is read-only for migration rollback;
no bootstrap publication or administration is allowed. Keep actual runtime settings
in a separate private config. Do not substitute example or initial disabled settings.

```bash
JSII_RUNTIME_PACKAGE_CACHE=disabled CDK_DISABLE_CLI_TELEMETRY=1 \
  .venv/bin/python -m scripts.prepare_delivery_setup \
  --config /private/path/earnings-delivery.local.json \
  --output /private/path/earnings-delivery-review
```

Output must be new and outside Git (or ignored build storage). Directories/files
are owner-only. The bundle contains an access assembly, GitHub payloads, disabled
bindings and review prerequisites. CI runs `--example` only. No preparation command
applies resources or GitHub settings. Initial generated payloads **retain the existing
production reviewer**; removing it is a separate final step after effective proof.
The phase-0 proposal records the eventual automatic gate, not initial migration.

During the separately authorized phase-4 migration: drain/retire pending legacy jobs,
publish with new delivery disabled, revalidate baseline, review/apply access and
runtime boundary, install main-only environments/admin bypass disabled, preserve the
existing production reviewer, seed original deployed evidence, approve the initial
migration and verify hosted/native checks and effective permissions. Retire the
old `finbot-earnings-release-access` bootstrap-assuming permissions explicitly; local
changes do not revoke installed roles. Verify old identities cannot retain a bypass.
Only after genuine proof should automatic mode and reviewer removal be considered.

## Protected settings

| Scope | Setting | Purpose |
| --- | --- | --- |
| Repository variable | `EARNINGS_DELIVERY_ENABLED` | Missing/false disables ordinary delivery, retry and rollback |
| Every production environment variable | `AWS_REGION` | Explicit installation region |
| `production-plan` secret | `EARNINGS_PLAN_ROLE_ARN` | Planning identity |
| `production-plan` secret | `EARNINGS_CONFIG_JSON` | Exact existing runtime settings, consumption/fiscal pin/contact |
| All three environments secret | `EARNINGS_DELIVERY_BINDINGS` | Same target/archive/executor/seed/proof bindings |
| `production` secret | `EARNINGS_APPLY_ROLE_ARN` | Restricted application identity |
| `production-infrastructure` secret | `EARNINGS_APPLY_ROLE_ARN` | Distinct approval-gated infrastructure identity |

Bindings contain no provider credential or recipient. Apply receives the protected
version-pinned plan rather than separate runtime settings. `FINBOT_EARNINGS_CONFIG`
is mandatory for manual synthesis; the historical tracked config is not a default.
New private JSON is ignored and excluded from distributions; only synthetic settings
are used by public CI. Recheck immutable OIDC subjects during setup.

## Seed, authorization proof and archive

Archive the original live ZIP without rebuilding, rechecking source parity, Lambda
checksum, runtime and native target. On an authorized Linux verification host,
`scripts.validate_release --existing-deployment` verifies the original ZIP and marks
`artifact_origin=verified-deployed-seed`; source match and verification-run identity
do not claim original CI build provenance. Normal manifests use `ci-build`.
Installer-only `python -m scripts.release seed --artifact <verified-directory>` with
protected bindings, `GITHUB_SHA=<matching-clean-source>`, and `RELEASE_ID=seed-<hex>`
checks actual Lambda code/source and writes archive objects only. It is unreachable
from delivery workflows. Replace initial bindings' seed placeholder with that ID
before seeding. No such operation has run during phase 2.

For automatic mode, the administrator writes a conditional immutable private
`authorization/...` object; delivery roles cannot write that prefix. Bindings pin
its key/version/SHA256. JSON identifies stack/account/application executor, current
`AWS.access_fingerprint()` and every check in `PROOF_CHECKS`: actual application
success, denied missing/wrong executor/IAM/configuration/change-set/bootstrap/other
stack, exact provider path, archive seed and GitHub gates. Keep evidence private.
Changed installed trust/inline/runtime-boundary policies invalidate proof. Validate
session/resource/organization policy effects during rollout; offline assertions and
Access Analyzer syntax checks are not effective enforcement evidence.

Immutable evidence writes require TLS, AES256, `If-None-Match: *` and a real S3 object version.
There is no lifecycle expiry or evidence overwrite/delete grant. Plans pin ZIP/tree,
source/run/attempt/fiscal/lock/verifier identities, target, baseline, assembly and
bindings checksums. Successful ZIP/assembly/bundle and the final receipt live under
`releases/<id>/`; receipt is written last. Partial failures cannot become rollback
targets. Intermediate GitHub artifacts expire after 14 days; successful S3 releases
do not depend on them. Monitor archive growth before reviewing any cleanup policy.

Rollback uses current template/tools and retains current settings/history. Exact
compatibility plus the artifact fiscal pin must match. `earnings-processing-v2`
is the explicit stored-record/retry compatibility contract: revise it and recovery
rules for incompatible future changes. Infrastructure equality alone does not prove
semantic compatibility. The first migrated successful release becomes the normal
archive-compatible rollback baseline; the original seed remains emergency evidence.
Templates above the inline 51,200-byte limit stop for a reviewed transfer extension.

## Verification

Run repo-local full pytest, compile, pip check, distribution build, strict synthetic
application/access synth and pinned actionlint. Fake clients/Stubber and temporary
state exercise classification, stale/tampered inputs, mixed/settings/pause routes,
retry expiry, private failures, retained rollback and original resource identities.
Hosted CI additionally executes Linux native wheels; workstation tests do not.

## Phase 3.5 release controls

The seed creates a versioned `current.json` pointing to its verified receipt.
Planning reads the pointer and checks the receipt checksum and live signature
without listing historical releases. Only deployment roles can advance this
key with the previously observed ETag and `If-Match`. The planner cannot.
Immutable objects keep conditional creation, encryption and retention.
An intent binds the candidate version and prior pointer before mutation.
The verified receipt closes the evidence bundle before the pointer advances.
A retry accepts existing evidence only when its bytes match.

A completed rollback may change timestamps and revision tokens. The recovery
comparison still checks stack identity, executor, application, configuration,
permissions and trigger or service state. Active updates, failed rollbacks and
incompatible releases block. Keep runtime health checks and access fingerprint
verification in each job. The historical schema-2 proof requires actual
`pointer_scope_verified` and versioned owner-reviewed-main gate evidence. It makes
no independent-App protection claim; original immutable qualification and old
authorization remain historical. Fresh examples contain no affirmative checks.

For `finbot-evidence`, schema 3 adds the new identity, current access fingerprint
and a separate qualification. The validator checks the previous proof by reversing
only the three expected environment subjects in memory. Live roles trust only the
new name. Keep both generations of versioned evidence available.

The following App procedure records the original Phase 4 installation and is
superseded for earnings by Step 4. Do not reinstall its rules or tooling pins.
The original activation installed the independent App rule in all three environments
and pinned its approved revision outside the repository. That policy required
independent review for deployment tooling. The current policy instead trusts
owner-reviewed main. Both retain exactly the infrastructure owner, main-only
branches, no administrator bypass, permission qualification and scoped executors.
Review the private candidate diff before approving supported infrastructure changes.

## Phase 4 baseline compatibility

The original deployed earnings ZIP includes historical Python bytecode caches.
Installer verification preserves its exact bytes and verifies the live checksum,
application source parity and native imports. Only `verified-deployed-seed`
artifacts permit those caches; ordinary CI artifacts still reject bytecode.
The seed is retained as original emergency evidence, not rebuilt as a substitute.

SNS reports subscriptions managed by separate resources or consumer stacks as
aggregate topic drift. Drift checks inspect resource differences: only added
aggregate subscriptions are allowed when the topic defines no inline subscriptions.
Topic setting changes, removed subscriptions and changes to every owned standalone
subscription remain blocking. Deployment does not delete downstream subscriptions.

## Original qualification and historical independent approval

The one-time **Qualify restricted application delivery** workflow requires owner
review and automatic mode off. It updates only the code location of the same
verified bytes using the actual application identity, checks the denied privilege
paths and records unchanged configuration and consumption. It does not invoke the
worker, call a model, read a queue, replay work or send a test event.

The original administrator verified GitHub gates and the App, retained immutable
qualification/authorization evidence and pinned its object version/SHA and access
fingerprint in protected bindings. Original tooling needed separate independent
approval. Step 4 supersedes that App requirement and preserves actual qualification
and historical evidence. Service roles still cannot write authorization evidence;
a changed access fingerprint blocks release. Permission simulation alone does not
replace qualification.

## Verified simplification acceptance

Step 4 published the policy implementation with earnings delivery disabled and
required exact hosted CI [52314539957](https://github.com/ilancooke/finbot-evidence/actions/runs/52314539957),
including native Linux/Python 3.13 ZIP verification. The private administrator
transition reused actual original permission/provider qualification only after
unchanged access, provider source/toolchain, healthy receipt and new gates were
verified. It installed new immutable policy/proof objects and identical bindings
in all three environments. Existing evidence was not changed or relabeled.
No IAM grant or runtime setting changed. Fresh clients verified proof/access and
unchanged runtime/receipt before reopening the delivery flag.

Normal main CI [52315767982](https://github.com/ilancooke/finbot-evidence/actions/runs/52315767982)
then deployed a harmless package-description change automatically, without App or
manual application approval. Exact tested/archived bytes, fiscal/provider settings,
production alias and enabled mapping were verified. The subsequent documentation-only
push uses the same planner and must report `noop`, leaving runtime/receipt unchanged.
Final run identities and evidence are in the workspace Step 4 checkpoint.
