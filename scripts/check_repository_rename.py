"""Offline comparison of the original and proposed delivery access templates."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

from scripts.build_lambda import canonical
from scripts.release_core import require

OLD = "repo:ilancooke@8453151/finbot-earnings@1350331204"
NEW = "repo:ilancooke@8453151/finbot-evidence@1350331204"
ROLES = {
    "PlanDAF4E53A": ("plan", "production-plan"),
    "ApplicationD9CED6CE": ("application", "production"),
    "InfrastructureE3CED866": ("infrastructure", "production-infrastructure"),
}
SUB = "token.actions.githubusercontent.com:sub"


def renamed_template(original):
    """Change only the three exact subject strings in a reviewed access template."""
    expected = deepcopy(original)
    provider = None
    for logical_id, (kind, environment) in ROLES.items():
        role = expected["Resources"][logical_id]
        props = role["Properties"]
        require(role["Type"] == "AWS::IAM::Role" and props["RoleName"] == "finbot-earnings-delivery-" + kind,
                "unexpected_delivery_role")
        trust = props["AssumeRolePolicyDocument"]
        if provider is None:
            provider = trust["Statement"][0]["Principal"]["Federated"]
            require(re.fullmatch(r"arn:aws:iam::[0-9]{12}:oidc-provider/token\.actions\.githubusercontent\.com",
                                 provider), "unexpected_provider")
        suffix = ":environment:" + environment
        require(trust == {"Version": "2012-10-17", "Statement": [{
            "Action": "sts:AssumeRoleWithWebIdentity", "Effect": "Allow",
            "Principal": {"Federated": provider},
            "Condition": {"StringEquals": {"token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
                                           SUB: OLD + suffix}},
        }]}, "unexpected_delivery_trust")
        trust["Statement"][0]["Condition"]["StringEquals"][SUB] = NEW + suffix
    return expected


def check(original, proposed):
    require(canonical(renamed_template(original)) == canonical(proposed), "unexpected_access_change")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("proposed", type=Path)
    args = parser.parse_args()
    try:
        check(json.loads(args.original.read_text()), json.loads(args.proposed.read_text()))
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        parser.error("Expected exactly three reviewed GitHub subject changes in JSON access templates.")
    print("Verified only the three earnings-to-evidence delivery trust changes.")


def previous_access(documents):
    """Reconstruct the exact v2 fingerprint input, preserving all other IAM fields."""
    original = deepcopy(documents)
    for kind, environment in ROLES.values():
        trust = original["finbot-earnings-delivery-" + kind]["trust"]
        statements = trust["Statement"]
        require(len(statements) == 1, "unexpected_delivery_trust")
        conditions = statements[0]["Condition"]["StringEquals"]
        suffix = ":environment:" + environment
        require(conditions[SUB] == NEW + suffix, "unexpected_delivery_trust")
        conditions[SUB] = OLD + suffix
    return original


if __name__ == "__main__":
    main()
