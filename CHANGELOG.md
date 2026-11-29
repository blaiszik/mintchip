# Changelog

All notable changes to `mintchip` are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) once 1.0 is reached.

## [0.2.4] - 2026-11-28

### Fixed
- **`mintchip diff` correctness:** A change from a base of `0` now classifies by delta sign (`pct_defined=False`, JSON `null`) and counts toward `--fail-on-regression` instead of reporting "unchanged". Benchmarks present in `BASE` but missing from `HEAD` now fail the regression gate unless `--allow-missing` is passed. `diff_benchmarks()` accepts either file paths or raw text.
- **Fail-loud `mintchip table`:** A column key absent from every row now raises a clear error with a did-you-mean suggestion instead of rendering a blank column of `—`. Unmatched `--highlight` / `--baseline` names warn, and `[estimate, lo, hi]` triples are inferred as `ci` rather than a sparkline headlined by the upper bound.
- **MCP server robustness:** Warnings now appear in `content` text (not only `structuredContent`), stdio uses UTF-8 cleanly on non-UTF-8 hosts, and per-request exceptions no longer terminate the MCP session.

### Changed
- **Clearer `share` text & chip styling:** `share` names its parts in default text output (`code 62·docs 28·tests 10%`; `--compact` keeps numbers only), `ci` joins its zero tick to the interval with a subtle axis, `spark` target bands render as a tinted region, highlighted table rows keep glyph shapes unbolded, low heat-ramp values remain visible, and gallery terminal SVGs draw Braille dots as circles.
- **Docs & gallery:** Verified Claude Code plugin install commands, generated and tested the README Python session block, and regenerated the live gallery.

## [0.2.3] - 2026-11-28

### Added
- **Zero-dependency native stdio MCP server (`mintchip mcp`) & agent extensions:** Pure-stdlib JSON-RPC 2.0 MCP server exposing 5 schema-backed tools (`mintchip_chip`, `mintchip_render`, `mintchip_table`, `mintchip_from`, `mintchip_diff`), plus `mintchip mcp --install/--status/--print-config/--dry-run/--json`, Claude Code plugin (`.claude-plugin/marketplace.json`, `plugins/claude-code/`), and Gemini CLI / Antigravity extension (`gemini-extension.json`, `GEMINI.md`).
- **First-class `theme=` on `Chip.text()` and `Table.text()`:** Pass `theme="mint_dark"` (or any `Theme`) directly alongside `color=True` without importing private helpers.
- **Natural ingestor aliases & `--json` shorthand:** `mintchip from` now accepts `pytest-benchmark`, `git`, `go`, `cargo`, `actions`, and `trace` aliases; `--json` shorthand (`--format json`) works across chip subcommands, `table`, `from`, and `diff`.
- **HTML `mint` / `mint_dark` CSS schemes:** Added `[data-mc-scheme="mint"]` and `[data-mc-scheme="mint_dark"]` rules to `mintchip.css()` matching `THEMES["mint"]` and `THEMES["mint_dark"]`.
- **Upgraded `mintchip doctor`:** Added 2×4 dot-matrix probes, `PATH` verification, installed agent skill checks, and optional companion `mintfig` availability reporting.

### Changed
- **Unified `--matrix` / `matrix=` naming:** Renamed `--braille` / `braille=` / `braille_mode` to `--matrix` / `matrix=` / `matrix_mode` across the CLI, Python API, and docs for cross-package consistency with `mintfig`.
- **Fixed `heat --matrix` visual identity:** Replaced bottom-aligned bar-height masks with uniform full-height 2×4 dot-density stipple patterns paired with 24-bit color ramps, keeping `heat` visually distinct from `spark` and `hist`.
- **Distinct `bullet` catalog example:** Updated `bullet`'s registered example (`240 req/s` vs `280 req/s` target on `(150, 225, 300)` ranges) so `bar` and `bullet` are clearly distinct in catalogs and docs.
- **Hardened agent guide & snippet:** Updated `mintchip guide --agents` (< 900 chars) with negative-trigger guardrails, `mintchip from auto`, and `mintchip diff`, and updated PyPI classifier to `4 - Beta`.

## [0.2.2] - 2026-11-27

### Added
- **Optional 2×4 inline Braille rendering (`braille=True` / `--braille`):** High-resolution Braille glyphs for `spark`, `hist`, `bullet`, and `heat` across `Chip.text()`, `Table.text()`, and every `mintchip` CLI command (cleanly overridden by `--ascii`; default `braille=False` unchanged).
- **CLI `--theme` flag & 24-bit ANSI mint palette:** Pass `--theme auto|light|dark|mono|mint|mint_dark` across `render`, `table`, `diff`, `from`, and chip subcommands, emitting crisp 24-bit ANSI true-color ramps in `--format ansi`.
- Synced `skills/mintchip/SKILL.md`, `llms.txt`, and `README.md`.

