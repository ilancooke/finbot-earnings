"""Private administrator CLI. Never changes trust, runtime, release pointers or delivery flags."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile

from scripts import transition_policy as admin
from scripts.authorization import (ENVIRONMENTS, POLICY, PROOF_CHECKS, qualification, read_evidence,
                                   validate_proof, validate_v2)
from scripts.build_lambda import canonical, sha256
from scripts.check_repository_rename import OLD, NEW, previous_access, renamed_template
from scripts.release_aws import AWS, verify_health
from scripts.release_core import Blocked, classify, compatibility, require, single
from scripts.repository_identity import REPOSITORY, SUBJECT, OWNER_ID, REPOSITORY_ID

STACK = "finbot-earnings-delivery-access"
SECRET = "EARNINGS_DELIVERY_BINDINGS"
WORKFLOW = "qualify-application.yml"


def digest(value):
    return sha256(canonical(value))


def github(commit, get):
    repo = get("")
    require(repo["full_name"] == REPOSITORY and str(repo["id"]) == REPOSITORY_ID
            and str(repo["owner"]["id"]) == OWNER_ID and repo["default_branch"] == "main", "wrong_repository")
    gates = admin.inspect_github(commit, get)
    require(len(gates["hosted_ci_runs"]) == 1, "ambiguous_main_ci")
    run, = gates["hosted_ci_runs"]
    path = f"actions/runs/{run}"
    row = get(path)
    require(row["head_sha"] == commit and row["head_branch"] == "main" and row["event"] == "push"
            and row["conclusion"] == "success", "wrong_main_ci")
    jobs = get(path + "/jobs?per_page=100")["jobs"]
    require(any(j["name"] == "check" and j["conclusion"] == "success" for j in jobs)
            and any(j["name"].split(" / ")[0] == "delivery" for j in jobs)
            and all(j["conclusion"] == "skipped" for j in jobs if j["name"] != "check"), "delivery_not_skipped")
    return gates


def dispatch(commit, get):
    rows = get(f"actions/workflows/{WORKFLOW}/runs?head_sha={commit}&per_page=100")
    if rows["total_count"] == 0:
        return None
    require(rows["total_count"] == 1, "ambiguous_qualification")
    run, = rows["workflow_runs"]
    require(run["head_branch"] == "main" and run["head_sha"] == commit and run["event"] == "workflow_dispatch"
            and run["path"] == ".github/workflows/" + WORKFLOW and run["status"] == "completed"
            and run["conclusion"] == "success" and run["run_attempt"] == 1, "incomplete_qualification")
    jobs = get(f"actions/runs/{run['id']}/attempts/1/jobs?per_page=100")
    require(jobs["total_count"] == 2 and {j["name"]: j["conclusion"] for j in jobs["jobs"]}
            == {"owner-review": "success", "qualify": "success"}, "missing_qualification_jobs")
    return str(run["id"]) + "-1"


def access_stack(aws):
    stack = aws.cf.describe_stacks(StackName=STACK)["Stacks"][0]
    require(stack["StackStatus"] in {"UPDATE_COMPLETE", "UPDATE_ROLLBACK_COMPLETE", "CREATE_COMPLETE"}
            and not stack.get("RoleARN"), "unexpected_access_stack")
    body = aws.cf.get_template(StackName=STACK, TemplateStage="Original")["TemplateBody"]
    ids = {r["LogicalResourceId"]: r["PhysicalResourceId"]
           for page in aws.cf.get_paginator("list_stack_resources").paginate(StackName=STACK)
           for r in page["StackResourceSummaries"]}
    return dict(stack_id=stack["StackId"], physical=ids, template=json.loads(body) if isinstance(body, str) else body)


def runtime(aws):
    state = aws.snapshot()
    receipt = aws.baseline_receipt(state)
    content, retained = aws.retained(receipt["release"])
    require(receipt == retained and receipt["manifest"]["artifact_origin"] == "ci-build"
            and state["mapping"]["State"] == "Enabled", "unexpected_release")
    verify_health(state, state["template"], receipt["manifest"], aws.settings)
    return dict(state=state, receipt=receipt, version=aws.pointer_version, etag=aws.pointer_etag), content


def parent(aws, documents):
    proof = read_evidence(aws.get, aws.settings["permissions_proof"])
    validate_v2(proof, aws.settings, aws.get, digest(documents), "ilancooke/finbot-earnings", OLD)


def prepare(aws, commit, get):
    require(SUBJECT == OLD and aws.settings["automatic_application_enabled"] is True, "wrong_starting_identity")
    gates = github(commit, get)
    aws.verify_account()
    documents = aws.access_documents()
    parent(aws, documents)
    stack = access_stack(aws)
    proposed = renamed_template(stack["template"])
    baseline, _ = runtime(aws)
    return dict(schema_version=1, commit=commit, bindings=deepcopy(aws.settings), github=gates,
                access=digest(documents), stack=stack, proposed=proposed, baseline=baseline)


def asset(aws, content, *, stage):
    key = "candidates/assets/" + sha256(content) + "-qualification.zip"
    if stage:
        aws.immutable(key, content)
    bucket = aws.settings["archive_bucket"]
    response = aws.s3.get_object(Bucket=bucket, Key=key)
    version = response.get("VersionId")
    require(version not in ("", None, "null") and response.get("ServerSideEncryption") == "AES256"
            and response["Body"].read(len(content) + 1) == content, "wrong_qualification_asset")
    return dict(S3Bucket=bucket, S3Key=key, S3ObjectVersion=version)


def disabled(plan):
    return dict(plan["bindings"], automatic_application_enabled=False)


def qualified(aws, plan, commit, release, current, content, access):
    before = plan["baseline"]
    receipt = current["receipt"]
    manifest = before["receipt"]["manifest"]
    require(receipt["release"] == release and receipt["tooling_commit"] == commit
            and receipt["manifest"] == manifest and current["version"] != before["version"]
            and current["etag"] != before["etag"], "wrong_qualification_receipt")
    target = deepcopy(before["state"]["template"])
    single(target, "AWS::Lambda::Function")[1]["Properties"]["Code"] = asset(aws, content, stage=False)
    require(classify(before["state"]["template"], target, access_verified=True)[0] == "application"
            and receipt["compatibility_sha256"] == compatibility(target) and receipt["rollback_release"] is None,
            "wrong_qualification_target")
    state = current["state"]
    verify_health(state, target, manifest, aws.settings)
    require(state["role"] == aws.settings["application_executor_arn"]
            and all(state[k] == before["state"][k] for k in
                    ("stack_id", "physical", "parameters", "published", "mapping", "secret_metadata"))
            and state["latest"]["config"] == before["state"]["latest"]["config"]
            and state["alias"]["FunctionVersion"] == before["state"]["alias"]["FunctionVersion"],
            "qualification_changed_settings")
    prefix = "releases/" + release + "/"
    intent = dict(baseline=before["state"], target=target, commit=commit, parent_version=before["version"],
                  bindings_sha256=digest(disabled(plan)))
    bundle = dict(manifest=manifest, target=target, baseline=before["state"], qualification=True)
    require(aws.get(prefix + "qualification-intent.json") == canonical(intent)
            and aws.get(prefix + "bundle.json") == canonical(bundle), "wrong_qualification_lineage")
    q = json.loads(aws.get(prefix + "qualification.json"))
    qualification(q, access, release, commit)
    return q


def inspect(aws, plan, commit, phase, get):
    require(phase in ("baseline", "authorize", "restore"), "unknown_phase")
    restore = phase == "restore"
    require(plan["schema_version"] == 1 and aws.settings == plan["bindings"]
            and SUBJECT == (OLD if restore else NEW), "wrong_migration_phase")
    gates = github(commit, get)
    require(gates["environments"] == plan["github"]["environments"], "changed_gates")
    release = dispatch(commit, get)
    require(bool(release) == (phase == "authorize"), "wrong_qualification_phase")
    aws.verify_account()
    stack = deepcopy(plan["stack"])
    if not restore:
        stack["template"] = plan["proposed"]
    require(digest(access_stack(aws)) == digest(stack), "changed_access_stack")
    documents = aws.access_documents()
    original = documents if restore else previous_access(documents)
    require(digest(original) == plan["access"], "changed_effective_access")
    parent(aws, original)
    current, content = runtime(aws)
    q = None
    if release:
        q = qualified(aws, plan, commit, release, current, content, digest(documents))
    else:
        require(digest(current) == digest(plan["baseline"]), "changed_baseline")
    return gates, documents, current, content, q


def renew(aws, gates, documents, q):
    prefix = "authorization/earnings-evidence-" + q["release"]
    ref = admin.create(aws, prefix + "-qualification.json", q)
    proof = {k: aws.settings[k] for k in ("account", "stack", "application_executor_arn")}
    proof.update(schema_version=3, deployment_policy=POLICY, checks={k: True for k in PROOF_CHECKS},
                 previous_authorization=aws.settings["permissions_proof"], qualification_evidence=ref,
                 qualification_release=q["release"], source_commit=q["source_commit"], access_sha256=digest(documents),
                 **gates)
    proof_ref = admin.create(aws, prefix + "-proof.json", proof)
    validate_proof(read_evidence(aws.get, proof_ref), aws.settings, aws.get, digest(documents),
                   repository=REPOSITORY, subject_prefix=SUBJECT, documents=documents)
    return dict(aws.settings, permissions_proof=proof_ref)


def timestamp(name, get):
    return get(f"environments/{name}/secrets/{SECRET}")["updated_at"]


def confirm(record, get):
    for name in record["installed_environments"]:
        require(timestamp(name, get) == record["timestamps"][name], "secret_changed")


def install(aws, plan, commit, phase, get, set_binding, checkpoint):
    gates, documents, current, content, q = inspect(aws, plan, commit, phase, get)
    settings = plan["bindings"]
    if phase == "baseline":
        asset(aws, content, stage=True)
        settings = disabled(plan)
    elif phase == "authorize":
        settings = renew(aws, gates, documents, q)
    result = dict(commit=commit, phase=phase, bindings=settings, installed_environments=[], timestamps={},
                  pointer_version=current["version"], plan_sha256=digest(plan))
    checkpoint(result)
    for name in ENVIRONMENTS:
        require(github(commit, get) == gates and dispatch(commit, get) == (q and q["release"]), "changed_gates")
        aws.current()
        require(aws.pointer_version == current["version"], "pointer_changed")
        old = timestamp(name, get)
        set_binding(name, canonical(settings))
        result["timestamps"][name] = timestamp(name, get)
        require(result["timestamps"][name] > old, "secret_update_unconfirmed")
        result["installed_environments"].append(name)
        checkpoint(result)
    _, _, final, _, _ = inspect(aws, plan, commit, phase, get)
    require(final == current, "changed_baseline")
    confirm(result, get)
    result["verified"] = True
    checkpoint(result)
    return result


def save(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(canonical(value) + b"\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def set_secret(name, content):
    subprocess.run(["gh", "secret", "set", SECRET, "--repo", REPOSITORY, "--env", name],
                   input=content, check=True, capture_output=True)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=admin.ROOT, stderr=subprocess.PIPE).decode().strip()


def check_revision(plan, phase):
    old = plan["commit"]
    git("merge-base", "--is-ancestor", old, "HEAD")
    identity = "scripts/repository_identity.py"
    if phase == "restore":
        require(not git("diff", "--name-only", old, "HEAD"), "unexpected_rollback_revision")
    else:
        require(git("diff", "--name-only", old, "HEAD") == identity
                and git("show", old + ":" + identity).replace('REPOSITORY_NAME = "finbot-earnings"',
                    'REPOSITORY_NAME = "finbot-evidence"') == git("show", "HEAD:" + identity), "unexpected_pin_revision")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "verify", "apply", "recover"))
    parser.add_argument("--directory", required=True, type=Path)
    parser.add_argument("--bindings", type=Path)
    parser.add_argument("--phase", choices=("baseline", "authorize", "restore"))
    parser.add_argument("--digest")
    args = parser.parse_args()
    root = args.directory.resolve()
    require(not root.is_relative_to(admin.ROOT) and not git("status", "--porcelain"), "unsafe_workspace")
    commit = git("rev-parse", "HEAD")
    path = root / "plan.local.json"
    if args.operation == "prepare":
        require(args.bindings and not args.phase and not args.digest, "expected_bindings")
        settings = json.loads(args.bindings.read_text())
        plan = prepare(AWS(settings.get("bindings", settings)), commit, admin.gh)
        root.mkdir(parents=True, mode=0o700, exist_ok=False)
        save(path, plan)
        save(root / "original.local.json", plan["stack"]["template"])
        save(root / "proposed.local.json", plan["proposed"])
        print("Private plan SHA256", digest(plan))
        return
    require(args.phase and args.digest and not args.bindings and root.stat().st_mode & 0o077 == 0, "unsafe_review")
    plan = json.loads(path.read_text())
    require(digest(plan) == args.digest, "changed_plan")
    check_revision(plan, args.phase)
    aws = AWS(plan["bindings"])
    baseline = root / "baseline.local.json"
    if args.phase == "authorize":
        record = json.loads(baseline.read_text())
        require(record.get("verified") is True and record["plan_sha256"] == args.digest
                and record["installed_environments"] == list(ENVIRONMENTS) and record["commit"] == commit
                and record["bindings"] == disabled(plan), "incomplete_baseline")
        if not (root / "authorize.local.json").exists():
            confirm(record, admin.gh)
    if args.phase == "restore" and baseline.exists():
        require(not dispatch(json.loads(baseline.read_text())["commit"], admin.gh), "qualification_started")
    result = root / (args.phase + ".local.json")
    if args.operation == "apply":
        install(aws, plan, commit, args.phase, admin.gh, set_secret, lambda r: save(result, r))
    else:
        _, _, current, _, _ = inspect(aws, plan, commit, args.phase, admin.gh)
        if args.operation == "recover":
            record = json.loads(result.read_text())
            require(record["plan_sha256"] == args.digest and record["commit"] == commit
                    and record["pointer_version"] == current["version"], "stale_checkpoint")
            confirm(record, admin.gh)
            print("Confirmed environment writes", len(record["installed_environments"]))
            print("Final verification recorded", record.get("verified", False))
    print("Checks passed. Keep delivery paused.")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except Blocked as error:
        raise SystemExit("Migration stopped. Keep delivery paused. " + str(error)) from None
    except Exception as error:
        raise SystemExit("Migration stopped. Keep delivery paused. " + type(error).__name__) from None
