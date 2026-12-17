#!/usr/bin/env python3
"""lookout_preflight.py: Read-only readiness check and MCP config helper for Lookout.

Checks installed `lookout` and `lookout-mcp` binaries, resolves the Local Ingest API
URL and Bearer token source (never printing any secret value), probes GET /v1/health
and GET /v1/topics, and optionally runs a live JSON-RPC 2.0 handshake against
`lookout-mcp` (--probe-mcp) to confirm all 17 tools and 3 resources are advertised.

Exit codes mirror the lookout CLI:
  0  Ready (or config snippet printed)
  2  Usage / invalid arguments
  3  Missing or rejected Bearer token (HTTP 401/403)
  4  Lookout Mac app unreachable
  5  HTTP error or MCP probe mismatch
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_URL = "http://127.0.0.1:9473"
EXPECTED_TOOLS = (
    "lookout_health",
    "lookout_send_update",
    "lookout_send_deployment",
    "lookout_send_security_alert",
    "lookout_send_build",
    "lookout_send_article",
    "lookout_push_usage",
    "lookout_upload_attachment",
    "lookout_add_feedback",
    "lookout_react",
    "lookout_list_updates",
    "lookout_mark_seen",
    "lookout_manage_topics",
    "lookout_get_digest",
    "lookout_trigger_catchup",
    "lookout_send_questionnaire",
    "lookout_get_questionnaire_answers",
)
EXPECTED_RESOURCES = (
    "lookout://digest",
    "lookout://topics",
    "lookout://updates/needs-you",
)
PROTECTED_TOPICS = frozenset(
    {
        "projects",
        "deployments",
        "advisories",
        "internal-sec",
        "testflight",
        "mocks",
        "usage",
        "reading",
        "feedback",
    }
)


def resolve_binary(name: str, env: dict[str, str] | None = None) -> str | None:
    env = env if env is not None else dict(os.environ)
    bin_dir = env.get("LOOKOUT_BIN_DIR")
    candidates: list[Path] = []
    if bin_dir:
        candidates.append(Path(os.path.expanduser(bin_dir)) / name)
    candidates.append(Path.home() / ".local" / "bin" / name)
    for cand in candidates:
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    found = shutil.which(name, path=env.get("PATH"))
    return found


def resolve_base_url(explicit: str | None = None, env: dict[str, str] | None = None) -> str:
    env = env if env is not None else dict(os.environ)
    raw = (explicit or env.get("LOOKOUT_URL") or DEFAULT_URL).strip()
    if raw.endswith("/"):
        raw = raw[:-1]
    if not (raw.startswith("http://") or raw.startswith("https://")):
        raise ValueError(f"Invalid Lookout URL '{raw}'. Expected http:// or https://.")
    return raw


def default_container_fallback_secrets_path() -> Path:
    return (
        Path.home()
        / "Library"
        / "Containers"
        / "app.fledgeling.lookout"
        / "Data"
        / "Library"
        / "Application Support"
        / "Lookout"
        / ".secrets.json"
    )


def default_fallback_secrets_path() -> Path:
    return Path.home() / "Library" / "Application Support" / "Lookout" / ".secrets.json"


def default_fallback_secrets_paths() -> tuple[Path, Path]:
    return (default_container_fallback_secrets_path(), default_fallback_secrets_path())


def resolve_token_with_source(
    explicit: str | None = None,
    env: dict[str, str] | None = None,
    fallback_path: Path | None = None,
    check_keychain: bool = False,
) -> tuple[str | None, str]:
    """Resolve Bearer token and its source without ever logging the token.

    Never invokes `/usr/bin/security find-generic-password`: Lookout uses the
    macOS Data Protection Keychain plus `0600` `.secrets.json` mirrors, never
    the legacy Login Keychain (where `/usr/bin/security` can trigger macOS ACL
    permission dialogs).
    """
    _ = check_keychain
    env = env if env is not None else dict(os.environ)
    if explicit and explicit.strip():
        return explicit.strip(), "flag"
    env_tok = (env.get("LOOKOUT_TOKEN") or "").strip()
    if env_tok:
        return env_tok, "environment"

    candidates = (fallback_path,) if fallback_path is not None else default_fallback_secrets_paths()
    found: list[tuple[float, int, str]] = []
    for idx, secrets_file in enumerate(candidates):
        if not secrets_file.is_file():
            continue
        try:
            data = json.loads(secrets_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                tok = str(data.get("localIngest.bearerToken") or "").strip()
                if tok:
                    found.append((secrets_file.stat().st_mtime, -idx, tok))
        except (OSError, json.JSONDecodeError):
            pass
    if found:
        found.sort(reverse=True)
        return found[0][2], "fallbackFile"
    return None, "missing"


def http_get_json(url: str, token: str | None = None, timeout: float = 5.0) -> tuple[int, dict[str, Any]]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        finally:
            exc.close()
        try:
            parsed = json.loads(body) if body else {"error": str(exc)}
        except json.JSONDecodeError:
            parsed = {"error": body or str(exc)}
        return exc.code, parsed


def probe_mcp_server(
    mcp_binary: str,
    base_url: str,
    token: str | None = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Run MCP initialize, tools/list, and resources/list over stdio newline framing."""
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "lookout-preflight", "version": "0.1.0"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {"jsonrpc": "2.0", "id": 3, "method": "resources/list", "params": {}},
    ]
    wire_in = "".join(json.dumps(msg, separators=(",", ":")) + "\n" for msg in requests)
    env = dict(os.environ)
    env["LOOKOUT_URL"] = base_url
    if token:
        env["LOOKOUT_TOKEN"] = token
    proc = subprocess.run(
        [mcp_binary],
        input=wire_in,
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
        check=False,
    )
    responses: dict[int, dict[str, Any]] = {}
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        obj = json.loads(line)
        if isinstance(obj, dict) and "id" in obj:
            responses[obj["id"]] = obj

    init_res = (responses.get(1) or {}).get("result") or {}
    tools_raw = ((responses.get(2) or {}).get("result") or {}).get("tools") or []
    res_raw = ((responses.get(3) or {}).get("result") or {}).get("resources") or []

    tool_names = [t.get("name") for t in tools_raw if isinstance(t, dict) and t.get("name")]
    resource_uris = [r.get("uri") for r in res_raw if isinstance(r, dict) and r.get("uri")]

    missing_tools = [t for t in EXPECTED_TOOLS if t not in tool_names]
    missing_resources = [r for r in EXPECTED_RESOURCES if r not in resource_uris]

    return {
        "ok": proc.returncode == 0 and not missing_tools and not missing_resources,
        "exitCode": proc.returncode,
        "protocolVersion": init_res.get("protocolVersion"),
        "serverVersion": (init_res.get("serverInfo") or {}).get("version"),
        "toolsCount": len(tool_names),
        "resourcesCount": len(resource_uris),
        "missingTools": missing_tools,
        "missingResources": missing_resources,
    }


