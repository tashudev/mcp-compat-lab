# Official Python SDK interoperability smoke

This optional example runs the installed CLI against two tools registered in a real official Python SDK server. The server is original toy code, not a copied server or a manually implemented JSON-RPC simulator. The tool bodies only write an isolated test marker and fail if called; the runner verifies they were not called. It validates each produced report against the repository's v1 JSON Schema using the SDK environment's already-present validator.

Each dependency list records the exact versions resolved in isolated Python 3.12 environments. Use separate environments for SDK v1 and v2 because they expose different APIs. No SDK dependencies enter the core package. The official SDK is separately maintained and MIT licensed; its transitive dependencies retain their own licenses.

## Reproduce on Linux / Python 3.12

From the repository root:

```sh
python3.12 -m venv .venv-sdk-v1
. .venv-sdk-v1/bin/activate
python -m pip install -r integrations/sdk_smoke/requirements-v1.txt
python -m pip install .
python -m pip check
python integrations/sdk_smoke/run.py
deactivate
```

Repeat in a new virtual environment, using `requirements-v2.txt`. Dependencies require ordinary package installation once (or a trusted local wheelhouse). The actual smoke runner makes no network requests and uses no account, model, credentials, or external service. It sends only discovery/handshake and listing messages through local stdio.

## Observed evidence

| SDK | Probe | Observed status | Tool definitions | Tool bodies invoked |
|---|---|---|---:|---:|
| 1.29.0 | 2025-11-25 | Pass | 2 | 0 |
| 2.4.1 | 2026-07-28 | Pass | 2 | 0 |
| 2.4.1 | 2025-11-25 | Pass | 2 | 0 |

The local developmental run on Python 3.12 found a real compatibility bug: the v2 SDK defaults to an empty legacy implementation-version string. The lab had required nonempty strings for both identity fields, stricter than the [official legacy schema](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/schema/2025-11-25/schema.ts). Correcting the type-only check made the third row pass. Tests now verify an empty version is accepted, and a missing or non-string version still fails.

The reported cleanup status can be graceful or forced: the lab first offers EOF, then terminates an unresponsive process within a short bound. A forced cleanup is surfaced in the record, not hidden. The fixture's separately checked execution marker is false across all three observed profiles.

See the exact [v1 JSON output](../../examples/official-sdk-v1-report.json), [v2 JSON output](../../examples/official-sdk-v2-report.json), and [synthetic control output](../../examples/synthetic-controls.json). These are development-time observations; the separate SDK CI workflow reruns the same pinned tests, and its status must be checked on GitHub rather than inferred from these files.

## Reference

- [Official Python SDK v1 maintenance documentation](https://py.sdk.modelcontextprotocol.io/v1/)
- [Official Python SDK v2 documentation](https://py.sdk.modelcontextprotocol.io/)
- [SDK 1.29.0 release](https://pypi.org/project/mcp/1.29.0/)
- [SDK 2.4.1 release](https://pypi.org/project/mcp/2.4.1/)

For a new SDK version, create a separate environment, verify package provenance, update pins deliberately, then rerun the example and record the actual supported revision(s). Do not claim general compatibility based on this narrow smoke run.
