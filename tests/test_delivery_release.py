"""Offline production-shaped release simulations. Never send or invoke a worker."""
from copy import deepcopy
from dataclasses import asdict
import io
import json
from pathlib import Path
import subprocess
import sys
import zipfile

from aws_cdk import App, Environment, aws_lambda as function, aws_s3 as s3
from aws_cdk.assertions import Template
import pytest

from infra.cdk.stack import EarningsStack
from scripts.build_lambda import canonical, record, sha256, zip_asset
from scripts import release
from scripts.release_core import (Blocked, check_alias_template, classify, code_b64, compatibility, public_summary,
                                  change_summary, rollback_template, reuse_identical_version, single, resources, verify_artifact, zip_entries)
from scripts.release_aws import bindings, verify_health

ROOT = Path(__file__).parents[1]
COMMIT = "a" * 40


def test_manifest_uses_the_same_path_order_as_zip_validation(tmp_path):
    from scripts.build_lambda import file_entries
    asset = tmp_path / "asset"
    (asset / "package").mkdir(parents=True)
    (asset / "package.dist-info").mkdir()
    (asset / "package/__init__.py").write_text("")
    (asset / "package.dist-info/METADATA").write_text("Name: package")
    destination = tmp_path / "asset.zip"
    zip_asset(asset, destination)
    assert file_entries(asset) == zip_entries(destination.read_bytes())


@pytest.fixture
def artifact(tmp_path):
    directory = tmp_path / "application"
    (directory / "finbot_earnings/processing/fiscal/resources").mkdir(parents=True)
    (directory / "finbot_earnings/processing/lambda_handler.py").write_text("def handler(event, context): return {}\n")
    (directory / "finbot_earnings/processing/fiscal/resources/earnings_eps_fiscal_v2.schema.json").write_text("{}")
    from finbot_earnings.processing.fiscal.config import load_config
    (directory / "finbot_earnings/processing/fiscal/resources/configuration.json").write_bytes(canonical(load_config()))
    destination = tmp_path / "lambda.zip"
    zip_asset(directory, destination)
    manifest = record(directory, destination, commit=COMMIT, run_id="100", run_attempt="1", source_dirty=False)
    manifest["native_verified"] = True  # Simulated hosted evidence; no local target execution claim.
    manifest["verifier_sha256"] = sha256((ROOT / "scripts/check_lambda_asset.py").read_bytes())
    return destination.read_bytes(), manifest


@pytest.fixture
def target(tmp_path, artifact):
    from infra.cdk.settings import Settings
    settings = Settings.load(ROOT / "infra/cdk/config.example.json")
    app = App(outdir=str(tmp_path / "synth"))
    stack = EarningsStack(app, settings.stack_name, settings=settings,
        asset_location=dict(S3Bucket="finbot-earnings-releases-example", S3Key="candidates/assets/asset.zip", S3ObjectVersion="version-1"),
        code_sha256=code_b64(artifact[1]), runtime_boundary_arn="arn:aws:iam::123456789012:policy/finbot-earnings-runtime-boundary",
        env=Environment(account=settings.account, region=settings.region))
    return Template.from_stack(stack).to_json()


@pytest.fixture
def config():
    return dict(account="123456789012", region="us-east-1", stack="finbot-earnings-prod",
        archive_bucket="finbot-earnings-releases-example", worker_role_arn="arn:aws:iam::123456789012:role/finbot-earnings-prod-WorkerRoleEXAMPLE",
        application_executor_arn="arn:aws:iam::123456789012:role/finbot-earnings-application-executor",
        infrastructure_executor_arn="arn:aws:iam::123456789012:role/finbot-earnings-infrastructure-executor",
        seed_release="seed-" + "0" * 16, automatic_application_enabled=False, permissions_proof=None)


def changed_code(target):
    result = deepcopy(target)
    _, worker = single(result, "AWS::Lambda::Function")
    worker["Properties"]["Code"]["S3Key"] = "candidates/assets/new.zip"
    _, version = single(result, "AWS::Lambda::Version")
    version["Properties"]["CodeSha256"] = "new-code-checksum"
    return result


def test_exact_commit_run_attempt_checksums_and_native_proof(artifact):
    content, manifest = artifact
    verify_artifact(content, manifest, commit=COMMIT, run_id="100", run_attempt="1")
    for kwargs in ({"commit": "b" * 40}, {"run_id": "101"}, {"run_attempt": "2"}):
        with pytest.raises(Blocked):
            verify_artifact(content, manifest, **kwargs)
    for field, wrong in (("source_dirty", True), ("native_verified", False), ("architecture", "arm64"),
                         ("tree_sha256", "0" * 64), ("zip_sha256", "0" * 64)):
        with pytest.raises(Blocked):
            verify_artifact(content, {**manifest, field: wrong})
    with pytest.raises(Blocked, match="wrong_checksum"):
        verify_artifact(content + b"tampering", manifest)


@pytest.mark.parametrize("path", ["../escape", "/absolute", "x\\escape", "config.prod.json", "x.local.json", "x.pyc"])
def test_untrusted_archives_cannot_escape_or_include_private_settings(path):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr(path, "canary-private@example.test")
    with pytest.raises(Blocked):
        zip_entries(stream.getvalue())



