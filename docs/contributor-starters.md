# Starter contribution proposals

These are scoped suggestions, not evidence of incoming outside contributions.

## Add a malformed RPC error fixture

**Why:** A JSON-RPC error still needs a typed code and message. The existing parser rejects malformed error objects; give that behavior a CLI-level control.

**Acceptance:** Add independent valid-error and malformed-error cases. Assert `server_rpc_error` vs `invalid_rpc_error`; the report must omit server error text. Both cases run offline.

## Validate report-v1 against its JSON Schema in optional tests

**Why:** CI currently checks representative field contracts in the standard-library suite. A complete optional meta-validation test would catch schema drift.

**Acceptance:** Pin the optional test-only validator and check every synthetic report against `schemas/report-v1.json`; verify a deliberately malformed report is rejected. Keep runtime dependencies empty and base suite offline.

## Extend the real SDK stdio smoke-test example

**Why:** The pinned official Python SDK v1/v2 checks now exist. Coverage of other SDKs and revisions remains open.

**Acceptance:** Add a tiny read-only toy server for a different, pinned public official MCP SDK release or implementation and at least one profile. Document the pinned dependencies, install instructions, exact probe command, and actual result. No real tool invocation, secrets or remote services. Keep optional integration isolated from base suite.

## Improve schema advisory coverage

**Why:** Metadata checking intentionally covers shape, not complete JSON Schema semantics.

**Acceptance:** Identify one missing structural check from the official spec; add a minimal valid counterexample and invalid fixture plus CLI assertions. Do not dereference remote references or mislabel a recommendation as a protocol requirement.
