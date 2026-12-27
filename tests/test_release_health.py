"""Verify actual alias/code/configuration and both trigger states with synthetic metadata."""
from copy import deepcopy
from datetime import datetime, timezone
from io import BytesIO
import json
from types import SimpleNamespace

from botocore.stub import Stubber
import boto3
import pytest

from scripts.build_lambda import canonical, sha256
from scripts.release_core import Blocked, code_b64, single, resources
from scripts.release_aws import AWS, PROOF_CHECKS, resolve, verify_health
from tests.test_delivery_release import artifact, target, config, COMMIT


def healthy_state(target, manifest, config):
    physical = {}
    for key, resource in target["Resources"].items():
        kind, properties = resource["Type"], resource.get("Properties", {})
        if kind == "AWS::IAM::Role": physical[key] = config["worker_role_arn"].rsplit("/", 1)[-1]
        elif kind == "AWS::Lambda::Function": physical[key] = config["stack"]
        elif kind == "AWS::Lambda::Version": physical[key] = config["stack"] + ":7"
        elif kind == "AWS::Lambda::Alias": physical[key] = f"arn:aws:lambda:{config['region']}:{config['account']}:function:{config['stack']}:production"
        elif kind == "AWS::SQS::Queue": physical[key] = f"https://sqs.{config['region']}.amazonaws.com/{config['account']}/{properties['QueueName']}"
        elif kind == "AWS::SNS::Topic": physical[key] = f"arn:aws:sns:{config['region']}:{config['account']}:{properties['TopicName']}"
        elif kind == "AWS::DynamoDB::Table": physical[key] = properties["TableName"]
        elif kind == "AWS::SecretsManager::Secret": physical[key] = f"arn:aws:secretsmanager:{config['region']}:{config['account']}:secret:{properties['Name']}-ABCDEF"
        elif kind == "AWS::Logs::LogGroup": physical[key] = properties["LogGroupName"]
    state = dict(template=target, physical=physical, parameters=[])
    worker = single(target, "AWS::Lambda::Function")[1]["Properties"]
    function = {key: resolve(worker[key], state, config) for key in
                ("Runtime", "Role", "Handler", "Timeout", "MemorySize", "Environment", "Architectures", "LoggingConfig")}
    arn = f"arn:aws:lambda:{config['region']}:{config['account']}:function:{config['stack']}:production"
    mapping = single(target, "AWS::Lambda::EventSourceMapping")[1]["Properties"]
    state.update(latest=dict(sha=code_b64(manifest), config=function), published=dict(sha=code_b64(manifest), config=deepcopy(function)),
        alias=dict(FunctionVersion="7", AliasArn=arn), mapping=dict(FunctionArn=arn, State="Enabled",
            **{key: resolve(mapping[key], state, config) for key in ("EventSourceArn", "BatchSize", "FunctionResponseTypes", "ScalingConfig")}))
    return state


def test_verification_checks_exact_code_configuration_alias_and_sqs_trigger(target, artifact, config):
    state = healthy_state(target, artifact[1], config)
    state["latest"]["config"]["LoggingConfig"]["SystemLogLevel"] = "INFO"
    state["published"]["config"]["LoggingConfig"]["SystemLogLevel"] = "INFO"
    verify_health(state, target, artifact[1], config)
    for field, key, value in (("latest", "sha", "wrong"), ("published", "sha", "wrong"),
                              ("alias", "FunctionVersion", "6"), ("mapping", "FunctionArn", "unqualified"),
                              ("mapping", "State", "Disabled")):
        broken = deepcopy(state)
        broken[field][key] = value
        with pytest.raises(Blocked): verify_health(broken, target, artifact[1], config)
    broken = deepcopy(state)
    broken["latest"]["config"]["Environment"]["Variables"]["EARNINGS_SETTINGS"] = "different-private-cutoff@example.test"
    with pytest.raises(Blocked): verify_health(broken, target, artifact[1], config)


def test_pause_preserves_disabled_consumption(target, artifact, config):
    paused = deepcopy(target)
    single(paused, "AWS::Lambda::EventSourceMapping")[1]["Properties"]["Enabled"] = False
    state = healthy_state(paused, artifact[1], config)
    state["mapping"]["State"] = "Disabled"
    verify_health(state, paused, artifact[1], config)


def test_update_stack_always_selects_owned_executor_and_preserves_parameters(target, config):
    aws = AWS(config)
    stack = dict(StackName=config["stack"], StackId="arn:aws:cloudformation:us-east-1:123456789012:stack/finbot-earnings-prod/id",
        CreationTime=datetime(2026, 12, 1, tzinfo=timezone.utc), StackStatus="UPDATE_COMPLETE",
        Parameters=[dict(ParameterKey="Existing", ParameterValue="preserved")])
    target = deepcopy(target)
    target["Parameters"] = {"Existing": {"Type": "String"}}
    expected = dict(StackName=config["stack"], TemplateBody=canonical(target).decode(), RoleARN=config["application_executor_arn"],
        Parameters=[dict(ParameterKey="Existing", UsePreviousValue=True)], Capabilities=["CAPABILITY_NAMED_IAM"], ClientRequestToken="earnings-100-1")
    with Stubber(aws.cf) as stub:
        stub.add_response("describe_stacks", {"Stacks": [stack]}, {"StackName": config["stack"]})
        stub.add_response("update_stack", {"StackId": stack["StackId"]}, expected)
        stub.add_response("describe_stacks", {"Stacks": [stack]}, {"StackName": config["stack"]})
        aws.update(target, "application", "100-1")
        stub.assert_no_pending_responses()


