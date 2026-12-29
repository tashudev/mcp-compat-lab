"""Report-only command line interface. Never renders raw server output."""
import argparse
import json
import math
import sys

from . import __version__
from .fixtures import CASES
from .probe import LEGACY, MODERN, PROTOCOLS, Limits, inspect_server

# Negative-control expectations are declared independently of returned reports.
DEMO_CASES = (
    (MODERN, "healthy", "pass", "ok"),
    (LEGACY, "healthy", "pass", "ok"),
    (LEGACY, "old_legacy", "pass", "ok"),
    (MODERN, "bad_json", "fail", "invalid_json"),
    (MODERN, "wrong_id", "fail", "response_id_mismatch"),
    (MODERN, "bad_schema", "fail", "invalid_tool_schema"),
    (MODERN, "cursor_cycle", "fail", "cursor_cycle"),
    (MODERN, "bad_cache", "fail", "invalid_cache_hints"),
    (MODERN, "cache_scope_changed", "fail", "cache_scope_changed"),
    (MODERN, "timeout", "fail", "response_timeout"),
    (LEGACY, "unsupported_version", "fail", "unsupported_protocol"),
    (MODERN, "no_tools", "pass", "tools_not_advertised"),
    (MODERN, "duplicate_tool", "warn", "metadata_advisory"),
)


def fixture_command(case, protocol):
    return [sys.executable, "-m", "mcp_compat_lab.fixtures", case, protocol]


def _seconds(value):
    number = float(value)
    if not math.isfinite(number) or not 0.1 <= number <= 60:
        raise argparse.ArgumentTypeError("timeout must be between 0.1 and 60 seconds")
    return number


def _pages(value):
    number = int(value)
    if not 1 <= number <= 100:
        raise argparse.ArgumentTypeError("max-pages must be between 1 and 100")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(prog="mcp-compat", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="operation", required=True)
    check = sub.add_parser("check", help="inspect an explicitly trusted local stdio command")
    check.add_argument("--trust-local-server", action="store_true",
                       help="acknowledge this executes local software with your privileges")
    check.add_argument("--protocol", choices=PROTOCOLS, default=MODERN)
    check.add_argument("--timeout", type=_seconds, default=3.0)
    check.add_argument("--max-pages", type=_pages, default=20)
    check.add_argument("command", nargs=argparse.REMAINDER,
                       help="local command and arguments after --")
    fixture = sub.add_parser("fixture", help="run one bundled deterministic server")
    fixture.add_argument("case", choices=CASES)
    fixture.add_argument("--protocol", choices=PROTOCOLS, default=MODERN)
    fixture.add_argument("--timeout", type=_seconds, default=3.0)
    fixture.add_argument("--max-pages", type=_pages, default=20)
    sub.add_parser("demo", help="run healthy and intentionally broken controls")
    args = parser.parse_args(argv)
    if args.operation == "demo":
        results = []
        for protocol, case, wanted_status, wanted_code in DEMO_CASES:
            timeout = 0.8 if case == "timeout" else 3.0
            actual = inspect_server(fixture_command(case, protocol), protocol, Limits(timeout=timeout))
            results.append({"case": case, "expected_status": wanted_status,
                            "expected_code": wanted_code, "report": actual,
                            "matched": actual["status"] == wanted_status and actual["code"] == wanted_code})
        matched = sum(item["matched"] for item in results)
        print(json.dumps({"report_version": 1, "lab_version": __version__,
                          "kind": "synthetic_controls", "matched": matched,
                          "total": len(results), "controls": results}, indent=2))
        return 0 if matched == len(results) else 1
    if args.operation == "check":
        command = args.command
        if not args.trust_local_server:
            parser.error("check requires --trust-local-server; never inspect untrusted software")
        if not command or command[0] != "--" or len(command) < 2:
            parser.error("place the local server command after --")
        command = command[1:]
        if command[0].lower().startswith(("http://", "https://", "ws://", "wss://")):
            parser.error("only local stdio commands are supported")
    else:
        command = fixture_command(args.case, args.protocol)
    limits = Limits(timeout=args.timeout, pages=args.max_pages)
    report = inspect_server(command, args.protocol, limits)
    print(json.dumps(report, indent=2))
    return 1 if report["status"] == "fail" else 0
