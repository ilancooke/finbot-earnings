"""Offline rehearsal using synthesized templates, real release receipts and versioned fake storage."""
from copy import deepcopy
from io import BytesIO
import json
from types import SimpleNamespace

from botocore.exceptions import ClientError
import pytest

from scripts import repository_migration as m, release_aws
from scripts.authorization import PROOF_CHECKS, POLICY
from scripts.build_lambda import canonical
from scripts.check_repository_rename import ROLES
from scripts.release_core import Blocked, compatibility, single
from scripts.release_history import restored_signature
from tests.test_authorization import authorization
from tests.test_delivery_access import access
from tests.test_delivery_release import config, artifact, target
from tests.test_policy_transition import github_api

OLD_COMMIT = "b" * 40
COMMIT = "c" * 40


@pytest.fixture
def rehearsal(authorization, target, artifact, access, monkeypatch):
    aws, proof, policy, q, objects, publish = authorization
    content, manifest = artifact
    template = json.loads(json.dumps(access).replace(m.NEW, m.OLD))
    documents = {}
    for key in ROLES:
        props = template["Resources"][key]["Properties"]
        documents[props["RoleName"]] = dict(trust=props["AssumeRolePolicyDocument"])
    policy["oidc"]["sub_claim_prefix"] = m.OLD
    ref = policy["previous_authorization"]
    prior = json.loads(aws.get(ref["key"], version=ref["version_id"]))
    prior["access_sha256"] = proof["access_sha256"] = policy["access_sha256"] = q["access_sha256"] = m.digest(documents)
    policy["provider_path"]["access_sha256"] = m.digest(documents)
    objects[ref["key"], ref["version_id"]] = canonical(prior)
    ref["sha256"] = m.digest(prior)
    publish()
    del aws.get, aws.access_fingerprint
    state = dict(template=target, stack_id="runtime", alias=dict(FunctionVersion="9"), published={},
                 mapping=dict(State="Enabled"), latest=dict(config={}), parameters=[], secret_metadata={},
                 role=aws.settings["application_executor_arn"], physical={})
    ctx = SimpleNamespace(aws=aws, template=template, documents=documents, commit=OLD_COMMIT, state=state,
                          objects=objects, installed={}, checkpoints=[], run=None, pointer="v1", writes=[])
    def pin(subject):
        for module in (m, m.admin, release_aws):
            monkeypatch.setattr(module, "SUBJECT", subject)
            monkeypatch.setattr(module, "REPOSITORY", "ilancooke/finbot-" + ("earnings" if subject == m.OLD else "evidence"))
    pin(m.OLD)
    ctx.pin = pin

    def get(path):
        if not path:
            return dict(full_name=m.REPOSITORY, id=1350331204, owner=dict(id=8453151), default_branch="main")
        if path == "git/ref/heads/main":
            return dict(object=dict(sha=ctx.commit))
        if path == "actions/runs/100":
            return dict(head_sha=ctx.commit, head_branch="main", event="push", conclusion="success")
        if path.startswith("actions/workflows/"):
            return dict(total_count=int(bool(ctx.run)), workflow_runs=[ctx.run] if ctx.run else [])
        if path.startswith("actions/runs/200/"):
            return dict(total_count=2, jobs=[dict(name=name, conclusion="success") for name in ("owner-review", "qualify")])
        if path.endswith(m.SECRET):
            return dict(updated_at=str(ctx.writes.count(path.split("/")[1])))
        return github_api(path)

    def read(Bucket, Key, VersionId=None):
        if Key == "current.json":
            VersionId = ctx.pointer
        if VersionId is None:
            VersionId = next((v for k, v in objects if k == Key), None)
        return dict(Body=BytesIO(objects[Key, VersionId]), ServerSideEncryption="AES256", VersionId=VersionId,
                    ETag=VersionId)

    def put(key, raw):
        if any(k == key for k, _ in objects):
            raise ClientError(dict(Error=dict(Code="PreconditionFailed")), "PutObject")
        objects[key, "immutable"] = raw
        return "immutable"

    def receipt(release):
        record = dict(schema_version=1, result="verified", release=release, tooling_commit=ctx.commit, manifest=manifest,
                      compatibility_sha256=compatibility(state["template"]), rollback_release=None,
                      after_signature=m.digest(state), restored_signature=restored_signature(state))
        put("releases/" + release + "/receipt.json", canonical(record))
        put("releases/" + release + "/lambda.zip", content)
        objects["current.json", ctx.pointer] = canonical(dict(release=release, sha256=m.digest(record)))

    receipt("101-1")
    aws.verify_account = lambda: None
    aws.access_documents = lambda: deepcopy(ctx.documents)
    aws.snapshot = lambda: deepcopy(state)
    aws.put = put
    aws.s3 = SimpleNamespace(get_object=read)
    aws.cf = SimpleNamespace(
        describe_stacks=lambda **_: dict(Stacks=[dict(StackStatus="UPDATE_COMPLETE", StackId="access")]),
        get_template=lambda **_: dict(TemplateBody=deepcopy(ctx.template)),
        get_paginator=lambda _: SimpleNamespace(paginate=lambda **_: [dict(StackResourceSummaries=[])]))
    monkeypatch.setattr(m, "verify_health", lambda observed, expected, *_: m.require(
        observed["template"] == expected, "wrong_template"))
    ctx.get = get
    ctx.plan = m.prepare(aws, OLD_COMMIT, get)
    ctx.commit = COMMIT
    pin(m.NEW)
    ctx.template = deepcopy(ctx.plan["proposed"])
    ctx.documents = json.loads(json.dumps(documents).replace(m.OLD, m.NEW))

    def set_secret(name, raw):
        ctx.installed[name] = json.loads(raw)
        ctx.writes.append(name)
    ctx.set_secret = set_secret

    def install(phase, write=None):
        return m.install(aws, ctx.plan, ctx.commit, phase, get, write or ctx.set_secret,
                         lambda record: ctx.checkpoints.append(deepcopy(record)))
    ctx.install = install

    def qualify():
        ctx.run = dict(id=200, run_attempt=1, head_branch="main", head_sha=COMMIT, status="completed",
                       conclusion="success", path=".github/workflows/qualify-application.yml", event="workflow_dispatch")
        before = deepcopy(state)
        single(state["template"], "AWS::Lambda::Function")[1]["Properties"]["Code"] = m.asset(aws, content, stage=False)
        ctx.pointer = "v2"
        receipt("200-1")
        prefix = "releases/200-1/"
        put(prefix + "qualification-intent.json", canonical(dict(baseline=before, target=state["template"],
            commit=COMMIT, parent_version="v1", bindings_sha256=m.digest(ctx.installed["production"]))))
        put(prefix + "bundle.json", canonical(dict(baseline=before, target=state["template"], manifest=manifest,
                                                   qualification=True)))
        put(prefix + "qualification.json", canonical(dict(schema_version=2, deployment_policy=POLICY,
            checks={k: k != "github_gates_verified" for k in PROOF_CHECKS}, access_sha256=m.digest(ctx.documents),
            source_commit=COMMIT, release="200-1", operation="same_verified_bytes_code_location_update")))
    ctx.qualify = qualify
    return ctx