## [0.2.1] - 2026-11-27

### Added
- **Zero-yellow mint themes (`mint` and `mint_dark`):** All ink/accent/good/bad/warn roles pass WCAG AA ≥ 4.5:1 contrast on `#FFFFFF` and `#14181F`, with automatic `data-mc-scheme` support in `mintchip.document()` and `Table.save()`.
- **4 new zero-dependency inline micro-graphic chips:**
  - `mintchip.bullet(value, target, ranges=...)`: Stephen Few inline bullet graph with qualitative bands, actual bar, and target tick.
  - `mintchip.heat(values, ...)`: single-row word-sized heatmap strip with graduated intensity slots.
  - `mintchip.hist(samples, bins=..., reference=...)`: miniature inline histogram with modal-bin highlight and skew/bimodality facts.
  - `mintchip.status(passed, failed=0, skipped=0)`: stacked CI pass/fail/skip bar preserving visible failure slivers even at 1/1,000.
- Updated `README.md`, `gallery/README.md`, `skills/mintchip/SKILL.md`, `llms.txt`, and golden tests.

## [0.2.0] - 2026-11-27

### Added
- **Bare word-sized graphics and 14-kind registry:**
  - Separated chip data records (`Chip`) from rendering (`chip.text()`, `chip.markdown()`, `chip.svg()`, `chip.html()`, `chip.save()`, `chip.to_dict()` / `Chip.from_dict()`).
  - 14 registered kinds (`num`, `spark`, `ci`, `dist`, `bar`, `gauge`, `delta`, `strip`, `share`, `ratio`, `timeline`, `rank`, `waterfall`, `funnel`) with 1em SVG height, automatic light/dark theming, and a single unified text/ASCII/ANSI grammar.
- **Shared-scale tables (`mintchip table` / `mc.table`):**
  - Small-multiple tables with automatic shared column scales (forest plots, aligned bars, sparklines, strips) in terminal text, ANSI, Markdown, HTML, and JSON, plus row sorting, highlighting, and baseline separators.
- **One-command CLI (`mintchip`):**
  - Subcommand per chip kind, `mintchip render` for prose with `{{kind ...}}` directives (skipping Markdown fenced and inline code spans), `mintchip table`, `mintchip guide`, `mintchip schema`, `mintchip catalog`, `mintchip doctor`, and `mintchip skill`.
  - `-V` / `--version`, `-o` / `--out FILE`, unified `--format html` (with `--fragment` for embeddable markup), and `--format md` / `markdown` with pure-ASCII support.
- **Zero-dependency developer tool ingestors & benchmark diffing (`mintchip from`, `mintchip diff`):**
  - Built-in parsers for `git-diff`, `hyperfine`, `junit`, `pytest-benchmark`, `go-bench`, `cargo-bench`, `github-actions`, `k6`, `esbuild`, and `chrome-trace`.
  - `mintchip diff BASE HEAD` with shared-scale delta + 95% CI tables, CI-overlap noise gating, `--fail-on-regression PCT`, and missing-benchmark warnings.
- **Agent skills & evaluation:**
  - `mintchip skill --install --global` supporting Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Antigravity, `AGENTS.md`, and `CLAUDE.md`.
  - Generated `skills/mintchip/SKILL.md` and `llms.txt` synced from `mintchip guide --write .`, plus trigger evaluation suite in `evals/trigger_eval/`.
- **CI/CD, typing, and GitHub integrations:**
  - PEP 561 `py.typed` marker included in wheels.
  - Cross-platform CI matrix (Linux/macOS/Windows across Python 3.10, 3.12, 3.13) with isolated wheel install smoke test.
  - Reusable composite GitHub Action at `.github/actions/mintchip-diff/action.yml` for PR benchmark diffs.
  - GitHub Pages workflow publishing the live interactive gallery (`gallery/output/index.html` and `baseline.html`).
  - Static light/dark SVG pairs and absolute raw GitHub URLs in `README.md` so PyPI and GitHub both render cleanly in light and dark modes.

### Changed (Breaking)
- Rebuilt `mintchip` from v0.1.0's 17 pill-styled chips to 14 bare, 1em word-sized chips (`evidence` and `scatter` removed; `dual_spark` and `quantiles` merged into `spark` and `dist`; `num` added).
- Removed presentation parameters (`width`, `height`, `style`, `palette`, `accent`, `expand`) from chip constructors; theme, accent, width, and domain are now render-time arguments.
- Trimmed generated `gallery/output/` assets from the PyPI source distribution (`sdist`) to keep downloads compact.

## [0.1.0] - 2026-11-25

### Added
- Initial zero-dependency prototype with 17 inline graphic chips, basic CLI (`catalog`, `demo`), test suite, and visual gallery.
