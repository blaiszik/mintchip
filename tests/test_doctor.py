"""Tests for ``mintchip.doctor`` and ``mintchip doctor``."""

from __future__ import annotations

import json

import mintchip as mc
from mintchip import doctor
from mintchip.cli import run


def test_doctor_report_structure_and_probes(tmp_path) -> None:
    rep = doctor.doctor_report(home=tmp_path / "home", cwd=tmp_path / "proj")
    assert rep["mintchip"] == mc.__version__
    assert rep["python"]
    assert "encoding" in rep["stdout"]
    assert isinstance(rep["stdout"]["isatty"], bool)
    assert isinstance(rep["stdout"]["ansi_color"], bool)
    assert isinstance(rep["cli"]["on_path"], bool)
    assert rep["skills"]["installed"] == []
    assert rep["skills"]["hint"] == "mintchip skill --install --global"
    assert isinstance(rep["mintfig"]["installed"], bool)

    kinds = [p["kind"] for p in rep["probes"]]
    assert kinds == list(doctor.PROBE_KINDS)
    for probe in rep["probes"]:
        assert probe["unicode"]
        assert "\x1b[" in probe["ansi"]
        assert probe["matrix"]
        assert probe["ascii"].isascii()

    assert [p["kind"] for p in rep["matrix_probes"]] == list(doctor.MATRIX_PROBE_KINDS)
    for mprobe in rep["matrix_probes"]:
        assert any(0x2800 <= ord(ch) <= 0x28FF for ch in mprobe["matrix"])
        assert "\x1b[" in mprobe["ansi"]
        assert mprobe["ascii"].isascii()

    # Installed skill detection (global + local)
    skill_path = tmp_path / "home" / ".claude" / "skills" / "mintchip" / "SKILL.md"
    skill_path.parent.mkdir(parents=True)
    skill_path.write_text("# mintchip\n", encoding="utf-8")
    rep_with_skill = doctor.doctor_report(home=tmp_path / "home", cwd=tmp_path / "proj")
    assert len(rep_with_skill["skills"]["installed"]) == 1
    assert rep_with_skill["skills"]["installed"][0]["target"] == "claude"
    assert rep_with_skill["skills"]["hint"] is None


def test_cli_doctor_text_ascii_and_json() -> None:
    code, out, err = run(["doctor"])
    assert (code, err) == (0, "")
    assert f"mintchip {mc.__version__}" in out
    assert "CLI on PATH" in out
    assert "Agent skills" in out
    assert "Sister mintfig" in out
    assert "Matrix (2x4 dot-matrix)" in out
    for kind in ("spark", "ci", "dist", "bar", "strip", "hist", "bullet", "heat"):
        assert kind in out

    code, out_ascii, err = run(["doctor", "--ascii"])
    assert (code, err) == (0, "")
    assert out_ascii.isascii()

    code, out_json, err = run(["doctor", "--json"])
    assert (code, err) == (0, "")
    payload = json.loads(out_json)
    assert payload["mintchip"] == mc.__version__
    assert [p["kind"] for p in payload["probes"]] == ["spark", "ci", "dist", "bar", "strip"]
    assert [p["kind"] for p in payload["matrix_probes"]] == ["spark", "hist", "bullet", "heat"]
    assert "cli" in payload and "skills" in payload and "mintfig" in payload


def test_doctor_respects_no_color_and_force_color(monkeypatch) -> None:
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    rep = doctor.doctor_report()
    assert rep["stdout"]["ansi_color"] is False
    assert rep["stdout"]["no_color"] is True

    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("FORCE_COLOR", "1")
    rep2 = doctor.doctor_report()
    assert rep2["stdout"]["ansi_color"] is True
