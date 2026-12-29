# MCP Compatibility Lab

**Test a local MCP server before attaching it to Claude Code, Codex, or any MCP client.**

MCP Compatibility Lab is an independent CLI for debugging MCP stdio discovery and running reproducible JSON-RPC compatibility checks in CI. No affiliation with any MCP host is implied.

A small Python CLI for inspecting local Model Context Protocol **stdio** servers. Verify the 2026 stateless discovery exchange or the older handshake, follow tool-list pagination, and catch malformed JSON-RPC, mismatched response IDs, timeouts, and basic tool metadata errors. Export a compact JSON report with stable diagnostic codes for your CI.

> Compatibility probe, not certification. No tools are invoked, no model/API account is required, and no remote server is contacted by the lab itself. Only run a server you **already trust**; subprocess execution is not a sandbox.

## Quickstart

Python 3.11 or newer; no runtime dependencies. Build backend is pinned to the locally tested version. Install from the repository:

```sh
git clone https://github.com/tashudev/mcp-compat-lab.git
cd mcp-compat-lab
python -m pip install .
mcp-compat demo
```

The demo runs healthy and intentionally broken **synthetic local servers** in separate processes. It exits 0 only when every predeclared outcome matches. A negative control is expected to be rejected: a green demo does not mean the broken server passed.

For a single check:

```sh
mcp-compat fixture healthy
mcp-compat fixture bad_schema
```

Inspect your own, already-installed and trusted server using the exact executable and arguments you normally use for stdio:

```sh
mcp-compat check --trust-local-server -- /path/to/python /path/to/server.py
# Force the legacy initialization path:
mcp-compat check --trust-local-server --protocol 2025-11-25 -- /path/to/python /path/to/server.py
```

Prefer absolute paths. The default profile is the 2026-07-28 specification. There is **no automatic fallback** or extra subprocess probe: choose the legacy profile explicitly for an older server. The legacy probe accepts known older handshake revisions if the server counter-offers one. No package installation or remote download is performed by this utility.

Options: `--timeout SECONDS` (per exchange, 0.1–60, default 3), `--max-pages N` (1–100, default 20). No cancellation message is sent after a timeout: this short-lived probe immediately closes the subprocess instead. The lab also limits response frames to 256 KiB, tool entries to 4096, cursor length to 1024 characters, and unsolicited messages to 64. These are lab resource limits, not MCP-wide limits. A large but valid server can exceed them.

## Real SDK compatibility

The v0.2.0 probe was run against independently maintained official Python and TypeScript SDKs, not only our handwritten controls. Each local SDK server exposes two harmless toy tool definitions; a separate marker checks that their implementations were not invoked.

| SDK package | 2025-11-25 handshake | 2026-07-28 discovery |
|---|---|---|
| Official Python SDK `mcp==1.29.0` | Pass ([report](examples/official-sdk-v1-report.json)) | Not tested; legacy line |
| Official Python SDK `mcp==2.4.1` | Pass ([report](examples/official-sdk-v2-report.json)) | Pass ([same report](examples/official-sdk-v2-report.json)) |
| Official TypeScript SDK `@modelcontextprotocol/server==2.6.0` (Node 24.24.0) | Pass ([report](examples/official-ts-sdk-v2-report.json)) | Pass ([same report](examples/official-ts-sdk-v2-report.json)) |

These are observed local stdio smoke results (Python 3.12 probe, Node 24.24.0 for the TypeScript server) for the exact pins and profiles, not certification of an SDK or all MCP servers. In the v2 legacy profile an initial smoke exposed a false rejection of an empty server-version string. v0.2.0 corrects that schema mismatch; the regression also rejects missing or non-string values.

Reproduce the official SDK tests using the [pinned Python instructions](integrations/sdk_smoke/README.md) or [separate TypeScript SDK / Node instructions](integrations/ts_sdk_smoke/README.md), or inspect the [sample report](examples/sample-probe-report.json) and [full synthetic control run](examples/synthetic-controls.json).

## What is checked?