@pytest.mark.parametrize("interrupted", ["baseline", "authorize"])
def test_partial_secret_install_replays_identical_values_and_links_original_proof(rehearsal, interrupted):
    ctx = rehearsal
    for phase in ("baseline", "authorize"):
        if phase == interrupted:
            def fail(name, content):
                if name == "production":
                    raise OSError
                ctx.set_secret(name, content)
            with pytest.raises(OSError):
                ctx.install(phase, fail)
            assert ctx.checkpoints[-1]["installed_environments"] == ["production-plan"]
            recorded = deepcopy(ctx.objects)
        result = ctx.install(phase)
        if phase == interrupted:
            assert ctx.objects == recorded
        assert result["verified"] and all(ctx.installed[n] == result["bindings"] for n in m.ENVIRONMENTS)
        if phase == "baseline":
            assert result["bindings"] == m.disabled(ctx.plan) and ctx.pointer == "v1"
            ctx.qualify()
    ctx.aws.settings = result["bindings"]
    assert ctx.aws.proof()
    original = ctx.plan["bindings"]["permissions_proof"]
    ctx.objects[original["key"], original["version_id"]] += b" "
    with pytest.raises(Blocked, match="wrong_evidence_checksum"):
        ctx.aws.proof()


@pytest.mark.parametrize("fault", ["other_policy", "partial", "template", "pointer", "conflict", "gate"])
def test_unreviewed_change_prevents_install(rehearsal, fault):
    ctx = rehearsal
    if fault == "other_policy":
        ctx.documents["extra"] = {}
    if fault == "partial":
        ctx.documents["finbot-earnings-delivery-plan"] = json.loads(json.dumps(
            ctx.documents["finbot-earnings-delivery-plan"]).replace(m.NEW, m.OLD))
    if fault == "template":
        ctx.template["extra"] = {}
    if fault == "pointer":
        ctx.objects["current.json", "other"] = ctx.objects["current.json", "v1"]
        ctx.pointer = "other"
    if fault == "gate":
        ctx.commit = "e" * 40
        with pytest.raises(Blocked):
            m.inspect(ctx.aws, ctx.plan, COMMIT, "baseline", ctx.get)
        return
    if fault == "conflict":
        digest = ctx.plan["baseline"]["receipt"]["manifest"]["zip_sha256"]
        ctx.aws.put("candidates/assets/" + digest + "-qualification.zip", b"wrong")
    with pytest.raises(Blocked):
        ctx.install("baseline")
    assert not ctx.writes


