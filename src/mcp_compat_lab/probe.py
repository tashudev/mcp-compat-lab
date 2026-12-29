"""Bounded stdio client and a deliberately narrow MCP compatibility profile."""

import json
import os
import queue
import re
import signal
import subprocess
import threading
import time
from dataclasses import dataclass

from . import __version__

MODERN = "2026-07-28"
LEGACY = "2025-11-25"
LEGACY_VERSIONS = frozenset(
    {LEGACY, "2025-06-18", "2025-03-26", "2024-11-05"}
)
PROTOCOLS = (MODERN, LEGACY)
CLIENT = {"name": "mcp-compat-lab", "version": __version__}
META_PREFIX = "io.modelcontextprotocol/"
TOOL_NAME = re.compile(r"[A-Za-z0-9_.-]{1,128}\Z")


class ProbeError(Exception):
    """Fixed diagnostic codes only; never contain server-controlled content."""


@dataclass(frozen=True)
class Limits:
    timeout: float = 3.0
    pages: int = 20
    frame_bytes: int = 256 * 1024
    notifications: int = 64
    tools: int = 4096


# Do not forward credentials or arbitrary environment entries. Executables run
# with the caller's filesystem privileges; this is intentionally not a sandbox.
ENV_KEYS = {
    "PATH", "LANG", "LC_ALL", "LC_CTYPE", "SYSTEMROOT", "WINDIR",
    "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "TEMP", "TMP", "TMPDIR",
}


def child_env():
    return {k: v for k, v in os.environ.items() if k.upper() in ENV_KEYS}


def _reject_constant(_):
    raise ValueError("nonfinite constant")


def _unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate object member")
        out[key] = value
    return out


def _decode(line):
    try:
        value = json.loads(
            line.decode("utf-8"), parse_constant=_reject_constant,
            object_pairs_hook=_unique_pairs,
        )
    except (UnicodeError, ValueError, RecursionError):
        raise ProbeError("invalid_json") from None
    if not isinstance(value, dict) or value.get("jsonrpc") != "2.0":
        raise ProbeError("invalid_envelope")
    return value


def _integer(value):
    return type(value) is int


def _id(value):
    return isinstance(value, str) or _integer(value)


