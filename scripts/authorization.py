"""Versioned administrator evidence. No clients, credentials or cloud writes."""
from datetime import datetime
import json
import re

from scripts.build_lambda import canonical, sha256
from scripts.check_repository_rename import OLD, NEW, previous_access
from scripts.release_core import require, valid_release

POLICY = "owner-reviewed-main-v1"
PROOF_CHECKS = ("pointer_scope_verified", "application_success", "deny_missing_executor", "deny_privileged_executor",
                "deny_iam", "deny_runtime_configuration", "deny_execute_changeset", "deny_bootstrap", "deny_other_stack",
                "exact_provider_path_verified", "baseline_seed_verified", "github_gates_verified")
QUALIFICATION_CHECKS = tuple(k for k in PROOF_CHECKS if k != "github_gates_verified")
ENVIRONMENTS = ("production-plan", "production", "production-infrastructure")


def reference(value):
    require(isinstance(value, dict) and set(value) == {"key", "version_id", "sha256"}, "invalid_evidence_reference")
    require(isinstance(value["key"], str) and re.fullmatch(r"authorization/[A-Za-z0-9_./-]+", value["key"])
            and ".." not in value["key"].split("/") and isinstance(value["version_id"], str)
            and value["version_id"] not in ("", "null") and isinstance(value["sha256"], str)
            and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]), "invalid_evidence_reference")
    return value


def read_evidence(read, ref):
    reference(ref)
    raw = read(ref["key"], version=ref["version_id"])
    require(sha256(raw) == ref["sha256"], "wrong_evidence_checksum")
    value = json.loads(raw)
    require(isinstance(value, dict), "invalid_evidence")
    return value


def identity(value, settings):
    require(all(value.get(k) == settings[k] for k in ("account", "stack", "application_executor_arn")),
            "wrong_permissions_proof")


def github_gates(environments, oidc, repository, subject_prefix):
    require(set(environments) == set(ENVIRONMENTS), "unsafe_environment")
    for name, row in environments.items():
        require(row["can_admins_bypass"] is False and row["deployment_branch_policy"] ==
                {"protected_branches": False, "custom_branch_policies": True}
                and row["branches"] == [{"name": "main", "type": "branch"}], "unsafe_environment")
        require(row["reviewers"] == ([{"type": "User", "id": 8453151}] if name == "production-infrastructure" else []),
                "unsafe_environment_reviewers")
        require(row["custom_app_ids"] == [], "legacy_app_rule_present")
    match = re.fullmatch(r"repo:([^/@:]+)@8453151/([^/@:]+)@[0-9]+", subject_prefix)
    require(match is not None and repository == match[1] + "/" + match[2]
            and oidc.get("use_immutable_subject") is True and oidc.get("sub_claim_prefix") == subject_prefix, "unsafe_oidc")


def validate_proof(value, settings, read, access, *, repository, subject_prefix, documents=None):
    if type(value.get("schema_version")) is int and value["schema_version"] == 3:
        require(repository == "ilancooke/finbot-evidence" and subject_prefix == NEW
                and documents and sha256(canonical(documents)) == access, "wrong_rename_identity")
        old = sha256(canonical(previous_access(documents)))
        parent = read_evidence(read, value["previous_authorization"])
        validate_v2(parent, settings, read, old, "ilancooke/finbot-earnings", OLD)
        identity(value, settings)
        github_gates(value["environments"], value["oidc"], repository, subject_prefix)
        q = read_evidence(read, value["qualification_evidence"])
        require(value["deployment_policy"] == POLICY and value["access_sha256"] == access
                and value["checks"].keys() == set(PROOF_CHECKS) and all(v is True for v in value["checks"].values()),
                "invalid_renewal")
        qualification(q, access, value["qualification_release"], value["source_commit"])
        require(q["release"] != parent["qualification_release"] and q["source_commit"] != parent["source_commit"],
                "stale_qualification")
        return True
    return validate_v2(value, settings, read, access, repository, subject_prefix)


def qualification(q, access, release, commit):
    require(re.fullmatch(r"[1-9][0-9]*-[1-9][0-9]*", release) and re.fullmatch(r"[a-f0-9]{40}", commit)
            and canonical(q) == canonical(dict(schema_version=2, deployment_policy=POLICY,
                checks={k: k != "github_gates_verified" for k in PROOF_CHECKS}, access_sha256=access,
                source_commit=commit, release=release, operation="same_verified_bytes_code_location_update")),
            "invalid_rename_qualification")


def validate_v2(value, settings, read, access, repository, subject_prefix):
    require(type(value.get("schema_version")) is int and value["schema_version"] == 2
            and value.get("deployment_policy") == POLICY, "unsupported_authorization_policy")
    identity(value, settings)
    checks = value.get("checks", {})
    require(set(checks) == set(PROOF_CHECKS) and all(checks[k] is True for k in PROOF_CHECKS), "unverified_permissions")
    require(value.get("access_sha256") == access, "changed_effective_access")
    valid_release(value.get("qualification_release", ""))
    require(isinstance(value.get("source_commit"), str) and re.fullmatch(r"[0-9a-f]{40}", value["source_commit"]),
            "invalid_qualification_identity")
    qref, pref = reference(value.get("qualification_evidence")), reference(value.get("policy_evidence"))
    require(qref != pref, "invalid_evidence_reference")
    evidence = read_evidence(read, qref)
    q = evidence.get("qualification", evidence)
    require(q.get("access_sha256") == access and q.get("release") == value["qualification_release"]
            and q.get("source_commit") == value["source_commit"], "wrong_qualification_evidence")
    require(all(q.get("checks", {}).get(k) is True for k in QUALIFICATION_CHECKS), "unverified_qualification")
    policy = read_evidence(read, pref)
    identity(policy, settings)
    require(type(policy.get("schema_version")) is int and policy["schema_version"] == 1 and policy.get("deployment_policy") == POLICY
            and policy.get("access_sha256") == access and policy.get("qualification_evidence") == qref
            and policy.get("qualification_release") == value["qualification_release"]
            and policy.get("source_commit") == value["source_commit"], "wrong_policy_evidence")
    require(re.fullmatch(r"[0-9a-f]{40}", policy.get("tooling_commit", "")) is not None, "invalid_policy_revision")
    observed = datetime.fromisoformat(policy.get("observed_at", ""))
    require(observed.tzinfo is not None, "invalid_policy_timestamp")
    previous = read_evidence(read, policy.get("previous_authorization"))
    identity(previous, settings)
    require(previous.get("access_sha256") == access and previous.get("qualification_release") == value["qualification_release"]
            and previous.get("source_commit") == value["source_commit"], "wrong_previous_authorization")
    require(policy.get("provider_path") == {"assessment": "unchanged", "qualification_release": value["qualification_release"],
            "access_sha256": access}, "provider_path_requires_qualification")
    github_gates(policy["environments"], policy["oidc"], repository, subject_prefix)
    return True
