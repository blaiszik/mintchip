# mintchip Plugin for Claude Code

Teaches Claude Code how to turn numbers with shape into zero-dependency word-sized graphics (sparklines, confidence intervals, before/after deltas, pass/fail strips, bullet targets, heatmaps, histograms, and shared-scale tables) and wires the native `mintchip mcp` stdio server via `uvx`.

## Prerequisites

No installation is required when `uvx` is available (`.mcp.json` runs `uvx mintchip mcp` automatically). To also use the CLI directly in bash:

```bash
uv tool install mintchip
# or: pip install mintchip
```

## 1-Command Installation

Install directly from the repository marketplace (`.claude-plugin/marketplace.json`):

```bash
claude plugin install mintchip --marketplace https://github.com/blaiszik/mintchip.git
```

Or, inside Claude Code:

```text
/plugin marketplace add blaiszik/mintchip
/plugin install mintchip@mintchip
```

Or load directly from a local checkout:

```bash
claude --plugin-dir ./plugins/claude-code
```

Alternatively, install the global skill and MCP server entry via the CLI:

```bash
mintchip skill --install --global
mintchip mcp --install --target claude-code
```

## What Is Included

| Component | Path | Purpose |
| :--- | :--- | :--- |
| Agent skill | `skills/mintchip/SKILL.md` | Teaches all 18 chips, `{{kind ...}}` prose directives, `mintchip table`, `mintchip from auto`, `mintchip diff`, and escalation to `mintfig`. |
| Native stdio MCP server | `.mcp.json` | Registers `uvx mintchip mcp`, exposing 5 zero-dep tools (`mintchip_chip`, `mintchip_render`, `mintchip_table`, `mintchip_from`, `mintchip_diff`). |