class Connection:
    def __init__(self, command, limits):
        self.limits = limits
        self.proc = subprocess.Popen(
            command, shell=False, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=child_env(), start_new_session=(os.name == "posix"), bufsize=-1,
        )
        self.inbox = queue.Queue(maxsize=8)
        self.stop = threading.Event()
        self.writing = False
        self.writer = None
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        self.request_id = 0
        self.notifications = 0
        self.cleanup = "not_run"

    def _offer(self, frame):
        while not self.stop.is_set():
            try:
                self.inbox.put(frame, timeout=0.05)
                return
            except queue.Full:
                continue

    def _read(self):
        try:
            while not self.stop.is_set():
                line = self.proc.stdout.readline(self.limits.frame_bytes + 1)
                if not line:
                    self._offer(("error", "unexpected_eof"))
                    return
                if len(line) > self.limits.frame_bytes:
                    self._offer(("error", "frame_limit"))
                    return
                if not line.endswith(b"\n"):
                    self._offer(("error", "unterminated_frame"))
                    return
                self._offer(("frame", line))
        except (OSError, ValueError):
            self._offer(("error", "transport_read"))

    def send(self, msg, deadline):
        """A dedicated writer bounds even an unresponsive stdin pipe."""
        payload = json.dumps(msg, ensure_ascii=True, separators=(",", ":")).encode() + b"\n"
        done = threading.Event()
        failure = []
        def write():
            try:
                self.proc.stdin.write(payload)
                self.proc.stdin.flush()
            except (OSError, ValueError):
                failure.append(True)
            finally:
                done.set()
        self.writing = True
        self.writer = threading.Thread(target=write, daemon=True)
        self.writer.start()
        if not done.wait(max(0, deadline - time.monotonic())):
            raise ProbeError("transport_write_timeout")
        self.writing = False
        if failure:
            raise ProbeError("transport_write")

    def request(self, method, params=None, *, modern=False):
        self.request_id += 1
        request_id = self.request_id
        body = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if modern:
            params = dict(params or {})
            params["_meta"] = {
                META_PREFIX + "protocolVersion": MODERN,
                META_PREFIX + "clientCapabilities": {},
                META_PREFIX + "clientInfo": CLIENT,
            }
        if params is not None:
            body["params"] = params
        deadline = time.monotonic() + self.limits.timeout
        self.send(body, deadline)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ProbeError("response_timeout")
            try:
                kind, payload = self.inbox.get(timeout=remaining)
            except queue.Empty:
                raise ProbeError("response_timeout") from None
            if kind == "error":
                raise ProbeError(payload)
            value = _decode(payload)
            # Never act on server-provided instructions, log bodies or tool calls.
            if "method" in value:
                if ("result" in value or "error" in value
                    or not isinstance(value["method"], str)
                    or not isinstance(value.get("params", {}), dict)):
                    raise ProbeError("invalid_envelope")
                if "id" in value:
                    # Only legacy server-initiated ping is supported; refuse other
                    # requests, without repeating their content in logs.
                    if modern or not _id(value["id"]):
                        raise ProbeError("unexpected_server_request")
                    if value["method"] == "ping":
                        reply = {"result": {}}
                    else:
                        reply = {"error": {"code": -32601, "message": "Method not supported"}}
                    self.send({"jsonrpc":"2.0", "id":value["id"], **reply}, deadline)
                self.notifications += 1
                if self.notifications > self.limits.notifications:
                    raise ProbeError("notification_limit")
                continue
            if not _integer(value.get("id")) or value["id"] != request_id:
                raise ProbeError("response_id_mismatch")
            if ("result" in value) == ("error" in value):
                raise ProbeError("invalid_response_union")
            if "error" in value:
                error = value["error"]
                if (not isinstance(error, dict)
                    or not _integer(error.get("code"))
                    or not isinstance(error.get("message"), str)):
                    raise ProbeError("invalid_rpc_error")
                raise ProbeError("server_rpc_error")
            if not isinstance(value["result"], dict):
                raise ProbeError("invalid_result")
            return value["result"]

    def notify_initialized(self):
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"},
                  time.monotonic() + self.limits.timeout)

    def _signal_group(self, sig):
        try:
            if os.name == "posix":
                os.killpg(self.proc.pid, sig)
            elif self.proc.poll() is None:
                self.proc.terminate() if sig == signal.SIGTERM else self.proc.kill()
        except ProcessLookupError:
            pass

    def close(self):
        self.stop.set()
        disposition = "graceful"
        try:
            # Closing a buffered stdin while a writer is blocked can itself
            # block. Terminate that child first in the exceptional write case.
            if not self.writing:
                try:
                    self.proc.stdin.close()
                except OSError:
                    pass
            else:
                disposition = "forced"
                self._signal_group(signal.SIGTERM)
            try:
                self.proc.wait(timeout=0.35)
            except subprocess.TimeoutExpired:
                disposition = "forced"
                self._signal_group(signal.SIGTERM)
                try:
                    self.proc.wait(timeout=0.35)
                except subprocess.TimeoutExpired:
                    self._signal_group(getattr(signal, "SIGKILL", signal.SIGTERM))
                    self.proc.wait(timeout=0.35)
            # The direct server may have spawned children in its process group.
            if os.name == "posix":
                self._signal_group(signal.SIGKILL)
            if self.writer is not None:
                self.writer.join(timeout=0.35)
                if not self.writer.is_alive():
                    try:
                        self.proc.stdin.close()
                    except OSError:
                        pass
            self.reader.join(timeout=0.35)
            if not self.reader.is_alive():
                self.proc.stdout.close()
            self.cleanup = ("failed" if self.reader.is_alive() or
                            (self.writer is not None and self.writer.is_alive())
                            else disposition)
        except (OSError, subprocess.TimeoutExpired):
            self.cleanup = "failed"


def _cache(result):
    if result.get("resultType") != "complete":
        raise ProbeError("non_complete_result")
    if (not _integer(result.get("ttlMs")) or result["ttlMs"] < 0
        or result.get("cacheScope") not in ("public", "private")):
        raise ProbeError("invalid_cache_hints")
    return result["cacheScope"]


def _capabilities(result):
    caps = result.get("capabilities")
    if not isinstance(caps, dict):
        raise ProbeError("invalid_capabilities")
    if "tools" in caps:
        if not isinstance(caps["tools"], dict):
            raise ProbeError("invalid_tools_capability")
        flag = caps["tools"].get("listChanged")
        if "listChanged" in caps["tools"] and type(flag) is not bool:
            raise ProbeError("invalid_tools_capability")
    return caps


def _schema(schema, *, input_schema, modern):
    if not input_schema and modern and type(schema) is bool:
        return
    if not isinstance(schema, dict):
        raise ProbeError("invalid_tool_schema")
    if input_schema and schema.get("type") != "object":
        raise ProbeError("invalid_tool_schema")
    if not modern and not input_schema and schema.get("type") != "object":
        raise ProbeError("invalid_tool_schema")
    if "properties" in schema and (
        not isinstance(schema["properties"], dict)
        or any(not isinstance(v, dict) and type(v) is not bool
               for v in schema["properties"].values())
    ):
        raise ProbeError("invalid_tool_schema")
    if "required" in schema:
        req = schema["required"]
        if (not isinstance(req, list) or not all(isinstance(x, str) for x in req)
            or len(req) != len(set(req))):
            raise ProbeError("invalid_tool_schema")


