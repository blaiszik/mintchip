"""Generate real mintchip assets (src/assets.json) for the README hero demo GIF.

Every command typed on screen is stored here as an argv list, run against the input files
written below, and shown verbatim: its stdout, stderr and exit code go into assets.json
untouched. Chips that appear outside a transcript (the distortion close-up, the end card) come
from the same Python API. All data is synthetic.

Run with the code you want to show first on the path, e.g. from this directory:
    PYTHONPATH=../../src ../../.venv/bin/python make_assets.py
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

import mintchip as mc

HERE = Path(__file__).resolve().parent
SRC_DIR = HERE / "src"

# fmt: off
CI_RUNS = ["pass", "pass", "pass", "pass", "fail", "pass",
           "pass", "pass", "pass", "pass", "fail", "fail"]
DIST_SAMPLES = [146, 147, 148, 148, 149, 149, 150, 150, 151,
                151, 151, 152, 152, 153, 154, 155, 156, 240]
BENCH = [  # input, main ms, new ms, change % (estimate, low, high)
    ("small.json", 1.92, 1.41, (-27, -30, -24)),
    ("medium.json", 18.4, 12.9, (-30, -33, -27)),
    ("large.json", 212, 151, (-29, -31, -27)),
    ("nested.json", 44.0, 46.1, (5, 2, 8)),
    ("unicode.json", 31.2, 22.8, (-27, -30, -24)),
]
# fmt: on

BEFORE_TEXT = (
    "I ran CI and benchmarked the new parser against main (18 runs each). "
    "The last 12 CI runs on main went pass, pass, pass, pass, fail, pass, pass, pass, "
    "pass, pass, fail, fail (9 of 12 passed, 3 failed). "
    "small.json went from 1.92 ms to 1.41 ms (−27%, 95% CI −30% to −24%), "
    "medium.json from 18.4 ms to 12.9 ms (−30%, −33% to −27%), "
    "large.json from 212 ms to 151 ms (−29%, −31% to −27%), "
    "nested.json from 44.0 ms to 46.1 ms (+5%, +2% to +8%, a regression), "
    "and unicode.json from 31.2 ms to 22.8 ms (−27%, −30% to −24%). "
    "On large.json median latency was 151 ms (IQR 149 to 153 ms) with one 240 ms outlier. "
    "Peak memory fell from 84 MB to 61 MB."
)

REPORT_TXT = (
    "CI on main is {{strip " + " ".join(CI_RUNS) + "}}. "
    "The new parser is ~28% faster on 4 of 5 inputs and 5% slower on nested.json. "
    "On large.json runs took {{dist " + " ".join(str(x) for x in DIST_SAMPLES) + " unit=ms}}; "
    "peak memory fell {{delta 84 61 unit=MB higher_is_better=false}}.\n"
)

BENCH_JSON = (
    "[\n"
    + ",\n".join(
        json.dumps(
            {
                "input": name,
                "main": {"value": main, "unit": "ms"},
                "new": {"value": new, "unit": "ms"},
                "change": {"estimate": est, "interval": [lo, hi], "unit": "%", "level": 0.95},
            },
            ensure_ascii=False,
        )
        for name, main, new, (est, lo, hi) in BENCH
    )
    + "\n]\n"
)

TABLE_ARGS = [
    "bench.json", "--col", "input", "--col", "main:num", "--col", "new:num",
    "--col", "change:ci:change, 95% CI",
]  # fmt: skip

# Each command is typed on screen exactly as shlex.join(argv) shows it.
COMMANDS = {
    "render_ansi": ["mintchip", "render", "report.txt", "--compact", "--format", "ansi"],
    "table_ansi": ["mintchip", "table", *TABLE_ARGS, "--format", "ansi"],
    "table_md": ["mintchip", "table", *TABLE_ARGS, "--format", "md"],
    "render_html": ["mintchip", "render", "report.txt", "--compact", "--format", "html",
                    "--fragment"],
    "table_html": ["mintchip", "table", *TABLE_ARGS, "--format", "html", "--fragment"],
    "render_strict": ["mintchip", "render", "report.txt", "--compact", "--strict"],
}  # fmt: skip

ANSI_RE = re.compile(r"\x1b\[([0-9;]*)m")
ANSI_COLOR_MAP = {"31": "red", "32": "green", "33": "amber", "34": "blue", "36": "cyan"}


def parse_ansi(text: str) -> list[dict[str, object]]:
    """Convert real ANSI SGR escape sequences into structured spans for crisp rendering."""
    spans: list[dict[str, object]] = []
    pos = 0
    color: str | None = None
    dim = False
    bold = False

    for m in ANSI_RE.finditer(text):
        if m.start() > pos:
            spans.append({"t": text[pos : m.start()], "c": color, "dim": dim, "b": bold})
        codes = [c for c in m.group(1).split(";") if c] or ["0"]
        it = iter(codes)
        for code in it:
            if code == "0":
                color, dim, bold = None, False, False
            elif code == "1":
                bold = True
            elif code == "2":
                dim = True
            elif code == "22":
                dim = bold = False
            elif code == "39":
                color = None
            elif code == "38":  # 24-bit colour: 38;2;r;g;b
                if next(it, None) == "2":
                    r, g, b = (int(next(it, "0")) for _ in range(3))
                    color = f"#{r:02X}{g:02X}{b:02X}"
            elif code in ANSI_COLOR_MAP:
                color = ANSI_COLOR_MAP[code]
        pos = m.end()

    if pos < len(text):
        spans.append({"t": text[pos:], "c": color, "dim": dim, "b": bold})
    return spans


def run(name: str, cwd: Path) -> dict[str, object]:
    """Run one on-screen command in ``cwd`` and keep its streams verbatim."""
    argv = COMMANDS[name]
    proc = subprocess.run(
        [sys.executable, "-m", "mintchip", *argv[1:]],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,  # exit codes are asserted per command in main()
    )
    return {
        "cmd": shlex.join(argv),
        "stdout": proc.stdout.rstrip("\n"),
        "stderr": proc.stderr.rstrip("\n"),
        "exit": proc.returncode,
    }


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="mintchip_opener_") as tmp:
        cwd = Path(tmp)
        (cwd / "report.txt").write_text(REPORT_TXT, encoding="utf-8")
        (cwd / "bench.json").write_text(BENCH_JSON, encoding="utf-8")
        out = {name: run(name, cwd) for name in COMMANDS}

    for name, res in out.items():
        expected_exit = 1 if name == "render_strict" else 0
        assert res["exit"] == expected_exit, (name, res)
    warning = out["render_strict"]["stderr"]
    assert "beyond 3×IQR clipped" in warning, f"Unexpected stderr: {warning!r}"
    assert out["render_ansi"]["stderr"] == warning, "the strict run must name the same warning"

    table_plain = ANSI_RE.sub("", str(out["table_ansi"]["stdout"]))
    zero_cols = {line.index("│") for line in table_plain.splitlines() if "│" in line}
    assert len(zero_cols) == 1, f"Expected one aligned zero column, got {zero_cols}"

    dist_chip = mc.dist(DIST_SAMPLES, unit="ms")
    assert dist_chip.warnings and dist_chip.warnings[0] in warning

    end_chips = [
        ("strip", mc.strip(CI_RUNS)),
        ("dist", dist_chip),
        ("ci", mc.ci(-29, (-31, -27), unit="%", level=0.95)),
        ("spark", mc.spark([1.84, 1.32, 0.96, 0.74, 0.61, 0.52, 0.46, 0.43, 0.42],
                           band=(0.38, 0.48))),
    ]  # fmt: skip

    numbers_before = len(re.findall(r"[-+−]?\d+(?:\.\d+)?", BEFORE_TEXT))

    assets = {
        "before_text": BEFORE_TEXT,
        "numbers_before": numbers_before,
        "chip_count": len(mc.CATALOG),
        "css": mc.css(),
        "render_ansi": {**out["render_ansi"], "spans": parse_ansi(out["render_ansi"]["stdout"])},
        "table_ansi": {
            **out["table_ansi"],
            "lines": [parse_ansi(line) for line in out["table_ansi"]["stdout"].splitlines()],
        },
        "table_md": {**out["table_md"], "lines": out["table_md"]["stdout"].splitlines()},
        "render_html": out["render_html"],
        "table_html": out["table_html"],
        "render_strict": out["render_strict"],
        "distortion": {
            "dist_compact_text": dist_chip.text(compact=True),
            "dist_svg": dist_chip.svg(theme="auto"),
            "warning": dist_chip.warnings[0],
        },
        "end_chips": [{"kind": kind, "html": chip.html()} for kind, chip in end_chips],
    }

    SRC_DIR.mkdir(parents=True, exist_ok=True)
    out_path = SRC_DIR / "assets.json"
    out_path.write_text(json.dumps(assets, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Wrote {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")
    print(f"mintchip {mc.__version__} from {Path(mc.__file__).parent}")
    print(f"numbers_before={numbers_before}, chip_count={assets['chip_count']}")
    for name, res in out.items():
        if name.endswith("html"):
            continue
        print(f"\n$ {res['cmd']}   # exit {res['exit']}")
        print(ANSI_RE.sub("", str(res["stdout"])))
        if res["stderr"]:
            print(f"[stderr] {res['stderr']}")


if __name__ == "__main__":
    main()
