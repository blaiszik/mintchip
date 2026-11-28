"""Parity tests for Claude Code plugin, Gemini extension, SKILL.md sync, and version consistency."""

from __future__ import annotations

import json
import re
from pathlib import Path

import mintchip as mc

REPO_ROOT = Path(__file__).resolve().parents[1]


def _pyproject_version() -> str:
    text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, flags=re.MULTILINE)
    assert match is not None, "Could not find project version in pyproject.toml"
    return match.group(1)


def test_version_and_classifier_in_pyproject_and_package() -> None:
    expected = _pyproject_version()
    assert expected == mc.__version__
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"Development Status :: 4 - Beta"' in pyproject
    assert not (REPO_ROOT / "PLAN.md").exists()


def test_gemini_extension_manifest_and_gemini_md() -> None:
    ext_path = REPO_ROOT / "gemini-extension.json"
    assert ext_path.is_file()
    data = json.loads(ext_path.read_text(encoding="utf-8"))

    assert data["name"] == "mintchip"
    assert data["version"] == _pyproject_version()
    assert isinstance(data["description"], str) and len(data["description"].strip()) >= 20
    assert data["contextFileName"] == "GEMINI.md"
    assert data["mcpServers"]["mintchip"] == {"command": "uvx", "args": ["mintchip", "mcp"]}

    gemini_md = REPO_ROOT / data["contextFileName"]
    assert gemini_md.is_file()
    text = gemini_md.read_text(encoding="utf-8")
    for tool_name in (
        "mintchip_chip",
        "mintchip_render",
        "mintchip_table",
        "mintchip_from",
        "mintchip_diff",
    ):
        assert tool_name in text, f"Missing MCP tool {tool_name} in GEMINI.md"
    assert "--matrix" in text and "--braille" not in text


def test_claude_code_plugin_manifests_and_mcp_config() -> None:
    expected = _pyproject_version()
    marketplace = json.loads(
        (REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8")
    )
    plugin = json.loads(
        (REPO_ROOT / "plugins" / "claude-code" / ".claude-plugin" / "plugin.json").read_text(
            encoding="utf-8"
        )
    )
    mcp_cfg = json.loads(
        (REPO_ROOT / "plugins" / "claude-code" / ".mcp.json").read_text(encoding="utf-8")
    )

    assert marketplace["name"] == "mintchip"
    assert marketplace["metadata"]["version"] == expected
    assert marketplace["plugins"][0]["version"] == expected
    assert marketplace["plugins"][0]["source"] == "./plugins/claude-code"

    assert plugin["name"] == "mintchip"
    assert plugin["version"] == expected
    assert plugin["skills"] == "./skills/"

    assert mcp_cfg["mcpServers"]["mintchip"] == {"command": "uvx", "args": ["mintchip", "mcp"]}
    assert (REPO_ROOT / "plugins" / "claude-code" / "README.md").is_file()


def test_claude_plugin_skill_md_byte_identical_to_root_skill_md() -> None:
    root_skill = REPO_ROOT / "skills" / "mintchip" / "SKILL.md"
    plugin_skill = REPO_ROOT / "plugins" / "claude-code" / "skills" / "mintchip" / "SKILL.md"
    assert root_skill.is_file()
    assert plugin_skill.is_file()
    assert root_skill.read_bytes() == plugin_skill.read_bytes(), (
        "plugins/claude-code/skills/mintchip/SKILL.md differs from skills/mintchip/SKILL.md"
    )
