"""Subprocess integration tests through the installed entrypoint."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest

from mcp_compat_lab.probe import Limits, MODERN, LEGACY, inspect_server
from mcp_compat_lab.cli import fixture_command

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run_cli(*arguments, env=None):
    return subprocess.run([sys.executable, "-m", "mcp_compat_lab", *arguments],
                          capture_output=True, text=True, timeout=20, env=env)


class CliTests(unittest.TestCase):
    def fixture(self, case, code, status="fail", *args):
        result = run_cli("fixture", case, *args)
        self.assertEqual(result.returncode, 1 if status == "fail" else 0, result.stderr)
        self.assertEqual(result.stderr, "")
        report = json.loads(result.stdout)
        self.assertEqual((report["status"], report["code"]), (status, code), report)
        self.assertEqual(report["tools_executed"], 0)
        self.assertIn(report["cleanup"], {"graceful", "forced"})
        return report

    def test_modern_and_legacy(self):
        for version in (MODERN, LEGACY):
            with self.subTest(version=version):
                report = self.fixture("healthy", "ok", "pass", "--protocol", version)
                self.assertEqual(report["selected_protocol"], version)
                self.assertEqual((report["pages"], report["tools"]), (2, 2))

    def test_legacy_server_info_types(self):
        self.fixture("legacy_blank_version", "ok", "pass", "--protocol", LEGACY)
        for case in ("legacy_bad_version_type", "legacy_missing_version"):
            with self.subTest(case=case):
                self.fixture(case, "invalid_server_info", "fail", "--protocol", LEGACY)

    def test_legacy_counteroffer(self):
        for case, version in (("old_legacy", "2025-06-18"),
                              ("old_legacy_2025_03", "2025-03-26"),
                              ("old_legacy_2024_11", "2024-11-05")):
            with self.subTest(version=version):
                report = self.fixture(case, "ok", "pass", "--protocol", LEGACY)
                self.assertEqual(report["selected_protocol"], version)

    def test_expected_negative_controls(self):
        cases = {
            "bad_json":"invalid_json", "wrong_id":"response_id_mismatch",
            "bad_schema":"invalid_tool_schema", "cursor_cycle":"cursor_cycle",
            "bad_cache":"invalid_cache_hints", "cache_scope_changed":"cache_scope_changed",
            "unsupported_version":"unsupported_protocol", "unexpected_request":"unexpected_server_request",
            "huge_frame":"frame_limit", "wrong_union":"invalid_response_union",
            "trailing_frame":"unterminated_frame", "bad_stdout":"invalid_json",
        }
        for case, code in cases.items():
            with self.subTest(case=case):
                self.fixture(case, code)

    def test_rpc_error_controls(self):
        # Both errors must be classified independently, without exposing raw messages.
        for version in (MODERN, LEGACY):
            for case, code in (("valid_rpc_error", "server_rpc_error"),
                               ("malformed_rpc_error", "invalid_rpc_error")):
                with self.subTest(version=version, case=case):
                    result = run_cli("fixture", case, "--protocol", version)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertEqual(result.stderr, "")
                    self.assertNotIn("RPC_ERROR_MESSAGE_SENTINEL", result.stdout)
                    self.assertNotIn("RPC_ERROR_DATA_SENTINEL", result.stdout)
                    report = json.loads(result.stdout)
                    self.assertEqual((report["status"], report["code"]), ("fail", code))
                    self.assertEqual(report["tools_executed"], 0)
                    self.assertIn(report["cleanup"], {"graceful", "forced"})

    def test_metadata_advisory(self):
        report = self.fixture("duplicate_tool", "metadata_advisory", "warn")
        self.assertEqual(report["duplicate_names"], 1)

    def test_no_tools_capability(self):
        report = self.fixture("no_tools", "tools_not_advertised", "pass")
        self.assertEqual(report["tools"], 0)

    def test_bounded_timeout(self):
        start = time.monotonic()
        report = self.fixture("timeout", "response_timeout", "fail", "--timeout", "0.6")
        self.assertLess(time.monotonic() - start, 5)
        self.assertEqual(report["cleanup"], "forced")

    def test_notifications_and_stderr(self):
        report = self.fixture("notification", "ok", "pass")
        self.assertEqual(report["notifications"], 3)
        self.fixture("stderr_noise", "ok", "pass")

    def test_page_and_tool_bounds(self):
        self.fixture("healthy", "page_limit", "fail", "--max-pages", "1")
        report = inspect_server(fixture_command("healthy", MODERN), MODERN, Limits(tools=1))
        self.assertEqual(report["code"], "tool_limit")

    def test_report_redaction(self):
        res = run_cli("fixture", "secret_marker")
        self.assertNotIn("FIXTURE_SECRET_SENTINEL", res.stdout + res.stderr)
        data = json.loads(res.stdout)
        expected = json.loads((ROOT / "schemas" / "report-v1.json").read_text())
        self.assertEqual(set(data), set(expected["required"]))
        for field, rule in expected["properties"].items():
            if "const" in rule:
                self.assertEqual(data[field], rule["const"])
            if "enum" in rule:
                self.assertIn(data[field], rule["enum"])

    def test_trust_gate(self):
        marker = "SHOULD_NOT_RUN"
        r = run_cli("check", "--", sys.executable, "-c", f"print('{marker}')")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(marker, r.stdout)
        self.assertIn("requires --trust-local-server", r.stderr)
        for cmd in ("https://example.invalid", "wss://example.invalid"):
            r = run_cli("check", "--trust-local-server", "--", cmd)
            self.assertEqual(r.returncode, 2)

    @unittest.skipUnless(os.name == "posix", "POSIX process group cleanup")
    def test_process_group_cleanup(self):
        program = textwrap.dedent("""
            import json, pathlib, subprocess, sys, time
            base = pathlib.Path(sys.argv[1])
            child = ("import pathlib,sys,time;"
                     "base=pathlib.Path(sys.argv[1]);"
                     "(base/'started').touch();"
                     "time.sleep(1.2);"
                     "(base/'escaped').touch()")
            subprocess.Popen([sys.executable,"-c",child,str(base)])
            deadline = time.monotonic()+2
            while not (base/"started").exists() and time.monotonic()<deadline:
                time.sleep(0.01)
            assert (base/"started").exists()
            for line in sys.stdin:
                req=json.loads(line)
                result={"resultType":"complete","ttlMs":0,"cacheScope":"private",
                        "supportedVersions":["2026-07-28"],"capabilities":{}}
                print(json.dumps({"jsonrpc":"2.0","id":req["id"],"result":result}),flush=True)
        """)
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "group server.py"
            path.write_text(program)
            r = run_cli("check", "--trust-local-server", "--", sys.executable, str(path), tmp)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
            self.assertTrue((pathlib.Path(tmp)/"started").exists())
            time.sleep(1.3)
            self.assertFalse((pathlib.Path(tmp)/"escaped").exists())

    def test_cli_invalid_limits(self):
        for val in ("nan", "inf", "0", "999"):
            r = run_cli("fixture", "healthy", "--timeout", val)
            self.assertEqual(r.returncode, 2)

    def test_real_local_command_and_environment_filter(self):
        # Independent local server implementation, not the packaged fixture.
        program = textwrap.dedent("""
            import os, sys, json
            assert "MCP_COMPAT_SECRET_TEST" not in os.environ
            for line in sys.stdin:
                req = json.loads(line)
                assert req["method"] in {"server/discover", "tools/list"}
                assert req["params"]["_meta"]["io.modelcontextprotocol/protocolVersion"] == "2026-07-28"
                result = {"resultType":"complete", "ttlMs":0, "cacheScope":"private"}
                if req["method"] == "server/discover":
                    result.update(supportedVersions=["2026-07-28"], capabilities={"tools":{}})
                else:
                    result.update(tools=[{"name":"independent", "inputSchema":{"type":"object"}}])
                print(json.dumps({"jsonrpc":"2.0", "id":req["id"], "result":result}), flush=True)
        """)
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "local server.py"
            path.write_text(program)
            r = run_cli("check", "--trust-local-server", "--", sys.executable, str(path),
                        env={**os.environ, "MCP_COMPAT_SECRET_TEST":"not forwarded"})
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(r.stdout)
            self.assertEqual(data["tools"], 1)
            self.assertEqual(data["tools_executed"], 0)
            self.assertNotIn(str(path), r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
