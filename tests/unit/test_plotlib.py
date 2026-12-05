"""plot-is-all-you-need adapter: gallery parsing, ranking, graceful degradation."""
from __future__ import annotations

from pathlib import Path

from ommw.visualization.plotlib import PlotLibrary, library_status

CARD = """---
title: 分组柱状图（三情景，圆角色块，顶部写合计）
kind: 组合图
purpose: [组间比较, 构成占比]
data: 3 个情景 × 3 根柱
loudness: 3
code: grouped-bars.py
appreciated: true
---

**评价**：干净的组间比较。
"""

CARD2 = """---
title: 山脊密度图
kind: 分布
purpose: [分布]
data: 每组一组连续值
loudness: 2
code:
appreciated: true
---
"""


def _make_library(tmp_path: Path) -> Path:
    root = tmp_path / "plotlib"
    gallery = root / "gallery"
    gallery.mkdir(parents=True)
    (gallery / "grouped-bars.md").write_text(CARD, encoding="utf-8")
    (gallery / "grouped-bars.py").write_text("print('plot')\n", encoding="utf-8")
    (gallery / "ridge.md").write_text(CARD2, encoding="utf-8")
    (gallery / "INDEX.md").write_text(
        "# gallery 索引\n\n| id | 标题 | 用途 | 数据 | 张扬度 | 标记 |\n"
        "|---|---|---|---|---|---|\n| grouped-bars | 分组柱 | 组间比较、构成占比 | 3×3 | 3 | 有代码 |\n",
        encoding="utf-8")
    return root


def test_unavailable_library_degrades_with_hint(tmp_path):
    lib = PlotLibrary(tmp_path / "nope")
    st = lib.status()
    assert st.available is False
    assert "PLOT_LIB_HOME" in st.note or "vendor-fetch" in st.note
    assert lib.cards() == []
    assert lib.recommend("comparison") == []
    path, note = lib.copy_recipe("anything", tmp_path)
    assert path is None and "not found" in note


def test_cards_and_index_are_parsed(tmp_path):
    lib = PlotLibrary(_make_library(tmp_path))
    cards = lib.cards()
    assert {c.id for c in cards} == {"grouped-bars", "ridge"}
    grouped = lib.card("grouped-bars")
    assert grouped is not None
    assert grouped.loudness == 3
    assert "组间比较" in grouped.purpose
    assert grouped.has_recipe() is True
    assert lib.index_rows()[0]["id"] == "grouped-bars"


def test_search_by_purpose_and_code_only(tmp_path):
    lib = PlotLibrary(_make_library(tmp_path))
    assert [c.id for c in lib.search(purpose="组间比较")] == ["grouped-bars"]
    assert [c.id for c in lib.search(code_only=True)] == ["grouped-bars"]
    assert [c.id for c in lib.search(query="密度")] == ["ridge"]


def test_recommend_maps_claim_type(tmp_path):
    lib = PlotLibrary(_make_library(tmp_path))
    rec = lib.recommend("comparison", limit=4)
    assert rec and rec[0].id == "grouped-bars"
    dist = lib.recommend("distribution", limit=4)
    assert any(c.id == "ridge" for c in dist)


def test_copy_recipe_writes_script_and_card(tmp_path):
    lib = PlotLibrary(_make_library(tmp_path))
    dest = tmp_path / "code"
    path, note = lib.copy_recipe("grouped-bars", dest)
    assert path is not None and path.exists()
    assert "data block" in note
    assert (dest / "fig_grouped_bars.card.md").exists()


def test_copy_recipe_reports_no_script(tmp_path):
    lib = PlotLibrary(_make_library(tmp_path))
    path, note = lib.copy_recipe("ridge", tmp_path / "code")
    assert path is None
    assert "no recipe script" in note


def test_library_status_shape(tmp_path):
    st = library_status(_make_library(tmp_path))
    assert st["available"] is True
    assert st["cards"] == 2
    assert st["with_code"] == 1
