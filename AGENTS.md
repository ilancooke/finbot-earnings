# finbot-evidence

Read workspace guidance when available. Start with [README](README.md) for checks,
the workspace root `ROADMAP.md` for planned work and [contracts](docs/CONTRACTS.md) for exact
identities and acceptance. Preserve the finbot-earnings distribution, finbot_earnings
namespace and existing resource names.

- Process complete FilingReady snapshots. Never silently drop an attachment,
  truncate input or infer unsupported content. Discovery owns acquisition.
- Preserve immutable source references, exact responses, leases and transactional
  checkpoints. A publication retry must reuse the saved event without inference.
- Retain issuer checks. Financial quotes are audit evidence and do not establish
  correctness. Keep quality experiments and golden labels in finbot-filing-evals.
- Keep tests offline with temporary data and mocked clients. Run the README
  checks and build both distributions with `.venv/bin/python -m build --no-isolation`.
- Keep private settings outside Git. Consult [deployment](docs/DEPLOYMENT.md).
  Use AWS MCP for read-only inspection. Live provider calls, replay, queue reads
  that change visibility, publication and AWS changes require explicit authorization.
