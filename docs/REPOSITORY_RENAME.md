# Earnings repository rename

**Migration complete.** The active pin is `finbot-evidence`. Preparation and
the pin change passed CI with delivery skipped. All three trusts were updated
in place. [Qualification 52672162284](https://github.com/ilancooke/finbot-evidence/actions/runs/52672162284)
passed and the linked authorization is installed. [Controlled delivery 52674859818](https://github.com/ilancooke/finbot-evidence/actions/runs/52674859818)
passed at `9fa7078`. Delivery is enabled and the merge freeze has ended.
The procedure below records the cutover.
Do not repeat preparation, qualification or installation.

## What changes

The cutover changes only `REPOSITORY_NAME` in `scripts/repository_identity.py`
to `finbot-evidence`. Confirm repository ID 1350331204 and owner ID 8453151
before and after the in-place rename. Never accept both names concurrently.
The release coordinator and artifact selector check the full name, numeric IDs
and main ref. Access synthesis, fresh setup, policy tooling and proof validation
use the same pin. The phase-0 file is historical. Its environment definitions
still supply setup defaults.

Keep `SERVICE = "earnings"`, `finbot_earnings`, `earnings-application-*`,
`EARNINGS_*`, the production concurrency group and AWS resource names unchanged.
Existing ZIP manifests bind commit, run, attempt, content and compatibility
independently of repository name. Keep the verified receipt, archive and rollback
checks. Never relabel stored evidence.

## Cutover sequence

1. With approval, freeze merges, set `EARNINGS_DELIVERY_ENABLED=false`, drain
   jobs and confirm hosted main CI for the reviewed preparation commit.
   Save the original access template, current bindings, proof references,
   receipt, pointer version and alias configuration privately. Recheck live
   health, access and environment gates. Keep manual workflows idle.
2. Rename on GitHub, verify IDs and immutable OIDC prefix, update origin and
   local paths, rebuild the venv and publish the single pin edit under the freeze.
   Require successful native ZIP checks on the new main SHA with delivery skipped.
3. Compare the original and proposed JSON templates for
   `finbot-earnings-delivery-access` offline from the repository root.

   ```bash
   .venv/bin/python -m scripts.check_repository_rename "$original" "$proposed"
   ```

   The checker allows only exact subject substitutions for plan, application
   and infrastructure. Review the actual CloudFormation change set separately.
   Reject replacements, additional changes or different principals. Obtain
   approval before execution. Recheck all three trusts, the worker and the
   existing receipt. Trust changes affect the access fingerprint but are
   outside the runtime snapshot. Stop on any receipt mismatch.
4. Renew authorization under separate approval. The old v2 proof requires
   unchanged access. The original transition helper cannot migrate it.
   Validate the old chain against the saved identity and access. Install
   disabled bindings in all three environments and stage the verified current
   ZIP at `candidates/assets/<zip_sha256>-qualification.zip` with a version,
   encryption and matching bytes. Never overwrite conflicting evidence.
   **Qualify restricted application delivery** requires main, explicit false
   on the switch, infrastructure owner review and automatic mode disabled.
   It performs live denial checks and a real same-byte code-location update.
   Verify the execution succeeded, the new receipt and qualification evidence
   agree, and the alias, ZIP digest, settings and mapping remain healthy.
5. Bind the new proof to fresh qualification, verified gates, new access and
   the immutable previous authorization. Verify all three environment writes.
   After approval, reopen under the freeze and run the coordinator against
   exact main CI. Compare the CI ZIP with the retained ZIP. During this rename,
   six dependency launchers incorporated the new runner path and their RECORD
   checksums changed. The new digest required a Lambda version and alias update.
   Review the expected route before dispatch. Close delivery on failure or unexpected routing.
   Verify receipt, code, mapping, alarms and queues before lifting the freeze.

## Stop and recover

Keep delivery closed and merges frozen. Before qualification, either finish
the reviewed forward migration or reverse the rename and pin, restore the saved
access template and matching bindings under approval, then verify CI, trust,
proof and runtime again. Recheck the deployed template before any reversal.
After qualification starts, inspect its intent, stack events, actual alias,
receipt and pointer before retrying. A failed job can leave a successful update
with incomplete evidence. Follow [release recovery](RELEASE_RUNBOOK.md) and
reconcile the qualification separately. Never assume ordinary retry repairs
qualification, rewind the pointer, or use an older proof for changed access.

## Administrator commands

Use a clean checkout of the reviewed main commit, the package virtual environment,
an authenticated GitHub administrator and the approved AWS profile. Keep the
existing freeze and closed delivery switch throughout. Use a new directory
outside Git under a private parent. Protect it and a separate backup as secrets.
The utility never renames a repository, edits a stack, dispatches a workflow,
updates a release pointer or opens delivery.

Before renaming, set `installed` to the private policy installation result or
its bindings JSON and `review` to the new directory. After preparation CI passes
with delivery skipped, capture the read-only baseline.

```bash
.venv/bin/python -m scripts.repository_migration prepare \
  --bindings "$installed" --directory "$review"
.venv/bin/python -m scripts.check_repository_rename \
  "$review/original.local.json" "$review/proposed.local.json"
```

Record the printed canonical plan SHA256 separately as `digest`. Retain the
original plan and both templates. Compare any actual change set against these
files and the saved stack before execution. Do not prepare again after renaming.
The only permitted Git tree change from preparation through qualification is
the identity pin. Keep documentation follow-up outside frozen main.

After the separately approved trust change, use the renamed checkout. The
baseline phase verifies the stack identity, physical resources, IAM documents,
v2 authorization, original receipt, pointer version, alias and enabled mapping.
It leaves the receipt intact. Run each apply only with explicit approval.

```bash
migration() {
  .venv/bin/python -m scripts.repository_migration "$1" --phase "$2" \
    --directory "$review" --digest "$digest"
}
migration verify baseline
# With staging and environment approval
migration apply baseline
migration recover baseline
```

Check for three confirmed writes and final verification. The ZIP is staged
create-only with encryption, version and byte checks. The three bindings have
automatic application delivery disabled. GitHub exposes secret update times
only. Inspect the private checkpoint and confirm the timestamps before dispatch.

Obtain separate approval for one qualification dispatch and the GitHub
infrastructure review. Wait for completion. The intent records the original
pointer version and disabled binding digest. The tool requires one successful
first attempt on the frozen commit, both jobs successful, matching intent,
bundle, retained bytes, verified receipt, settings and denial results.

```bash
migration verify authorize
# With authorization archive and environment approval
migration apply authorize
migration recover authorize
```

The version 3 proof references a versioned copy of the qualification and the
original version 2 proof. Each delivery checks the live fingerprint and derives
the historical fingerprint by reversing just the three exact subjects in memory.
All historical checks run with the original identity. Only the current identity
can use the renewed proof. Keep delivery closed pending Step 4 approval.

### Interruptions

- `verify` and `recover` perform reads only. The latter also checks the phase
  checkpoint and secret timestamps. An interrupted write can succeed remotely
  before its checkpoint. After reconciling, repeat the same approved apply
  with the same plan. It verifies identical immutable objects and rewrites all
  three secrets. If no checkpoint exists, start with `verify`. Stop on any
  conflicting version, content, changed settings or new workflow activity.
- Before any qualification dispatch, the approved reversal path requires the
  original repository name, matching tree on main with successful paused CI,
  restored trust template, original effective access and unchanged pointer.
  Use `migration verify restore`, then separately approved `migration apply restore`
  and `migration recover restore` to restore original bindings. Keep the original
  review directory and checkpoints throughout.
- A failed, repeated or partially recorded qualification blocks normal renewal.
  Preserve the run ID, intent, logs and actual stack and pointer state for
  separate recovery review. Do not redispatch, fabricate successful checks or
  delete a checkpoint to bypass a failure.