def _tool(tool, *, modern):
    if not isinstance(tool, dict) or not isinstance(tool.get("name"), str) or not tool["name"]:
        raise ProbeError("invalid_tool_metadata")
    for optional in ("title", "description"):
        if optional in tool and not isinstance(tool[optional], str):
            raise ProbeError("invalid_tool_metadata")
    _schema(tool.get("inputSchema"), input_schema=True, modern=modern)
    if "outputSchema" in tool:
        _schema(tool["outputSchema"], input_schema=False, modern=modern)
    if "annotations" in tool and not isinstance(tool["annotations"], dict):
        raise ProbeError("invalid_tool_metadata")
    return tool["name"]


def inspect_server(command, protocol=MODERN, limits=Limits()):
    """Return only fixed diagnostic codes and aggregate counts for a local process."""
    report = {
        "report_version": 1, "lab_version": __version__,
        "requested_protocol": protocol, "selected_protocol": None,
        "status": "fail", "stage": "launch", "code": "not_started",
        "pages": 0, "tools": 0, "nonstandard_names": 0,
        "duplicate_names": 0, "notifications": 0, "cleanup": "not_run",
        "tools_executed": 0,
    }
    conn = None
    try:
        conn = Connection(command, limits)
        modern = protocol == MODERN
        report["stage"] = "discover" if modern else "initialize"
        if modern:
            result = conn.request("server/discover", modern=True)
            _cache(result)
            versions = result.get("supportedVersions")
            if (not isinstance(versions, list) or not versions
                or not all(isinstance(v, str) for v in versions)):
                raise ProbeError("invalid_protocol_versions")
            if MODERN not in versions:
                raise ProbeError("unsupported_protocol")
            selected = MODERN
        else:
            result = conn.request("initialize", {
                "protocolVersion": LEGACY, "capabilities": {}, "clientInfo": CLIENT,
            })
            selected = result.get("protocolVersion")
            if not isinstance(selected, str) or selected not in LEGACY_VERSIONS:
                raise ProbeError("unsupported_protocol")
            info = result.get("serverInfo")
            # The legacy Implementation schema requires string types, not
            # nonempty strings. SDK 2.4.1 emits an empty version by default.
            if not isinstance(info, dict) or not all(isinstance(info.get(k), str)
                for k in ("name", "version")):
                raise ProbeError("invalid_server_info")
        caps = _capabilities(result)
        report["selected_protocol"] = selected
        if not modern:
            conn.notify_initialized()
        if "tools" not in caps:
            report.update(status="pass", stage="complete", code="tools_not_advertised")
        else:
            report["stage"] = "tools/list"
            names, cursors = set(), set()
            params, scope = {}, None
            for _ in range(limits.pages):
                result = conn.request("tools/list", params, modern=modern)
                if modern:
                    new_scope = _cache(result)
                    if scope is not None and new_scope != scope:
                        raise ProbeError("cache_scope_changed")
                    scope = new_scope
                if not isinstance(result.get("tools"), list):
                    raise ProbeError("invalid_tools_list")
                report["pages"] += 1
                for tool in result["tools"]:
                    name = _tool(tool, modern=modern)
                    report["tools"] += 1
                    if report["tools"] > limits.tools:
                        raise ProbeError("tool_limit")
                    if not TOOL_NAME.fullmatch(name):
                        report["nonstandard_names"] += 1
                    if name in names:
                        report["duplicate_names"] += 1
                    names.add(name)
                if "nextCursor" not in result:
                    break
                cursor = result["nextCursor"]
                if not isinstance(cursor, str):
                    raise ProbeError("invalid_cursor")
                if len(cursor) > 1024:
                    raise ProbeError("cursor_limit")
                if cursor in cursors:
                    raise ProbeError("cursor_cycle")
                cursors.add(cursor)
                params = {"cursor": cursor}
            else:
                raise ProbeError("page_limit")
            # Lists may change during a modern pagination sequence. These are
            # advisories, not an assertion that the server violated a MUST.
            advisory = report["duplicate_names"] or report["nonstandard_names"]
            report.update(status="warn" if advisory else "pass",
                          stage="complete", code="metadata_advisory" if advisory else "ok")
    except ProbeError as error:
        report["code"] = str(error)
    except (OSError, ValueError, subprocess.SubprocessError):
        report["code"] = "launch_or_transport_error"
    finally:
        if conn is not None:
            conn.close()
            report["cleanup"] = conn.cleanup
            report["notifications"] = conn.notifications
            if conn.cleanup == "failed":
                report.update(status="fail", stage="cleanup", code="cleanup_failed")
    return report
