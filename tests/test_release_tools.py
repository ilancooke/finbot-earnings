from pathlib import Path

import pytest
import yaml

from scripts import build_lambda
from scripts.build_lambda import asset_hash, build, verify_target
from scripts.verify_release import verify
from scripts.select_ci_run import select_run

ROOT = Path(__file__).resolve().parents[1]

COMMIT = 'a' * 40


def ci_run(**changes):
    return dict(id=100, head_sha=COMMIT, head_branch='main', event='push',
                status='completed', conclusion='success', path='.github/workflows/ci.yml') | changes


def test_ci_selection_handles_successful_run_without_server_status_filter():
    payload = {'workflow_runs': [ci_run(id=400, conclusion='failure'),
        ci_run(id=300, event='pull_request'), ci_run(id=250), ci_run(id=200)]}
    assert select_run(payload, COMMIT) == 250


@pytest.mark.parametrize('changes', [
    {'head_sha': 'b' * 40}, {'head_branch': 'feature'}, {'event': 'pull_request'},
    {'status': 'in_progress'}, {'conclusion': 'failure'}, {'conclusion': None},
    {'path': '.github/workflows/deploy.yml'}, {'path': None}, {'id': True}, {'id': -1},
])
def test_ci_selection_refuses_ineligible_release_sources(changes):
    with pytest.raises(ValueError, match='No completed successful'):
        select_run({'workflow_runs': [ci_run(**changes)]}, COMMIT)


@pytest.mark.parametrize('payload', [{}, {'workflow_runs': None}, None])
def test_ci_selection_rejects_malformed_api_responses(payload):
    with pytest.raises(ValueError, match='Invalid GitHub'):
        select_run(payload, COMMIT)


def test_ci_selection_does_not_fall_back_to_another_commit_or_empty_result():
    with pytest.raises(ValueError, match='No completed successful'):
        select_run({'workflow_runs': []}, COMMIT)
    with pytest.raises(ValueError, match='full lowercase'):
        select_run({'workflow_runs': [ci_run()]}, 'short')


def test_build_refuses_to_replace_unrelated_directory(tmp_path):
    output = tmp_path / "user-files"
    output.mkdir()
    (output / "important.txt").write_text("preserve me")
    with pytest.raises(ValueError, match="Refusing to replace"):
        build(output)
    assert (output / "important.txt").read_text() == "preserve me"


def test_asset_digest_changes_with_contents_and_ignores_host_directory(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    for path in (first, second):
        (path / "handler.py").write_text("version1")
    assert asset_hash(first) == asset_hash(second)
    (second / "handler.py").write_text("version2")
    assert asset_hash(first) != asset_hash(second)


def test_native_target_check_uses_asset_only_imports_and_current_deployment_pin(monkeypatch, tmp_path):
    import json
    monkeypatch.setattr(build_lambda.sys, 'platform', 'linux')
    monkeypatch.setattr(build_lambda.sys, 'version_info', (3, 13))
    monkeypatch.setattr(build_lambda.platform, 'machine', lambda: 'x86_64')
    calls = []
    monkeypatch.setattr(build_lambda.subprocess, 'run', lambda args, **kwargs: calls.append((args, kwargs)))
    verify_target(tmp_path)
    args, options = calls[0]
    from finbot_earnings.processing.fiscal.config import digest, load_config
    expected = digest(load_config())
    assert args == [build_lambda.sys.executable, '-I', '-S', str(ROOT / 'scripts/check_lambda_asset.py'),
                    str(tmp_path.resolve()), expected]
    assert options == {'check': True}


@pytest.mark.parametrize('system,machine,version', [('darwin', 'arm64', (3, 13)),
    ('linux', 'aarch64', (3, 13)), ('linux', 'x86_64', (3, 14))])
def test_native_target_check_refuses_incompatible_host(monkeypatch, tmp_path, system, machine, version):
    monkeypatch.setattr(build_lambda.sys, 'platform', system)
    monkeypatch.setattr(build_lambda.sys, 'version_info', version)
    monkeypatch.setattr(build_lambda.platform, 'machine', lambda: machine)
    with pytest.raises(ValueError, match='requires Linux x86_64 Python 3.13'):
        verify_target(tmp_path)


def test_tampered_or_wrong_commit_release_cannot_be_deployed(tmp_path):
    import json
    assembly = tmp_path / "cdk.out"
    assembly.mkdir()
    asset = assembly / "asset.test"
    asset.mkdir()
    (asset / "worker.py").write_text("original")
    (assembly / "stack.assets.json").write_text(json.dumps({"files": {"code": {
        "source": {"path": "asset.test", "packaging": "zip"}}}}))
    template = {"Resources": {"worker": {"Type": "AWS::Lambda::Function", "Properties": {
        "Environment": {"Variables": {"EARNINGS_FISCAL_CONFIG_SHA256": "frozen"}}}},
        "mapping": {"Type": "AWS::Lambda::EventSourceMapping", "Properties": {"Enabled": False}}}}
    (assembly / "stack.template.json").write_text(json.dumps(template))
    manifest = dict(commit="abc", source_dirty=False, stack_name="stack", consumption_enabled=False,
                    fiscal_config_sha256="frozen", assembly_sha256=asset_hash(assembly), asset_sha256=asset_hash(asset))
    path = tmp_path / "release-manifest.json"
    path.write_text(json.dumps(manifest))
    assert verify(tmp_path, "abc")["commit"] == "abc"
    with pytest.raises(ValueError, match="commit mismatch"):
        verify(tmp_path, "different")
    manifest["source_dirty"] = True
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="source must be clean"):
        verify(tmp_path, "abc")
    manifest["source_dirty"] = False
    manifest["consumption_enabled"] = True
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="consumption configuration mismatch"):
        verify(tmp_path, "abc")
    manifest["consumption_enabled"] = False
    path.write_text(json.dumps(manifest))
    (asset / "worker.py").write_text("tampered")
    with pytest.raises(ValueError, match="assembly checksum mismatch"):
        verify(tmp_path, "abc")
    manifest["assembly_sha256"] = asset_hash(assembly)
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Lambda asset checksum mismatch"):
        verify(tmp_path, "abc")


