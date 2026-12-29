# Official TypeScript SDK v2 interoperability smoke

A local, original fixture exercises the independently maintained Open Model
Context Protocol TypeScript server SDK from the installed Python MCP Compat Lab.
The fixture exposes two harmless tool definitions over standard input/output.
The probe checks discovery and protocol negotiation only. An independent
temporary-file marker detects any attempted execution of a tool body.

## Reproduce

Use Node.js 24.24.0 and Python 3.12. All four npm dependencies are pinned by
the committed lockfile; Python's schema-checking dependencies are isolated
from the dependency-free lab.

From the repository root:

```sh
python -m venv .venv-ts
. .venv-ts/bin/activate
python -m pip install -r integrations/ts_sdk_smoke/requirements.txt .
python -m pip check
(cd integrations/ts_sdk_smoke && npm ci --ignore-scripts)
python integrations/ts_sdk_smoke/run.py
```

Dependency installation needs normal package-registry access; the smoke test
itself makes no network requests, uses no model, API credential, paid service
or access to a real business system. It starts the original fixture via local
stdio, verifies the selected protocol and exactly two definitions, independently
checks that the marker was never written, and validates each report against the
repository's JSON Schema Draft 2020-12.

## Report and limitations

| Official SDK | Requested profile | Result | Selected profile | Definitions | Tool executions | Cleanup |
|---|---|---|---|---:|---:|---|
| 2.6.0 | 2026-07-28 | Pass | 2026-07-28 | 2 | 0 | Graceful |
| 2.6.0 | 2025-11-25 | Pass | 2025-11-25 | 2 | 0 | Graceful |

See [the observed local smoke output](../../examples/official-ts-sdk-v2-report.json).
This verifies the two named discovery profiles on a pinned local server and
does not establish general MCP conformance, remote transports, tool-call
behavior, production safety or independent third-party acceptance. The
dedicated CI workflow reruns the same smoke; check actual Actions status.

Third-party packages are not vendored and remain under their own licenses.
The dependency lock lists Apache-2.0 and MIT package licenses.
The fixture and runner are original; AI-assisted development is disclosed.

- [Official SDK v2 stdio documentation](https://ts.sdk.modelcontextprotocol.io/v2/serving/stdio)
- [Official stdio API and legacy mode](https://ts.sdk.modelcontextprotocol.io/v2/api/@modelcontextprotocol/server/server/serveStdio.html)
- [Official server package](https://www.npmjs.com/package/@modelcontextprotocol/server/v/2.6.0)
