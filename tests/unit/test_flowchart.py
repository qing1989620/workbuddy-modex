"""Flowchart renderer: spec validation, real rendering, deterministic output."""
from __future__ import annotations

from pathlib import Path

import pytest

from ommw.visualization import flowchart as fc

pytest.importorskip("matplotlib")

SPEC_DIR = Path(__file__).resolve().parents[2] / "templates" / "flowchart"


def test_demo_spec_is_valid():
    spec = fc.parse_spec(fc.demo_spec())
    assert fc.validate(spec) == []
    assert len(spec.nodes) >= 10


def test_shipped_examples_are_valid():
    for name in ("framework", "decision-loop"):
        spec = fc.load_spec_file(SPEC_DIR / f"{name}.example.yaml")
        assert fc.validate(spec) == [], name
        assert spec.palette == "cumcm-lavender"


def test_unknown_kind_is_rejected():
    spec = fc.parse_spec({
        "nodes": [{"id": "a", "label": "x", "kind": "cloud"}],
        "edges": [],
    })
    errs = fc.validate(spec)
    assert any("unknown kind" in e for e in errs)


def test_dangling_edge_is_rejected():
    spec = fc.parse_spec({
        "nodes": [{"id": "a", "label": "x"}],
        "edges": [{"from": "a", "to": "ghost"}],
    })
    assert any("unknown endpoint" in e for e in fc.validate(spec))


def test_render_produces_png_and_pdf(tmp_path):
    spec = fc.parse_spec(fc.demo_spec())
    outcome = fc.render(spec, tmp_path / "figure", formats=("png", "pdf"))
    assert outcome.status == "RENDERED", outcome.errors
    png, pdf = tmp_path / "figure.png", tmp_path / "figure.pdf"
    assert png.exists() and png.stat().st_size > 10_000
    assert pdf.exists() and pdf.stat().st_size > 5_000


def test_render_is_deterministic(tmp_path):
    spec = fc.parse_spec(fc.demo_spec())
    fc.render(spec, tmp_path / "a", formats=("png",))
    fc.render(spec, tmp_path / "b", formats=("png",))
    assert (tmp_path / "a.png").read_bytes() == (tmp_path / "b.png").read_bytes()


def test_decision_loop_renders_with_loop_back(tmp_path):
    spec = fc.load_spec_file(SPEC_DIR / "decision-loop.example.yaml")
    assert any(e.route == "loop" for e in spec.edges)
    outcome = fc.render(spec, tmp_path / "loop", formats=("png",))
    assert outcome.status == "RENDERED", outcome.errors


def test_text_wrapping_respects_cjk_width():
    wrapped = fc.wrap_label("负荷信息 / 历史负荷与预测负荷", 6.0)
    assert "\n" in wrapped
    assert all(fc.text_width_em(line) <= 6.5 for line in wrapped.split("\n"))


def test_style_summary_exposes_documented_palette():
    s = fc.style_summary()
    assert s["default_palette"] == "cumcm-lavender"
    assert s["palettes"]["cumcm-lavender"]["primary"].upper() == "#755F89"
    assert "pdf (vector)" in s["outputs"]
