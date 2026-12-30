"""Single reviewed GitHub identity. Service, archive and package names stay stable."""
import json
import os
from pathlib import Path

REPOSITORY_NAME = "finbot-earnings"
REPOSITORY_ID = "1350331204"
OWNER_ID = "8453151"
REPOSITORY = f"ilancooke/{REPOSITORY_NAME}"
SUBJECT = f"repo:ilancooke@{OWNER_ID}/{REPOSITORY_NAME}@{REPOSITORY_ID}"


def trusted_main():
    return (os.environ.get("GITHUB_REPOSITORY") == REPOSITORY
            and os.environ.get("GITHUB_REPOSITORY_ID") == REPOSITORY_ID
            and os.environ.get("GITHUB_REPOSITORY_OWNER_ID") == OWNER_ID
            and os.environ.get("GITHUB_REF") == "refs/heads/main")


def github_setup():
    """Reuse phase-0 environment definitions without changing the historical record."""
    path = Path(__file__).resolve().parents[1] / "infra/delivery/phase0-setup.json"
    setup = json.loads(path.read_text())["github"]
    return dict(setup, repository=REPOSITORY, oidc_subject_prefix=SUBJECT)
