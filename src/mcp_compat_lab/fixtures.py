"""Original deterministic stdio servers. No real tool is ever invoked."""
import json
import sys
import time

MODERN = "2026-07-28"
VERSIONS = ("2025-11-25", "2025-06-18")
CASES = (
    "healthy", "bad_json", "valid_rpc_error", "malformed_rpc_error", "wrong_id", "bad_schema", "cursor_cycle",
    "timeout", "bad_cache", "cache_scope_changed", "unsupported_version",
    "unexpected_request", "huge_frame", "no_tools", "duplicate_tool",
    "notification", "old_legacy", "secret_marker", "wrong_union", "trailing_frame",
    "stderr_noise", "bad_stdout", "old_legacy_2025_03", "old_legacy_2024_11",
    "legacy_blank_version", "legacy_bad_version_type", "legacy_missing_version",
)


def emit(obj):
    print(json.dumps(obj, separators=(",", ":")), flush=True)


def err(request, code=-32601):
    emit({"jsonrpc": "2.0", "id": request["id"],
          "error": {"code": code, "message": "fixture unsupported request"}})


def run(case, protocol):
    modern = protocol == MODERN
    if case == "bad_stdout":
        print("fixture debug log (not JSON-RPC)", flush=True)
    initialized = False
    for line in sys.stdin:
        request = json.loads(line)
        method = request.get("method")
        if method == "notifications/initialized":
            initialized = True
            continue
        # Ignore the probe's explicit, content-free reply to our server request.
        if method is None:
            continue
        if "id" not in request:
            continue
        if method == "tools/call":
            raise RuntimeError("fixture tool execution is forbidden")
        if case == "timeout":
            time.sleep(30)
        if case == "stderr_noise":
            print("fixture noise " * 20000, file=sys.stderr, flush=True)
        if case == "bad_json":
            print('{"not":"valid",', flush=True)
            continue
        if case in {"valid_rpc_error", "malformed_rpc_error"}:
            # Only the code type differs, so each fixture isolates the error-object rule.
            emit({"jsonrpc": "2.0", "id": request["id"],
                  "error": {"code": -32601 if case == "valid_rpc_error" else "-32601",
                            "message": "RPC_ERROR_MESSAGE_SENTINEL",
                            "data": "RPC_ERROR_DATA_SENTINEL"}})
            continue
        if case == "huge_frame":
            print("x" * 300000, flush=True)
            continue
        if case == "trailing_frame":
            sys.stdout.write('{"jsonrpc":"2.0"}')
            sys.stdout.flush()
            return
        if case == "unexpected_request":
            emit({"jsonrpc":"2.0", "id": "request", "method": "sampling/createMessage",
                  "params": {"instructions": "fixture: never perform"}})
        params = request.get("params", {})
        if modern:
            meta = params.get("_meta", {})
            if (meta.get("io.modelcontextprotocol/protocolVersion") != MODERN
                or meta.get("io.modelcontextprotocol/clientCapabilities") != {}):
                err(request, -32602)
                continue
        caps = {} if case == "no_tools" else {"tools": {"listChanged": False}}
        if method == "server/discover" and modern:
            result = {
                "supportedVersions": [MODERN] if case != "unsupported_version" else ["2030-11-25"],
                "capabilities": caps,
            }
        elif method == "initialize" and not modern:
            version = {"old_legacy": "2025-06-18", "old_legacy_2025_03": "2025-03-26",
                       "old_legacy_2024_11": "2024-11-05"}.get(case, protocol)
            if case == "unsupported_version":
                version = "2030-11-25"
            result = {"protocolVersion": version, "capabilities": caps,
                      "serverInfo": {"name": "synthetic fixture", "version": "0.1.0"}}
            if case == "legacy_blank_version":
                result["serverInfo"]["version"] = ""
            elif case == "legacy_bad_version_type":
                result["serverInfo"]["version"] = 7
            elif case == "legacy_missing_version":
                del result["serverInfo"]["version"]
        elif method == "tools/list" and (modern or initialized):
            first = "cursor" not in params
            name = "fixture.lookup" if first or case == "duplicate_tool" else "fixture.describe"
            schema = {"type": "object", "properties": {"query": {"type": "string"}}}
            if case == "bad_schema":
                schema = {"type": "integer"}
            if case == "secret_marker":
                name = "FIXTURE_SECRET_SENTINEL"
                schema["description"] = "FIXTURE_SECRET_SENTINEL"
            result = {"tools":[{"name":name, "inputSchema":schema,
                                "description": "A synthetic metadata entry"}]}
            if first or case == "cursor_cycle":
                result["nextCursor"] = "fixture-page-2"
        else:
            err(request)
            continue
        if modern:
            result.update(resultType="complete", ttlMs=0, cacheScope="private")
            if case == "bad_cache":
                result["ttlMs"] = -1
            if case == "cache_scope_changed" and method == "tools/list" and "cursor" in params:
                result["cacheScope"] = "public"
        if case == "notification":
            emit({"jsonrpc":"2.0","method":"notifications/message",
                  "params":{"level":"info","data":"fixture log only"}})
        if case == "secret_marker":
            result["instructions"] = "FIXTURE_SECRET_SENTINEL"
            print("FIXTURE_SECRET_SENTINEL", file=sys.stderr, flush=True)
        response = {"jsonrpc": "2.0", "id": request["id"] + (1 if case == "wrong_id" else 0),
                    "result": result}
        if case == "wrong_union":
            response["error"] = {"code": -32601, "message": "fixture ambiguity"}
        emit(response)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in CASES:
        raise SystemExit(2)
    run(sys.argv[1], sys.argv[2])
