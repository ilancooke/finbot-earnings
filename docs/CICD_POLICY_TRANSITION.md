# Owner-reviewed-main policy transition

**Deploy Guard retirement — 2026-12-28:** all three service cutovers are complete.
The GitHub App, two dedicated AWS stacks, webhook table and pinned host ZIP version
are removed; App-only source was retired from workspace tooling. The dedicated
secret has 30-day recovery until 2027-01-27 17:13:51.395 UTC; restoring it cannot
restore the App. Audit logs retain 30-day event retention, owner `ilancooke`, group
review 2027-01-27; group deletion requires separate authorization. Service resources,
shared release storage/tooling, historical authorization/qualification objects and
release receipts remain. Current proof validation still needs those old evidence
objects. Routine delivery and recovery use the installed owner-reviewed-main policy.

Status: **Step 4 earnings live cutover complete, 2026-12-28 America/Phoenix**.
Earnings uses schema-2 `owner-reviewed-main-v1` authorization with no Deploy Guard
rules or tooling-pin approval. All three services completed their cutovers and the
shared App was retired in Step 8.
Do not repeat the one-time procedure below.

The completed cutover experience is:

The owner reviews and merges changes to main and watches CI/CD.
Tooling filenames do not cause a second approval. Actual supported AWS/settings
changes still require a private plan and exactly the infrastructure owner reviewer.
Unknown resources/properties or unsupported migrations block before apply. This
trusts merged code, including deployment code; it does not independently protect
against malicious merged tooling or a trusted administrator.

## Implemented changes

- `scripts/authorization.py` requires schema 2 and policy `owner-reviewed-main-v1`.
  The proof and each evidence reference use exact private S3 key/version/SHA256.
  Actual permission-denial/provider/CAS/health qualification remains separate from
  the new administrator gate record. New checks omit the independent-App claim;
  original immutable evidence remains unchanged and readable.
- The planner and apply step classify the actual template. Unchanged targets are
  no-ops; code/version/alias-only compatible changes use the restricted application
  executor; supported in-place configuration uses infrastructure review. Unsupported
  resource/attribute/property changes are rejected during planning and rechecked
  before apply. No new resource creation outside initial alias/version handling is
  enabled by ordinary infrastructure approval.
- Existing OIDC/main-only/no-bypass/exact infrastructure reviewer, artifact/health/
  drift/current-main/stale-plan checks, serialized handoffs and compatible rollback
  remain. Runtime behavior, IAM grants, infrastructure definitions and business
  configuration are unchanged. The provider references, fiscal pin, seed bytecode compatibility, SNS aggregate-drift handling and stored processing history are preserved.
- Setup payloads/examples and one-time qualification evidence use the new policy;
  examples still have automatic mode off and no affirmative checks. Qualification
  is not a routine deployment or a way to grant its own authorization.

## Step 4 — authorized live cutover checklist

Historical completed cutover only. App-preservation instructions in this sequence
record the state at that step; Step 8 subsequently retired the shared App/host.
Do not replay this installation against advanced main/runtime/evidence.

The following records the completed one-time Step 4 procedure and recovery
preconditions. Do not rerun its old private plan: main and production have advanced.
Routine releases do not repeat it. Any future policy transition needs a fresh reviewed baseline and
explicit authorization. Handle earnings only; leave notifications/filings and the
App host/installation intact. Re-read current GitHub/AWS state; the Phase 4 and
Step 0 values are dated evidence, not assumptions.

1. Revalidate main, the healthy runtime and current successful receipt. Privately
   save current environment rules, branches, OIDC, flag, secret metadata and the
   known installer bindings. GitHub secrets cannot be read back; reconcile known
   bindings against the current bundle before using them. Preserve private config.
2. Set only `EARNINGS_DELIVERY_ENABLED=false`. Wait for all active/waiting
   work to drain; reconcile obsolete waiting runs explicitly. Do not cancel an
   active runtime operation or stop service consumption.
3. Publish the reviewed earnings implementation with delivery closed. Require
   the exact main-push hosted CI `check` job, including native ZIP verification.
   Do not dispatch historical workflow revisions or seed/reinstall the service.
4. Remove only this App's rule from earnings' `production-plan`, `production`
   and `production-infrastructure` after confirming no protected jobs are active.
   Re-read rule IDs and verify App identity. Keep main-only branch policy, no admin
   bypass, no manual reviewer on plan/production, and exactly owner review on
   infrastructure. No OIDC, role/config secret, IAM or runtime setting change.
5. Prepare and review a private bundle with `scripts.transition_policy`. It checks
   current main and successful hosted CI, closed flag/drained jobs, new gates,
   immutable OIDC, current healthy receipt and exact old binding hash, actual
   fingerprint, original versioned qualification and unchanged provider update
   implementation/toolchain. If reuse cannot be established, stop and plan genuine
   requalification; do not broaden grants or relabel false checks.
6. Install the reviewed bundle. The helper rechecks main/flag/jobs/gates, drift,
   baseline/receipt/pointer, access and provider source before immutable writes.
   It installs only new authorization/policy objects and the same new binding in
   the three earnings environments. Each secret write has a private progress
   checkpoint. It neither removes rules nor opens flags nor updates runtime.
7. Independently re-read immutable proof/evidence and use a fresh AWS adapter to
   recompute access; compare current runtime/receipt with the pre-cutover state.
   Check all three secret update results/metadata. Normal planner/apply subsequently
   verify the binding hash across their environments. Reopen only earnings'
   delivery flag when a coherent code/gates/proof configuration is established.
