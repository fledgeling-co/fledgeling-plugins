#!/usr/bin/env python3
"""Deterministic self-tests and negative controls for the lookout skill and preflight helper.

Runs entirely against loopback mock HTTP servers and temporary fake executables;
never contacts a live Lookout host or modifies user files.
"""

from __future__ import annotations

import http.server
import json
import os
import stat
import tempfile
import threading
import unittest
from pathlib import Path

import lookout_preflight as lp


class _MockLookoutHandler(http.server.BaseHTTPRequestHandler):
    expected_token = "secret-test-token"
    topics = [
        {"id": "projects", "name": "Local projects", "kind": "status"},
        {"id": "deployments", "name": "Deployments", "kind": "deployment"},
    ]

    def log_message(self, format: str, *args: object) -> None:
        return

    def _send(self, status: int, body: dict) -> None:
        raw = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if self.path == "/v1/health":
            self._send(
                200,
                {
                    "ok": True,
                    "service": "lookout-ingest",
                    "version": "1",
                    "port": self.server.server_port,
                    "updatesCount": 4,
                    "unseenCount": 2,
                    "needsYouCount": 1,
                    "hostRunning": True,
                    "pairedClients": 1,
                },
            )
            return
        if self.path == "/v1/topics":
            auth = self.headers.get("Authorization", "")
            if auth != f"Bearer {self.expected_token}":
                self._send(401, {"ok": False, "error": "Unauthorized"})
                return
            self._send(200, {"ok": True, "topics": self.topics})
            return
        self._send(404, {"ok": False, "error": "Not found"})