def test_deterministic_zip_and_manifest_exclude_private_sibling(tmp_path):
    asset = tmp_path / "asset"
    asset.mkdir()
    (asset / "file.py").write_text("pass\n")
    (tmp_path / "config.prod.json").write_text("private@example.test")
    a, b = tmp_path / "a.zip", tmp_path / "b.zip"
    zip_asset(asset, a)
    zip_asset(asset, b)
    assert a.read_bytes() == b.read_bytes()
    assert b"private@example.test" not in a.read_bytes()


def test_existing_alias_retention_and_resource_identities(target, artifact):
    worker_id, version_id, alias_id = check_alias_template(target, artifact[1])
    assert target["Resources"][version_id]["DeletionPolicy"] == "Retain"
    legacy = json.loads((ROOT / "tests/pre_delivery_logical_ids.json").read_text())
    assert all(target["Resources"][ident]["Type"] == kind for ident, kind in legacy.items())
    assert "FilingSubscription" in target["Resources"] and "OutputSubscription" in target["Resources"]
    assert "BootstrapVersion" not in target.get("Parameters", {})
    assert "CheckBootstrapVersion" not in target.get("Rules", {})
    assert single(target, "AWS::Lambda::EventSourceMapping")[0].startswith("ProductionSqsEventSource")
    assert target["Resources"][worker_id]["Properties"]["Role"] == {"Fn::GetAtt": [single(target, "AWS::IAM::Role")[0], "Arn"]}


def test_code_only_noop_review_unknown_and_disabled_access(target):
    updated = changed_code(target)
    assert classify(target, target, access_verified=True) == ("noop", "unchanged")
    assert classify(target, updated, access_verified=True)[0] == "application"
    assert classify(target, updated, access_verified=False) == ("infrastructure", "application_access_unverified")
    for path in (("Runtime", "python3.14"), ("MemorySize", 512), ("Environment", {"Variables": {"CANARY": "private@example.test"}})):
        changed = deepcopy(updated)
        single(changed, "AWS::Lambda::Function")[1]["Properties"][path[0]] = path[1]
        if path[0] == "Environment":
            with pytest.raises(Blocked, match="unknown_environment_migration"): classify(target, changed, access_verified=True)
        else:
            assert classify(target, changed, access_verified=True)[0] == "infrastructure"
    unknown = deepcopy(updated)
    unknown["Resources"]["Unknown"] = {"Type": "Custom::Unknown", "Properties": {"Canary": "private@example.test"}}
    with pytest.raises(Blocked, match="resource_migration_required"): classify(target, unknown, access_verified=True)
    initial = deepcopy(target)
    del initial["Resources"][single(initial, "AWS::Lambda::Alias")[0]]
    del initial["Resources"][single(initial, "AWS::Lambda::Version")[0]]
    assert classify(initial, target, access_verified=True)[0] == "infrastructure"
    hidden = deepcopy(updated)
    single(hidden, "AWS::Lambda::Function")[1]["Properties"]["Environment"]["Variables"]["Metadata"] = "private-setting@example.test"
    with pytest.raises(Blocked): classify(target, hidden, access_verified=True)
    hidden = deepcopy(updated)
    single(hidden, "AWS::Lambda::Function")[1]["Metadata"] = {"unknown-review-required": True}
    with pytest.raises(Blocked): classify(target, hidden, access_verified=True)


def test_versions_cannot_smuggle_scaling_or_routing_changes(target, artifact):
    changed = changed_code(target)
    single(changed, "AWS::Lambda::Version")[1]["Properties"]["ProvisionedConcurrencyConfig"] = {"ProvisionedConcurrentExecutions": 1}
    single(changed, "AWS::Lambda::Version")[1]["Properties"]["CodeSha256"] = code_b64(artifact[1])
    with pytest.raises(Blocked, match="unsupported_version_configuration"):
        check_alias_template(changed, artifact[1])
    with pytest.raises(Blocked, match="unsupported_infrastructure_change"): classify(target, changed, access_verified=True)
    alias = deepcopy(target)
    single(alias, "AWS::Lambda::Alias")[1]["Properties"]["RoutingConfig"] = {"AdditionalVersionWeights": []}
    with pytest.raises(Blocked, match="unsupported_infrastructure_change"): classify(target, alias, access_verified=True)


@pytest.mark.parametrize("kind,property,value", [("AWS::SNS::Subscription", "Endpoint", "other@example.test"),
    ("AWS::DynamoDB::Table", "TableName", "replacement"), ("AWS::SQS::Queue", "MessageRetentionPeriod", 60)])
def test_storage_or_subscription_migration_is_not_an_ordinary_release(target, kind, property, value):
    changed = deepcopy(target)
    resource = next(v for v in changed["Resources"].values() if v["Type"] == kind)
    resource["Properties"][property] = value
    with pytest.raises(Blocked):
        classify(target, changed, access_verified=True)


