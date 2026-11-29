"""Tests for the zero-dep native stdio MCP server and host config management."""

from __future__ import annotations

import io
import json
import os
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


class TestMcpWarningsAndRobustness:
    def test_warnings_reach_content_not_only_structured_content(self) -> None:
        """Clients show the model ``content``; a warning only in ``structuredContent`` is lost."""
        server = mcp_server.MCPServer()
        over = _call(server, "mintchip_chip", {"kind": "bar", "args": {"value": 82}})
        text = over["content"][0]["text"]
        assert text.startswith("8,200% ") and "\n\nwarnings:\n- value 8,200% exceeds" in text
        assert over["structuredContent"]["warnings"], "still structured too"

        as_json = _call(server, "mintchip_chip",
                        {"kind": "bar", "args": {"value": 82}, "format": "json"})  # fmt: skip
        assert json.loads(as_json["content"][0]["text"])["kind"] == "bar", "payload stays JSON"
        assert as_json["content"][1]["text"].startswith("warnings:\n- value 8,200%")

        rendered = _call(server, "mintchip_render", {"text": "Fill {{bar 1.5}}.", "check": True})
        assert "warnings:\n- " in rendered["content"][0]["text"]

        rows = [{"model": "a", "lift": [0.08, 0.05, 0.11]}, {"model": "b", "lift": [0.01, 0, 0.04]}]
        tbl = _call(server, "mintchip_table", {"rows": rows})
        assert "drawn as a ci" in tbl["content"][0]["text"]

        clean = _call(server, "mintchip_chip", {"kind": "spark", "args": {"values": [1, 2, 3]}})
        assert len(clean["content"]) == 1 and "warnings" not in clean["content"][0]["text"]

    def test_table_and_diff_refuse_silent_wrong_output(self) -> None:
        server = mcp_server.MCPServer()
        bad = _call(server, "mintchip_table",
                    {"rows": [{"model": "a", "acc": 0.8}], "columns": {"accuracy": "bar"}})  # fmt: skip
        assert bad["isError"] and "Did you mean 'acc'?" in bad["content"][0]["text"]
        args = {"base": '{"x": 0, "slow": 5}', "head": '{"x": 1}', "fail_on_regression": 5}
        res = _call(server, "mintchip_diff", args)
        assert res["structuredContent"]["failed"] is True
        assert "percent change is undefined" in res["content"][0]["text"]
        res = _call(server, "mintchip_diff", {**args, "head": '{"x": 0}', "allow_missing": True})
        assert res["structuredContent"]["failed"] is False

    def test_serves_utf8_through_a_non_utf8_stream(self) -> None:
        """Windows pipes use the ANSI code page; cp1252 cannot encode a glyph."""
        req = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "mintchip_chip",
                          "arguments": {"kind": "spark", "args": {"values": [1, 2, 3]}}}}  # fmt: skip
        raw_in = io.BytesIO((json.dumps(req, ensure_ascii=False) + "\n").encode("utf-8"))
        raw_out = io.BytesIO()
        stdin = io.TextIOWrapper(raw_in, encoding="cp1252")
        stdout = io.TextIOWrapper(raw_out, encoding="cp1252")
        assert mcp_server.run_stdio_server(stdin=stdin, stdout=stdout) == 0
        resp = json.loads(raw_out.getvalue().decode("utf-8"))
        assert resp["result"]["content"][0]["text"].endswith("▁▅█")
        stdout.write("still open")  # the server hands the stream back without closing it

        env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
        proc = subprocess.run([sys.executable, "-m", "mintchip", "mcp"], input=raw_in.getvalue(),
                              capture_output=True, env=env, check=False)  # fmt: skip
        assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
        assert "▁▅█" in json.loads(proc.stdout.decode("utf-8"))["result"]["content"][0]["text"]

    def test_one_bad_request_does_not_end_the_session(self, monkeypatch) -> None:
        deep = "[" * 50000 + "]" * 50000
        ping = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"})
        out = io.StringIO()
        server = mcp_server.MCPServer()

        def boom(arguments):
            raise KeyError("surprise")

        monkeypatch.setattr(server, "_tool_chip", boom)
        call = json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                           "params": {"name": "mintchip_chip", "arguments": {}}})  # fmt: skip
        monkeypatch.setattr(server, "handle_request", _raise_on_id(server.handle_request, 4))
        crash = json.dumps({"jsonrpc": "2.0", "id": 4, "method": "ping"})
        server.serve(stdin=io.StringIO(f"{deep}\n{ping}\n{call}\n{crash}\n{ping}\n"), stdout=out)
        lines = [json.loads(ln) for ln in out.getvalue().splitlines()]
        assert [ln.get("id") for ln in lines] == [None, 2, 3, 4, 2], "every request answered"
        assert lines[0]["error"]["code"] == -32700
        assert lines[2]["result"]["isError"] and "KeyError" in lines[2]["result"]["content"][0]["text"]
        assert lines[3]["error"]["code"] == -32603


def _raise_on_id(handle, bad_id):
    def wrapped(request):
        if isinstance(request, dict) and request.get("id") == bad_id:
            raise IndexError("handler bug")
        return handle(request)

    return wrapped