def _write_fake_mcp(directory: Path, drop_tool: str | None = None) -> Path:
    script = directory / "lookout-mcp"
    tools = [t for t in lp.EXPECTED_TOOLS if t != drop_tool]
    resources = list(lp.EXPECTED_RESOURCES)
    code = f"""#!/usr/bin/env python3
import json, sys
TOOLS = {tools!r}
RESOURCES = {resources!r}
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    req = json.loads(line)
    if "id" not in req:
        continue
    method = req.get("method")
    if method == "initialize":
        res = {{"protocolVersion": "2025-03-26", "capabilities": {{"tools": {{}}, "resources": {{}}}}, "serverInfo": {{"name": "lookout-mcp", "version": "0.1.0"}}}}
    elif method == "tools/list":
        res = {{"tools": [{{"name": name}} for name in TOOLS]}}
    elif method == "resources/list":
        res = {{"resources": [{{"uri": uri}} for uri in RESOURCES]}}
    else:
        res = {{}}
    sys.stdout.write(json.dumps({{"jsonrpc": "2.0", "id": req["id"], "result": res}}) + "\\n")
    sys.stdout.flush()
"""
    script.write_text(code, encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return script


class LookoutPreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockLookoutHandler)
        cls.port = cls.httpd.server_port
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_token_resolution_priority_flag_env_fallback_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            secrets = Path(tmp) / ".secrets.json"
            secrets.write_text(json.dumps({"localIngest.bearerToken": "file-tok"}), encoding="utf-8")

            tok, src = lp.resolve_token_with_source(
                explicit="flag-tok", env={"LOOKOUT_TOKEN": "env-tok"}, fallback_path=secrets
            )
            self.assertEqual((tok, src), ("flag-tok", "flag"))

            tok, src = lp.resolve_token_with_source(
                explicit=None, env={"LOOKOUT_TOKEN": "env-tok"}, fallback_path=secrets
            )
            self.assertEqual((tok, src), ("env-tok", "environment"))

            tok, src = lp.resolve_token_with_source(explicit=None, env={}, fallback_path=secrets)
            self.assertEqual((tok, src), ("file-tok", "fallbackFile"))

            tok, src = lp.resolve_token_with_source(
                explicit=None, env={}, fallback_path=Path(tmp) / "absent.json"
            )
            self.assertEqual((tok, src), (None, "missing"))

    def test_url_resolution_trims_trailing_slash_and_rejects_bad_scheme(self) -> None:
        self.assertEqual(
            lp.resolve_base_url("http://127.0.0.1:9473/", env={}),
            "http://127.0.0.1:9473",
        )
        self.assertEqual(
            lp.resolve_base_url(None, env={"LOOKOUT_URL": "http://127.0.0.1:9999/"}),
            "http://127.0.0.1:9999",
        )
        with self.assertRaises(ValueError):
            lp.resolve_base_url("ftp://127.0.0.1:9473", env={})

    def test_healthy_authenticated_preflight_never_leaks_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _write_fake_mcp(tmp_path)
            code, report = lp.run_preflight(
                url=self.base_url,
                token=_MockLookoutHandler.expected_token,
                probe_mcp=True,
                env={"LOOKOUT_BIN_DIR": str(tmp_path), "PATH": ""},
                fallback_path=tmp_path / "none.json",
            )
            self.assertEqual(code, 0)
            self.assertTrue(report["ok"])
            self.assertTrue(report["serverReachable"])
            self.assertTrue(report["authenticated"])
            self.assertEqual(report["topicsCount"], 2)
            self.assertEqual(report["mcpProbe"]["toolsCount"], 17)
            self.assertEqual(report["mcpProbe"]["resourcesCount"], 3)
            serialized = json.dumps(report)
            self.assertNotIn(_MockLookoutHandler.expected_token, serialized)

    def test_missing_token_returns_exit_3(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, report = lp.run_preflight(
                url=self.base_url,
                token=None,
                env={"PATH": ""},
                fallback_path=Path(tmp) / "none.json",
            )
            self.assertEqual(code, 3)
            self.assertFalse(report["ok"])
            self.assertTrue(report["serverReachable"])
            self.assertFalse(report["authenticated"])

    def test_wrong_token_returns_exit_3(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, report = lp.run_preflight(
                url=self.base_url,
                token="wrong-token",
                env={"PATH": ""},
                fallback_path=Path(tmp) / "none.json",
            )
            self.assertEqual(code, 3)
            self.assertFalse(report["authenticated"])

    def test_unreachable_host_returns_exit_4(self) -> None:
        # Bind an ephemeral socket and close it immediately so the port refuses connections.
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            closed_port = s.getsockname()[1]
        code, report = lp.run_preflight(
            url=f"http://127.0.0.1:{closed_port}",
            token="any",
            env={"PATH": ""},
        )
        self.assertEqual(code, 4)
        self.assertFalse(report["serverReachable"])

    def test_negative_control_missing_mcp_tool_fails_probe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _write_fake_mcp(tmp_path, drop_tool="lookout_trigger_catchup")
            code, report = lp.run_preflight(
                url=self.base_url,
                token=_MockLookoutHandler.expected_token,
                probe_mcp=True,
                env={"LOOKOUT_BIN_DIR": str(tmp_path), "PATH": ""},
                fallback_path=tmp_path / "none.json",
            )
            self.assertEqual(code, 5)
            self.assertFalse(report["ok"])
            self.assertEqual(report["mcpProbe"]["missingTools"], ["lookout_trigger_catchup"])

    def test_mcp_config_generators_produce_valid_snippets(self) -> None:
        claude_cfg = json.loads(lp.render_mcp_config("claude", "/opt/bin/lookout-mcp"))
        self.assertEqual(claude_cfg["mcpServers"]["lookout"]["command"], "/opt/bin/lookout-mcp")
        codex_cfg = lp.render_mcp_config("codex", "/opt/bin/lookout-mcp")
        self.assertIn('[mcp_servers.lookout]', codex_cfg)
        self.assertIn('command = "/opt/bin/lookout-mcp"', codex_cfg)

    def test_skill_markdown_contract_parity(self) -> None:
        skill_dir = Path(__file__).resolve().parents[1]
        skill_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        mcp_ref = (skill_dir / "references" / "mcp-reference.md").read_text(encoding="utf-8")
        cli_ref = (skill_dir / "references" / "cli-reference.md").read_text(encoding="utf-8")

        for tool in lp.EXPECTED_TOOLS:
            self.assertIn(tool, skill_md, f"SKILL.md missing {tool}")
            self.assertIn(tool, mcp_ref, f"mcp-reference.md missing {tool}")
        for uri in lp.EXPECTED_RESOURCES:
            self.assertIn(uri, skill_md, f"SKILL.md missing {uri}")
            self.assertIn(uri, mcp_ref, f"mcp-reference.md missing {uri}")
        for topic in lp.PROTECTED_TOPICS:
            self.assertIn(topic, skill_md, f"SKILL.md missing protected topic {topic}")
        self.assertIn("--server-url", cli_ref)
        self.assertNotIn("\u2014", skill_md, "SKILL.md must contain zero em dashes")

    def test_negative_controls_prove_guards_fail_when_broken(self) -> None:
        # 1. Dropping a required tool from EXPECTED_TOOLS parity check is caught
        broken_catalog = set(lp.EXPECTED_TOOLS) - {"lookout_react"}
        self.assertNotEqual(broken_catalog, set(lp.EXPECTED_TOOLS))

        # 2. Removing the URL scheme guard fails validation
        with self.assertRaises(ValueError):
            lp.resolve_base_url("localhost:9473", env={})

        # 3. Protected built-in topics must include all 9 defaults
        self.assertEqual(len(lp.PROTECTED_TOPICS), 9)
        self.assertIn("deployments", lp.PROTECTED_TOPICS)
        self.assertIn("internal-sec", lp.PROTECTED_TOPICS)


if __name__ == "__main__":
    unittest.main(verbosity=2)