def test_rollback_uses_current_template_and_preserves_operational_state(target, artifact):
    old_content, old_manifest = artifact
    current = deepcopy(target)
    worker = single(current, "AWS::Lambda::Function")[1]["Properties"]
    worker["Environment"]["Variables"]["EARNINGS_SETTINGS"] = "private-current-cutoff-and-recipient@example.test"
    code = {"S3Bucket": "archive", "S3Key": "retained.zip", "S3ObjectVersion": "immutable"}
    rolled = rollback_template(current, old_manifest, code)
    assert compatibility(rolled) == compatibility(current)
    assert single(rolled, "AWS::Lambda::Function")[1]["Properties"]["Environment"] == worker["Environment"]
    assert single(rolled, "AWS::Lambda::EventSourceMapping") == single(current, "AWS::Lambda::EventSourceMapping")
    assert resources(rolled, "AWS::SNS::Subscription") == resources(current, "AWS::SNS::Subscription")


def test_public_summary_and_failure_output_never_include_private_canaries(target, monkeypatch, tmp_path, capsys):
    canary = "unique-private-canary@example.test"
    changed = changed_code(target)
    single(changed, "AWS::Lambda::Function")[1]["Properties"]["Environment"] = {"Variables": {canary: canary}}
    changed["Resources"][canary] = {"Type": canary, "Properties": {canary: canary}}
    text = public_summary("100-1", COMMIT, "infrastructure", "reviewed_configuration") + change_summary(target, changed)
    assert canary not in text and "Environment" in text and "Unrecognized resource" in text
    def broken(argv):
        print(canary)
        raise ValueError(canary)
    monkeypatch.setattr(release, "main", broken)
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    try:
        assert release.entrypoint([]) == 1
    finally:
        # entrypoint deliberately tightens its process umask.
        import os
        os.umask(0o022)
    assert canary not in capsys.readouterr().out
    assert canary not in (tmp_path / "summary").read_text()
    private = tmp_path / "earnings-private/diagnostics.local.txt"
    assert canary in private.read_text() and private.stat().st_mode & 0o777 == 0o600


from scripts.release_history import History
from types import SimpleNamespace


class FakeAWS(History):
    pointer_etag = "original"
    validate_id = staticmethod(str)
    s3 = SimpleNamespace(put_object=lambda **kwargs: {"VersionId": "pointer-version"})

    @staticmethod
    def require(condition, reason):
        if not condition:
            raise Blocked(reason)

    def current(self):
        return dict(release="previous", tooling_commit=COMMIT, after_signature=sha256(canonical(self.before)))

    def recovery_candidate(self, identifier):
        if f"releases/{identifier}/intent.json" not in self.writes:
            raise Blocked("changed_baseline")
        return super().recovery_candidate(identifier)

    def __init__(self, config, before, after, bundle, content):
        self.settings, self.before, self.after, self.bundle, self.content = config, deepcopy(before), after, bundle, content
        self.updated = False
        self.writes = {}
        self.reads = []
    def verify_account(self, kind=None): pass
    def access_fingerprint(self): return "proof"
    def proof(self): return True
    def drift(self): pass
    def baseline_receipt(self, before): return {"tooling_commit": COMMIT}
    def snapshot(self): return deepcopy(self.after if self.updated else self.before)
    def get(self, key, version=None):
        self.reads.append((key, version))
        if key in self.writes: return self.writes[key]
        if key.endswith("bundle.json"): return canonical(self.bundle)
        if key.endswith("assembly.zip"): return b"reviewed-private-assembly"
        return self.content
    def update(self, target, route, release_id):
        self.updated = True
    def put(self, key, content):
        self.writes[key] = content
        return "retained-version"


@pytest.fixture
def application_plan(target, artifact, config):
    content, manifest = artifact
    baseline = {"secret_metadata": {"Name": "private-secret-name"}, "template": deepcopy(target), "latest": {"config": {"private": "canary@example.test"}},
                "mapping": {"State": "Enabled"}}
    single(baseline["template"], "AWS::Lambda::Function")[1]["Properties"]["Code"]["S3Key"] = "old.zip"
    single(baseline["template"], "AWS::Lambda::Version")[1]["Properties"]["CodeSha256"] = "old"
    baseline.update(stack_id="stack", role=config["application_executor_arn"], alias=None)
    after = deepcopy(baseline)
    after["template"] = target
    bundle = dict(parent="original", access_sha256="proof", schema_version=1, release="100-1", tooling_commit=COMMIT, rollback_release=None,
        manifest=manifest, baseline=baseline, target=target, route="application", reason="code_and_version_only",
        bindings_sha256=sha256(canonical(config)), assembly_sha256=sha256(b"reviewed-private-assembly"), assembly_version="assembly-v1",
        code=single(target, "AWS::Lambda::Function")[1]["Properties"]["Code"], compatibility_sha256=compatibility(target))
    return FakeAWS(config, baseline, after, bundle, content)


def apply_fake(monkeypatch, aws):
    monkeypatch.setenv("DELIVERY_ENVIRONMENT", "production")
    monkeypatch.setattr(release, "verify_github", lambda _: None)
    monkeypatch.setattr(release, "verify_health", lambda *_: None)
    return release.apply(aws, release="100-1", commit=COMMIT, candidate_version="plan-v1", expected_route="application")


