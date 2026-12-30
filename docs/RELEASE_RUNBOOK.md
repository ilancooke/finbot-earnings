# Production delivery and recovery

The earnings pipeline is installed and enabled following the authorized Phase 4
rollout. Routine source changes deploy automatically after CI; infrastructure and
settings changes retain owner approval. The restricted application role passed an
actual CloudFormation code update and permission-denial qualification. Its private
immutable authorization proof is bound to the installed access fingerprint.
Historical launch and emergency references remain in
[RELEASE_HISTORY.md](RELEASE_HISTORY.md); do not repeat those setup operations.

## Installed owner-reviewed-main policy

Step 4 installed schema-2 `owner-reviewed-main-v1` authorization. Earnings' three
App rules are removed; exact main-only branches, no administrator bypass, immutable
OIDC and infrastructure owner review remain. The owner reviews before merging;
pipeline/tooling filenames alone do not require a second approval. This trusts
merged deployment code and is not independent protection against malicious merged
code or an administrator. See the [cutover record and recovery](CICD_POLICY_TRANSITION.md).

Actual supported infrastructure/settings changes require owner approval; unknown
changes block, including before an approved apply. Fiscal, artifact, baseline,
permission, rollback and consumption safeguards remain.

For the [repository rename](REPOSITORY_RENAME.md), keep delivery closed until
authorization is renewed. Manual qualification requires an explicit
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
construct/logical identities. The first reviewed migration adds the separately
administered runtime boundary and explicit code/version checksums, and switches the
code location to the package archive. It creates no subscription or credential.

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

[Delivery setup](CICD_DELIVERY.md) specifies the one-time private setup entry point,
GitHub settings, seed, access proof and existing-role retirement. Phase 4 installation
and qualification are complete. The temporary application reviewer was removed
after successful restricted-provider qualification; infrastructure retains owner
review. Do not reinstall, reseed or rerun qualification for routine changes. Fresh
installations or changed delivery access require separately reviewed administration.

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
See [release controls](CICD_DELIVERY.md#phase-35-release-controls).
