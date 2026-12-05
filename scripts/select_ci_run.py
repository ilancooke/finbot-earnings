"""Select a successful main-push CI run from a read-only GitHub API response."""
import argparse
import json
from pathlib import Path
import re


def select_run(payload, commit):
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('A full lowercase commit SHA is required')
    if not isinstance(payload, dict) or not isinstance(payload.get('workflow_runs'), list):
        raise ValueError('Invalid GitHub workflow-runs response')
    candidates = [run['id'] for run in payload['workflow_runs']
        if isinstance(run, dict) and run.get('head_sha') == commit
        and run.get('head_branch') == 'main' and run.get('event') == 'push'
        and run.get('status') == 'completed' and run.get('conclusion') == 'success'
        and isinstance(run.get('path'), str)
        and run.get('path', '').split('@', 1)[0] == '.github/workflows/ci.yml'
        and type(run.get('id')) is int and run['id'] > 0]
    if not candidates:
        raise ValueError('No completed successful main-push CI run found for ' + commit)
    return max(candidates)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('response', type=Path)
    parser.add_argument('commit')
    args = parser.parse_args()
    try:
        print(select_run(json.loads(args.response.read_text()), args.commit))
    except (ValueError, OSError) as exc:
        parser.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    main()
