"""Zero-dependency JSON-RPC 2.0 stdio MCP server for mintchip.

Exposes five schema-backed word-sized graphics tools over standard Model Context Protocol
(JSON-RPC 2.0 over newline-delimited stdin/stdout) using only the Python standard library:

- ``mintchip_chip``: Render one word-sized chip (text, ANSI, Markdown, SVG, HTML, JSON, or all).
- ``mintchip_render``: Replace ``{{kind ...}}`` directives in prose with chips.
- ``mintchip_table``: Render a shared-scale small-multiple table from row objects.
- ``mintchip_from``: Ingest any of the 10 SWE tool outputs (or ``auto``) into a chip or table.
- ``mintchip_diff``: Noise-gated benchmark comparison with 95% CI overlap gating.

CLI Entry Point
---------------
- ``mintchip mcp``: Start the stdio JSON-RPC 2.0 MCP server.
- ``mintchip mcp --install [--target ...] [--dry-run]``: Register mintchip in agent hosts.
- ``mintchip mcp --status [--json]``: Report which MCP hosts have mintchip configured.
- ``mintchip mcp --print-config``: Print the standard ``mcpServers`` JSON config snippet.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, TextIO

import mintchip as mc

from .cli import _html_scheme, _lint, _normalize_format, _normalize_theme, chip_output, schema
from .diff import diff_benchmarks, load_benchmark_entries, render_diff
from .directives import render as render_directives
from .ingest import FORMAT_ALIASES, INGEST_FORMATS, detect_format, ingest, render_result
from .render import html as _html_mod
from .spec import REGISTRY, Chip, ChipError
from .themes import THEMES

__all__ = [
    "DEFAULT_PROTOCOL_VERSION",
    "MCP_SERVER_ENTRY",
    "MCP_TARGETS",
    "SUPPORTED_PROTOCOL_VERSIONS",
    "MCPServer",
    "add_mcp_parser",
    "cmd_mcp",
    "default_mcp_config_paths",
    "install_mcp_config",
    "mcp_status",
    "print_mcp_config",
    "run_stdio_server",
]

DEFAULT_PROTOCOL_VERSION: str = "2025-03-26"
SUPPORTED_PROTOCOL_VERSIONS: tuple[str, ...] = ("2025-03-26", "2024-11-05")
MCP_SERVER_ENTRY: dict[str, Any] = {
    "command": "uvx",
    "args": ["mintchip", "mcp"],
}
MCP_TARGETS: tuple[str, ...] = (
    "claude-code",
    "claude-desktop",
    "cursor",
    "gemini",
    "antigravity",
)
_TARGET_ALIASES: dict[str, str] = {
    "claude": "claude-code",
    "claude-code": "claude-code",
    "claude_code": "claude-code",
    "claude-desktop": "claude-desktop",
    "claude_desktop": "claude-desktop",
    "desktop": "claude-desktop",
    "cursor": "cursor",
    "gemini": "gemini",
    "gemini-cli": "gemini",
    "gemini_cli": "gemini",
    "antigravity": "antigravity",
    "agy": "antigravity",
}
_PROTOCOL_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_SERVER_INSTRUCTIONS = (
    "mintchip renders zero-dependency word-sized graphics for numbers with shape (sparklines, "
    "confidence intervals, before/after deltas, pass/fail strips, bullet targets, heatmaps, "
    "histograms, and shared-scale tables) in text, 24-bit ANSI, Markdown, SVG, and HTML. "
    "Use mintchip_chip for one chip, mintchip_render for prose with {{kind ...}} directives, "
    "mintchip_table for 3+ comparable rows, mintchip_from for SWE tool outputs (git-diff, "
    "hyperfine, pytest-benchmark, go-bench, cargo-bench, junit, github-actions, k6, esbuild, "
    "chrome-trace), and mintchip_diff for 95% CI noise-gated benchmark diffs. Skip routine code "
    "edits and 1-3 bare scalars with no shape."
)


def _kind_param_summary() -> str:
    """Build a compact parameter reference across all registered chip kinds."""
    parts: list[str] = []
    for entry in mc.CATALOG:
        k = REGISTRY[entry["name"]]
        pnames = [p.name if p.required else f"{p.name}?" for p in k.params]
        parts.append(f"{k.name}({', '.join(pnames)})")
    return "; ".join(parts)


def _maybe_read_file(value: str) -> tuple[str, str]:
    """Return ``(content, source_label)``; reads ``value`` as a file path when it exists."""
    if value and len(value) < 512 and "\n" not in value and "\r" not in value and "\t" not in value:
        p = Path(value)
        try:
            if p.is_file():
                return p.read_text(encoding="utf-8"), str(p)
        except OSError:
            pass
    return value, "<input>"


def _tool_definitions() -> list[dict[str, Any]]:
    """Build MCP tool definitions dynamically from ``REGISTRY``, ``THEMES``, and ``schema()``."""
    kind_names = [entry["name"] for entry in mc.CATALOG]
    theme_names = list(THEMES)
    chip_defs = schema()["$defs"]
    ingest_list = ", ".join(INGEST_FORMATS)
    alias_list = ", ".join(f"{k}->{v}" for k, v in FORMAT_ALIASES.items())

    return [
        {
            "name": "mintchip_chip",
            "description": (
                "Render a single word-sized chip in text, 24-bit ANSI, Markdown, SVG, HTML, JSON, "
                "or all formats. Pass `kind` plus `args` matching the kind's parameters: "
                f"{_kind_param_summary()}."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "kind": {
                        "type": "string",
                        "enum": kind_names,
                        "description": "Registered chip kind.",
                    },
                    "args": {
                        "type": "object",
                        "description": (
                            "Constructor keyword arguments for `kind` (matches `mintchip schema`)."
                        ),
                    },
                    "format": {
                        "type": "string",
                        "enum": ["text", "ansi", "md", "svg", "html", "json", "all"],
                        "default": "text",
                        "description": "Primary text response format (structuredContent includes all).",
                    },
                    "theme": {
                        "type": "string",
                        "enum": theme_names,
                        "default": "auto",
                        "description": "Colour theme for ansi, svg, and html rendering.",
                    },
                    "matrix": {
                        "type": "boolean",
                        "default": False,
                        "description": "Use 2x4 dot-matrix glyphs (for spark, hist, bullet, heat).",
                    },
                    "ascii": {
                        "type": "boolean",
                        "default": False,
                        "description": "Pure ASCII output (overrides matrix).",
                    },
                    "compact": {
                        "type": "boolean",
                        "default": False,
                        "description": "Shorten the printed value for inline prose.",
                    },
                    "domain": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 2,
                        "maxItems": 2,
                        "description": "Optional explicit [lo, hi] render domain.",
                    },
                },
                "required": ["kind", "args"],
                "$defs": chip_defs,
            },
        },
        {
            "name": "mintchip_render",
            "description": (
                "Replace {{kind ...}} directives in prose with word-sized chips (leaving code "
                "blocks and inline backtick spans untouched). Supports text, ansi, md, and html."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "Prose containing {{kind ...}} directives.",
                    },
                    "format": {
                        "type": "string",
                        "enum": ["text", "ansi", "md", "html"],
                        "default": "text",
                        "description": "Output format.",
                    },
                    "theme": {
                        "type": "string",
                        "enum": theme_names,
                        "default": "auto",
                        "description": "Colour theme for ansi and html.",
                    },
                    "matrix": {
                        "type": "boolean",
                        "default": False,
                        "description": "Use 2x4 dot-matrix glyphs (ignored when ascii=true).",
                    },
                    "ascii": {
                        "type": "boolean",
                        "default": False,
                        "description": "Pure ASCII output.",
                    },
                    "compact": {
                        "type": "boolean",
                        "default": False,
                        "description": "Shorter inline values.",
                    },
                    "fragment": {
                        "type": "boolean",
                        "default": False,
                        "description": "For format='html', emit bare <p> blocks without page shell.",
                    },
                    "title": {
                        "type": "string",
                        "default": "mintchip",
                        "description": "Document title for full HTML pages.",
                    },
                    "check": {
                        "type": "boolean",
                        "default": False,
                        "description": "Also run chip density lint checks.",
                    },
                },
                "required": ["text"],
            },
        },
        {
            "name": "mintchip_table",
            "description": (
                "Render 3+ comparable rows as a shared-scale small-multiple table in aligned text, "
                "24-bit ANSI, Markdown, HTML, JSON, or all formats."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "rows": {
                        "type": "array",
                        "items": {"type": "object"},
                        "description": "List of row objects (e.g. [{'model': 'a', 'acc': 0.82}]).",
                    },
                    "columns": {
                        "type": "object",
                        "description": (
                            "Optional mapping of row key -> chip kind ('bar', 'ci', 'spark', 'text') "
                            "or spec object {'chip': kind, 'header': ..., ...}."
                        ),
                    },
                    "sort": {"type": "string", "description": "Column key to sort by."},
                    "descending": {"type": "boolean", "description": "Override sort direction."},
                    "limit": {"type": "integer", "minimum": 1, "description": "Keep top N rows."},
                    "title": {"type": "string", "description": "Optional title above the table."},
                    "highlight": {
                        "oneOf": [
                            {"type": "string"},
                            {"type": "array", "items": {"type": "string"}},
                        ],
                        "description": "Row name(s) in the first text column to emphasise.",
                    },
                    "baseline": {
                        "type": "string",
                        "description": "Row name in the first text column to mark as baseline.",
                    },
                    "width": {
                        "type": "integer",
                        "minimum": 1,
                        "default": 80,
                        "description": "Target character width for text/ansi output.",
                    },
                    "format": {
                        "type": "string",
                        "enum": ["text", "ansi", "md", "html", "json", "all"],
                        "default": "text",
                        "description": "Output format.",
                    },
                    "theme": {
                        "type": "string",
                        "enum": theme_names,
                        "default": "auto",
                        "description": "Colour theme for ansi and html.",
                    },
                    "matrix": {
                        "type": "boolean",
                        "default": False,
                        "description": "Use 2x4 dot-matrix glyphs (ignored when ascii=true).",
                    },
                    "ascii": {
                        "type": "boolean",
                        "default": False,
                        "description": "Pure ASCII output.",
                    },
                    "fragment": {
                        "type": "boolean",
                        "default": False,
                        "description": "For format='html', emit bare <table> without page shell.",
                    },
                },
                "required": ["rows"],
            },
        },
        {
            "name": "mintchip_from",
            "description": (
                "Ingest SWE tool output directly into a chip or shared-scale table. "
                f"Formats: {ingest_list}. Aliases: {alias_list}."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "string",
                        "description": "Raw tool output text (provide either `input` or `path`).",
                    },
                    "path": {
                        "type": "string",
                        "description": "Path to a tool output file (alternative to `input`).",
                    },
                    "source_format": {
                        "type": "string",
                        "default": "auto",
                        "description": f"Input format or alias ({ingest_list}).",
                    },
                    "title": {
                        "type": "string",
                        "description": "Optional chip label or table title.",
                    },
                    "format": {
                        "type": "string",
                        "enum": ["text", "ansi", "md", "html", "json", "all"],
                        "default": "text",
                        "description": "Output format.",
                    },
                    "theme": {
                        "type": "string",
                        "enum": theme_names,
                        "default": "auto",
                        "description": "Colour theme for ansi and html.",
                    },
                    "matrix": {
                        "type": "boolean",
                        "default": False,
                        "description": "Use 2x4 dot-matrix glyphs (ignored when ascii=true).",
                    },
                    "ascii": {
                        "type": "boolean",
                        "default": False,
                        "description": "Pure ASCII output.",
                    },
                    "fragment": {
                        "type": "boolean",
                        "default": False,
                        "description": "For format='html', emit bare markup without page shell.",
                    },
                },
            },
        },
        {
            "name": "mintchip_diff",
            "description": (
                "Compare BASE and HEAD benchmark runs (JSON, CSV, hyperfine, pytest-benchmark, "
                "go-bench, or cargo-bench) with shared-scale delta + 95% CI noise gating."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "base": {
                        "type": "string",
                        "description": "Baseline benchmark content or file path.",
                    },
                    "head": {
                        "type": "string",
                        "description": "Candidate benchmark content or file path.",
                    },
                    "higher_is_better": {
                        "type": "boolean",
                        "description": "Override metric direction (default inferred from unit/name).",
                    },
                    "fail_on_regression": {
                        "type": "number",
                        "minimum": 0,
                        "description": (
                            "Regression percentage threshold (sets failed=true if exceeded, or if "
                            "a base benchmark is missing from head)."
                        ),
                    },
                    "allow_missing": {
                        "type": "boolean",
                        "default": False,
                        "description": "Do not fail the gate for base benchmarks missing from head.",
                    },
                    "ci_gate": {
                        "type": "boolean",
                        "default": True,
                        "description": "Treat changes whose 95% CI crosses 0 as noise.",
                    },
                    "title": {"type": "string", "description": "Optional title above the diff table."},
                    "format": {
                        "type": "string",
                        "enum": ["text", "ansi", "md", "html", "json", "all"],
                        "default": "text",
                        "description": "Output format.",
                    },
                    "theme": {
                        "type": "string",
                        "enum": theme_names,
                        "default": "auto",
                        "description": "Colour theme for ansi and html.",
                    },
                    "matrix": {
                        "type": "boolean",
                        "default": False,
                        "description": "Use 2x4 dot-matrix glyphs (ignored when ascii=true).",
                    },
                    "ascii": {
                        "type": "boolean",
                        "default": False,
                        "description": "Pure ASCII output.",
                    },
                    "fragment": {
                        "type": "boolean",
                        "default": False,
                        "description": "For format='html', emit bare markup without page shell.",
                    },
                },
                "required": ["base", "head"],
            },
        },
    ]


class MCPServer:
    """Pure-stdlib JSON-RPC 2.0 MCP server exposing mintchip's 5 core tools."""

    def __init__(self) -> None:
        self._tools = _tool_definitions()

    def handle_request(self, request: Mapping[str, Any]) -> dict[str, Any] | None:
        """Process one decoded JSON-RPC 2.0 message; return response dict or ``None`` for notifications."""
        if not isinstance(request, Mapping) or request.get("jsonrpc") != "2.0":
            return _rpc_error(request.get("id") if isinstance(request, Mapping) else None, -32600, "Invalid Request")

        method = request.get("method")
        req_id = request.get("id")
        is_notification = "id" not in request
        params = request.get("params")

        if not isinstance(method, str):
            return None if is_notification else _rpc_error(req_id, -32600, "Invalid Request: missing method")

        if method.startswith("notifications/"):
            return None

        if params is None:
            params = {}
        elif not isinstance(params, Mapping):
            return None if is_notification else _rpc_error(req_id, -32602, "Invalid params: expected object")

        if method == "initialize":
            client_proto = params.get("protocolVersion")
            if isinstance(client_proto, str) and (
                client_proto in SUPPORTED_PROTOCOL_VERSIONS
                or _PROTOCOL_DATE_RE.fullmatch(client_proto)
            ):
                proto = client_proto
            else:
                proto = DEFAULT_PROTOCOL_VERSION
            return _rpc_result(
                req_id,
                {
                    "protocolVersion": proto,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "mintchip", "version": mc.__version__},
                    "instructions": _SERVER_INSTRUCTIONS,
                },
            )

        if method == "ping":
            return _rpc_result(req_id, {})

        if method == "tools/list":
            return _rpc_result(req_id, {"tools": self._tools})

        if method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments")
            if not isinstance(name, str):
                return _rpc_error(req_id, -32602, "Invalid params: 'name' must be a string")
            if arguments is None:
                arguments = {}
            if not isinstance(arguments, Mapping):
                return _rpc_error(req_id, -32602, "Invalid params: 'arguments' must be an object")
            return _rpc_result(req_id, self._call_tool(name, arguments))

        return None if is_notification else _rpc_error(req_id, -32601, f"Method not found: {method}")

    def serve(self, stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
        """Read newline-delimited JSON-RPC 2.0 requests from ``stdin`` and write responses to ``stdout``.

        Both streams are read and written as UTF-8 whatever the locale (a Windows code page
        would fail on the first glyph), and each message is handled on its own: a message
        that cannot be parsed or that raises gets a JSON-RPC error, and the session goes on."""
        raw_in = stdin if stdin is not None else sys.stdin
        raw_out = stdout if stdout is not None else sys.stdout
        in_stream, out_stream = _utf8(raw_in, write=False), _utf8(raw_out, write=True)
        try:
            self._serve_lines(in_stream, out_stream)
        finally:  # hand the byte buffers back without closing them
            for wrapped, raw in ((in_stream, raw_in), (out_stream, raw_out)):
                if wrapped is not raw:
                    with contextlib.suppress(OSError, ValueError):
                        wrapped.flush()
                        wrapped.detach()
        return 0

    def _serve_lines(self, in_stream: TextIO, out_stream: TextIO) -> None:
        for raw_line in in_stream:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except (ValueError, RecursionError) as exc:
                resp = _rpc_error(None, -32700, f"Parse error: {exc}")
            else:
                try:
                    resp = self.handle_request(msg)
                except Exception as exc:  # noqa: BLE001 - keep the session alive
                    req_id = msg.get("id") if isinstance(msg, Mapping) else None
                    resp = _rpc_error(req_id, -32603, f"Internal error: {type(exc).__name__}: {exc}")
            if resp is not None:
                try:
                    out = json.dumps(resp, ensure_ascii=False)
                except (TypeError, ValueError, RecursionError) as exc:
                    out = json.dumps(_rpc_error(resp.get("id"), -32603, f"Internal error: {exc}"))
                out_stream.write(out + "\n")
                out_stream.flush()

    def _call_tool(self, name: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
        handlers = {
            "mintchip_chip": self._tool_chip,
            "mintchip_render": self._tool_render,
            "mintchip_table": self._tool_table,
            "mintchip_from": self._tool_from,
            "mintchip_diff": self._tool_diff,
        }
        handler = handlers.get(name)
        if handler is None:
            valid = ", ".join(handlers)
            return _tool_error(f"Unknown tool {name!r}. Available tools: {valid}.")
        try:
            return handler(arguments)
        except ChipError as exc:
            msg = exc.message
            if exc.fix_hint:
                msg = f"{msg} Fix: {exc.fix_hint}"
            return _tool_error(msg)
        except (TypeError, ValueError, OSError) as exc:
            return _tool_error(str(exc))
        except Exception as exc:  # noqa: BLE001 - report it to the model, keep serving
            return _tool_error(f"mintchip internal error in {name}: {type(exc).__name__}: {exc}")

    def _tool_chip(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        kind = arguments.get("kind")
        if not isinstance(kind, str) or kind not in REGISTRY:
            valid = ", ".join(e["name"] for e in mc.CATALOG)
            raise ChipError(
                f"mintchip_chip: unknown kind {kind!r}.",
                fix_hint=f"Use one of: {valid}.",
            )
        raw_args = arguments.get("args")
        if raw_args is None:
            raw_args = {}
        if not isinstance(raw_args, Mapping):
            raise ChipError(
                "mintchip_chip: 'args' must be a JSON object of constructor keyword arguments.",
                fix_hint=f'Pass e.g. {{"kind": "{kind}", "args": {json.dumps(REGISTRY[kind].example)}}}.',
            )
        fmt = str(arguments.get("format", "text")).strip().lower()
        if fmt != "all":
            fmt = _normalize_format(fmt, ("text", "ansi", "md", "svg", "html", "json"))
        theme = _normalize_theme(str(arguments.get("theme", "auto")))
        ascii_only = bool(arguments.get("ascii", False))
        matrix = bool(arguments.get("matrix", False) and not ascii_only)
        compact = bool(arguments.get("compact", False))
        domain = arguments.get("domain")

        kw = {k: v for k, v in raw_args.items() if k != "chip"}
        chip = REGISTRY[kind].fn(**kw)

        text_out = chip.text(
            ascii=ascii_only, compact=compact, domain=domain, matrix=matrix
        )
        ansi_out = chip.text(
            ascii=ascii_only,
            compact=compact,
            color=True,
            domain=domain,
            theme=theme,
            matrix=matrix,
        )
        md_out = chip.markdown(compact=compact, ascii=ascii_only, matrix=matrix)
        svg_out = chip.svg(theme=theme, domain=domain, standalone=True)
        html_out = chip.html(theme=theme, domain=domain, compact=compact)

        structured: dict[str, Any] = {
            "tool": "mintchip_chip",
            "kind": chip.kind,
            "theme": theme,
            "matrix": matrix,
            "text": text_out,
            "ansi": ansi_out,
            "markdown": md_out,
            "svg": svg_out,
            "html": html_out,
            "alt": chip.alt,
            "facts": list(chip.facts),
            "warnings": list(chip.warnings_for(domain)),
            "spec": chip.to_dict(),
        }
        if fmt == "text":
            primary = text_out
        elif fmt == "ansi":
            primary = ansi_out
        elif fmt == "md":
            primary = md_out
        elif fmt == "svg":
            primary = svg_out or text_out
        elif fmt == "html":
            primary = html_out
        elif fmt == "json":
            primary = chip_output(
                chip, format="json", ascii=ascii_only, compact=compact, theme=theme, matrix=matrix
            )
        else:
            primary = json.dumps(structured, indent=2, ensure_ascii=ascii_only)
        return _tool_result(primary, fmt, structured)

    def _tool_render(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        text = arguments.get("text")
        if not isinstance(text, str):
            raise ChipError(
                "mintchip_render: 'text' must be a string.",
                fix_hint='Pass {"text": "Loss settled at {{spark 1.84 0.96 0.42}}."}.',
            )
        fmt = _normalize_format(str(arguments.get("format", "text")), ("text", "ansi", "md", "html"))
        theme = _normalize_theme(str(arguments.get("theme", "auto")))
        ascii_only = bool(arguments.get("ascii", False))
        matrix = bool(arguments.get("matrix", False) and not ascii_only)
        compact = bool(arguments.get("compact", False))
        fragment = bool(arguments.get("fragment", False))
        title = str(arguments.get("title", "mintchip"))
        check = bool(arguments.get("check", False))

        rendered, found = render_directives(
            text,
            format=fmt,
            ascii=ascii_only,
            compact=compact,
            title=title,
            theme=theme,
            fragment=fragment,
            matrix=matrix,
        )
        warnings = [
            f"{d.where}: {w}" for d in found for w in (d.chip.warnings_for(d.domain) if d.chip else ())
        ]
        check_notes = _lint(text, found) if check else []
        structured: dict[str, Any] = {
            "tool": "mintchip_render",
            "format": fmt,
            "theme": theme,
            "matrix": matrix,
            "chip_count": len(found),
            "rendered": rendered,
            "warnings": warnings,
            "check_notes": check_notes,
        }
        return _tool_result(rendered, fmt, structured)

    def _tool_table(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        rows = arguments.get("rows")
        if not isinstance(rows, list):
            raise ChipError(
                "mintchip_table: 'rows' must be a JSON array of row objects.",
                fix_hint='Pass {"rows": [{"model": "a", "acc": 0.82}]}.',
            )
        fmt = str(arguments.get("format", "text")).strip().lower()
        if fmt != "all":
            fmt = _normalize_format(fmt, ("text", "ansi", "md", "html", "json"))
        theme = _normalize_theme(str(arguments.get("theme", "auto")))
        ascii_only = bool(arguments.get("ascii", False))
        matrix = bool(arguments.get("matrix", False) and not ascii_only)
        width = arguments.get("width", 80)
        fragment = bool(arguments.get("fragment", False))

        tbl = mc.table(
            rows,
            arguments.get("columns"),
            sort=arguments.get("sort"),
            descending=arguments.get("descending"),
            limit=arguments.get("limit"),
            title=arguments.get("title"),
            highlight=arguments.get("highlight"),
            baseline=arguments.get("baseline"),
        )
        text_out = tbl.text(ascii=ascii_only, color=False, width=width, theme=theme, matrix=matrix)
        ansi_out = tbl.text(ascii=ascii_only, color=True, width=width, theme=theme, matrix=matrix)
        md_out = tbl.markdown(ascii=ascii_only, matrix=matrix)
        tbl_html = tbl.html(theme=theme)
        html_out = (
            tbl_html
            if fragment
            else _html_mod._shell(
                tbl.title or "mintchip",
                f'<div class="mc-wide">{tbl_html}</div>',
                _html_scheme(theme),
            )
        )
        structured: dict[str, Any] = {
            "tool": "mintchip_table",
            "theme": theme,
            "matrix": matrix,
            "row_count": len(tbl.rows),
            "columns": [c.key for c in tbl.columns],
            "text": text_out,
            "ansi": ansi_out,
            "markdown": md_out,
            "html": html_out,
            "warnings": list(tbl.warnings),
            "spec": tbl.to_dict(),
        }
        if fmt == "text":
            primary = text_out
        elif fmt == "ansi":
            primary = ansi_out
        elif fmt == "md":
            primary = md_out
        elif fmt == "html":
            primary = html_out
        elif fmt == "json":
            primary = json.dumps(tbl.to_dict(), indent=2, ensure_ascii=ascii_only)
        else:
            primary = json.dumps(structured, indent=2, ensure_ascii=ascii_only)
        return _tool_result(primary, fmt, structured)

    def _tool_from(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        raw_input = arguments.get("input")
        path = arguments.get("path")
        if raw_input is None and path is None:
            raise ChipError(
                "mintchip_from: provide either 'input' (raw text) or 'path' (file path).",
                fix_hint='Pass {"input": "...", "source_format": "auto"} or {"path": "bench.json"}.',
            )
        if raw_input is not None:
            if not isinstance(raw_input, str):
                raise ChipError("mintchip_from: 'input' must be a string.")
            raw = raw_input
        else:
            if not isinstance(path, str):
                raise ChipError("mintchip_from: 'path' must be a string.")
            p = Path(path)
            if not p.is_file():
                raise ChipError(
                    f"mintchip_from: file not found: {path!r}.",
                    fix_hint="Pass an existing file path or raw text via 'input'.",
                )
            raw = p.read_text(encoding="utf-8")

        source_format = str(arguments.get("source_format", "auto"))
        title = arguments.get("title")
        fmt = str(arguments.get("format", "text")).strip().lower()
        if fmt != "all":
            fmt = _normalize_format(fmt, ("text", "ansi", "md", "html", "json"))
        theme = _normalize_theme(str(arguments.get("theme", "auto")))
        ascii_only = bool(arguments.get("ascii", False))
        matrix = bool(arguments.get("matrix", False) and not ascii_only)
        fragment = bool(arguments.get("fragment", False))

        resolved_source = FORMAT_ALIASES.get(
            source_format.strip().lower().replace("_", "-"),
            source_format.strip().lower().replace("_", "-"),
        )
        detected = detect_format(raw) if resolved_source == "auto" else resolved_source
        obj = ingest(raw, fmt=source_format, title=title)

        text_out = render_result(obj, format="text", ascii=ascii_only, theme=theme, matrix=matrix)
        ansi_out = render_result(obj, format="ansi", ascii=ascii_only, theme=theme, matrix=matrix)
        md_out = render_result(obj, format="md", ascii=ascii_only, theme=theme, matrix=matrix)
        html_out = render_result(
            obj, format="html", ascii=ascii_only, fragment=fragment, theme=theme, matrix=matrix
        )
        json_out = render_result(obj, format="json", ascii=ascii_only, theme=theme, matrix=matrix)

        structured: dict[str, Any] = {
            "tool": "mintchip_from",
            "source_format": detected,
            "result_type": "chip" if isinstance(obj, Chip) else "table",
            "theme": theme,
            "matrix": matrix,
            "text": text_out,
            "ansi": ansi_out,
            "markdown": md_out,
            "html": html_out,
            "warnings": list(obj.warnings),
            "spec": obj.to_dict(),
        }
        if fmt == "text":
            primary = text_out
        elif fmt == "ansi":
            primary = ansi_out
        elif fmt == "md":
            primary = md_out
        elif fmt == "html":
            primary = html_out
        elif fmt == "json":
            primary = json_out
        else:
            primary = json.dumps(structured, indent=2, ensure_ascii=ascii_only)
        return _tool_result(primary, fmt, structured)

    def _tool_diff(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        base_arg = arguments.get("base")
        head_arg = arguments.get("head")
        if not isinstance(base_arg, str) or not isinstance(head_arg, str):
            raise ChipError(
                "mintchip_diff: 'base' and 'head' must be strings (benchmark content or file paths).",
                fix_hint='Pass {"base": "base.json", "head": "head.json"}.',
            )
        fail_thr = arguments.get("fail_on_regression")
        if fail_thr is not None:
            if isinstance(fail_thr, bool) or not isinstance(fail_thr, (int, float)) or fail_thr < 0:
                raise ChipError(
                    f"mintchip_diff: fail_on_regression must be >= 0; got {fail_thr!r}.",
                    fix_hint="Pass a non-negative percentage, e.g. 5.",
                )
            fail_thr = float(fail_thr)

        fmt = str(arguments.get("format", "text")).strip().lower()
        if fmt != "all":
            fmt = _normalize_format(fmt, ("text", "ansi", "md", "html", "json"))
        theme = _normalize_theme(str(arguments.get("theme", "auto")))
        ascii_only = bool(arguments.get("ascii", False))
        matrix = bool(arguments.get("matrix", False) and not ascii_only)
        fragment = bool(arguments.get("fragment", False))
        ci_gate = bool(arguments.get("ci_gate", True))
        hib = arguments.get("higher_is_better")
        if hib is not None and not isinstance(hib, bool):
            raise ChipError("mintchip_diff: 'higher_is_better' must be true, false, or null.")
        allow_missing = bool(arguments.get("allow_missing", False))

        base_text, base_src = _maybe_read_file(base_arg)
        head_text, head_src = _maybe_read_file(head_arg)
        base_entries = load_benchmark_entries(base_text, source=base_src)
        head_entries = load_benchmark_entries(head_text, source=head_src)
        res = diff_benchmarks(
            base_entries,
            head_entries,
            higher_is_better=hib,
            fail_on_regression=fail_thr,
            title=arguments.get("title"),
            ci_gate=ci_gate,
            allow_missing=allow_missing,
        )

        text_out = render_diff(res, format="text", ascii=ascii_only, theme=theme, matrix=matrix)
        ansi_out = render_diff(res, format="ansi", ascii=ascii_only, theme=theme, matrix=matrix)
        md_out = render_diff(res, format="md", ascii=ascii_only, theme=theme, matrix=matrix)
        html_out = render_diff(
            res, format="html", ascii=ascii_only, fragment=fragment, theme=theme, matrix=matrix
        )
        json_payload = json.loads(
            render_diff(res, format="json", ascii=ascii_only, theme=theme, matrix=matrix)
        )
        structured: dict[str, Any] = {
            "tool": "mintchip_diff",
            "theme": theme,
            "matrix": matrix,
            "text": text_out,
            "ansi": ansi_out,
            "markdown": md_out,
            "html": html_out,
            **json_payload,
        }
        if fmt == "text":
            primary = text_out
        elif fmt == "ansi":
            primary = ansi_out
        elif fmt == "md":
            primary = md_out
        elif fmt == "html":
            primary = html_out
        elif fmt == "json":
            primary = json.dumps(json_payload, indent=2, ensure_ascii=ascii_only)
        else:
            primary = json.dumps(structured, indent=2, ensure_ascii=ascii_only)
        return _tool_result(primary, fmt, structured)


def _rpc_result(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _rpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


_INLINE_NOTE_FORMATS = frozenset({"text", "ansi", "md"})


def _tool_result(primary: str, fmt: str, structured: Mapping[str, Any]) -> dict[str, Any]:
    """A successful tool result whose ``content`` carries the warnings and check notes too.

    Clients show the model ``content``, not ``structuredContent``, so a distortion warning
    kept only in the latter is never seen. For text, ANSI and Markdown the notes follow the
    output in the same text block; for SVG, HTML, JSON and ``all`` they go in a second text
    block so the primary payload stays valid markup or JSON."""
    blocks = []
    for title, key in (("warnings", "warnings"), ("check notes", "check_notes")):
        items = structured.get(key) or ()
        if items:
            blocks.append(f"{title}:\n" + "\n".join(f"- {w}" for w in items))
    content = [{"type": "text", "text": primary}]
    if blocks:
        extra = "\n\n".join(blocks)
        if fmt in _INLINE_NOTE_FORMATS:
            content[0]["text"] = f"{primary.rstrip(chr(10))}\n\n{extra}"
        else:
            content.append({"type": "text", "text": extra})
    return {"isError": False, "content": content, "structuredContent": dict(structured)}


def _utf8(stream: Any, *, write: bool) -> Any:
    """``stream`` re-wrapped as UTF-8 when it is a byte-backed text stream in another encoding."""
    enc = (getattr(stream, "encoding", None) or "utf-8").lower().replace("-", "").replace("_", "")
    buf = getattr(stream, "buffer", None)
    if enc == "utf8" or buf is None:
        return stream
    if write:
        with contextlib.suppress(OSError, ValueError):
            stream.flush()
        return io.TextIOWrapper(buf, encoding="utf-8", newline="\n", write_through=True)
    return io.TextIOWrapper(buf, encoding="utf-8", errors="replace")


def _tool_error(message: str) -> dict[str, Any]:
    return {
        "isError": True,
        "content": [{"type": "text", "text": message}],
        "structuredContent": {"error": message},
    }


# --------------------------------------------------------------------------- #
# One-command MCP Host Config Installer & Status
# --------------------------------------------------------------------------- #


def _claude_desktop_config_path(home: Path, platform_name: str | None = None) -> Path:
    plat = platform_name or sys.platform
    if plat == "darwin":
        return home / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    if plat.startswith("win"):
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else (home / "AppData" / "Roaming")
        return base / "Claude" / "claude_desktop_config.json"
    return home / ".config" / "Claude" / "claude_desktop_config.json"


def default_mcp_config_paths(
    home: str | Path | None = None,
    *,
    platform_name: str | None = None,
) -> dict[str, Path]:
    """Return standard MCP JSON config file paths for supported agent hosts."""
    home_path = Path(home).expanduser() if home is not None else Path.home()
    return {
        "claude-code": home_path / ".claude.json",
        "claude-desktop": _claude_desktop_config_path(home_path, platform_name=platform_name),
        "cursor": home_path / ".cursor" / "mcp.json",
        "gemini": home_path / ".gemini" / "settings.json",
        "antigravity": home_path / ".gemini" / "antigravity" / "mcp_config.json",
    }


def _normalize_mcp_targets(
    targets: Sequence[str] | None,
    available: Mapping[str, Path],
) -> list[str]:
    if targets is None:
        return list(available.keys())
    expanded: list[str] = []
    for raw in targets:
        for part in str(raw).split(","):
            key = part.strip().lower()
            if not key:
                continue
            if key == "all":
                for k in available:
                    if k not in expanded:
                        expanded.append(k)
                continue
            canonical = _TARGET_ALIASES.get(key, key)
            if canonical not in available:
                valid = ", ".join((*available.keys(), "all"))
                raise ChipError(
                    f"mintchip mcp: unknown target {raw!r}.",
                    fix_hint=f"Use --target with one of: {valid}.",
                )
            if canonical not in expanded:
                expanded.append(canonical)
    return expanded or list(available.keys())


def _resolve_config_paths(config_paths: Mapping[str, str | Path] | None) -> dict[str, Path]:
    if config_paths is None:
        return default_mcp_config_paths()
    return {str(k): Path(v).expanduser() for k, v in config_paths.items()}


def install_mcp_config(
    targets: Sequence[str] | None = None,
    *,
    dry_run: bool = False,
    config_paths: Mapping[str, str | Path] | None = None,
    entry: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Safely merge ``mintchip`` into MCP host configuration JSON files without clobbering."""
    paths = _resolve_config_paths(config_paths)
    chosen = _normalize_mcp_targets(targets, paths)
    server_entry = (
        dict(entry)
        if entry is not None
        else {
            "command": MCP_SERVER_ENTRY["command"],
            "args": list(MCP_SERVER_ENTRY["args"]),
        }
    )

    results: list[dict[str, Any]] = []
    for target in chosen:
        cfg_path = paths[target]
        existed = cfg_path.exists()
        if existed:
            raw_text = cfg_path.read_text(encoding="utf-8").strip()
            if raw_text:
                try:
                    data = json.loads(raw_text)
                except json.JSONDecodeError as exc:
                    raise ChipError(
                        f"mintchip mcp: {cfg_path} contains invalid JSON ({exc}).",
                        fix_hint="Fix the JSON syntax in the host config file and retry.",
                    ) from None
                if not isinstance(data, dict):
                    raise ChipError(
                        f"mintchip mcp: {cfg_path} must contain a top-level JSON object.",
                        fix_hint="Ensure the config file is a JSON object.",
                    )
            else:
                data = {}
        else:
            data = {}

        servers = data.get("mcpServers")
        if servers is None:
            servers = {}
        elif not isinstance(servers, dict):
            raise ChipError(
                f"mintchip mcp: {cfg_path} has a non-object 'mcpServers' key.",
                fix_hint="Fix 'mcpServers' in the host config file to be a JSON object.",
            )

        existing_entry = servers.get("mintchip")
        if existing_entry == server_entry:
            status = "unchanged"
        elif existing_entry is None:
            status = "would_install" if dry_run else "installed"
        else:
            status = "would_update" if dry_run else "updated"

        if not dry_run and status != "unchanged":
            merged_servers = dict(servers)
            merged_servers["mintchip"] = server_entry
            updated = dict(data)
            updated["mcpServers"] = merged_servers
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            cfg_path.write_text(
                json.dumps(updated, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

        results.append(
            {
                "target": target,
                "path": str(cfg_path),
                "existed": existed,
                "status": status,
            }
        )

    return {
        "ok": True,
        "dry_run": dry_run,
        "entry": {"mintchip": server_entry},
        "results": results,
    }


def mcp_status(config_paths: Mapping[str, str | Path] | None = None) -> dict[str, Any]:
    """Inspect MCP host configs and report where ``mintchip`` is configured."""
    paths = _resolve_config_paths(config_paths)
    hosts: dict[str, dict[str, Any]] = {}
    configured_count = 0

    for target, cfg_path in paths.items():
        exists = False
        configured = False
        entry: dict[str, Any] | None = None
        error: str | None = None

        try:
            exists = cfg_path.is_file()
            if exists:
                raw_text = cfg_path.read_text(encoding="utf-8").strip()
                data = json.loads(raw_text) if raw_text else {}
                servers = data.get("mcpServers") if isinstance(data, dict) else None
                if isinstance(servers, dict) and isinstance(servers.get("mintchip"), dict):
                    configured = True
                    entry = dict(servers["mintchip"])
                    configured_count += 1
        except (OSError, json.JSONDecodeError) as exc:
            error = str(exc)

        info: dict[str, Any] = {
            "path": str(cfg_path),
            "exists": exists,
            "configured": configured,
            "entry": entry,
        }
        if error:
            info["error"] = error
        hosts[target] = info

    return {
        "configured_count": configured_count,
        "total_targets": len(hosts),
        "hosts": hosts,
    }


def print_mcp_config() -> dict[str, Any]:
    """Return the canonical ``mcpServers`` JSON config snippet for mintchip."""
    return {
        "mcpServers": {
            "mintchip": {
                "command": MCP_SERVER_ENTRY["command"],
                "args": list(MCP_SERVER_ENTRY["args"]),
            }
        }
    }


def run_stdio_server(stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
    """Instantiate :class:`MCPServer` and serve JSON-RPC 2.0 over stdio."""
    return MCPServer().serve(stdin=stdin, stdout=stdout)


# --------------------------------------------------------------------------- #
# CLI integration (``mintchip mcp``)
# --------------------------------------------------------------------------- #


def add_mcp_parser(sub: Any, formatter_class: Any) -> argparse.ArgumentParser:
    """Register the ``mintchip mcp`` subcommand."""
    p = sub.add_parser(
        "mcp",
        help="Run the zero-dep stdio MCP server, or install/check MCP host configs.",
        description=(
            "Start the pure-stdlib JSON-RPC 2.0 MCP server over stdio (default), or manage\n"
            "MCP host configuration entries for Claude Code, Claude Desktop, Cursor,\n"
            "Gemini CLI, and Antigravity."
        ),
        formatter_class=formatter_class,
    )
    p.add_argument(
        "--install",
        action="store_true",
        help="Register mintchip MCP in Claude Code, Claude Desktop, Cursor, Gemini CLI, and Antigravity.",
    )
    p.add_argument(
        "--target",
        action="append",
        default=None,
        metavar="TARGET",
        help=(
            "Target host(s) for --install (repeatable or comma-separated): "
            "claude-code, claude-desktop, cursor, gemini, antigravity, or all."
        ),
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview --install changes without modifying any files.",
    )
    p.add_argument(
        "--status",
        action="store_true",
        help="Report which MCP hosts currently have mintchip configured.",
    )
    p.add_argument(
        "--print-config",
        action="store_true",
        help="Print the standard mcpServers JSON snippet to stdout and exit.",
    )
    p.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Emit machine-readable JSON for --install or --status.",
    )
    p.set_defaults(func=cmd_mcp, _parser=p)
    return p


def cmd_mcp(args: argparse.Namespace) -> int:
    """Execute ``mintchip mcp``."""
    from .cli import _error, _out

    if args.print_config:
        _out(json.dumps(print_mcp_config(), indent=2, ensure_ascii=False))
        return 0

    if args.status:
        report = mcp_status()
        if args.as_json:
            _out(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            lines = [
                f"mintchip MCP status: {report['configured_count']}/{report['total_targets']} hosts configured"
            ]
            for host, info in report["hosts"].items():
                mark = (
                    "configured"
                    if info["configured"]
                    else ("present (not configured)" if info["exists"] else "not found")
                )
                lines.append(f"  {host:<16} {mark:<25} {info['path']}")
            _out("\n".join(lines))
        return 0

    if args.install:
        try:
            res = install_mcp_config(targets=args.target, dry_run=args.dry_run)
        except ChipError as exc:
            return _error(exc)
        if args.as_json:
            _out(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            prefix = "[dry-run] " if args.dry_run else ""
            lines = [f"{prefix}mintchip MCP configuration:"]
            for item in res["results"]:
                lines.append(f"  {item['target']:<16} {item['status']:<15} {item['path']}")
            _out("\n".join(lines))
        return 0

    return run_stdio_server()
