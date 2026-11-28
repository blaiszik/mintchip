# mintchip — Word-Sized Graphics for Agent Reports

Use `mintchip` whenever you report numbers that have a shape (trends, confidence intervals, before/after deltas, pass/fail runs, targets, distributions, shares, or 3+ comparable rows in a table) across terminal, Markdown, PR, or HTML surfaces.

## When to Use — and When to Skip

- **Skip completely** for routine code edits, bug fixes, refactoring, stack traces, configs, or **1–3 bare scalars with no shape** (write plain prose like `0.82`).
- **Use `mintchip`** for inline word-sized chips (`spark`, `ci`, `delta`, `dist`, `bar`, `bullet`, `heat`, `hist`, `status`, `strip`, `share`, `gauge`, `timeline`, `rank`, `ratio`, `waterfall`, `funnel`, `num`), shared-scale terminal/Markdown tables, SWE tool pipes (`mintchip from auto`), and CI benchmark diffs (`mintchip diff`).
- **Escalate to `mintfig`** when you need multi-panel figures, 2D relationships, Matplotlib script/notebook auditing (`mint.check`), interactive MCP App charts, or publication-ready journal plates.

## Native MCP Tools (`uvx mintchip mcp`)

This extension registers the zero-dependency `mintchip` stdio MCP server exposing 5 tools:

- **`mintchip_chip`** — Render one chip in `text`, 24-bit `ansi`, `md`, `svg`, `html`, `json`, or `all` (supports `matrix: true` for 2×4 dot-matrix glyphs and `theme: "mint" | "mint_dark"`).
- **`mintchip_render`** — Replace `{{kind ...}}` directives in prose while leaving fenced code blocks and inline code spans untouched.
- **`mintchip_table`** — Render 3+ comparable rows as a shared-scale small-multiple table (`matrix`, `theme`, `sort`, `highlight`, `baseline`).
- **`mintchip_from`** — Ingest SWE tool outputs (`auto`, `git-diff`, `hyperfine`, `pytest-bench` / `pytest-benchmark`, `go-bench`, `cargo-bench`, `junit`, `github-actions`, `k6`, `esbuild`, `chrome-trace`).
- **`mintchip_diff`** — Compare baseline and candidate benchmark runs with shared-scale deltas, 95% CI overlap noise gating, and `fail_on_regression` thresholds.

## CLI Quick Reference

- `mintchip spark 1.84 1.32 0.96 0.42 --matrix --format ansi --theme mint_dark` — 2×4 dot-matrix sparkline in 24-bit ANSI.
- `mintchip render report.md --format md` — render inline `{{kind ...}}` directives for PR comments or Markdown.
- `mintchip table results.json --col model --col acc:bar --col lift:ci --matrix` — shared-scale table.
- `git diff --numstat | mintchip from auto` / `mintchip from pytest-benchmark bench.json --json` — direct SWE tool ingestion.
- `mintchip diff base.json head.json --fail-on-regression 5` — CI regression gate.
- `mintchip doctor` — check `PATH`, agent skills, optional `mintfig`, and Unicode/ANSI/matrix glyph probes.

## Quality Rules

1. **Number first:** Every chip prints its number before its glyph so prose reads cleanly even without graphics.
2. **Respect density:** Keep 1–2 chips per sentence; move 3+ comparable rows into a shared-scale table.
3. **Never fabricate uncertainty:** Only draw intervals or CI gates from real bounds or samples.