8. Observe a harmless source-description main push through actual application
   deployment with no App/manual application approval. Verify exact tested bytes,
   alias, enabled SQS mapping, original settings/consumption and successful receipt.
   Then observe a docs-only main push reporting no runtime update. Use offline
   route tests and installed gate inspection for infrastructure/unsupported paths;
   do not manufacture an infrastructure mutation, email, replay or rollback test.
9. Record run IDs, receipts/artifact identity, proof references/fingerprint, final
   runtime and gate snapshots privately; update the workspace checkpoint and this
   status. Drain all jobs and stop before filings preparation.

Administrator entry points, run from a **clean, published earnings checkout**
with the separately authorized deployment identity and GitHub access. Placeholders
are private files/directories; no configuration belongs in command arguments:

```bash
.venv/bin/python -m scripts.transition_policy prepare \
  --bindings /private/path/current-bindings.local.json \
  --directory /private/path/new-policy-review
# Review plan.local.json; leave the closed flag and drained state intact.
.venv/bin/python -m scripts.transition_policy install \
  --bindings /private/path/current-bindings.local.json \
  --directory /private/path/new-policy-review
```

These are one-time engineering steps, not the routine owner deployment process.
The helper is not called by Actions. Step 3 was local preparation; separately
authorized Step 4 ran prepare/install against AWS and GitHub. `prepare` is read-only
apart from drift detection and private local output; `install` is a separately authorized cloud/GitHub mutation. It writes
`authorization/earnings-owner-reviewed-main-<full-commit>-policy.json` and
`...-proof.json`, and only the `EARNINGS_DELIVERY_BINDINGS` secret. Existing
S3 create-only and encryption requirements apply; exact matching bytes allow a
safe resumed installation. Different existing bytes block rather than overwrite.

## Failure and recovery

Keep new delivery closed on any partial failure. Existing consumption continues.
Inspect `plan.local.json`, `install-result.local.json` and private diagnostics.
The fixed error fallback is `$TMPDIR/finbot-earnings-transition-error.local.txt`
(or `/tmp` when TMPDIR is absent), mode 0600. No provider/configuration errors
are printed in public output. Recover a transient partial secret update by resuming
**the same reviewed plan**, only if its main/gates/access/runtime/receipt/pointer
preconditions still hold. Do not reprepare over a partial installation or infer
success from an elapsed wait. Every new deployment remains disabled until checked.

If main, runtime, access or evidence advances, stop and reconcile. Never reseed,
rewind `current.json`, restore old runtime settings or overwrite old evidence to
fit this plan. The helper has no automatic rollback/flag-opening operation.

The App and host were permanently retired in Step 8. The previous procedure
for restoring rules in a still-running App no longer applies. A return to
independent protection requires a separately reviewed trust-model change, new App
identity/credentials and coherent current code, gates, proof and bindings. Restoring
the scheduled secret cannot restore the App. Do not automatically recreate it,
reuse stale bindings, reset pointers or replay cutover helpers. Routine release
retry and compatible application rollback use the current package runbook and
owner-reviewed-main authorization, preserving configuration and business history.


## Earnings-specific preparation

The helper compares the qualified `AWS.update` AST, `infra/cdk/stack.py`,
`requirements-dev.txt` and `package-lock.json`; earnings does not have the
notifications `requirements-dev.lock` file. Any mismatch requires genuine
provider requalification, rather than ignoring the discrepancy. The current
provider implementation and those inputs were unchanged by Step 3.

Source-bucket, upstream-topic and packaged fiscal-pin changes are supported only
through infrastructure review, with the existing artifact/fiscal and runtime
checks. The provider secret reference, queue/table/output identities, subscriptions,
managed operator policies and unknown environment keys remain protected. A secret
migration requires separate administration. This step changes none of those values.
Initial fresh setup still retains the temporary production reviewer until actual
qualification; it is not the installed cutover payload. Automatic mode remains off
in fresh examples. Step 4 uses the transition helper against the established
qualified deployment and the final owner-reviewed gate configuration.

## Completed Step 4 evidence

Implementation `9ab9fb68e849c4be541a161c859375d64e5b9087`, hosted
[52314539957](https://github.com/ilancooke/finbot-evidence/actions/runs/52314539957),
passed with delivery closed. Only earnings' verified App rules were removed.
Existing main-only/no-bypass/immutable-OIDC/exact infrastructure-owner controls stayed.
New policy/proof and identical binding writes were independently verified before
reopening the flag. Access and original qualification/provider implementation were
unchanged; false historical checks were not relabeled.

Harmless source-description commit `307fee73589c4d2691ff8f401b741402ba567667`
ran normal main-push CI
[52315767982](https://github.com/ilancooke/finbot-evidence/actions/runs/52315767982),
automatically deployed without App/manual approval and retained the exact tested
ZIP/receipt. Original fiscal/provider settings and enabled mapping were preserved.
The following [documentation-only run 52316989575](https://github.com/ilancooke/finbot-evidence/actions/runs/52316989575)
verified the no-op route. The workspace closeout summarizes acceptance; receipt,
alias, checksums and drained-job evidence remain owner-only under workspace
`data/operations/cicd/simplification/step4/`; no configuration is published here.
Local suite: 454 passed. Exact hosted checks include native ZIP validation.
No live test invocation, queue read, replay/redrive, paid model call or notification
send was performed. The acceptance changed only the package description.