def test_drift_rejects_changed_or_incomplete_diagnostics(config):
    aws = AWS(config)
    with Stubber(aws.cf) as stub:
        template = {"Resources": {"Worker": {"Type": "AWS::Lambda::Function"}, "Secret": {"Type": "AWS::SecretsManager::Secret"}}}
        stub.add_response("get_template", {"TemplateBody": canonical(template).decode()}, {"StackName": config["stack"], "TemplateStage": "Original"})
        stub.add_response("detect_stack_drift", {"StackDriftDetectionId": "drift-id"}, {"StackName": config["stack"], "LogicalResourceIds": ["Worker"]})
        stub.add_response("describe_stack_drift_detection_status", dict(StackId="stack-id", StackDriftDetectionId="drift-id",
            StackDriftStatus="DRIFTED", DetectionStatus="DETECTION_COMPLETE", Timestamp=datetime(2026,12,1,tzinfo=timezone.utc)),
            {"StackDriftDetectionId": "drift-id"})
        stub.add_response("describe_stack_resource_drifts", {"StackResourceDrifts": []},
            {"StackName": config["stack"], "StackResourceDriftStatusFilters": ["MODIFIED", "DELETED"]})
        with pytest.raises(Blocked, match="unexplained_drift"): aws.drift(sleep=lambda _: None)


def test_automatic_gate_requires_immutable_admin_proof_bound_to_current_access(config):
    aws = AWS(config)
    assert aws.proof() is False
    aws.settings["automatic_application_enabled"] = True
    aws.settings["permissions_proof"] = {"key": "authorization/proof.json", "version_id": "v1", "sha256": ""}
    value = dict(stack=config["stack"], account=config["account"], application_executor_arn=config["application_executor_arn"],
                 access_sha256="current-access", checks={key: True for key in PROOF_CHECKS})
    aws.get = lambda key, version: canonical(value)
    aws.access_fingerprint = lambda: "current-access"
    def update_proof(): aws.settings["permissions_proof"]["sha256"] = sha256(canonical(value))
    update_proof()
    assert aws.proof() is True
    for key in PROOF_CHECKS:
        value["checks"][key] = False
        update_proof()
        with pytest.raises(Blocked, match="unverified_permissions"): aws.proof()
        value["checks"][key] = True
    update_proof()
    aws.access_fingerprint = lambda: "changed-access"
    with pytest.raises(Blocked, match="changed_effective_access"): aws.proof()



def test_only_legacy_bootstrap_metadata_parameter_is_recognized():
    from scripts.release_aws import verify_parameters
    template = {"Parameters": {"BootstrapVersion": {"Type": "AWS::SSM::Parameter::Value<String>",
        "Default": "/cdk-bootstrap/hnb659fds/version"}}}
    legacy = {"ParameterKey": "BootstrapVersion", "ParameterValue": "/cdk-bootstrap/hnb659fds/version", "ResolvedValue": "32"}
    verify_parameters([legacy], template)
    for change in ({"ParameterKey": "RuntimeSettings"}, {"ParameterValue": "/private/runtime"}, {"ResolvedValue": "unknown"}):
        with pytest.raises(Blocked, match="mutable_parameter_reference"):
            verify_parameters([{**legacy, **change}], template)


@pytest.mark.parametrize('status,path,change,inline,allowed', [
    ('IN_SYNC', '', '', False, True),
    ('MODIFIED', '/Subscription/0', 'ADD', False, True),
    ('MODIFIED', '/Subscription/0', 'REMOVE', False, False),
    ('MODIFIED', '/TopicName', 'NOT_EQUAL', False, False),
    ('MODIFIED', '/Subscription/0', 'ADD', True, False),
    ('DELETED', '/Subscription/0', 'ADD', False, False),
])
def test_drift_preserves_separately_managed_subscriptions_only(config, status, path, change, inline, allowed):
    from unittest.mock import Mock
    aws = AWS(config)
    aws.cf = Mock()
    topic = {'Type': 'AWS::SNS::Topic', 'Properties': {'TopicName': 'owned'}}
    if inline:
        topic['Properties']['Subscription'] = []
    aws.cf.get_template.return_value = {'TemplateBody': {'Resources': {
        'Topic': topic, 'OwnedSubscription': {'Type': 'AWS::SNS::Subscription'},
        'Secret': {'Type': 'AWS::SecretsManager::Secret'}}}}
    aws.cf.describe_stack_resource_drifts.return_value = {'StackResourceDrifts': [{
        'LogicalResourceId': 'Topic', 'ResourceType': 'AWS::SNS::Topic', 'StackResourceDriftStatus': status,
        'PropertyDifferences': [] if not path else [{'PropertyPath': path, 'DifferenceType': change}]}]}
    aws.cf.detect_stack_drift.return_value = {'StackDriftDetectionId': 'checked'}
    aws.cf.describe_stack_drift_detection_status.return_value = {
        'DetectionStatus': 'DETECTION_COMPLETE', 'StackDriftStatus': 'IN_SYNC' if status == 'IN_SYNC' else 'DRIFTED'}
    if allowed:
        aws.drift(sleep=lambda _: None)
        aws.cf.detect_stack_drift.assert_called_once_with(StackName=config['stack'], LogicalResourceIds=['OwnedSubscription', 'Topic'])
    else:
        with pytest.raises(Blocked, match='unexplained_drift'):
            aws.drift(sleep=lambda _: None)
        aws.cf.detect_stack_drift.assert_called_once()
