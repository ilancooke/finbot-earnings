"""Build disposable source copies to verify private config never enters distributions."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import zipfile

ROOT = Path(__file__).parents[1]


def test_distribution_excludes_private_deployment_settings(tmp_path):
    source = tmp_path / 'source'
    source.mkdir()
    for name in ('src', 'infra', 'scripts', 'tests', 'docs'):
        shutil.copytree(ROOT / name, source / name, ignore=shutil.ignore_patterns('__pycache__', '*.egg-info'))
    for name in ('pyproject.toml', 'README.md', 'MANIFEST.in', 'cdk.json', 'package.json', 'package-lock.json', 'requirements-lambda.txt', 'requirements-dev.txt'):
        shutil.copy2(ROOT / name, source / name)
    canary = b'private-distribution-canary@example.test'
    (source / 'infra/cdk/config.prod.json').write_bytes(canary)
    (source / 'infra/delivery/deployment.local.json').write_bytes(canary)
    destination = tmp_path / 'distributions'
    result = subprocess.run([sys.executable, '-m', 'build', '--no-isolation', '--outdir', str(destination)],
        cwd=source, text=True, capture_output=True, timeout=60)
    assert result.returncode == 0, result.stderr
    for archive in destination.iterdir():
        if archive.suffix == '.whl':
            with zipfile.ZipFile(archive) as value:
                files = [(n, value.read(n)) for n in value.namelist()]
        else:
            with tarfile.open(archive) as value:
                files = [(m.name, value.extractfile(m).read()) for m in value.getmembers() if m.isfile()]
        for name, content in files:
            assert not name.endswith(('config.prod.json', '.local.json'))
            # The test's canary text may itself be packaged as test source.
            if not name.endswith('test_release_distribution.py'):
                assert canary not in content
