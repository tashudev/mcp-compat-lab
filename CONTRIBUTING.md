# Contributing

Thanks for helping make local MCP integration debugging less painful. Code, fixtures, tests and documentation are welcome.

1. Fork this repository and create a topic branch.
2. Use Python 3.11 or later in a virtual environment. Install with `python -m pip install .`.
3. Run `python -m unittest discover -s tests -v` and `mcp-compat demo`.
4. Make one focused change, include a test that demonstrates the contract, reinstall the package and rerun both commands.
5. Open a pull request describing the observed behavior, relevant official specification section, proposed check, and test evidence.

## Fixture contributions

The packaged fixture server lives in `src/mcp_compat_lab/fixtures.py`. Add an original, deterministic mode to `CASES`. Keep fixtures offline, no credentials, no external services, no real tool actions. A fixture must distinguish the behavior it tests from all unrelated checks. Preserve valid controls and add standard-compatible counterexamples to avoid false positives.

For a new diagnostic, add a CLI subprocess test in `tests/test_cli.py` that verifies status, fixed code, and exit code. A fixture must never echo secrets in a report. The checker should not include arbitrary server-provided strings in errors. New reports must keep existing v1 fields compatible; breaking changes need a new report version and migration notes.

For interoperability contributions, see the [SDK smoke integration guide](integrations/sdk_smoke/README.md). Keep third-party SDKs in their own optional environment and document an actual result for the exact pin.

Use small, readable functions and the Python standard library when practical. Avoid broad refactors, hidden network requests or extra dependencies. If a dependency is necessary, explain why and pin the tested version in CI. Do not submit generated or fabricated test results.

New checks should be grounded in an explicit MCP/JSON-RPC rule, or clearly labeled as a lab resource policy/advisory. Report limits and unsupported behavior honestly. No pull request is guaranteed to be accepted, and no security scan of untrusted endpoints is in scope.
