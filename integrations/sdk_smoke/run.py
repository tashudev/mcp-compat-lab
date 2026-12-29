"""Rerunnable SDK interoperability smoke, using the installed lab CLI and SDK."""
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import subprocess
import sys
import tempfile

PROFILES = {
    "1.29.0": ("2025-11-25",),
    "2.4.1": ("2026-07-28", "2025-11-25"),
}


def main() -> int:
    try:
        sdk_version = version("mcp")
        from jsonschema import Draft202012Validator, ValidationError
    except (PackageNotFoundError, ImportError):
        print("Install a documented pinned SDK requirements file.", file=sys.stderr)
        return 2
    if sdk_version not in PROFILES:
        print("Install a documented pinned SDK version.", file=sys.stderr)
        return 2
    server = Path(__file__).resolve().with_name("server.py")
    schema = json.loads((server.parents[2] / "schemas" / "report-v1.json").read_text())
    validator = Draft202012Validator(schema)
    results = []
    for profile in PROFILES[sdk_version]:
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "tool_was_called"
            cmd = [
                sys.executable, "-m", "mcp_compat_lab", "check",
                "--trust-local-server", "--protocol", profile, "--timeout", "10",
                "--", sys.executable, str(server), str(marker),
            ]
            try:
                actual = subprocess.run(cmd, capture_output=True, text=True, timeout=50)
                raw = json.loads(actual.stdout)
                validator.validate(raw)
                invoked = marker.exists()
                passed = (
                    actual.returncode == 0
                    and raw["status"] == "pass"
                    and raw["code"] == "ok"
                    and raw["selected_protocol"] == profile
                    and raw["tools"] == 2
                    and raw["tools_executed"] == 0
                    and raw["cleanup"] in ("graceful", "forced")
                    and not invoked
                )
                record = {
                    "profile": profile,
                    "status": "pass" if passed else "fail",
                    "fixture_tool_invoked": invoked,
                    "report": raw,
                }
            except (subprocess.TimeoutExpired, ValueError, KeyError, TypeError, ValidationError):
                # Do not print paths, SDK log content, or arbitrary diagnostics.
                record = {
                    "profile": profile, "status": "fail",
                    "fixture_tool_invoked": marker.exists(),
                    "code": "smoke_runner_failed",
                }
            results.append(record)
    print(json.dumps({
        "report_version": 1, "kind": "official_python_sdk_smoke",
        "sdk_version": sdk_version,
        "lab_version": version("mcp-compat-lab"),
        "results": results,
    }, indent=2))
    return 0 if all(r["status"] == "pass" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
