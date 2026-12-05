# BehaviorDiff

**Git diff for software behavior — starting with HTTP APIs.**

Compare the same read-only API requests against two running versions of an application. Detect changes in status codes, JSON values and selected response headers, then generate a machine-readable report.

## Quick start

Python 3.10+; no runtime dependencies.

```bash
python -m pip install .
behaviordiff http://localhost:8000 http://localhost:8001 --path /health --path /api/items --out behavior.json
```

Both versions must already be running. Use a disposable test environment and non-sensitive responses; requests are GET only. Redirects are not followed. No authentication or cookie forwarding is implemented. Exit codes: 0 no detected differences, 1 differences, 2 incomplete comparison/error.

```bash
behaviordiff http://localhost:8000 http://localhost:8001 --path /api/items --ignore /generated_at --ignore /items/0/id
```

Ignore rules use exact JSON Pointers (RFC 6901 escaping). Array order matters. Non-JSON response bodies are compared by SHA-256, not included in the report. JSON values may be included in differences; inspect reports before sharing. Only content-type and location headers are compared. Timing is collected for context, not treated as a statistically significant regression.

## What v0.1 does not do

It does not launch Git commits, compare UI/database state, replay mutations, or prove semantic equivalence. The client makes one request per endpoint per version. Network failures are inconclusive, never equality. Limit: 1 MiB per body by default.

## Develop

```bash
python -m unittest discover -s tests -v
```

Roadmap: repeatable scenarios, OpenAPI integration, Git worktree orchestration, browser snapshots, database state adapters, CI PR reports.

MIT license.