@pytest.mark.parametrize("fault", ["failed", "skipped", "missing", "denial", "intent", "bundle", "retry"])
def test_incomplete_qualification_never_renews_or_rewinds(rehearsal, fault):
    ctx = rehearsal
    ctx.install("baseline")
    ctx.qualify()
    key = ("releases/200-1/qualification.json", "immutable")
    if fault == "failed":
        ctx.run["conclusion"] = "failure"
    if fault == "retry":
        ctx.run["run_attempt"] = 2
    if fault == "skipped":
        get = ctx.get
        ctx.get = lambda path: dict(total_count=0, jobs=[]) if "/attempts/" in path else get(path)
        with pytest.raises(Blocked):
            m.inspect(ctx.aws, ctx.plan, COMMIT, "authorize", ctx.get)
        return
    if fault == "missing":
        del ctx.objects[key]
    if fault == "denial":
        q = json.loads(ctx.objects[key])
        q["checks"]["deny_iam"] = False
        ctx.objects[key] = canonical(q)
    if fault in ("intent", "bundle"):
        name = "qualification-intent" if fault == "intent" else fault
        ctx.objects[f"releases/200-1/{name}.json", "immutable"] = b"{}"
    with pytest.raises((Blocked, KeyError)):
        ctx.install("authorize")
    assert len(ctx.writes) == 3 and ctx.pointer == "v2"
    assert not any(k.startswith("authorization/earnings-evidence-") for k, _ in ctx.objects)


def test_restore_only_after_access_and_identity_reverted(rehearsal):
    ctx = rehearsal
    ctx.install("baseline")
    with pytest.raises(Blocked):
        ctx.install("restore")
    ctx.pin(m.OLD)
    ctx.template = ctx.plan["stack"]["template"]
    ctx.documents = m.previous_access(ctx.documents)
    assert ctx.install("restore")["bindings"] == ctx.plan["bindings"]
    assert ctx.pointer == "v1"


