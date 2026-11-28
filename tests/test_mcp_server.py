"""Tests for the zero-dep native stdio MCP server and host config management."""

from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

import mintchip as mc
from mintchip import mcp_server
from mintchip.cli import run


def _call(server: mcp_server.MCPServer, name: str, arguments: dict) -> dict:
    resp = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    assert resp is not None and "result" in resp
    return resp["result"]


class TestMcpProtocolAndTools:
    def test_initialize_ping_notifications_and_tools_list(self) -> None:
        server = mcp_server.MCPServer()

        init = server.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-03-26", "clientInfo": {"name": "test"}},
            }
        )
        assert init is not None
        res = init["result"]
        assert res["protocolVersion"] == "2025-03-26"
        assert res["serverInfo"] == {"name": "mintchip", "version": mc.__version__}
        assert res["capabilities"]["tools"] == {"listChanged": False}
        assert "mintchip_chip" in res["instructions"]

        # Notification returns None
        assert (
            server.handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"})
            is None
        )

        # Ping returns empty object
        ping = server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "ping"})
        assert ping == {"jsonrpc": "2.0", "id": 2, "result": {}}

        # tools/list exposes all 5 schema-backed tools
        listed = server.handle_request({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
        assert listed is not None
        tools = listed["result"]["tools"]
        names = [t["name"] for t in tools]
        assert names == [
            "mintchip_chip",
            "mintchip_render",
            "mintchip_table",
            "mintchip_from",
            "mintchip_diff",
        ]
        chip_schema = tools[0]["inputSchema"]
        assert chip_schema["properties"]["kind"]["enum"] == [e["name"] for e in mc.CATALOG]
        assert chip_schema["properties"]["theme"]["enum"] == list(mc.THEMES)
        assert "matrix" in chip_schema["properties"]
        assert "braille" not in chip_schema["properties"]

        # Unknown method returns -32601
        bad = server.handle_request({"jsonrpc": "2.0", "id": 4, "method": "nope/method"})
        assert bad is not None and bad["error"]["code"] == -32601

    @pytest.mark.parametrize("kind", [e["name"] for e in mc.CATALOG])
    def test_mintchip_chip_all_registered_kinds(self, kind: str) -> None:
        server = mcp_server.MCPServer()
        ex = mc.REGISTRY[kind].example
        res = _call(
            server,
            "mintchip_chip",
            {"kind": kind, "args": dict(ex), "matrix": True, "theme": "mint_dark"},
        )
        assert res["isError"] is False
        sc = res["structuredContent"]
        assert sc["kind"] == kind
        expected_chip = mc.REGISTRY[kind].example_chip()
        assert sc["text"] == expected_chip.text(matrix=True)
        assert sc["ansi"] == expected_chip.text(color=True, theme="mint_dark", matrix=True)
        assert sc["theme"] == "mint_dark"

    def test_mintchip_render_table_from_and_diff(self, tmp_path: Path) -> None:
        server = mcp_server.MCPServer()

        # mintchip_render
        r = _call(
            server,
            "mintchip_render",
            {
                "text": "Loss {{spark 1.84 1.32 0.96 0.42}} and load {{heat 10 40 90 20}}.",
                "matrix": True,
                "format": "ansi",
                "theme": "mint_dark",
                "check": True,
            },
        )
        assert r["isError"] is False
        assert r["structuredContent"]["chip_count"] == 2
        assert "\x1b[38;2;" in r["content"][0]["text"]

        # mintchip_table
        t = _call(
            server,
            "mintchip_table",
            {
                "rows": [
                    {"svc": "api", "acc": 0.91, "loss": [1.8, 1.1, 0.42]},
                    {"svc": "base", "acc": 0.78, "loss": [1.9, 1.5, 0.95]},
                ],
                "columns": {"svc": "text", "acc": "bar", "loss": "spark"},
                "matrix": True,
                "theme": "mint_dark",
                "format": "md",
            },
        )
        assert t["isError"] is False
        assert t["content"][0]["text"].startswith("| svc")
        assert any(0x2800 <= ord(ch) <= 0x28FF for ch in t["structuredContent"]["text"])

        # mintchip_from with natural alias pytest-benchmark
        pb = json.dumps(
            {
                "benchmarks": [
                    {"name": "test_fast", "stats": {"mean": 0.002, "stddev": 0.0001, "rounds": 20}},
                    {"name": "test_slow", "stats": {"mean": 0.008, "stddev": 0.0002, "rounds": 20}},
                ]
            }
        )
        f = _call(
            server,
            "mintchip_from",
            {"input": pb, "source_format": "pytest-benchmark", "format": "text"},
        )
        assert f["isError"] is False
        assert f["structuredContent"]["source_format"] == "pytest-bench"
        assert "test_fast" in f["content"][0]["text"]

        # mintchip_diff from file paths
        base_f = tmp_path / "base.json"
        head_f = tmp_path / "head.json"
        base_f.write_text(json.dumps({"parse_ms": 10.0, "render_ms": 20.0}), encoding="utf-8")
        head_f.write_text(json.dumps({"parse_ms": 8.0, "render_ms": 25.0}), encoding="utf-8")
        d = _call(
            server,
            "mintchip_diff",
            {"base": str(base_f), "head": str(head_f), "fail_on_regression": 10},
        )
        assert d["isError"] is False
        assert d["structuredContent"]["failed"] is True
        assert [r["name"] for r in d["structuredContent"]["regressions"]] == ["render_ms"]

    def test_mcp_tool_errors_return_is_error_with_fix_hint(self) -> None:
        server = mcp_server.MCPServer()
        bad_kind = _call(server, "mintchip_chip", {"kind": "bogus", "args": {}})
        assert bad_kind["isError"] is True
        assert "Fix:" in bad_kind["content"][0]["text"]

        bad_tool = _call(server, "nonexistent_tool", {})
        assert bad_tool["isError"] is True
        assert "Unknown tool" in bad_tool["content"][0]["text"]

    def test_stdio_serve_stream_and_zero_deps(self) -> None:
        reqs = "\n".join(
            [
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
                json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
                "not valid json",
            ]
        ) + "\n"
        out = io.StringIO()
        code = mcp_server.run_stdio_server(stdin=io.StringIO(reqs), stdout=out)
        assert code == 0
        lines = [json.loads(ln) for ln in out.getvalue().splitlines() if ln.strip()]
        assert len(lines) == 3
        assert lines[0]["id"] == 1 and lines[0]["result"]["serverInfo"]["name"] == "mintchip"
        assert lines[1]["id"] == 2 and len(lines[1]["result"]["tools"]) == 5
        assert lines[2]["error"]["code"] == -32700

        # Confirm zero third-party imports in fresh subprocess
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys, mintchip.mcp_server; "
                    "assert not ({'matplotlib','numpy','pandas','PIL','mintfig'} & set(sys.modules))"
                ),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr


class TestMcpHostConfigAndCli:
    def test_install_dry_run_idempotency_and_status(self, tmp_path: Path) -> None:
        paths = mcp_server.default_mcp_config_paths(home=tmp_path)
        # Pre-populate existing claude-code config to verify non-destructive merge
        paths["claude-code"].write_text(
            json.dumps({"mcpServers": {"other": {"command": "echo"}}}), encoding="utf-8"
        )

        dry = mcp_server.install_mcp_config(
            targets=["claude", "cursor"], dry_run=True, config_paths=paths
        )
        assert dry["ok"] is True and dry["dry_run"] is True
        assert [r["status"] for r in dry["results"]] == ["would_install", "would_install"]
        assert not paths["cursor"].exists()

        real = mcp_server.install_mcp_config(targets=["claude", "cursor"], config_paths=paths)
        assert [r["status"] for r in real["results"]] == ["installed", "installed"]
        saved_claude = json.loads(paths["claude-code"].read_text(encoding="utf-8"))
        assert "other" in saved_claude["mcpServers"]
        assert saved_claude["mcpServers"]["mintchip"] == {"command": "uvx", "args": ["mintchip", "mcp"]}

        again = mcp_server.install_mcp_config(targets=["claude", "cursor"], config_paths=paths)
        assert [r["status"] for r in again["results"]] == ["unchanged", "unchanged"]

        st = mcp_server.mcp_status(config_paths=paths)
        assert st["configured_count"] == 2
        assert st["hosts"]["claude-code"]["configured"] is True
        assert st["hosts"]["cursor"]["configured"] is True
        assert st["hosts"]["gemini"]["configured"] is False

    def test_cli_mcp_print_config_status_and_bad_target(self) -> None:
        code, out, err = run(["mcp", "--print-config"])
        assert (code, err) == (0, "")
        cfg = json.loads(out)
        assert cfg == {"mcpServers": {"mintchip": {"command": "uvx", "args": ["mintchip", "mcp"]}}}

        code, out_st, err_st = run(["mcp", "--status", "--json"])
        assert (code, err_st) == (0, "")
        st = json.loads(out_st)
        assert st["total_targets"] == len(mcp_server.MCP_TARGETS)

        code, out_dry, err_dry = run(["mcp", "--install", "--target", "cursor", "--dry-run", "--json"])
        assert (code, err_dry) == (0, "")
        dry = json.loads(out_dry)
        assert dry["dry_run"] is True and dry["results"][0]["target"] == "cursor"

        code, _, err_bad = run(["mcp", "--install", "--target", "bogus", "--dry-run"])
        assert code == 2 and "unknown target" in err_bad