def test_exact_private_candidate_deploys_and_archive_survives_ci_expiry(application_plan, monkeypatch):
    aws = application_plan
    apply_fake(monkeypatch, aws)
    assert aws.updated
    assert ("candidates/100-1/bundle.json", "plan-v1") in aws.reads
    assert ("candidates/100-1/assembly.zip", "assembly-v1") in aws.reads
    assert list(aws.writes)[-1] == "releases/100-1/receipt.json"
    assert json.loads(aws.writes["releases/100-1/receipt.json"])["result"] == "verified"
    # Archived bytes/evidence suffice; no GitHub-artifact API is needed by retained().
    from scripts.release_aws import AWS
    aws.get = lambda key, version=None: aws.writes[key]
    retained_code, receipt = AWS.retained(aws, "100-1")
    assert retained_code == aws.content and receipt["compatibility_sha256"] == compatibility(aws.after["template"])


@pytest.mark.parametrize("failure", ["stale", "tampered_asset", "tampered_assembly", "changed_settings", "wrong_role", "superseded", "drift"])
def test_invalid_or_stale_plans_never_mutate_or_archive_success(application_plan, monkeypatch, failure):
    aws = application_plan
    if failure == "stale": aws.before["mapping"]["State"] = "Disabled"
    if failure == "tampered_asset": aws.content += b"tampered"
    if failure == "tampered_assembly": aws.bundle["assembly_sha256"] = "0" * 64
    if failure == "changed_settings": aws.settings["automatic_application_enabled"] = True
    if failure == "wrong_role": aws.bundle["route"] = "infrastructure"
    if failure == "superseded":
        monkeypatch.setattr(release, "verify_github", lambda _: (_ for _ in ()).throw(Blocked("superseded_main")))
        monkeypatch.setenv("DELIVERY_ENVIRONMENT", "production")
    if failure == "drift": aws.drift = lambda: (_ for _ in ()).throw(Blocked("unexplained_drift"))
    with pytest.raises(Blocked):
        if failure == "superseded":
            release.apply(aws, release="100-1", commit=COMMIT, candidate_version="plan-v1", expected_route="application")
        else:
            apply_fake(monkeypatch, aws)
    assert not aws.updated and not aws.writes


def test_failed_handoff_never_creates_success_receipt(application_plan, monkeypatch):
    aws = application_plan
    def fail(*args): raise RuntimeError("private CloudFormation failure")
    aws.update = fail
    with pytest.raises(RuntimeError): apply_fake(monkeypatch, aws)
    assert list(aws.writes) == ["releases/100-1/intent.json"]


def test_bindings_reject_shared_admin_or_wrong_target(config):
    bindings(config)
    for field, value in (("application_executor_arn", "arn:aws:iam::123456789012:role/cdk-admin"),
                         ("stack", "finbot-other-prod"), ("archive_bucket", "public-bucket")):
        with pytest.raises(Blocked): bindings({**config, field: value})


@pytest.mark.parametrize("access,route", [(True, "application"), (False, "infrastructure")])
def test_trusted_main_planner_uses_exact_ci_bytes_and_selects_one_path(application_plan, artifact, monkeypatch, tmp_path, access, route):
    aws = application_plan
    aws.proof = lambda: access
    directory = tmp_path / "tested"
    directory.mkdir()
    (directory / "lambda.zip").write_bytes(artifact[0])
    (directory / "asset-manifest.json").write_bytes(canonical(artifact[1]))
    monkeypatch.setenv("GITHUB_RUN_ID", "100")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    monkeypatch.setenv("EARNINGS_CONFIG_JSON", json.dumps({"account": aws.settings["account"], "region": aws.settings["region"], "stack_name": aws.settings["stack"]}))
    monkeypatch.setattr(release, "verify_github", lambda _: None)
    monkeypatch.setattr(release, "code_location", lambda client, content: aws.bundle["code"] if content == artifact[0] else pytest.fail("rebuild or wrong artifact"))
    calls = []
    def synthesize(work, supplied, config, location, *, baseline):
        calls.append(supplied)
        assert (supplied / "lambda.zip").read_bytes() == artifact[0]
        return aws.after["template"], b"reviewed-private-assembly"
    monkeypatch.setattr(release, "synthesize", synthesize)
    bundle, version = release.prepare(aws, release="100-1", commit=COMMIT, artifact=directory, directory=tmp_path)
    assert bundle["route"] == route and version == "retained-version" and calls == [directory]
    assert not aws.updated and all(k.startswith("candidates/100-1/") for k in aws.writes)