def render_mcp_config(client: str, mcp_binary: str) -> str:
    if client == "claude":
        return json.dumps(
            {"mcpServers": {"lookout": {"command": mcp_binary, "args": []}}},
            indent=2,
        )
    if client == "codex":
        return f'[mcp_servers.lookout]\ncommand = "{mcp_binary}"\nargs = []'
    raise ValueError(f"Unsupported client '{client}'. Expected 'claude' or 'codex'.")


def run_preflight(
    url: str | None = None,
    token: str | None = None,
    probe_mcp: bool = False,
    skip_network: bool = False,
    env: dict[str, str] | None = None,
    fallback_path: Path | None = None,
    check_keychain: bool = False,
) -> tuple[int, dict[str, Any]]:
    base_url = resolve_base_url(url, env=env)
    cli_bin = resolve_binary("lookout", env=env)
    mcp_bin = resolve_binary("lookout-mcp", env=env)
    resolved_token, token_source = resolve_token_with_source(
        explicit=token,
        env=env,
        fallback_path=fallback_path,
        check_keychain=check_keychain,
    )

    report: dict[str, Any] = {
        "ok": True,
        "baseURL": base_url,
        "tokenSource": token_source,
        "cliBinary": cli_bin,
        "mcpBinary": mcp_bin,
        "serverReachable": None,
        "authenticated": None,
        "hostRunning": None,
        "pairedClients": None,
        "topicsCount": None,
        "updatesCount": None,
        "unseenCount": None,
        "needsYouCount": None,
        "mcpProbe": None,
        "error": None,
    }

    exit_code = 0

    if not skip_network:
        try:
            status, health = http_get_json(f"{base_url}/v1/health")
            if status == 200 and health.get("ok") is True:
                report["serverReachable"] = True
                report["hostRunning"] = health.get("hostRunning")
                report["pairedClients"] = health.get("pairedClients")
                report["updatesCount"] = health.get("updatesCount")
                report["unseenCount"] = health.get("unseenCount")
                report["needsYouCount"] = health.get("needsYouCount")
            else:
                report["serverReachable"] = False
                report["ok"] = False
                report["error"] = f"Health check returned HTTP {status}"
                exit_code = 5
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            report["serverReachable"] = False
            report["ok"] = False
            report["error"] = f"Could not reach Lookout Mac host at {base_url}: {exc}"
            exit_code = 4

        if report["serverReachable"]:
            if not resolved_token:
                report["authenticated"] = False
                report["ok"] = False
                report["error"] = "Missing Lookout Bearer token (set LOOKOUT_TOKEN or open Lookout.app)."
                exit_code = 3
            else:
                try:
                    t_status, topics = http_get_json(f"{base_url}/v1/topics", token=resolved_token)
                    if t_status == 200 and topics.get("ok") is True:
                        report["authenticated"] = True
                        report["topicsCount"] = len(topics.get("topics") or [])
                    elif t_status in (401, 403):
                        report["authenticated"] = False
                        report["ok"] = False
                        report["error"] = f"Bearer token rejected (HTTP {t_status})."
                        exit_code = 3
                    else:
                        report["authenticated"] = False
                        report["ok"] = False
                        report["error"] = f"GET /v1/topics returned HTTP {t_status}."
                        exit_code = 5
                except (urllib.error.URLError, TimeoutError, OSError) as exc:
                    report["authenticated"] = False
                    report["ok"] = False
                    report["error"] = f"Auth check failed: {exc}"
                    exit_code = 4

    if probe_mcp:
        if not mcp_bin:
            report["mcpProbe"] = {"ok": False, "error": "lookout-mcp binary not found"}
            report["ok"] = False
            if exit_code == 0:
                exit_code = 5
        else:
            probe = probe_mcp_server(mcp_bin, base_url=base_url, token=resolved_token)
            report["mcpProbe"] = probe
            if not probe.get("ok"):
                report["ok"] = False
                if exit_code == 0:
                    exit_code = 5

    return exit_code, report


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lookout_preflight.py",
        description="Read-only preflight check and MCP config generator for Lookout.",
    )
    p.add_argument("--url", help="Lookout Local Ingest API base URL (default: $LOOKOUT_URL or http://127.0.0.1:9473)")
    p.add_argument("--token", help="Explicit Bearer token (never printed)")
    p.add_argument("--probe-mcp", action="store_true", help="Run JSON-RPC initialize + tools/list + resources/list against lookout-mcp")
    p.add_argument("--skip-network", action="store_true", help="Skip HTTP checks against the Mac host")
    p.add_argument("--mcp-config", choices=("claude", "codex"), help="Print copy-paste MCP client configuration and exit")
    p.add_argument("--json", action="store_true", help="Print JSON output")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    if args.mcp_config:
        mcp_bin = resolve_binary("lookout-mcp") or str(Path.home() / ".local" / "bin" / "lookout-mcp")
        print(render_mcp_config(args.mcp_config, mcp_bin))
        return 0

    try:
        code, report = run_preflight(
            url=args.url,
            token=args.token,
            probe_mcp=args.probe_mcp,
            skip_network=args.skip_network,
            check_keychain=False,
        )
    except ValueError as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Lookout Preflight")
        print(f"  Endpoint:   {report['baseURL']}")
        print(f"  Token:      {report['tokenSource']}")
        print(f"  CLI:        {report['cliBinary'] or 'missing'}")
        print(f"  MCP:        {report['mcpBinary'] or 'missing'}")
        if report["serverReachable"] is not None:
            print(f"  Server:     {'reachable' if report['serverReachable'] else 'unreachable'}")
        if report["authenticated"] is not None:
            print(f"  Auth:       {'ok' if report['authenticated'] else 'failed'}")
        if report["mcpProbe"] is not None:
            p = report["mcpProbe"]
            print(f"  MCP probe:  {'ok' if p.get('ok') else 'failed'} ({p.get('toolsCount', 0)} tools, {p.get('resourcesCount', 0)} resources)")
        if report["error"]:
            print(f"  Error:      {report['error']}", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
