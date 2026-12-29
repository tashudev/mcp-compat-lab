"""Run the installed mcp-compat CLI against a pinned official JS SDK fixture."""
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SDK = "2.6.0"
NODE = "v24.24.0"
PROFILES = ("2026-07-28", "2025-11-25")


def main() -> int:
    try:
        node = subprocess.check_output(["node", "--version"], text=True, timeout=5).strip()
        SDK_meta = json.loads((HERE / "node_modules/@modelcontextprotocol/server/package.json").read_text())
        if node != NODE or SDK_meta["version"] != SDK:
            raise ValueError("incorrect pinned toolchain")
        validator = Draft202012Validator(json.loads((ROOT / "schemas/report-v1.json").read_text()))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        print("Install the exact pinned Node and SDK from the lockfile.", file=sys.stderr)
        return 2

    results = []
    for profile in PROFILES:
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "unexpected-tool-call"
            cmd = [
                sys.executable, "-m", "mcp_compat_lab", "check",
                "--trust-local-server", "--protocol", profile, "--timeout", "10",
                "--", "node", str(HERE / "server.mjs"), str(marker),
            ]
            try:
                actual = subprocess.run(cmd, capture_output=True, text=True, timeout=50)
                report = json.loads(actual.stdout)
                validator.validate(report)
                invoked = marker.exists()
                passed = (
                    actual.returncode == 0
                    and report["status"] == "pass"
                    and report["code"] == "ok"
                    and report["selected_protocol"] == profile
                    and report["tools"] == 2
                    and report["tools_executed"] == 0
                    and report["cleanup"] in ("graceful", "forced")
                    and not invoked
                )
                results.append({
                    "profile": profile, "status": "pass" if passed else "fail",
                    "fixture_tool_invoked": invoked, "report": report,
                })
            except (subprocess.TimeoutExpired, OSError, ValueError, KeyError, TypeError, ValidationError):
                # Only fixed diagnostics; never echo SDK stderr, paths or untrusted text.
                results.append({
                    "profile": profile, "status": "fail",
                    "fixture_tool_invoked": marker.exists(), "code": "smoke_runner_failed",
                })
    print(json.dumps({
        "report_version": 1, "kind": "official_typescript_sdk_smoke",
        "node_version": node, "sdk_version": SDK, "lab_version": version("mcp-compat-lab"),
        "results": results,
    }, indent=2))
    return 0 if all(r["status"] == "pass" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