| Area | 2026-07-28 | 2025-11-25 handshake profile |
|---|---|---|
| Transport | UTF-8 JSON-RPC objects, newline framing, bounded read/write, ID correlation, duplicate JSON key rejection | Same |
| Discovery | `server/discover`, per-request protocol/capability metadata, version availability | `initialize`, legacy version counter-offer, server identity and `notifications/initialized` |
| Tools capability | If advertised, fetch all bounded `tools/list` pages | If advertised, fetch all bounded pages |
| Metadata | Names, basic root schema shape, optional metadata types | Handshake-era input and output schema root shapes |
| Pagination | Opaque cursor handling, repeated-cursor detection | Same |
| Cache hints | Complete result, nonnegative TTL, page-scope consistency | Not required |
| Shutdown | Close input, bounded wait, terminate/kill if needed | Same |

Nonstandard tool names or duplicate names produce a **warning**, not a protocol violation assertion; duplicates can result from changes between pages. When no tools capability is advertised, a successful discovery reports `tools_not_advertised`, **not** verified tool availability. A tool schema passes basic shape checks only: no full JSON Schema meta-validation, dereferencing, argument generation, or tool invocation occurs.

The lab does not certify tool semantics, security, auth, network behavior, tool return schemas, resource/prompt support, extensions, or all protocol obligations. It does not simulate user input or complete server-initiated sampling. A 2026 server requesting additional input is not automatically answered.

## Reading reports

```sh
mcp-compat fixture healthy > report.json
mcp-compat fixture bad_schema > rejection.json
```

See a [real example probe report](examples/sample-probe-report.json) and the [SDK report files](integrations/sdk_smoke/README.md).

Exit code 0 means the bounded probe passed or produced a metadata advisory; 1 means it failed; 2 is a command-line usage error. Demo exit 0 means all declared control outcomes matched. In CI, inspect `status` if warnings must also fail your own gate.

The versioned [report schema](schemas/report-v1.json) documents the machine-readable fields. Reports contain aggregate counts, protocol revision, stage, and fixed code only. The server's name, tool names, input schema contents, log output, raw messages, arguments, and environment variables are not included.

Examples of failure codes: `response_timeout`, `invalid_json`, `response_id_mismatch`, `invalid_tool_schema`, `cursor_cycle`, `invalid_cache_hints`. `forced` cleanup means the subprocess did not shut down within the initial grace period; it is separate from protocol status.

## Security model and platform support

This is a local diagnostic client, **not isolation**. A trusted executable still has your user's filesystem/network privileges and may perform its own actions on startup or on discovery. The lab cannot enforce that an implementation's discovery has no side effects. The `--trust-local-server` flag requires deliberate acknowledgement. Do not paste remote commands, installation commands, tokens or credentials. Only a short fixed set of OS/path/locale/temp environment keys is forwarded; ordinary API key environment variables are not forwarded. Some servers require environment configuration and may therefore not run under this profile.

On POSIX, the server is started in an independent process group, closed with a bounded EOF/TERM/KILL sequence, and the group is signalled during cleanup. Software that detaches itself cannot be contained by this mechanism. Linux/macOS are the initial CI targets. No Windows process-tree guarantee is claimed.

See [SECURITY.md](SECURITY.md) for responsible use and reporting.

## Contribute

Browse [open tasks for contributors](https://github.com/tashudev/mcp-compat-lab/issues). Start with [CONTRIBUTING.md](CONTRIBUTING.md). The fixture suite is deliberately small and dependency-free; contributions should include a failing test and a deterministic positive/negative control when relevant.

[Starter contribution proposals](docs/contributor-starters.md) include concrete acceptance criteria and additional context:
- Add a safe malformed-response fixture for a new JSON-RPC edge case.
- Extend input-schema structural checks, with a valid counterexample test.
- Improve the report-schema validation test or CI documentation.
- Extend the existing pinned official SDK integration to another documented SDK/hosted protocol implementation in a benign local stdio test (no credentials or remote endpoints).

## Protocol references

- [MCP 2026-07-28 specification](https://modelcontextprotocol.io/specification/2026-07-28)
- [Modern base protocol and metadata](https://modelcontextprotocol.io/specification/2026-07-28/basic)
- [Modern tool discovery](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- [Cache hints](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/caching)
- [Legacy lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)
- [Modern transport](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports)

Independent original implementation, not affiliated with the MCP project. MIT licensed.
