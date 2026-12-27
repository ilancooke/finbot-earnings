"""Explicit private configuration and exact verified CI ZIP; no AWS lookups."""
import json
import os
from pathlib import Path
from aws_cdk import App, Environment
from infra.cdk.settings import Settings
from infra.cdk.stack import EarningsStack


def main():
    root = Path(__file__).resolve().parents[2]
    path = os.environ.get("FINBOT_EARNINGS_CONFIG")
    if not path:
        raise ValueError("Set FINBOT_EARNINGS_CONFIG to private production settings or config.example.json")
    settings = Settings.load(path)
    asset = Path(os.environ.get("FINBOT_EARNINGS_ASSET", root / "build/lambda"))
    release = os.environ.get("FINBOT_EARNINGS_ARTIFACT_DIR")
    options = {}
    if release:
        from scripts.release_core import verify_artifact, code_b64, require
        directory = Path(release)
        manifest = json.loads((directory / "asset-manifest.json").read_text())
        verify_artifact((directory / "lambda.zip").read_bytes(), manifest, commit=os.environ["GITHUB_SHA"])
        require(manifest["fiscal_config_sha256"] == settings.fiscal_config_sha256, "wrong_fiscal_configuration")
        location = json.loads(Path(os.environ["FINBOT_EARNINGS_CODE_LOCATION"]).read_text())
        require(set(location) == {"S3Bucket", "S3Key", "S3ObjectVersion"} and all(location.values()), "invalid_code_location")
        options = dict(asset_location=location, code_sha256=code_b64(manifest),
            runtime_boundary_arn=f"arn:aws:iam::{settings.account}:policy/finbot-earnings-runtime-boundary")
    elif not (asset / "finbot_earnings/processing/lambda_handler.py").is_file():
        raise ValueError("Build the Lambda asset before synthesis")
    app = App()
    EarningsStack(app, settings.stack_name, settings=settings, asset_path=asset, **options,
        env=Environment(account=settings.account, region=settings.region))
    app.synth()


if __name__ == "__main__":
    main()