def test_pull_request_stale_main_and_bypassed_review_are_rejected(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", release.REPOSITORY)
    monkeypatch.setenv("GITHUB_REPOSITORY_ID", "1350331204")
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER_ID", "8453151")
    monkeypatch.setenv("GITHUB_REF", "refs/pull/1/merge")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setattr(release, "github", lambda path: pytest.fail("PR must be rejected before API/AWS access"))
    with pytest.raises(Blocked, match="untrusted_workflow"): release.verify_github(COMMIT)
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setattr(release, "github", lambda path: {"object": {"sha": "b" * 40}})
    with pytest.raises(Blocked, match="superseded_main"): release.verify_github(COMMIT)
    def metadata(path):
        if path == "git/ref/heads/main": return {"object": {"sha": COMMIT}}
        return {"can_admins_bypass": True}
    monkeypatch.setattr(release, "github", metadata)
    with pytest.raises(Blocked, match="unsafe_environment"): release.verify_github(COMMIT)


def test_real_private_synth_uses_verified_zip_location_without_aws(tmp_path, artifact, config, monkeypatch):
    directory = tmp_path / "artifact"
    directory.mkdir()
    (directory / "lambda.zip").write_bytes(artifact[0])
    (directory / "asset-manifest.json").write_bytes(canonical(artifact[1]))
    configuration = json.loads((ROOT / "infra/cdk/config.example.json").read_text())
    configuration["alarm_email"] = "synth-private-canary@example.test"
    monkeypatch.setenv("GITHUB_SHA", COMMIT)
    monkeypatch.setenv("JSII_RUNTIME_PACKAGE_CACHE", "disabled")
    location = dict(S3Bucket=config["archive_bucket"], S3Key="candidates/assets/exact.zip", S3ObjectVersion="exact-version")
    template, assembly = release.synthesize(tmp_path, directory, json.dumps(configuration), location)
    check_alias_template(template, artifact[1])
    assert single(template, "AWS::Lambda::Function")[1]["Properties"]["Code"] == location
    with zipfile.ZipFile(io.BytesIO(assembly)) as archive:
        assert any(name.endswith(".template.json") for name in archive.namelist())
    assert not (ROOT / "infra/cdk/config.example.json").read_text().count(configuration["alarm_email"])


def test_unchanged_rollback_and_followup_build_reuse_current_version(target, artifact):
    code = single(target, "AWS::Lambda::Function")[1]["Properties"]["Code"]
    assert rollback_template(target, artifact[1], code) == target
    old_code = deepcopy(code)
    old_code["S3Key"] = "old.zip"
    rolled = rollback_template(target, artifact[1], old_code)
    rebuilt = deepcopy(target)
    single(rebuilt, "AWS::Lambda::Function")[1]["Properties"]["Code"] = old_code
    assert classify(rolled, reuse_identical_version(rolled, rebuilt), access_verified=True)[0] == "noop"
    changed = deepcopy(rebuilt)
    single(changed, "AWS::Lambda::Function")[1]["Properties"]["MemorySize"] = 512
    assert reuse_identical_version(rolled, changed) == changed


def test_asset_conditional_create_does_not_require_listing_candidates(config):
    from types import SimpleNamespace
    from botocore.exceptions import ClientError
    aws = SimpleNamespace(settings=config, put=lambda key, data: "new-version")
    # A new asset must not attempt GetObject (missing objects return 403 without listing).
    location = release.code_location(aws, b"exact-tested-zip")
    assert location["S3ObjectVersion"] == "new-version"
    def exists(key, data):
        raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
    aws.put = exists
    aws.s3 = SimpleNamespace(get_object=lambda **kwargs: dict(ServerSideEncryption="AES256", VersionId="retained-version", Body=io.BytesIO(b"exact-tested-zip")))
    assert release.code_location(aws, b"exact-tested-zip")["S3ObjectVersion"] == "retained-version"
    aws.s3 = SimpleNamespace(get_object=lambda **kwargs: dict(ServerSideEncryption="AES256", VersionId="bad", Body=io.BytesIO(b"wrong-zip")))
    with pytest.raises(Blocked, match="existing_asset_mismatch"):
        release.code_location(aws, b"exact-tested-zip")


def test_fiscal_configuration_is_bound_to_native_verified_archive_and_template(artifact, target):
    content, manifest = artifact
    wrong = {**manifest, 'fiscal_config_sha256': '0' * 64}
    with pytest.raises(Blocked, match='wrong_fiscal_configuration'):
        verify_artifact(content, wrong)
    current = deepcopy(target)
    single(current, 'AWS::Lambda::Function')[1]['Properties']['Environment']['Variables']['EARNINGS_FISCAL_CONFIG_SHA256'] = '0' * 64
    with pytest.raises(Blocked, match='wrong_fiscal_configuration'):
        rollback_template(current, manifest, dict(S3Bucket='archive', S3Key='old.zip', S3ObjectVersion='old'))


def test_code_release_and_rollback_preserve_version_output_and_pause(target, artifact):
    current = deepcopy(target)
    single(current, 'AWS::Lambda::EventSourceMapping')[1]['Properties']['Enabled'] = False
    rolled = rollback_template(current, artifact[1], dict(S3Bucket='archive', S3Key='old.zip', S3ObjectVersion='old'))
    version_id = single(rolled, 'AWS::Lambda::Version')[0]
    assert rolled['Outputs']['LambdaVersion']['Value'] == {'Fn::GetAtt': [version_id, 'Version']}
    assert compatibility(rolled) == compatibility(current)
    assert classify(current, rolled, access_verified=True)[0] == 'application'
    assert single(rolled, 'AWS::Lambda::EventSourceMapping')[1]['Properties']['Enabled'] is False


def test_rollback_plan_uses_retained_bytes_with_current_tooling_without_github_artifact(application_plan, artifact, monkeypatch, tmp_path):
    aws = application_plan
    retained_template = aws.before['template']
    receipt = dict(manifest=artifact[1], compatibility_sha256=compatibility(retained_template))
    aws.retained = lambda release_id: (artifact[0], receipt)
    monkeypatch.setattr(release, 'verify_github', lambda _: None)
    monkeypatch.setattr(release, 'code_location', lambda _, data: aws.bundle['code'] if data == artifact[0] else pytest.fail('wrong bytes'))
    bundle, version = release.prepare(aws, release='200-1', commit=COMMIT, artifact=tmp_path / 'expired-github-artifact', rollback='100-1', directory=tmp_path)
    assert bundle['rollback_release'] == '100-1' and bundle['route'] == 'application'
    assert bundle['tooling_commit'] == COMMIT and not aws.updated
    receipt['compatibility_sha256'] = 'changed-runtime-settings'
    with pytest.raises(Blocked, match='incompatible_rollback'):
        release.prepare(aws, release='201-1', commit=COMMIT, artifact=tmp_path / 'expired', rollback='100-1', directory=tmp_path)


def test_runtime_and_deployment_failure_diagnostics_remain_private(monkeypatch, tmp_path, capsys):
    canary = 'opaque-secret-reference-and-private-account@example.test'
    def fail(argv):
        release.PRIVATE_CONTEXT.update(mutation_started=True)
        raise RuntimeError(canary)
    monkeypatch.setattr(release, 'main', fail)
    monkeypatch.setenv('RUNNER_TEMP', str(tmp_path))
    try:
        assert release.entrypoint([]) == 1
    finally:
        import os
        os.umask(0o022)
    output = capsys.readouterr().out
    assert canary not in output and 'update was attempted' in output
    assert canary in (tmp_path / 'earnings-private/diagnostics.local.txt').read_text()


def test_owner_and_additional_reviewer_is_rejected(monkeypatch):
    module = release
    monkeypatch.setenv("GITHUB_REPOSITORY", module.REPOSITORY)
    monkeypatch.setenv("GITHUB_REPOSITORY_ID", "1350331204")
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER_ID", "8453151")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    reviewers = [{"type": "User", "reviewer": {"id": 8453151}}]

    def github(path):
        if path.startswith("git/"):
            return {"object": {"sha": COMMIT}}
        if "deployment-branch-policies" in path:
            return dict(total_count=1, branch_policies=[dict(type="branch", name="main")])
        rules = [dict(type="required_reviewers", reviewers=reviewers)] if path.endswith("infrastructure") else []
        return dict(can_admins_bypass=False, protection_rules=rules,
                    deployment_branch_policy=dict(protected_branches=False, custom_branch_policies=True))

    monkeypatch.setattr(module, "github", github)
    module.verify_github(COMMIT)
    reviewers.append({"type": "Team", "reviewer": {"id": 1}})
    with pytest.raises(Blocked, match="missing_infrastructure_reviewer"):
        module.verify_github(COMMIT)

def test_repair_interrupted_archive_never_submits_another_update(application_plan, monkeypatch):
    aws = application_plan
    original = aws.finish
    aws.finish = lambda *_: (_ for _ in ()).throw(RuntimeError("lost write"))
    with pytest.raises(RuntimeError, match="lost write"):
        apply_fake(monkeypatch, aws)
    assert aws.updated and "releases/100-1/receipt.json" not in aws.writes
    aws.finish = original
    aws.update = lambda *_: pytest.fail("duplicate deploy")
    monkeypatch.setenv("DELIVERY_ENVIRONMENT", "production-infrastructure")
    release.apply(aws, release="100-1", commit=COMMIT, candidate_version="plan-v1",
                  expected_route="application", recovery=True)
    assert json.loads(aws.writes["releases/100-1/receipt.json"])["result"] == "verified"


@pytest.mark.parametrize('unexpected_grant', [False, True])
def test_qualification_stops_on_unexpected_permissions(target, artifact, config, monkeypatch, unexpected_grant):
    from types import SimpleNamespace
    from botocore.exceptions import ClientError
    from scripts import qualify_application as qualify
    def reject(*args, **kwargs):
        raise ClientError({'Error': {'Code': 'AccessDenied'}}, 'probe')
    writes = []
    updates = []
    before = dict(stack_id='stack', alias={'FunctionVersion':'1'}, template=target,
                  latest={'config': {'MemorySize':256}},mapping={'State':'Enabled'})
    after = deepcopy(before)
    def update_stack(**kwargs):
        reject()
    def s3_get(**kwargs):
        data = b'pointer' if kwargs['Key']=='current.json' else artifact[0]
        return dict(Body=io.BytesIO(data),VersionId='qualification-version',ServerSideEncryption='AES256')
    def s3_put(**kwargs):
        if 'IfMatch' not in kwargs:
            reject()
        raise ClientError({'Error': {'Code':'PreconditionFailed'}}, 'PutObject')
    class QualificationAWS:
        pointer_version = "parent"
        settings = config
        cf = SimpleNamespace(update_stack=update_stack, execute_change_set=reject)
        iam = SimpleNamespace(list_role_policies=lambda **_: {'PolicyNames':['exact']},
            get_role_policy=lambda **_: {'PolicyDocument':{'Version':'2012-10-17','Statement':[]}},
            put_role_policy=(lambda **_: None) if unexpected_grant else reject)
        lambda_ = SimpleNamespace(update_function_configuration=reject)
        sts = SimpleNamespace(assume_role=reject)
        s3 = SimpleNamespace(get_object=s3_get,put_object=s3_put)
        def verify_account(self, kind): assert kind=='application'
        def access_fingerprint(self): return 'verified'
        def drift(self): pass
        def snapshot(self): return after if updates else before
        def baseline_receipt(self, value): return {'release':'100-1'}
        def retained(self, value): return artifact[0], {'manifest':artifact[1]}
        def immutable(self, key, content): writes.append(key)
        def update(self, template, route, identifier):
            assert route=='application'
            updates.append(template)
            after['template']=template
        def finish(self, receipt, state): pass
    monkeypatch.setenv('GITHUB_EVENT_NAME','workflow_dispatch')
    monkeypatch.setenv('GITHUB_SHA',COMMIT)
    monkeypatch.setenv('GITHUB_RUN_ID','200')
    monkeypatch.setenv('GITHUB_RUN_ATTEMPT','1')
    monkeypatch.setenv('EARNINGS_DELIVERY_BINDINGS',json.dumps(config))
    monkeypatch.setattr(qualify,'AWS',lambda _:QualificationAWS())
    monkeypatch.setattr(qualify,'verify_github',lambda _:None)
    monkeypatch.setattr(qualify,'verify_health',lambda *_:None)
    if unexpected_grant:
        with pytest.raises(ValueError,match='unexpected_permission'):
            qualify.main()
        assert not updates and not writes
    else:
        qualify.main()
        assert len(updates)==1 and writes[-1].endswith('/qualification.json')


def test_qualification_captures_context_before_github_preflight(config, monkeypatch):
    from scripts import qualify_application as qualify
    from unittest.mock import Mock
    import yaml

    workflow = yaml.safe_load((ROOT / '.github/workflows/qualify-application.yml').read_text())
    for job in ("owner-review", "qualify"):
        assert workflow["jobs"][job]["if"] == "github.ref == 'refs/heads/main' && vars.EARNINGS_DELIVERY_ENABLED == 'false'"
    step = workflow['jobs']['qualify']['steps'][-1]
    assert step['env']['GH_TOKEN'] == '${{ github.token }}'
    aws = Mock()
    monkeypatch.setenv('GITHUB_EVENT_NAME', 'workflow_dispatch')
    monkeypatch.setenv('GITHUB_SHA', COMMIT)
    monkeypatch.setenv('GITHUB_RUN_ID', '201')
    monkeypatch.setenv('GITHUB_RUN_ATTEMPT', '1')
    monkeypatch.setenv('EARNINGS_DELIVERY_BINDINGS', json.dumps(config))
    monkeypatch.setattr(qualify, 'AWS', lambda _: aws)
    monkeypatch.setattr(qualify, 'PRIVATE_CONTEXT', {})
    monkeypatch.setattr(qualify, 'verify_github', Mock(side_effect=RuntimeError('preflight unavailable')))
    with pytest.raises(RuntimeError, match='preflight unavailable'):
        qualify.main()
    assert qualify.PRIVATE_CONTEXT == {'aws': aws, 'release': '201-1'}
    assert not aws.mock_calls


def test_legacy_bytecode_is_accepted_only_in_verified_original_seed(artifact):
    content, manifest = artifact
    with zipfile.ZipFile(io.BytesIO(content)) as original:
        destination = io.BytesIO()
        with zipfile.ZipFile(destination, 'w') as updated:
            for name in original.namelist():
                updated.writestr(name, original.read(name))
            updated.writestr('finbot_earnings/__pycache__/__init__.cpython-313.pyc', b'original-cache')
    content = destination.getvalue()
    with pytest.raises(Blocked, match='invalid_zip'):
        zip_entries(content)
    entries = zip_entries(content, allow_bytecode=True)
    manifest = dict(manifest, artifact_origin='verified-deployed-seed', zip_sha256=sha256(content),
                    files=entries, tree_sha256=sha256(canonical(entries)))
    verify_artifact(content, manifest)
    with pytest.raises(Blocked, match='invalid_zip'):
        verify_artifact(content, dict(manifest, artifact_origin='ci-build'))


def test_infrastructure_approval_cannot_authorize_an_unknown_prepared_resource(application_plan, monkeypatch):
    aws = application_plan
    aws.bundle.update(route="infrastructure", reason="reviewed_configuration")
    aws.bundle["target"] = deepcopy(aws.bundle["target"])
    aws.bundle["target"]["Resources"]["Unexpected"] = dict(Type="Custom::Untrusted", Properties={})
    monkeypatch.setenv("DELIVERY_ENVIRONMENT", "production-infrastructure")
    monkeypatch.setattr(release, "verify_github", lambda _: None)
    with pytest.raises(Blocked, match="resource_migration_required"):
        release.apply(aws, release="100-1", commit=COMMIT, candidate_version="plan-v1", expected_route="infrastructure")
    assert not aws.updated and not aws.writes




def test_docs_or_tooling_only_planning_compares_target_without_git_path_review(application_plan, artifact, monkeypatch, tmp_path):
    aws = application_plan
    aws.before = deepcopy(aws.after)
    aws.before["latest"]["sha"] = code_b64(artifact[1])
    aws.baseline_receipt = lambda state: dict(tooling_commit="b" * 40)
    directory = tmp_path / "tested"
    directory.mkdir()
    (directory / "lambda.zip").write_bytes(artifact[0])
    (directory / "asset-manifest.json").write_bytes(canonical(artifact[1]))
    monkeypatch.setenv("GITHUB_RUN_ID", "100")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    monkeypatch.setenv("EARNINGS_CONFIG_JSON", json.dumps(dict(account=aws.settings["account"], region=aws.settings["region"], stack_name=aws.settings["stack"])))
    monkeypatch.setattr(release, "verify_github", lambda commit: None)
    monkeypatch.setattr(release.subprocess, "check_output", lambda *args, **kw: pytest.fail("filename/git review must not determine routing"))
    monkeypatch.setattr(release, "code_location", lambda client, content: aws.bundle["code"])
    monkeypatch.setattr(release, "synthesize", lambda *args, **kw: (aws.after["template"], b"private-assembly"))
    bundle, _ = release.prepare(aws, release="100-1", commit=COMMIT, artifact=directory, directory=tmp_path)
    assert (bundle["route"], bundle["reason"]) == ("noop", "unchanged")
    assert not aws.updated


@pytest.mark.parametrize("name", ["production-plan", "production"])
def test_preflight_rejects_a_second_application_review_gate(name, monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", release.REPOSITORY)
    monkeypatch.setenv("GITHUB_REPOSITORY_ID", "1350331204")
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER_ID", "8453151")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    def get(path):
        if path == "git/ref/heads/main": return {"object": {"sha": COMMIT}}
        if "deployment-branch-policies" in path:
            return dict(total_count=1, branch_policies=[dict(name="main", type="branch")])
        environment = path.split("/")[1]
        return dict(can_admins_bypass=False, deployment_branch_policy=dict(protected_branches=False, custom_branch_policies=True),
            protection_rules=[dict(type="required_reviewers", reviewers=[dict(type="User", reviewer=dict(id=8453151))])]
                if environment in {name, "production-infrastructure"} else [])
    monkeypatch.setattr(release, "github", get)
    with pytest.raises(Blocked, match="unexpected_application_reviewer"): release.verify_github(COMMIT)



@pytest.mark.parametrize("kind,property,value", [
    ("AWS::Lambda::Function", "Layers", ["arbitrary-layer"]),
    ("AWS::IAM::Role", "AssumeRolePolicyDocument", {"Statement": []}),
    ("AWS::Lambda::EventSourceMapping", "EventSourceArn", "other-queue"),
    ("AWS::Logs::LogGroup", "RetentionInDays", 1),
    ("AWS::DynamoDB::Table", "PointInTimeRecoverySpecification", {"PointInTimeRecoveryEnabled": False}),
])
def test_unknown_capabilities_and_destructive_settings_block_before_apply(target, kind, property, value):
    changed = changed_code(target)
    single(changed, kind)[1]["Properties"][property] = value
    with pytest.raises(Blocked): classify(target, changed, access_verified=True)



@pytest.mark.parametrize("variable", ["EARNINGS_SOURCE_BUCKET", "FILING_READY_TOPIC_ARN", "EARNINGS_FISCAL_CONFIG_SHA256"])
def test_mixed_code_and_supported_earnings_setting_requires_owner(target, variable):
    changed = changed_code(target)
    single(changed, "AWS::Lambda::Function")[1]["Properties"]["Environment"]["Variables"][variable] = "reviewed-new-value"
    assert classify(target, changed, access_verified=True) == ("infrastructure", "reviewed_configuration")


@pytest.mark.parametrize("variable", ["EARNINGS_OPENAI_SECRET_ARN", "EARNINGS_TABLE_NAME", "EARNINGS_QUEUE_ARN", "EARNINGS_TOPIC_ARN"])
def test_protected_earnings_environment_identity_requires_separate_migration(target, variable):
    changed = changed_code(target)
    single(changed, "AWS::Lambda::Function")[1]["Properties"]["Environment"]["Variables"][variable] = "replacement"
    with pytest.raises(Blocked, match="unknown_environment_migration"):
        classify(target, changed, access_verified=True)


def test_version_output_rebinding_is_allowed_but_unrelated_output_changes_block(target):
    changed = changed_code(target)
    changed["Outputs"]["Unknown"] = {"Value": "unreviewed-output"}
    with pytest.raises(Blocked, match="unsupported_template_change"):
        classify(target, changed, access_verified=True)