def test_recovery_detects_secret_drift_and_pointer_contention(rehearsal):
    ctx = rehearsal
    record = ctx.install("baseline")
    ctx.writes.append("production")
    with pytest.raises(Blocked, match="secret_changed"):
        m.confirm(record, ctx.get)

    def concurrent(name, raw):
        ctx.set_secret(name, raw)
        ctx.objects["current.json", "other"] = ctx.objects["current.json", "v1"]
        ctx.pointer = "other"
    with pytest.raises(Blocked, match="pointer_changed"):
        ctx.install("baseline", concurrent)
    assert ctx.checkpoints[-1]["installed_environments"] == ["production-plan"]


def test_new_proof_rejects_wrong_identity_and_changed_qualification(rehearsal):
    ctx = rehearsal
    ctx.install("baseline")
    ctx.qualify()
    ctx.aws.settings = ctx.install("authorize")["bindings"]
    proof = m.read_evidence(ctx.aws.get, ctx.aws.settings["permissions_proof"])
    ctx.pin(m.OLD)
    with pytest.raises(Blocked, match="wrong_rename_identity"):
        ctx.aws.proof()
    ctx.pin(m.NEW)
    ref = proof["qualification_evidence"]
    ctx.objects[ref["key"], ref["version_id"]] += b" "
    with pytest.raises(Blocked, match="wrong_evidence_checksum"):
        ctx.aws.proof()


def test_private_checkpoint_is_replaced_with_restricted_permissions(tmp_path):
    path = tmp_path / "record"
    m.save(path, {"verified": False})
    m.save(path, {"verified": True})
    assert json.loads(path.read_text()) == {"verified": True}
    assert path.stat().st_mode & 0o777 == 0o600


def test_operator_commands_pin_review_and_resume_after_interruption(rehearsal, tmp_path, monkeypatch, capsys):
    import sys
    ctx = rehearsal
    directory = tmp_path / "review"
    directory.mkdir(mode=0o700)
    m.save(directory / "plan.local.json", ctx.plan)
    monkeypatch.setattr(m, "AWS", lambda settings: ctx.aws)
    monkeypatch.setattr(m.admin, "gh", ctx.get)
    monkeypatch.setattr(m, "set_secret", ctx.set_secret)

    def git(*args):
        if args[0] == "rev-parse":
            return COMMIT
        if args[0] == "diff":
            return "scripts/repository_identity.py"
        if args[0] == "show":
            return 'REPOSITORY_NAME = "finbot-' + ("evidence" if args[1].startswith("HEAD") else "earnings") + '"'
        return ""
    monkeypatch.setattr(m, "git", git)

    def command(operation, phase, digest=m.digest(ctx.plan)):
        monkeypatch.setattr(sys, "argv", ["migration", operation, "--directory", str(directory),
                                          "--digest", digest, "--phase", phase])
        m.main()

    with pytest.raises(Blocked, match="changed_plan"):
        command("apply", "baseline", "0" * 64)
    command("verify", "baseline")
    assert not ctx.writes
    command("apply", "baseline")
    command("recover", "baseline")
    ctx.qualify()
    command("verify", "authorize")
    assert len(ctx.writes) == 3

    def interrupted(name, raw):
        if name == "production":
            raise OSError
        ctx.set_secret(name, raw)
    monkeypatch.setattr(m, "set_secret", interrupted)
    with pytest.raises(OSError):
        command("apply", "authorize")
    command("recover", "authorize")
    assert "Confirmed environment writes 1" in capsys.readouterr().out
    monkeypatch.setattr(m, "set_secret", ctx.set_secret)
    command("apply", "authorize")
    command("recover", "authorize")
    output = capsys.readouterr().out
    assert "Final verification recorded True" in output and ctx.aws.settings["account"] not in output
    assert len(ctx.writes) == 7
