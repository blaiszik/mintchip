"""Terminal & environment diagnostics for ``mintchip doctor``.

Reports Python version, mintchip version, ``PATH`` readiness, installed agent skills,
optional sister ``mintfig`` availability, stdout encoding/TTY/ANSI color support, and
renders compact Unicode, ANSI, 2×4 dot-matrix, and ASCII probe lines across key chips so
users and agents can verify glyph legibility in their terminal or editor.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import importlib.util
import json
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any

import mintchip as mc

__all__ = [
    "MATRIX_PROBE_KINDS",
    "PROBE_KINDS",
    "add_doctor_parser",
    "cmd_doctor",
    "doctor_report",
    "format_doctor",
]

PROBE_KINDS: tuple[str, ...] = ("spark", "ci", "dist", "bar", "strip")
MATRIX_PROBE_KINDS: tuple[str, ...] = ("spark", "hist", "bullet", "heat")


def _probe_chips() -> list[tuple[str, mc.Chip]]:
    return [
        ("spark", mc.spark([1.84, 1.32, 0.96, 0.62, 0.42], band=(0.38, 0.48))),
        ("ci", mc.ci(0.08, (0.05, 0.11), level=0.95)),
        (
            "dist",
            mc.dist(
                [18.9, 19.4, 19.8, 20.1, 20.3, 20.9, 21.6, 22.8, 47.8],
                threshold=21.0,
                unit="ms",
            ),
        ),
        ("bar", mc.bar(0.82, target=0.9)),
        ("strip", mc.strip([True, True, True, "warn", True, False, True, None])),
    ]


def _matrix_probe_chips() -> list[tuple[str, mc.Chip]]:
    return [
        ("spark", mc.spark([1.84, 1.32, 0.96, 0.74, 0.61, 0.52, 0.46, 0.43, 0.42], band=(0.38, 0.48))),
        ("hist", mc.hist([18, 19, 20, 20, 21, 22, 26, 31], bins=8, unit="ms")),
        ("bullet", mc.bullet(240, 280, ranges=(150, 225, 300), unit="req/s")),
        ("heat", mc.heat([12, 24, 68, 95, 78, 30, 15], unit="ms")),
    ]


def _ansi_color_status(isatty: bool) -> tuple[bool, str]:
    """Determine ANSI color readiness from standard env vars and TTY state."""
    if os.environ.get("NO_COLOR", "") != "":
        return False, "disabled (NO_COLOR is set)"
    if os.environ.get("FORCE_COLOR", "") not in ("", "0"):
        return True, "enabled (FORCE_COLOR is set)"
    term = os.environ.get("TERM", "")
    if term.lower() == "dumb":
        return False, "disabled (TERM=dumb)"
    if isatty:
        return True, f"enabled (TTY, TERM={term or 'unset'})"
    return False, "inactive (stdout is not a TTY; pass --format ansi to force)"


def _detect_installed_skills(
    home: Path | None = None,
    cwd: Path | None = None,
) -> list[dict[str, str]]:
    """Detect installed mintchip skills or instruction snippets in global and local locations."""
    home_path = home if home is not None else Path.home()
    cwd_path = cwd if cwd is not None else Path.cwd()
    candidates: tuple[tuple[str, str, Path, bool], ...] = (
        ("claude", "global", home_path / ".claude" / "skills" / "mintchip" / "SKILL.md", False),
        (
            "antigravity",
            "global",
            home_path / ".gemini" / "config" / "skills" / "mintchip" / "SKILL.md",
            False,
        ),
        ("gemini", "global", home_path / ".gemini" / "skills" / "mintchip" / "SKILL.md", False),
        ("cursor", "global", home_path / ".cursor" / "rules" / "mintchip.mdc", False),
        ("codex", "global", home_path / ".codex" / "skills" / "mintchip" / "SKILL.md", False),
        ("claude", "local", cwd_path / ".claude" / "skills" / "mintchip" / "SKILL.md", False),
        ("antigravity", "local", cwd_path / ".agents" / "skills" / "mintchip" / "SKILL.md", False),
        ("gemini", "local", cwd_path / ".gemini" / "skills" / "mintchip" / "SKILL.md", False),
        ("cursor", "local", cwd_path / ".cursor" / "rules" / "mintchip.mdc", False),
        ("codex", "local", cwd_path / ".codex" / "skills" / "mintchip" / "SKILL.md", False),
        ("agents-md", "local", cwd_path / "AGENTS.md", True),
        ("claude-md", "local", cwd_path / "CLAUDE.md", True),
    )
    found: list[dict[str, str]] = []
    for target, scope, path, check_marker in candidates:
        try:
            if not path.is_file():
                continue
            if check_marker:
                text = path.read_text(encoding="utf-8", errors="ignore")
                if "<!-- mintchip:start -->" not in text:
                    continue
        except OSError:
            continue
        found.append({"target": target, "scope": scope, "path": str(path)})
    return found


def _detect_mintfig() -> dict[str, Any]:
    """Check whether the optional companion ``mintfig`` package is installed without importing it."""
    spec = importlib.util.find_spec("mintfig")
    if spec is None:
        return {
            "installed": False,
            "version": None,
            "hint": "pip install mintfig (for multi-panel plots, Matplotlib auditing & journal plates)",
        }
    try:
        version: str | None = importlib.metadata.version("mintfig")
    except importlib.metadata.PackageNotFoundError:
        version = None
    return {
        "installed": True,
        "version": version,
        "hint": None,
    }


def doctor_report(
    *,
    home: str | Path | None = None,
    cwd: str | Path | None = None,
) -> dict[str, Any]:
    """Collect environment details and Unicode/ANSI/matrix/ASCII chip probe lines."""
    encoding = getattr(sys.stdout, "encoding", None) or "unknown"
    isatty_fn = getattr(sys.stdout, "isatty", None)
    isatty = bool(isatty_fn()) if callable(isatty_fn) else False
    unicode_ok = encoding.lower().replace("_", "-").startswith("utf")
    ansi_ok, ansi_reason = _ansi_color_status(isatty)

    cli_path = shutil.which("mintchip")
    home_path = Path(home).expanduser() if home is not None else Path.home()
    cwd_path = Path(cwd).expanduser() if cwd is not None else Path.cwd()
    installed_skills = _detect_installed_skills(home=home_path, cwd=cwd_path)
    mintfig_info = _detect_mintfig()

    probes: list[dict[str, str]] = []
    for kind, chip in _probe_chips():
        probes.append(
            {
                "kind": kind,
                "unicode": chip.text(ascii=False, compact=True, color=False),
                "ansi": chip.text(ascii=False, compact=True, color=True),
                "matrix": chip.text(ascii=False, compact=True, color=False, matrix=True),
                "ascii": chip.text(ascii=True, compact=True, color=False),
            }
        )

    matrix_probes: list[dict[str, str]] = []
    for kind, chip in _matrix_probe_chips():
        matrix_probes.append(
            {
                "kind": kind,
                "matrix": chip.text(ascii=False, compact=True, color=False, matrix=True),
                "ansi": chip.text(
                    ascii=False, compact=True, color=True, theme="mint_dark", matrix=True
                ),
                "ascii": chip.text(ascii=True, compact=True, color=False),
            }
        )

    return {
        "mintchip": mc.__version__,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cli": {
            "on_path": cli_path is not None,
            "path": cli_path,
            "hint": None
            if cli_path is not None
            else "uv tool install mintchip (or invoke via uvx mintchip)",
        },
        "skills": {
            "installed": installed_skills,
            "hint": None if installed_skills else "mintchip skill --install --global",
        },
        "mintfig": mintfig_info,
        "stdout": {
            "encoding": encoding,
            "isatty": isatty,
            "unicode": unicode_ok,
            "ansi_color": ansi_ok,
            "ansi_reason": ansi_reason,
            "term": os.environ.get("TERM", ""),
            "no_color": os.environ.get("NO_COLOR", "") != "",
        },
        "probes": probes,
        "matrix_probes": matrix_probes,
    }


def format_doctor(report: dict[str, Any], *, ascii: bool = False) -> str:
    """Format a :func:`doctor_report` dictionary for human/agent terminal display."""
    out = report["stdout"]
    cli_info = report.get("cli", {})
    skills_info = report.get("skills", {})
    mintfig_info = report.get("mintfig", {})

    rule = "-" * 64 if ascii else "─" * 64
    cli_str = (
        f"yes ({cli_info['path']})"
        if cli_info.get("on_path")
        else f"no ({cli_info.get('hint') or 'install with uv tool install mintchip'})"
    )
    installed = skills_info.get("installed") or []
    if installed:
        summary = ", ".join(f"{item['target']} ({item['scope']})" for item in installed)
        skills_str = f"{len(installed)} installed ({summary})"
    else:
        skills_str = f"none ({skills_info.get('hint') or 'mintchip skill --install --global'})"

    if mintfig_info.get("installed"):
        ver = mintfig_info.get("version")
        mintfig_str = f"yes ({ver})" if ver else "yes"
    else:
        mintfig_str = f"no ({mintfig_info.get('hint') or 'pip install mintfig'})"

    lines = [
        f"mintchip doctor (mintchip {report['mintchip']})",
        rule,
        f"  Python          : {report['python']}",
        f"  mintchip        : {report['mintchip']}",
        f"  CLI on PATH     : {cli_str}",
        f"  Agent skills    : {skills_str}",
        f"  Sister mintfig  : {mintfig_str}",
        f"  stdout encoding : {out['encoding']} ({'UTF ok' if out['unicode'] else 'non-UTF; use --ascii'})",
        f"  stdout TTY      : {'yes' if out['isatty'] else 'no'}",
        f"  ANSI color      : {out['ansi_reason']}",
        "",
        "Glyph probes (verify sparkline blocks, whiskers, histogram, bars, and strip cells):",
    ]
    kind_w = max(len(p["kind"]) for p in report["probes"])
    for probe in report["probes"]:
        k = f"{probe['kind']:<{kind_w}}"
        if ascii:
            lines.append(f"  {k}  ascii   {probe['ascii']}")
        else:
            lines.append(f"  {k}  uni     {probe['unicode']}")
            lines.append(f"  {' ' * kind_w}  ansi    {probe['ansi']}")
            if probe.get("matrix") and probe["matrix"] != probe["unicode"]:
                lines.append(f"  {' ' * kind_w}  matrix  {probe['matrix']}")
            lines.append(f"  {' ' * kind_w}  ascii   {probe['ascii']}")

    matrix_probes = report.get("matrix_probes") or []
    if matrix_probes:
        lines.append("")
        lines.append("Matrix (2x4 dot-matrix) probes (--matrix --theme mint_dark):")
        mk_w = max(len(p["kind"]) for p in matrix_probes)
        for probe in matrix_probes:
            k = f"{probe['kind']:<{mk_w}}"
            if ascii:
                lines.append(f"  {k}  ascii   {probe['ascii']}")
            else:
                lines.append(f"  {k}  matrix  {probe['matrix']}")
                lines.append(f"  {' ' * mk_w}  ansi    {probe['ansi']}")
    return "\n".join(lines)


def add_doctor_parser(sub: Any, formatter_class: Any) -> argparse.ArgumentParser:
    """Register the ``mintchip doctor`` subcommand."""
    p = sub.add_parser(
        "doctor",
        help="Check Python/PATH/skills/mintfig/TTY/UTF-8/ANSI readiness and glyph probes.",
        description=(
            "Report Python version, mintchip version, PATH readiness, installed agent skills,\n"
            "optional sister mintfig availability, stdout encoding/TTY/ANSI status, and render\n"
            "Unicode, ANSI, 2x4 dot-matrix, and ASCII probe lines across key chips."
        ),
        formatter_class=formatter_class,
    )
    p.add_argument("--json", dest="as_json", action="store_true", help="Print report as JSON.")
    p.add_argument("--ascii", action="store_true", help="ASCII-only probe output.")
    p.set_defaults(func=cmd_doctor, _parser=p)
    return p


def cmd_doctor(args: argparse.Namespace) -> int:
    """Execute ``mintchip doctor``."""
    from .cli import _out

    report = doctor_report()
    if args.as_json:
        _out(json.dumps(report, indent=2, ensure_ascii=args.ascii))
    else:
        _out(format_doctor(report, ascii=args.ascii))
    return 0
