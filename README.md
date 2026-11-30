# mintchip

**Turn walls of agent numbers into crisp, scannable prose — with zero dependencies.**

![One command, every surface: an agent's wall of numbers becomes inline chips and a shared-scale table in the terminal, Markdown and HTML, and a clipped outlier is marked in the chip and named on stderr](https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/opener.gif)

<!-- BEGIN mintchip:showcase -->
<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/catalog_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/catalog_light.svg"><img alt="The 18 mintchip chips at 1×, each under its name" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/catalog_light.svg" width="100%"></picture>
</p>
<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/pairs/tests_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/pairs/tests_light.svg"><img alt="A test run, rendered as HTML" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/pairs/tests_light.svg" width="49%"></picture>
  <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/pairs/experiment_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/pairs/experiment_light.svg"><img alt="An experiment summary, rendered as HTML" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/pairs/experiment_light.svg" width="49%"></picture>
</p>
<p align="center"><sub>All 18 chips at 1×, then a test run and an experiment summary rendered as HTML: chips inside the sentence, one shared scale down each table column.</sub></p>
<!-- END mintchip:showcase -->

[Install](#install) · [Commands](#three-commands) · [SWE Pipes & Terminal Matrix](#swe-pipes-ci-benchmark-diffs--24-bit-terminal-matrix) · [18 Chips](#pick-a-chip-by-what-you-have) · [MCP & Agents](#for-agents) · [Python & Notebooks](#python) · [Live Gallery](https://blaiszik.github.io/mintchip/)

**Make every number readable at a glance.** The best agent updates, terminal runs, and pull
requests let you spot a trend, a confidence interval, or a single outlier in a heartbeat — right
inside the sentence, with no walls of decimals to decode. Inspired by Tufte's sparklines,
`mintchip` tucks word-sized graphics directly beside each number across plain Unicode/ASCII text,
24-bit terminal dot-matrix (`--matrix`), Markdown, SVG, and zero-JS popover HTML, using only the
Python standard library (<15 ms startup).

<!-- BEGIN mintchip:hero -->
**Before**: the report as an agent usually writes it.

```text
The ablation finished (5 seeds, 8k steps each). Retrieval did best: validation
loss went from 1.84 to 1.32, 0.96, 0.74, 0.61, 0.52, 0.46, 0.43 and finally
0.42, which is inside the 0.38–0.48 target band, and accuracy reached 0.82, a
lift of +0.08 over the baseline (95% CI +0.05 to +0.11). The reranker reached
0.79 accuracy (+0.05, 95% CI +0.02 to +0.08) with a final validation loss of
0.51. Warmup reached 0.75 (+0.01, 95% CI −0.02 to +0.04), so its effect is not
distinguishable from zero; its validation loss ended at 0.70. The baseline
reached 0.74 accuracy and a final validation loss of 0.78.
```

**After**: the same report with two chips and one table, rendered as HTML (`--format html`) in your
light or dark theme,

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/pairs/experiment_dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/pairs/experiment_light.svg">
  <img alt="An experiment summary, rendered as HTML" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/pairs/experiment_light.svg">
</picture>

and as it prints in a terminal:

```text
The ablation finished (5 seeds, 8k steps). Retrieval wins: val loss settled at
0.42 (range 0.42 to 1.84) █▆▄▃▂▂▁▁▁, inside the target band, and accuracy rose
by +0.08 (95% CI +0.05 to +0.11) [·│···├─●─┤·]. Warmup's interval crosses zero,
so drop it.

variant    accuracy  lift, 95% CI         val loss
                           −0.03   +0.13
────────────────────────────────────────────────────────
retrieval      0.82  +0.08 [··│··├─●─┤·]  0.42 █▅▄▃▂▁▁▁▁
reranker       0.79  +0.05 [··│├─●─┤···]  0.51 █▆▄▃▂▂▂▁▁
warmup         0.75  +0.01 [·├┼○┤······]  0.70 █▆▅▄▃▃▃▂▂
baseline       0.74   —                   0.78 █▇▆▅▄▃▃▃▃
```

<details><summary>The two commands that wrote it</summary>

```text
$ cat message.txt
The ablation finished (5 seeds, 8k steps). Retrieval wins: val loss settled at {{spark 1.84 1.32 0.96 0.74 0.61 0.52 0.46 0.43 0.42 band=0.38:0.48}}, inside the target band, and accuracy rose by {{ci 0.08 0.05:0.11 level=0.95}}. Warmup's interval crosses zero, so drop it.
$ mintchip render message.txt
The ablation finished (5 seeds, 8k steps). Retrieval wins: val loss settled at 0.42 (range 0.42 to 1.84) █▆▄▃▂▂▁▁▁, inside the target band, and accuracy rose by +0.08 (95% CI +0.05 to +0.11) [·│···├─●─┤·]. Warmup's interval crosses zero, so drop it.

$ cat runs.json
[
{"variant": "retrieval", "acc": 0.82, "lift": [0.08, 0.05, 0.11], "loss": [1.84, 1.32, 0.96, 0.74, 0.61, 0.52, 0.46, 0.43, 0.42]},
{"variant": "reranker", "acc": 0.79, "lift": [0.05, 0.02, 0.08], "loss": [1.86, 1.41, 1.05, 0.83, 0.69, 0.6, 0.55, 0.52, 0.51]},
{"variant": "warmup", "acc": 0.75, "lift": [0.01, -0.02, 0.04], "loss": [1.8, 1.52, 1.25, 1.04, 0.9, 0.81, 0.75, 0.72, 0.7]},
{"variant": "baseline", "acc": 0.74, "lift": null, "loss": [1.85, 1.6, 1.36, 1.15, 0.99, 0.89, 0.83, 0.8, 0.78]}
]
$ mintchip table runs.json --col variant --col acc:num:accuracy --col 'lift:ci:lift, 95% CI' \
    --col 'loss:spark:val loss' --set lift.level=0.95
variant    accuracy  lift, 95% CI         val loss
                           −0.03   +0.13
────────────────────────────────────────────────────────
retrieval      0.82  +0.08 [··│··├─●─┤·]  0.42 █▅▄▃▂▁▁▁▁
reranker       0.79  +0.05 [··│├─●─┤···]  0.51 █▆▄▃▂▂▂▁▁
warmup         0.75  +0.01 [·├┼○┤······]  0.70 █▆▅▄▃▃▃▂▂
baseline       0.74   —                   0.78 █▇▆▅▄▃▃▃▃
```

</details>
<!-- END mintchip:hero -->

## Install

```bash
uv tool install mintchip            # isolated global CLI (recommended)
# or: pip install mintchip
# or run once with no install: uvx mintchip guide

mintchip skill --install --global   # auto-detects Claude Code, Codex, Cursor, Gemini, Copilot, Antigravity
mintchip mcp --install              # registers the zero-dep `uvx mintchip mcp` stdio server
# or install via plugin / extension:
claude plugin install mintchip --marketplace https://github.com/blaiszik/mintchip.git
# or inside Claude Code: /plugin marketplace add blaiszik/mintchip, then /plugin install mintchip@mintchip
gemini extensions install https://github.com/blaiszik/mintchip
```

Python 3.10 or later, zero dependencies. It installs one command, `mintchip`.

## Three commands

<!-- BEGIN mintchip:commands -->
**One chip.** Values fill the chip's slots in order; options are `--name value`.

```text
$ mintchip spark 1.84 1.32 0.96 0.74 0.61 0.52 0.46 0.43 0.42 --band 0.38:0.48
0.42 (range 0.42 to 1.84) █▆▄▃▂▂▁▁▁
```

**A message.** `render` replaces each `{{kind …}}` directive in the prose with its chip. The tokens
are the ones the command line takes, with options as `name=value`.

```text
$ mintchip render - <<'EOF'
Val loss settled at {{spark 1.84 1.32 0.96 0.74 0.61 0.52 0.46 0.43 0.42 band=0.38:0.48}}, and retrieval lifted accuracy by {{ci 0.08 0.05:0.11 level=0.95}}.
EOF
Val loss settled at 0.42 (range 0.42 to 1.84) █▆▄▃▂▂▁▁▁, and retrieval lifted accuracy by +0.08 (95% CI +0.05 to +0.11) [·│···├─●─┤·].
```

**A table.** Three or more comparable things go in a table, and each chip column shares one scale:
the `ci` column below is a forest plot with one zero line.

```text
$ mintchip table - --col variant --col acc:num:accuracy --col 'lift:ci:lift, 95% CI' \
    --set lift.level=0.95 <<'EOF'
[
{"variant": "retrieval", "acc": 0.82, "lift": [0.08, 0.05, 0.11]},
{"variant": "reranker", "acc": 0.79, "lift": [0.05, 0.02, 0.08]},
{"variant": "warmup", "acc": 0.75, "lift": [0.01, -0.02, 0.04]},
{"variant": "baseline", "acc": 0.74, "lift": null}
]
EOF
variant    accuracy  lift, 95% CI
                           −0.03   +0.13
────────────────────────────────────────
retrieval      0.82  +0.08 [··│··├─●─┤·]
reranker       0.79  +0.05 [··│├─●─┤···]
warmup         0.75  +0.01 [·├┼○┤······]
baseline       0.74   —
```

Every command takes `--format text|md|ansi|html|svg|json` (or `--json`), `--matrix`, `--ascii` and
`--compact`. stdout carries only the result. A distortion, such as a clipped outlier or a cut axis,
is marked in the chip and named in a warning on stderr; `--strict` makes that exit 1.
<!-- END mintchip:commands -->

## SWE pipes, CI benchmark diffs & 24-bit terminal matrix

<!-- BEGIN mintchip:pipes -->
**24-bit terminal dot-matrix (`--matrix`).** High-resolution 2×4 dot-matrix sparklines, confidence
intervals, and uniform-height dot-density heatmaps in 24-bit ANSI with `--theme mint` (light) and
`--theme mint_dark` (dark):

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/terminal/matrix_table_dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/terminal/matrix_table_light.svg">
  <img alt="Shared-scale 2x4 dot-matrix terminal table rendered with --matrix and mint/mint_dark themes" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/terminal/matrix_table_light.svg">
</picture>

**Pipe real SWE tools directly into `mintchip from`.** Auto-detect (`auto`) or name any of 10
zero-dependency parsers, including natural aliases (`pytest-benchmark`, `git`, `go`, `cargo`,
`actions`, `trace`):

```text
$ git diff --numstat | mintchip from git-diff
src 60·tests 27·root 13% ██████▏███▏█

$ mintchip from hyperfine bench.json
Command                 Mean  Distribution
                                           11        16
───────────────────────────────────────────────────────
mintchip spark ...   11.8 ms  med 11.70 ms [▆█▃▃▃·····]
mintchip table ...   14.2 ms  med 14.10 ms [····▃█▃▃▃▃]
mintchip render ...  12.9 ms  med 12.85 ms [·▅▅██▅·▅··]
```

**Noise-gated CI benchmark diffs (`mintchip diff`).** Compares baseline and candidate runs with
shared-scale deltas, 95% CI overlap gating, and `--fail-on-regression`:

```text
$ mintchip diff main.json pr.json --fail-on-regression 5
Benchmark     Base     Head  Delta                      95% CI
                                          1.2      242            −74       +10
───────────────────────────────────────────────────────────────────────────────
small      1.92 ms  1.41 ms  1.92→1.41 ms [●·········]  −0.510 ms [·········●·]
large       212 ms   151 ms    212→151 ms [······●─○·]     −61 ms [·├●······│·]
nested       44 ms  47.2 ms  44.0→47.2 ms [··●·······]   +3.20 ms [·········●·]

Compared 3 benchmarks: 2 improved, 1 regressed, 0 unchanged; worst regression nested (+7.3%, 44→47.2 ms); FAILED >5% gate (nested).
mintchip: diff: regression exceeded 5% threshold: nested (+7.3%)
# exit 1
```
<!-- END mintchip:pipes -->

All 10 zero-dependency SWE parsers work via `mintchip from <format>` or `mintchip from auto`:

- `git-diff` (`git`), `hyperfine`, `pytest-bench` (`pytest-benchmark`), `go-bench` (`go`),
  `cargo-bench` (`cargo`), `junit`, `github-actions` (`actions`), `k6`, `esbuild`, and
  `chrome-trace` (`trace`).

Compare two benchmark runs automatically in CI with the reusable
[`mintchip-diff` GitHub Action](https://github.com/blaiszik/mintchip/blob/main/.github/actions/mintchip-diff/action.yml),
emit machine-readable output from any command with `--json`, or verify terminal capabilities
(`PATH`, installed skills, sister `mintfig`, UTF-8, ANSI, and `--matrix` dot-matrix probes):

```bash
mintchip from pytest-benchmark bench.json --format md --matrix
mintchip spark 1.84 1.32 0.96 0.42 --json
mintchip render report.txt --format html --fragment     # embeddable HTML fragment (no <html> shell)
mintchip doctor                                         # check PATH, skills, ANSI & --matrix probes
```

## Pick a chip by what you have

Each image below is the chip at its real size, adapting cleanly to light and dark themes. The
[gallery](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md) (and the
[live interactive HTML gallery](https://blaiszik.github.io/mintchip/)) shows every chip in a
sentence, in a table beside its siblings, and at its edge cases, with the warning each one prints.

<!-- BEGIN mintchip:catalog -->
| You have | Chip | At 1× | As text |
|---|---|---|---|
| One number, no context | [`num`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#num) | — | `0.82 ± 0.03` |
| A series over time or steps | [`spark`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#spark) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/spark_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/spark_light.svg"><img alt="spark" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/spark_light.svg"></picture> | `0.42 █▆▄▃▂▂▁▁▁` |
| An estimate with an interval | [`ci`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#ci) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/ci_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/ci_light.svg"><img alt="ci" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/ci_light.svg"></picture> | `+0.08 [·│···├─●─┤·]` |
| Raw samples of one measurement | [`dist`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#dist) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/dist_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/dist_light.svg"><img alt="dist" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/dist_light.svg"></picture> | `med 20.3 ms [▃▃▃█·▃▃··▃]→47.8` |
| A value against a total | [`bar`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#bar) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/bar_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/bar_light.svg"><img alt="bar" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/bar_light.svg"></picture> | `82% ██████▌│` |
| A reading with a normal range | [`gauge`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#gauge) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/gauge_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/gauge_light.svg"><img alt="gauge" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/gauge_light.svg"></picture> | `7.38 [···├●───┤··]` |
| A before and an after value | [`delta`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#delta) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/delta_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/delta_light.svg"><img alt="delta" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/delta_light.svg"></picture> | `0.74→0.82 [··○────●··]` |
| A pass/warn/fail/skip result per item | [`strip`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#strip) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/strip_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/strip_light.svg"><img alt="strip" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/strip_light.svg"></picture> | `5/8 pass ███▄█×█·` |
| Parts of a whole | [`share`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#share) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/share_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/share_light.svg"><img alt="share" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/share_light.svg"></picture> | `62·28·10% ██████▏███▏█` |
| A count out of a total, or a probability | [`ratio`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#ratio) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/ratio_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/ratio_light.svg"><img alt="ratio" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/ratio_light.svg"></picture> | `3/10 ●●●○○○○○○○` |
| Durations of phases | [`timeline`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#timeline) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/timeline_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/timeline_light.svg"><img alt="timeline" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/timeline_light.svg"></picture> | `7.5 s ██▏██████▏██` |
| A position in a ranked field | [`rank`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#rank) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/rank_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/rank_light.svg"><img alt="rank" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/rank_light.svg"></picture> | `#2/18 [········●·]` |
| Signed contributions from a start to a total | [`waterfall`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#waterfall) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/waterfall_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/waterfall_light.svg"><img alt="waterfall" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/waterfall_light.svg"></picture> | `0.63→0.82 (+0.19)` |
| Counts through ordered stages | [`funnel`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#funnel) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/funnel_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/funnel_light.svg"><img alt="funnel" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/funnel_light.svg"></picture> | `1,200 → 290 (24%)` |
| A value against target & bands | [`bullet`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#bullet) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/bullet_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/bullet_light.svg"><img alt="bullet" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/bullet_light.svg"></picture> | `240 req/s ██████▍│` |
| Intensity across slots | [`heat`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#heat) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/heat_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/heat_light.svg"><img alt="heat" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/heat_light.svg"></picture> | `12 to 95 ms ░░▓█▓▒░` |
| Sample shape (histogram) | [`hist`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#hist) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/hist_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/hist_light.svg"><img alt="hist" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/hist_light.svg"></picture> | `med 20.5 ms ▆█▃·▃··▃` |
| Pass, fail & skip counts | [`status`](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#status) | <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/status_dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/status_light.svg"><img alt="status" src="https://raw.githubusercontent.com/blaiszik/mintchip/main/gallery/output/chips/status_light.svg"></picture> | `142/148 pass ███████▓░` |
| Three or more of the same thing | `mintchip table` | | |
<!-- END mintchip:catalog -->

## For agents

- **Native zero-dependency MCP server (`mintchip mcp`):** Pure-stdlib JSON-RPC 2.0 over stdio
  (`{"command": "uvx", "args": ["mintchip", "mcp"]}`), exposing 5 schema-backed tools:
  `mintchip_chip`, `mintchip_render`, `mintchip_table`, `mintchip_from`, and `mintchip_diff` (all
  supporting `matrix: true` and `theme: "mint" | "mint_dark"`). Run `mintchip mcp --install`,
  `mintchip mcp --status`, or `mintchip mcp --print-config`.
- **Claude Code plugin & Gemini CLI extension:** Ready-to-install manifests at
  [`plugins/claude-code/README.md`](https://github.com/blaiszik/mintchip/blob/main/plugins/claude-code/README.md),
  [`gemini-extension.json`](https://github.com/blaiszik/mintchip/blob/main/gemini-extension.json),
  and [`GEMINI.md`](https://github.com/blaiszik/mintchip/blob/main/GEMINI.md).
- **Agent skills:** `mintchip skill --install --global` installs the skill for Claude Code, Codex,
  Cursor, Gemini CLI, GitHub Copilot, and Antigravity (auto-detected), or `--target agents-md` /
  `--target claude-md` to upsert a marked block into `AGENTS.md` / `CLAUDE.md`.
- `mintchip guide` prints a cheat-sheet of under 6,000 characters: when a chip helps (and when to
  leave plain numbers alone), the table above, the token grammar, and the core commands with real
  output. It is written for a system prompt.
- [`skills/mintchip/SKILL.md`](https://github.com/blaiszik/mintchip/blob/main/skills/mintchip/SKILL.md)
  and [`llms.txt`](https://github.com/blaiszik/mintchip/blob/main/llms.txt) are generated directly
  from `mintchip guide --write .` so they never drift.
- `mintchip guide --agents` prints a concise paragraph for your own `AGENTS.md` or `CLAUDE.md`:

<!-- BEGIN mintchip:agents -->
```markdown
## Reporting numbers with mintchip
When reporting benchmarks, test runs, timings, diffs, or trends, give numbers with shape a
word-sized chip. Skip routine code edits, bug fixes, stack traces, and 1–3 bare scalars with no
shape. Run `mintchip guide` once for syntax; pipe `{{kind …}}` prose through `mintchip render`
(`--format md` for Markdown), put 3+ comparable rows in `mintchip table`, ingest SWE tool output
via `mintchip from auto`, and gate benchmark regressions with `mintchip diff`. Keep 1–2 chips per
sentence; use `mintfig` for multi-panel plots or journal plates.
```
<!-- END mintchip:agents -->

- `mintchip schema [KIND]` prints JSON Schema (draft 2020-12) for chip specs, ready to register
  as a tool definition. A directive takes the same JSON: `{{ {"chip": "ci", "estimate": 0.08,
  "interval": [0.05, 0.11]} }}`.
- [Recipes](https://github.com/blaiszik/mintchip/blob/main/gallery/README.md#recipes-for-coding-agents)
  for test results, diff size, coverage, benchmarks, time per phase and context budget.

## Escalation ladder (sister packages: `mintfig` & `mintmatter`)

Use the lightest visual that makes the numbers shine:

| What you are reporting | Reach for |
|---|---|
| 1–3 scalar numbers with no shape | Plain prose (no graphic needed) |
| Inline trends, intervals, before/after deltas, pass/fail strips, or shared-scale tables in terminal, Markdown, or HTML | **`mintchip`** (zero dependencies) |
| Standalone charts, multi-panel figures, 2×4 terminal charts, slides, or journal PDF plates | **[`mintfig`](https://github.com/blaiszik/mintfig)** (`pip install "mintfig[chip]"` installs both with shared light/dark themes and `mint.brief()` integration) |
| Materials & chemistry figures from CIF, XRD, spectra, electrochemistry, or microscopy files | **[`mintmatter`](https://github.com/blaiszik/mintmatter)** (39 domain panel kinds, journal presets, and 16:9 talk slides) |

## Design rules

1. **Bare.** The number in the text's own type, then a graphic with no frame, fill or border.
2. **Designed at 1×.** At most three kinds of mark; strokes at least 1.25 and dots at least
   1.75 units on a 16-unit line. A chip is never taller than the text.
3. **Four ink roles.** Data in the text colour, context at reduced opacity, blue for "look
   here", and green, amber and red only when you declare a direction or the data is
   pass/warn/fail. Red means bad and nothing else.
4. **Comparable things share a scale**, automatically, in a table column or a sentence.
5. **Number first.** A reader who sees only the number loses the shape, never the fact.
6. **If the glyph cannot beat the numbers, print the numbers** (`waterfall`, `funnel`).
7. **Three or more comparable values make a table.** One chip per sentence is normal; two is
   the ceiling.
8. **Distortions are announced**: a clipped outlier, a cut axis, a downsampled series or a
   stretched flat one gets a mark in the chip and a warning on stderr.

## Python

<!-- BEGIN mintchip:python -->
```python
>>> import mintchip as mc
>>> loss = mc.spark([1.84, 1.32, 0.96, 0.74, 0.61, 0.52, 0.46, 0.43, 0.42], band=(0.38, 0.48))
>>> print(loss)
0.42 (range 0.42 to 1.84) █▆▄▃▂▂▁▁▁
>>> print(loss.text(matrix=True))
0.42 (range 0.42 to 1.84) ⠑⠤⣀⣀⡀│⡀
>>> lift = mc.ci(0.08, (0.05, 0.11), level=0.95)
>>> print(mc.format_prose("Loss settled at {loss}; accuracy rose by {lift}.", loss=loss, lift=lift))
Loss settled at 0.42 █▆▄▃▂▂▁▁▁; accuracy rose by +0.08 [·│···├─●─┤·].
>>> lift.to_dict()
{'chip': 'ci', 'estimate': 0.08, 'interval': [0.05, 0.11], 'level': 0.95}
>>> rows = [{"run": "retrieval", "lift": (0.08, 0.05, 0.11)}, {"run": "warmup", "lift": (0.01, -0.02, 0.04)}]
>>> print(mc.table(rows, {"run": "text", "lift": {"chip": "ci", "level": 0.95}}))
run        lift
                 −0.03   +0.13
──────────────────────────────
retrieval  +0.08 [··│··├─●─┤·]
warmup     +0.01 [·├┼○┤······]
```

A chip is a small record; drawing happens when you render it:
`chip.text(ascii=, compact=, color=, matrix=, theme=)`, `chip.markdown(matrix=)`,
`chip.svg(theme=, standalone=)`, `chip.html()` (inline, with a popover that needs no JavaScript) and
`chip.save('x.svg')`. Tables support the same `table.text(matrix=, color=, theme=)` API,
`mc.ingest()` and `mc.diff_benchmarks()` expose the SWE parsers and CI diffing directly in Python,
and `mc.document(title, blocks)` builds a standalone HTML page styled by `mc.css()`. In **Jupyter,
Colab, and Marimo**, returning any `Chip` or `Table` renders automatically via `_repr_html_()`.
<!-- END mintchip:python -->

SWE ingestion and noise-gated benchmark diffing, with `bench.json` from hyperfine and `main.json` /
`pr.json` from two benchmark runs:

<!-- BEGIN mintchip:python-swe -->
```python
>>> import mintchip as mc
>>> bench = mc.ingest(open("bench.json").read(), fmt="hyperfine")
>>> print(bench)
Command                 Mean  Distribution
                                           11        16
───────────────────────────────────────────────────────
mintchip spark ...   11.8 ms  med 11.70 ms [▆█▃▃▃·····]
mintchip table ...   14.2 ms  med 14.10 ms [····▃█▃▃▃▃]
mintchip render ...  12.9 ms  med 12.85 ms [·▅▅██▅·▅··]
>>> diff = mc.diff_benchmarks("main.json", "pr.json", fail_on_regression=5.0)
>>> print(diff.takeaway)
Compared 3 benchmarks: 2 improved, 1 regressed, 0 unchanged; worst regression nested (+7.3%, 44→47.2 ms); FAILED >5% gate (nested).
>>> diff.failed
True
```
<!-- END mintchip:python-swe -->

**Themes:** `theme="auto"` (default, follows light/dark CSS), `"light"`, `"dark"`, `"mono"`, plus
zero-yellow **`"mint"`** and **`"mint_dark"`** (every role ≥ 4.5:1 WCAG AA contrast, matching
`mintfig`'s mint surface themes across terminal ANSI and HTML `data-mc-scheme`).

## Development

```bash
uv sync --extra dev
uv run pytest -q
uv run ruff check .
uv run python gallery/build_gallery.py    # regenerate the examples in both READMEs and gallery/output
uv run mintchip guide --write .           # regenerate skills/mintchip/SKILL.md and llms.txt
uv run python scripts/preview.py --out /tmp/preview.html   # judge chips at 1x, light and dark
```

Every output shown in this README is generated: `tests/test_readme.py` fails when it differs
from what the code prints now. MIT licensed.
