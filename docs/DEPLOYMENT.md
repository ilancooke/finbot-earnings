# Production delivery and recovery

Routine source changes deploy automatically after CI. Infrastructure and
settings changes retain owner approval. The restricted application role passed an
actual CloudFormation code update and permission-denial qualification. The original
authorization proof binds the previous access fingerprint. The [repository rename](https://github.com/ilancooke/finbot-evidence/blob/43524394891e7ddaa73a2038f2003909ec163b76/docs/REPOSITORY_RENAME.md)
linked that proof to the new identity through fresh qualification and a v3 authorization.
Historical launch and emergency references remain in
[RELEASE_HISTORY.md](https://github.com/ilancooke/finbot-evidence/blob/43524394891e7ddaa73a2038f2003909ec163b76/docs/RELEASE_HISTORY.md); do not repeat those setup operations.

## Installed owner-reviewed-main policy

The original installation used schema-2 `owner-reviewed-main-v1` authorization. Earnings' three
App rules are removed; exact main-only branches, no administrator bypass, immutable
OIDC and infrastructure owner review remain. The owner reviews before merging;
pipeline/tooling filenames alone do not require a second approval. This trusts
merged deployment code and is not independent protection against malicious merged
code or an administrator. See the [cutover record and recovery](https://github.com/ilancooke/finbot-evidence/blob/43524394891e7ddaa73a2038f2003909ec163b76/docs/CICD_POLICY_TRANSITION.md).

Actual supported infrastructure/settings changes require owner approval; unknown
changes block, including before an approved apply. Fiscal, artifact, baseline,
permission, rollback and consumption safeguards remain.

Manual qualification requires an explicit
`EARNINGS_DELIVERY_ENABLED=false` at both the review and execution jobs.

## Normal release

| Change | Operator action | Pipeline behavior |
| --- | --- | --- |
| Application | Push to main and watch CI | Test, build one ZIP, verify it natively, plan, deploy, verify, retain |
| Supported infrastructure/settings | Push, inspect private plan, approve the GitHub deployment | Apply the exact reviewed plan and verify |
| Documentation only | Push | Run checks; no runtime update if the actual target is unchanged |
| Retry a failed delivery | Run **Production delivery coordinator** on main and enter the CI run ID | Reuse its passed check artifact with current main tools and a fresh plan |
| Compatible rollback | Run **Roll back application** on main and enter a successful release ID | Restore retained code with current tools and current settings |

For a documentation-only merge, CI still runs checks and builds the ZIP. The
planner compares the proposed application and infrastructure with the verified
production baseline. Documentation is outside the runtime ZIP; when the actual
target and deployed code are unchanged, the planner selects `noop` and the apply
job is skipped. This is an actual-target comparison, not a blanket exemption for
Markdown filenames. A mixed documentation/code change follows the normal route.

Automatic code releases use the verified restricted executor. An access-policy
change invalidates the authorization proof and blocks release until requalified.
No App rule, tooling pin update or manual application approval is needed for routine
source/tooling changes. The planner routes the actual target; unchanged targets are
no-ops, compatible code is automatic and supported infrastructure requires review.
Missing or false `EARNINGS_DELIVERY_ENABLED` disables new delivery, retry and rollback
jobs; it does not pause queue consumption or cancel an active deployment.
No workstation build, SHA copying or CLI deployment is needed for normal releases.

CI is credential-free and uses synthetic configuration. It publishes only the
application ZIP and commit/run/attempt/checksum/fiscal-identity manifest. Native
Linux x86-64/Python 3.13 verification imports from the extracted ZIP with networking
blocked, loads its schema/frozen configuration, renders synthetic HTML and decodes
JPEG/PNG/GIF. It makes no model request or Lambda invocation.

Trusted-main planning uses protected production settings and the tested ZIP. Full
assemblies, configuration, deployed baselines and detailed failures remain in the
private S3 archive. Public summaries contain commit/release IDs, routing reason,
result and enumerated resource/property categories. Review values in the private
`candidates/<run>-<attempt>/bundle.json` and `assembly.zip` through the AWS console;
never paste them into public GitHub output. The apply job rechecks all checksums,
current main, classification and the exact deployed baseline. A changed baseline
or superseded commit blocks deployment; approval does not silently replan.

One coordinator lock spans planning, review, apply and verification for ordinary,
retry and rollback operations. Active operations are not cancelled. GitHub may
supersede pending runs; its concurrency queue is not FIFO. A newer release cannot
apply while an older infrastructure plan holds the lock. Re-run all jobs or use
retry for a fresh plan; rerunning only apply cannot bypass stale evidence.

## Existing alias and operational state

The existing `production` alias, SQS mapping, function, role, queues, table, topics,
subscriptions, secret, log group, alarms and unattached operator policies keep their
construct/logical identities. The runtime boundary, code and version checksums
and package archive location are part of the installed baseline.

Routine updates preserve the current fiscal configuration pin, provider secret
reference, environment, runtime, memory/timeout and enabled/paused consumption state.
Code-only authorization permits only code, retained versions and the alias version.
Settings/permissions/trigger changes require review. Subscription or provider-secret
resource changes, managed operator-policy changes, storage identity/schema changes,
retention reduction and resource removal require a separate migration, even with
ordinary infrastructure approval. The bounded infrastructure executor does not
support arbitrary new resources or shared-bootstrap administration.

Verification reads the actual template, latest/published code and configuration,
production alias/version, SQS target/state/batch/concurrency and secret metadata.
It reads no provider credential, business record, source document or queue message.
Resource health establishes deployment correctness, not financial accuracy or
end-to-end event delivery. No replay, paid smoke, redrive or email send is added.

## Pause, retry and rollback

**Currently off.** On 2027-01-01 the owner approved disabling the SQS mapping directly in
AWS and setting `EARNINGS_DELIVERY_ENABLED=false`, ahead of retiring this worker. The protected
`consumption_enabled` setting still says true, so the live mapping differs from the template.
Reconcile them before any new release. Re-enabling the mapping processes filings still queued.

For a deliberate pause, change protected `consumption_enabled` to false and start
a fresh reviewed main release. It disables the existing SQS mapping while retaining
messages/history/configuration. Resume is another reviewed setting change. There is
no disable/re-enable cycle around normal application updates.

Retry accepts only a completed main-push CI run for the current main commit whose
`check` job passed, including when subsequent delivery failed. The latest attempt that actually ran validation
must still have its exact tested artifact. If that intermediate artifact has expired
or is missing, rebuild current main through CI (rerun all jobs) and use that build;
never fall back to another commit or rebuild after approval. Reconcile unstable or
unrecognized production state before retrying.

Rollback reads a successful retained S3 receipt and checksummed ZIP directly, so
GitHub artifact expiry is irrelevant. It uses current main tooling/current template
and changes only code/version/alias, preserving current settings and all stored
jobs/events. Exact configuration/infrastructure compatibility and the fiscal pin
must match. Older binaries with another fiscal pin or storage semantics require a
separate recovery plan. The pre-migration seed is emergency evidence; the first
successful migrated release supplies an archive-compatible rollback baseline.

## Failure or cancellation

CloudFormation performs normal rollback on update failure. Tooling does not issue
a speculative second deployment, continue a failed stack rollback, or reverse
storage. Failed verification/partial archive produces no successful receipt. Private
`diagnostics-*.txt` files and mode-0600 runner fallback retain full errors; public
output says whether a runtime update was attempted. Cancellation can leave AWS
progressing. Subsequent plans stop on unstable/unrecognized state until separately
authorized recovery reconciles it. Preserve messages, attempts, receipts and events;
do not replay history or grant bootstrap administrator access to force a green run.

## Installation

Installation is complete. New environments or changes to delivery access require
separate administrative review. Do not rerun setup, seed or qualification for
routine releases. See [historical records](#historical-records) for the original review.

## Release retry and evidence repair

Use **Re-run failed jobs** for a temporary failure. The original build and
prepared plan keep their own IDs. For a fresh plan, open
**Actions → Production delivery coordinator → Run workflow** (`deploy.yml`) on main.
Supply only `ci_run` from the current main push. If the latest actual validation failed or its artifact
expired, rerun all CI jobs on current main. A changed plan needs fresh review.

When AWS completes a rollback and the prior configuration, permissions and
health still match the receipt, push the correction normally. If AWS completed
the intended deployment but the archive write failed, retry the failed job.
For reviewed repair, use the same workflow with only `recover_release` set to
the original **plan release ID**. Inspect the preview and private
`candidates/<id>/changes.diff`, then approve the infrastructure job. It can
complete evidence for an exact, previously started deployment without updating
the runtime. Wrong settings, changed permissions, unknown releases or uncertain
health require investigation. Never use repair to adopt unexplained changes.

Rollback remains a separate action for restoring compatible retained code.

## Release controls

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

## Packaging and release verification

The filing consumer remains Python 3.13/x86_64. `requirements-lambda.txt` pins the
runtime closure; `requirements-dev.txt` pins delivery tooling. `build_lambda.py`
retains its safe generated-directory marker and builds Linux binary wheels without
Docker. It also creates a deterministic ZIP, per-file/ZIP/tree/runtime-lock hashes,
source/run/attempt provenance and frozen fiscal configuration identity.

`scripts.validate_release` verifies and extracts that exact ZIP, then runs the
existing asset-only native import/config/schema/HTML/JPEG/PNG/GIF check with isolated
Python and networking blocked. `--existing-deployment` verifies original deployed
ZIP bytes for installer seeding; it does not rebuild them or invent original CI
provenance. Workstation checks do not claim to execute Linux native extensions.

PR/main CI synthesize only `config.example.json` and publish only application ZIP
and manifest. `FINBOT_EARNINGS_CONFIG` is now mandatory for manual synthesis; the
old tracked `config.prod.json` is historical and no longer a default. New production
settings live in protected GitHub environment secrets or ignored `*.local.json`.
The default recipient is no longer hardcoded in validation: the exact protected
recipient remains in the reviewed template and any change blocks ordinary delivery.
No recipient change is made by this implementation.

Trusted-main planning synthesizes a private assembly using the verified versioned
S3 ZIP, exact fiscal pin and runtime permissions boundary. Apply consumes this
reviewed target without rebuilding. `scripts.release_manifest`/`verify_release`
remain available for historical assembly evidence; current delivery uses
`release_core`, `release_aws` and `release` instead. The production alias and SQS
mapping keep their logical identities, concurrency two, batch one and existing
consumption state. Retained versions include a code checksum expectation.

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

## Historical records

For audit only. Do not replay installation or migration steps. The original files are available at commit `43524394` via `git show 43524394:docs/FILE.md`.

[CI/CD Policy Transition](https://github.com/ilancooke/finbot-evidence/blob/43524394891e7ddaa73a2038f2003909ec163b76/docs/CICD_POLICY_TRANSITION.md) · [Repository Rename](https://github.com/ilancooke/finbot-evidence/blob/43524394891e7ddaa73a2038f2003909ec163b76/docs/REPOSITORY_RENAME.md) · [Release Evidence](https://github.com/ilancooke/finbot-evidence/blob/43524394891e7ddaa73a2038f2003909ec163b76/docs/RELEASE_EVIDENCE.md) · [Release History](https://github.com/ilancooke/finbot-evidence/blob/43524394891e7ddaa73a2038f2003909ec163b76/docs/RELEASE_HISTORY.md) · [Production Parity](https://github.com/ilancooke/finbot-evidence/blob/43524394891e7ddaa73a2038f2003909ec163b76/docs/PRODUCTION_PARITY.md) · [Parity/Reference Export](https://github.com/ilancooke/finbot-evidence/blob/43524394891e7ddaa73a2038f2003909ec163b76/docs/parity/REFERENCE_EXPORT.md) · [CI/CD Delivery](https://github.com/ilancooke/finbot-evidence/blob/43524394891e7ddaa73a2038f2003909ec163b76/docs/CICD_DELIVERY.md)