def workflow(name):
    return yaml.safe_load((ROOT / ".github/workflows" / name).read_text())



def test_credential_free_ci_builds_once_and_only_publishes_application():
    ci = workflow("ci.yml")
    steps = ci["jobs"]["check"]["steps"]
    assert not any("configure-aws-credentials" in s.get("uses", "") for s in steps)
    upload = next(s["with"] for s in steps if "upload-artifact" in s.get("uses", ""))
    assert upload["path"].splitlines() == ["build/lambda.zip", "build/asset-manifest.json"]
    commands = "\n".join(s.get("run", "") for s in steps)
    assert commands.count("scripts/build_lambda.py") == 1
    assert "scripts.validate_release" in commands and "npm run synth -- --quiet" in commands
    assert ci["jobs"]["check"]["env"]["FINBOT_EARNINGS_CONFIG"].endswith("config.example.json")
    delivery = ci["jobs"]["delivery"]
    assert delivery["needs"] == "check" and delivery["uses"] == "./.github/workflows/deploy.yml"
    assert "github.event_name == 'push'" in delivery["if"] and "EARNINGS_DELIVERY_ENABLED" in delivery["if"]


def test_one_coordinator_serializes_automatic_retry_review_and_rollback():
    deploy, rollback = workflow("deploy.yml"), workflow("rollback.yml")
    assert "workflow_call" in deploy["on"] and "workflow_dispatch" in deploy["on"]
    assert deploy["concurrency"] == {"group": "finbot-earnings-production", "cancel-in-progress": False}
    assert "concurrency" not in rollback
    assert rollback["jobs"]["rollback"]["uses"] == "./.github/workflows/deploy.yml"
    prepare, apply = deploy["jobs"]["prepare"], deploy["jobs"]["apply"]
    assert prepare["environment"] == "production-plan"
    assert apply["environment"] == "${{ needs.prepare.outputs.environment }}"
    commands = "\n".join(s.get("run", "") for job in [prepare, apply] for s in job["steps"])
    assert "build_lambda" not in commands and "cdk deploy" not in commands
    assert "scripts.release plan" in commands and 'scripts.release "$OPERATION"' in commands and "recover" in str(apply)
    assert not any("upload-artifact" in s.get("uses", "") for job in [prepare, apply] for s in job["steps"])
    for name in ("ci.yml", "deploy.yml", "rollback.yml"):
        import re
        for job in workflow(name)["jobs"].values():
            for step in job.get("steps", []):
                if "uses" in step:
                    assert re.search(r"@[0-9a-f]{40}$", step["uses"])
