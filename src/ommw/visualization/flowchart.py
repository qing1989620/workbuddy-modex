"""Deterministic flowchart renderer in the "CUMCM lavender" house style.

Purpose (Layer 7): math-modeling papers need many *structure* figures —
research frameworks, per-question pipelines, decision loops. They are not data
plots, so the data-figure backend cannot draw them, and hand-drawing them in PPT
breaks reproducibility.

This module renders a **declarative spec** (YAML/JSON) into PNG/PDF/SVG with the
visual grammar extracted from the reference figures in
`skills/mathematical-modeling-workflow/assets/flowchart-style/`:

  * dark-lavender header bars with white bold text (primary/header nodes, group bands)
  * light-lavender rounded body boxes, thin borders, centered dark text
  * decision diamonds, pink branch-result boxes, gray dashed "note" boxes
  * thin orthogonal arrows with small solid heads and white-boxed edge labels
  * grid layout (row/col/span) with automatic row-height fitting, so text never
    overflows and the same spec always yields the same geometry

Everything is deterministic: fixed DPI, no random layout, no metadata timestamps.
The renderer never raises on a bad spec — it returns a `FlowOutcome` with errors
so the chapter gate can report `FIGURE FAILED` honestly.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:  # optional dependency (same as the data backend)
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

    HAVE_MPL = True
except Exception:  # pragma: no cover
    HAVE_MPL = False

STYLE_VERSION = "1.1"
INCH_PER_UNIT = 0.50  # uniform inches-per-data-unit; keeps aspect equal and fonts stable

PALETTES: dict[str, dict[str, str]] = {
    # extracted from the three reference figures (area-weighted dominant colors)
    "cumcm-lavender": {
        "ink": "#2F2D30",
        "primary": "#755F89",
        "primary_text": "#FFFFFF",
        "body": "#E0D4E6",
        "body_alt": "#CFCDE1",
        "pale": "#D8D7E9",
        "decision": "#DCD8E9",
        "warm": "#F5D9C4",
        "branch": "#F9D8D4",
        "container": "#F6F6F6",
        "container_edge": "#B3AFBB",
        "note": "#EDEDED",
        "arrow": "#4A4650",
        "grid": "#FFFFFF",
    },
    "academic-blue": {
        "ink": "#1F2937",
        "primary": "#2F5597",
        "primary_text": "#FFFFFF",
        "body": "#DCE6F2",
        "body_alt": "#BFD3EA",
        "pale": "#E8EEF7",
        "decision": "#CFE0F0",
        "warm": "#FCE4D6",
        "branch": "#FBE3E1",
        "container": "#F5F7FA",
        "container_edge": "#AAB4C2",
        "note": "#EEF1F5",
        "arrow": "#334155",
        "grid": "#FFFFFF",
    },
    "mono": {
        "ink": "#111111",
        "primary": "#333333",
        "primary_text": "#FFFFFF",
        "body": "#E9E9E9",
        "body_alt": "#D6D6D6",
        "pale": "#EFEFEF",
        "decision": "#E3E3E3",
        "warm": "#F2E6D8",
        "branch": "#F0E0E0",
        "container": "#F7F7F7",
        "container_edge": "#B5B5B5",
        "note": "#EDEDED",
        "arrow": "#222222",
        "grid": "#FFFFFF",
    },
    # clean-white: the reviewer-preferred print style -- white fill, dark thin
    # borders, dark text, no lavender/rounded "slide deck" look. Pair with
    # plain=True so decision diamonds also become rectangles (R-209).
    "clean-white": {
        "ink": "#1F2937",
        "primary": "#374151",
        "primary_text": "#1F2937",
        "body": "#FFFFFF",
        "body_alt": "#9CA3AF",
        "pale": "#FFFFFF",
        "decision": "#FFFFFF",
        "warm": "#FFFFFF",
        "branch": "#FFFFFF",
        "container": "#FFFFFF",
        "container_edge": "#9CA3AF",
        "note": "#FFFFFF",
        "arrow": "#374151",
        "grid": "#FFFFFF",
    },
}

KIND_STYLE: dict[str, dict[str, str]] = {
    "process": {"face": "body", "edge": "primary", "text": "ink", "weight": "normal"},
    "primary": {"face": "primary", "edge": "primary", "text": "primary_text", "weight": "bold"},
    "header": {"face": "primary", "edge": "primary", "text": "primary_text", "weight": "bold"},
    "pale": {"face": "pale", "edge": "body_alt", "text": "ink", "weight": "normal"},
    "muted": {"face": "body_alt", "edge": "body_alt", "text": "ink", "weight": "normal"},
    "decision": {"face": "decision", "edge": "primary", "text": "ink", "weight": "bold"},
    "warm-decision": {"face": "warm", "edge": "primary", "text": "ink", "weight": "bold"},
    "branch": {"face": "branch", "edge": "body_alt", "text": "ink", "weight": "normal"},
    "note": {"face": "note", "edge": "container_edge", "text": "ink", "weight": "normal"},
    "terminal": {"face": "body_alt", "edge": "primary", "text": "ink", "weight": "bold"},
    "choice": {"face": "pale", "edge": "primary", "text": "ink", "weight": "normal"},
}

FONT_CANDIDATES = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "Noto Sans SC",
                   "Source Han Sans SC", "WenQuanYi Zen Hei", "PingFang SC", "Heiti SC"]

MIN_FONT = 6.5
BASE_FONT = 9.5


@dataclass
class FlowOutcome:
    status: str  # RENDERED | DEGRADED | INVALID
    output: str = ""
    produced: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class Node:
    id: str
    label: str = ""
    kind: str = "process"
    row: int = 0
    col: int = 0
    span: int = 1
    hspan: int = 1
    width: float | None = None
    height: float | None = None
    fontsize: float | None = None
    mark: str = ""  # small corner tag, e.g. "Q1"


@dataclass
class Group:
    id: str = ""
    label: str = ""
    rows: tuple[int, int] = (0, 0)
    cols: tuple[int, int] = (0, 0)
    band: bool = True  # purple title band above the first row
    dashed: bool = False


@dataclass
class Edge:
    src: str
    dst: str
    label: str = ""
    style: str = "solid"  # solid | dashed
    route: str = "auto"  # auto | straight | elbow
    from_port: str = ""  # top|bottom|left|right|auto
    to_port: str = ""
    via: list[tuple[float, float]] = field(default_factory=list)
    curve: bool = False


@dataclass
class FlowSpec:
    title: str = ""
    palette: str = "cumcm-lavender"
    show_title: bool = True
    nodes: list[Node] = field(default_factory=list)
    groups: list[Group] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    col_width: float = 2.9
    row_height: float = 1.05
    gap_x: float = 0.42
    gap_y: float = 0.55
    margin: float = 0.30
    figure_scale: float = 1.0


# ---------------------------------------------------------------------------
# spec parsing
# ---------------------------------------------------------------------------

def _as_list(v: Any) -> list:
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def _pair(v: Any, default: tuple[int, int]) -> tuple[int, int]:
    if isinstance(v, (list, tuple)) and len(v) == 2:
        return (int(v[0]), int(v[1]))
    return default


def parse_spec(data: dict[str, Any]) -> FlowSpec:
    grid = data.get("grid") or {}
    spec = FlowSpec(
        title=str(data.get("title") or ""),
        palette=str(data.get("palette") or data.get("style") or "cumcm-lavender"),
        show_title=bool(data.get("show_title", True)),
        col_width=float(grid.get("col_width", data.get("col_width", 2.9))),
        row_height=float(grid.get("row_height", data.get("row_height", 1.05))),
        gap_x=float(grid.get("gap_x", data.get("gap_x", 0.42))),
        gap_y=float(grid.get("gap_y", data.get("gap_y", 0.55))),
        margin=float(data.get("margin", 0.30)),
        figure_scale=float(data.get("figure_scale", 1.0)),
    )
    for raw in _as_list(data.get("nodes")):
        spec.nodes.append(Node(
            id=str(raw.get("id", "")),
            label=str(raw.get("label", "")),
            kind=str(raw.get("kind", "process")),
            row=int(raw.get("row", 0)),
            col=int(raw.get("col", 0)),
            span=int(raw.get("span", 1)),
            hspan=int(raw.get("hspan", 1)),
            width=(float(raw["width"]) if raw.get("width") is not None else None),
            height=(float(raw["height"]) if raw.get("height") is not None else None),
            fontsize=(float(raw["fontsize"]) if raw.get("fontsize") is not None else None),
            mark=str(raw.get("mark", "")),
        ))
    for raw in _as_list(data.get("groups")):
        band = raw.get("header", "band")
        spec.groups.append(Group(
            id=str(raw.get("id", "")),
            label=str(raw.get("label", "")),
            rows=_pair(raw.get("rows"), (0, 0)),
            cols=_pair(raw.get("cols"), (0, 0)),
            band=(band not in ("plain", "none", False)),
            dashed=bool(raw.get("dashed", False)),
        ))
    for raw in _as_list(data.get("edges")):
        spec.edges.append(Edge(
            src=str(raw.get("from", raw.get("src", ""))),
            dst=str(raw.get("to", raw.get("dst", ""))),
            label=str(raw.get("label", "")),
            style=str(raw.get("style", "solid")),
            route=str(raw.get("route", "auto")),
            from_port=str(raw.get("from_port", raw.get("port_from", ""))),
            to_port=str(raw.get("to_port", raw.get("port_to", ""))),
            via=[(float(p[0]), float(p[1])) for p in _as_list(raw.get("via"))
                 if isinstance(p, (list, tuple)) and len(p) == 2],
            curve=bool(raw.get("curve", False)),
        ))
    return spec


def validate(spec: FlowSpec) -> list[str]:
    errs: list[str] = []
    if not spec.nodes:
        errs.append("spec has no nodes")
    ids = [n.id for n in spec.nodes]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        errs.append("duplicate node ids: " + ", ".join(sorted(dup)))
    if any(not n.id for n in spec.nodes):
        errs.append("node without id")
    for n in spec.nodes:
        if n.kind not in KIND_STYLE:
            errs.append(f"node {n.id}: unknown kind '{n.kind}' "
                        f"(allowed: {', '.join(sorted(KIND_STYLE))})")
        if n.row < 0 or n.col < 0:
            errs.append(f"node {n.id}: row/col must be >= 0")
    for e in spec.edges:
        for end in (e.src, e.dst):
            if end not in ids:
                errs.append(f"edge {e.src}->{e.dst}: unknown endpoint '{end}'")
    if spec.palette not in PALETTES:
        errs.append(f"unknown palette '{spec.palette}' (allowed: {', '.join(PALETTES)})")
    return errs


# ---------------------------------------------------------------------------
# text metrics (CJK-aware)
# ---------------------------------------------------------------------------

def char_em(ch: str) -> float:
    if ch == "\n":
        return 0.0
    if ord(ch) > 0x2E80:
        return 1.0
    if ch == " ":
        return 0.30
    return 0.56


def text_width_em(text: str) -> float:
    return sum(char_em(c) for c in str(text))


def wrap_label(label: str, width_em: float) -> str:
    """Wrap a label to fit width_em, preserving explicit newlines."""
    out: list[str] = []
    for hard in str(label).split("\n"):
        cur, cur_w = "", 0.0
        for ch in hard:
            cw = char_em(ch)
            if cur and cur_w + cw > max(2.0, width_em):
                out.append(cur)
                cur, cur_w = ch, cw
            else:
                cur += ch
                cur_w += cw
        out.append(cur)
    return "\n".join(out)


def _n_lines(text: str) -> int:
    return max(1, len(str(text).split("\n")))


def _auto_font(label: str, width_units: float, pptu: float) -> float:
    """Largest font (from BASE_FONT down) whose single-line width nearly fills the box."""
    natural_em = max(text_width_em(line) for line in str(label).split("\n")) if label else 1.0
    usable_pt = width_units * pptu * 0.88
    fs = usable_pt / max(natural_em, 1.0)
    return float(max(MIN_FONT, min(BASE_FONT, fs)))


# ---------------------------------------------------------------------------
# layout
# ---------------------------------------------------------------------------

@dataclass
class _Layout:
    boxes: dict[str, tuple[float, float, float, float]]  # id -> cx, cy, w, h
    lines: dict[str, str]
    fonts: dict[str, float]
    row_h: dict[int, float]
    bounds: tuple[float, float, float, float]
    pptu: float


def _layout(spec: FlowSpec) -> _Layout:
    pptu = 72.0 * INCH_PER_UNIT * spec.figure_scale
    boxes: dict[str, tuple[float, float, float, float]] = {}
    lines: dict[str, str] = {}
    fonts: dict[str, float] = {}

    def width_of(n: Node) -> float:
        if n.width is not None:
            return n.width
        return spec.col_width * n.span + spec.gap_x * (n.span - 1)

    # pass 1: fonts, wrapped labels, required height per node
    need_h: dict[str, float] = {}
    for n in spec.nodes:
        w = width_of(n)
        fs = n.fontsize or _auto_font(n.label, w, pptu)
        cap_em = max(2.0, (w * pptu * 0.90) / fs)
        wrapped = wrap_label(n.label, cap_em)
        lines[n.id] = wrapped
        fonts[n.id] = fs
        need = (_n_lines(wrapped) * fs * 1.34 + 6.0) / pptu + 0.12
        need_h[n.id] = need if n.height is None else max(n.height, min(need, n.height))

    # pass 2: row heights (max over nodes covering the row, split by hspan)
    row_h: dict[int, float] = {}
    for n in spec.nodes:
        per_row = need_h[n.id] / max(1, n.hspan)
        for r in range(n.row, n.row + n.hspan):
            row_h[r] = max(row_h.get(r, 0.0), per_row)
    for r in list(row_h):
        row_h[r] = max(spec.row_height, row_h[r])

    def row_top(r: int) -> float:
        y = 0.0
        for i in sorted(row_h):
            if i >= r:
                break
            y -= row_h[i] + spec.gap_y
        return y  # top edge of row r (y grows upward → smaller = lower)

    def col_left(c: int) -> float:
        return c * (spec.col_width + spec.gap_x)

    for n in spec.nodes:
        w = width_of(n)
        h = need_h[n.id] if n.height is None else n.height
        cx = col_left(n.col) + (spec.col_width * n.span + spec.gap_x * (n.span - 1)) / 2.0
        top = row_top(n.row)
        cy = top - h / 2.0
        boxes[n.id] = (cx, cy, w, h)

    xs0 = [b[0] - b[2] / 2 for b in boxes.values()]
    xs1 = [b[0] + b[2] / 2 for b in boxes.values()]
    ys0 = [b[1] - b[3] / 2 for b in boxes.values()]
    ys1 = [b[1] + b[3] / 2 for b in boxes.values()]
    return _Layout(boxes=boxes, lines=lines, fonts=fonts, row_h=row_h,
                   bounds=(min(xs0), max(xs1), min(ys0), max(ys1)), pptu=pptu)


def _group_rect(spec: FlowSpec, lay: _Layout, g: Group) -> tuple[float, float, float, float]:
    """Return (x0, y0, x1, y1) of a group container in data units."""
    x0 = g.cols[0] * (spec.col_width + spec.gap_x) - 0.16
    x1 = g.cols[1] * (spec.col_width + spec.gap_x) + spec.col_width + 0.16
    top_rows = [lay.boxes[n.id][1] + lay.boxes[n.id][3] / 2 for n in spec.nodes
                if g.rows[0] <= n.row <= g.rows[1]]
    bot_rows = [lay.boxes[n.id][1] - lay.boxes[n.id][3] / 2 for n in spec.nodes
                if g.rows[0] <= n.row <= g.rows[1]]
    y1 = (max(top_rows) if top_rows else 0.0) + 0.14
    y0 = (min(bot_rows) if bot_rows else -1.0) - 0.14
    return x0, y0, x1, y1


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------

def _pick_font() -> tuple[str | None, list[str]]:
    from matplotlib import font_manager

    names = {f.name for f in font_manager.fontManager.ttflist}
    for cand in FONT_CANDIDATES:
        if cand in names:
            return cand, []
    return None, ["未找到中文字体（Microsoft YaHei / SimHei / Noto Sans CJK）；图中中文可能显示为方块。"]


def render(spec: FlowSpec, output: Path, formats: tuple[str, ...] = ("png", "pdf"),
           dpi: int = 300, transparent: bool = False,
           plain: bool = False) -> FlowOutcome:
    """Render a FlowSpec. Returns an outcome; never raises.

    plain=True forces the clean-white palette and draws EVERY node -- including
    decision diamonds and terminal pills -- as a straight-corner rectangle with a
    dark thin border and dark text. Layout, labels and connectors are unchanged.
    """
    errs = validate(spec)
    if errs:
        return FlowOutcome("INVALID", errors=errs)
    if not HAVE_MPL:
        return FlowOutcome("DEGRADED", errors=["matplotlib 未安装（pip install ommw[plot]）"])

    pal = PALETTES["clean-white"] if plain else PALETTES[spec.palette]
    warnings: list[str] = []
    font, font_warn = _pick_font()
    warnings.extend(font_warn)

    lay = _layout(spec)
    minx, maxx, miny, maxy = lay.bounds
    for g in spec.groups:
        x0, y0, x1, y1 = _group_rect(spec, lay, g)
        minx, maxx = min(minx, x0), max(maxx, x1)
        miny, maxy = min(miny, y0), max(maxy, y1)
        if g.band and g.label:
            maxy += 0.40
    if any(e.route == "loop" for e in spec.edges):
        # loop-back connectors run outside the right edge; keep them inside the canvas
        maxx += 0.62

    pad = spec.margin
    width = (maxx - minx) + 2 * pad
    height = (maxy - miny) + 2 * pad + (0.5 if (spec.title and spec.show_title) else 0.0)
    fig_w = max(3.0, width * INCH_PER_UNIT * spec.figure_scale)
    fig_h = max(2.0, height * INCH_PER_UNIT * spec.figure_scale)

    rc = {
        "font.family": font or "DejaVu Sans",
        "axes.unicode_minus": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.hashsalt": "ommw-flowchart",
    }

    with plt.rc_context(rc):
        # The axes MUST fill the figure: the layout engine assumes
        # points-per-data-unit == 72 * INCH_PER_UNIT. Default subplot margins would
        # shrink the axes (~0.77 of the figure) and make every label overflow.
        fig = plt.figure(figsize=(fig_w, fig_h))
        ax = fig.add_axes((0.0, 0.0, 1.0, 1.0))
        ax.set_xlim(minx - pad, maxx + pad)
        ax.set_ylim(miny - pad, maxy + pad + (0.5 if (spec.title and spec.show_title) else 0.0))
        ax.set_aspect("equal")
        ax.axis("off")
        fig.patch.set_facecolor("white" if not transparent else "none")

        # ---- groups (behind nodes) --------------------------------------
        for g in spec.groups:
            x0, y0, x1, y1 = _group_rect(spec, lay, g)
            band_h = 0.34 if (g.band and g.label) else 0.0
            body_top = y1 if not band_h else y1 + band_h
            rect = Rectangle((x0, y0), x1 - x0, body_top - y0,
                             facecolor=pal["container"], edgecolor=pal["container_edge"],
                             linewidth=0.7, linestyle=(0, (4, 3)) if g.dashed else "solid",
                             zorder=1)
            ax.add_patch(rect)
            if band_h:
                band_face = "white" if plain else pal["primary"]
                band_text = pal["ink"] if plain else pal["primary_text"]
                ax.add_patch(Rectangle((x0, y1), x1 - x0, band_h,
                                       facecolor=band_face, edgecolor=pal["primary"],
                                       linewidth=0.7, zorder=2))
                ax.text((x0 + x1) / 2, y1 + band_h / 2, g.label, ha="center", va="center",
                        fontsize=10.5, color=band_text, fontweight="bold", zorder=3)
            elif g.label:
                ax.text((x0 + x1) / 2, y1 - 0.16, g.label, ha="center", va="center",
                        fontsize=9.5, color=pal["ink"], fontweight="bold", zorder=3)

        # ---- nodes -------------------------------------------------------
        for n in spec.nodes:
            cx, cy, w, h = lay.boxes[n.id]
            st = KIND_STYLE[n.kind]
            face, edge, tcolor = pal[st["face"]], pal[st["edge"]], pal[st["text"]]
            lw = 0.9 if n.kind != "note" else 0.7
            ls = (0, (4, 3)) if n.kind == "note" else "solid"

            if plain:
                # R-209: every node is a straight-corner white rectangle.
                edge_plain = pal["container_edge"] if n.kind == "note" else pal["primary"]
                ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h,
                                       facecolor="white", edgecolor=edge_plain,
                                       linewidth=lw, linestyle=ls, zorder=4))
                ax.text(cx, cy, lay.lines[n.id], ha="center", va="center",
                        fontsize=lay.fonts[n.id], color=pal["ink"],
                        fontweight=st["weight"], linespacing=1.34, zorder=5)
            else:
                if n.kind in ("decision", "warm-decision"):
                    ax.add_patch(Polygon([(cx, cy + h / 2), (cx + w / 2, cy),
                                          (cx, cy - h / 2), (cx - w / 2, cy)], closed=True,
                                         facecolor=face, edgecolor=edge, linewidth=lw, zorder=4))
                elif n.kind == "terminal":
                    ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h,
                                                boxstyle=f"round,pad=0.0,rounding_size={min(h / 2, 0.30) * 0.9}",
                                                facecolor=face, edgecolor=edge, linewidth=lw, zorder=4))
                else:
                    r = 0.10 if n.kind not in ("header",) else 0.05
                    ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h,
                                                boxstyle=f"round,pad=0.0,rounding_size={r}",
                                                facecolor=face, edgecolor=edge, linewidth=lw,
                                                linestyle=ls, zorder=4))
                ax.text(cx, cy, lay.lines[n.id], ha="center", va="center",
                        fontsize=lay.fonts[n.id], color=tcolor, fontweight=st["weight"],
                        linespacing=1.34, zorder=5)
            if n.mark:
                ax.text(cx + w / 2 - 0.07, cy + h / 2 - 0.05, n.mark, ha="right", va="top",
                        fontsize=8, color=pal["primary"], fontweight="bold", zorder=6)

        # ---- edges -------------------------------------------------------
        for e in spec.edges:
            if e.src in lay.boxes and e.dst in lay.boxes:
                _draw_edge(ax, spec, lay, e, pal)

        if spec.title and spec.show_title:
            ax.set_title(spec.title, fontsize=12, fontweight="bold", color=pal["ink"],
                         pad=8, loc="center")

        output.parent.mkdir(parents=True, exist_ok=True)
        produced: list[str] = []
        for fmt in formats:
            if fmt not in ("png", "pdf", "svg"):
                warnings.append(f"unsupported format '{fmt}'")
                continue
            target = output.with_suffix(f".{fmt}")
            try:
                fig.savefig(target, dpi=dpi, bbox_inches="tight",
                            facecolor=fig.get_facecolor(), metadata={"Date": None})
            except TypeError:  # pragma: no cover - older matplotlib
                fig.savefig(target, dpi=dpi, bbox_inches="tight",
                            facecolor=fig.get_facecolor())
            produced.append(str(target))
        plt.close(fig)

    if not produced:
        return FlowOutcome("DEGRADED", errors=["no output format produced"], warnings=warnings)
    return FlowOutcome("RENDERED", output=produced[0], produced=produced, warnings=warnings)


def _port_point(kind: str, box: tuple[float, float, float, float], port: str) -> tuple[float, float]:
    cx, cy, w, h = box
    g = 0.02 if kind in ("decision", "warm-decision") else 0.0
    return {"top": (cx, cy + h / 2 + g), "bottom": (cx, cy - h / 2 - g),
            "left": (cx - w / 2 - g, cy), "right": (cx + w / 2 + g, cy)}.get(port, (cx, cy))


def _node_kind(spec: FlowSpec, node_id: str) -> str:
    for n in spec.nodes:
        if n.id == node_id:
            return n.kind
    return "process"


def _node_col(spec: FlowSpec, node_id: str) -> int:
    for n in spec.nodes:
        if n.id == node_id:
            return n.col
    return 0


def _draw_edge(ax, spec: FlowSpec, lay: _Layout, e: Edge, pal: dict[str, str]) -> None:
    box_a = lay.boxes[e.src]
    box_b = lay.boxes[e.dst]
    a = (box_a[0], box_a[1])
    b = (box_b[0], box_b[1])
    same_row = abs(a[1] - b[1]) < 0.25 and abs(box_a[3] - box_b[3]) < 0.6
    adjacent = abs(_node_col(spec, e.src) - _node_col(spec, e.dst)) <= 1

    if same_row:
        p_from = e.from_port or ("right" if b[0] > a[0] else "left")
        p_to = e.to_port or ("left" if b[0] > a[0] else "right")
    else:
        p_from = e.from_port or ("bottom" if b[1] < a[1] else "top")
        p_to = e.to_port or ("top" if b[1] < a[1] else "bottom")

    start = _port_point(_node_kind(spec, e.src), box_a, p_from)
    end = _port_point(_node_kind(spec, e.dst), box_b, p_to)

    if same_row and not e.via:
        # snap side ports onto one horizontal line: boxes of different heights
        # would otherwise produce a diagonal connector
        y = start[1]
        if p_from == "right" and p_to == "left":
            end = (end[0], y)
        elif p_from == "left" and p_to == "right":
            end = (end[0], y)

    if e.via:
        pts = [start, *e.via, end]
    elif e.route == "loop":
        # feedback loop: out to the right margin, up, back into the target's right port
        xs = max(box_a[0], box_b[0]) + max(box_a[2], box_b[2]) / 2 + 0.62
        start = _port_point(_node_kind(spec, e.src), box_a, e.from_port or "right")
        end = _port_point(_node_kind(spec, e.dst), box_b, e.to_port or "right")
        pts = [start, (xs, start[1]), (xs, end[1]), end]
    elif e.route == "straight":
        pts = [start, end]
    elif same_row:
        if adjacent:
            pts = [start, end]
        else:
            # detour above the row so the line does not cut through middle nodes
            detour_y = max(box_a[1] + box_a[3] / 2, box_b[1] + box_b[3] / 2) + 0.30
            pts = [start, (start[0], detour_y), (end[0], detour_y), end]
    elif e.route == "auto" and abs(a[0] - b[0]) > (spec.col_width / 3):
        # different columns, different rows: Z route with a horizontal run in the gap
        if p_from in ("top", "bottom") and p_to in ("top", "bottom"):
            mid_y = (start[1] + end[1]) / 2
            pts = [start, (start[0], mid_y), (end[0], mid_y), end]
        else:
            mid_x = (start[0] + end[0]) / 2
            pts = [start, (mid_x, start[1]), (mid_x, end[1]), end]
    else:
        pts = [start, end]

    ls = "dashed" if e.style == "dashed" else "solid"
    if e.curve and len(pts) == 2:
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=9,
                                     linewidth=0.9, color=pal["arrow"], linestyle=ls,
                                     connectionstyle="arc3,rad=0.18", shrinkA=0, shrinkB=1,
                                     zorder=3))
    else:
        for i in range(len(pts) - 1):
            p, q = pts[i], pts[i + 1]
            ax.plot([p[0], q[0]], [p[1], q[1]], color=pal["arrow"], linewidth=0.9,
                    linestyle=ls, solid_capstyle="butt", zorder=3)
        ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>", mutation_scale=9,
                                     linewidth=0.9, color=pal["arrow"], shrinkA=0, shrinkB=0,
                                     zorder=3))

    if e.label:
        # put the label on the longest segment; if that segment is shorter than the
        # label itself, lift it clear of the boxes instead of letting it overlap text
        best = max(range(len(pts) - 1),
                   key=lambda i: abs(pts[i + 1][0] - pts[i][0]) + abs(pts[i + 1][1] - pts[i][1]))
        (x0, y0), (x1, y1) = pts[best], pts[best + 1]
        horizontal = abs(x1 - x0) >= abs(y1 - y0)
        seg_len = abs(x1 - x0) if horizontal else abs(y1 - y0)
        label_len = text_width_em(e.label) * 8.2 / lay.pptu
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        if horizontal:
            if seg_len < label_len * 1.05:
                my = max(box_a[1] + box_a[3] / 2, box_b[1] + box_b[3] / 2) + 0.16
            else:
                my += 0.13
        else:
            if seg_len < label_len * 0.7:
                mx = max(box_a[0], box_b[0]) + max(box_a[2], box_b[2]) / 2 + 0.10
            else:
                # keep the label off the line; on a loop-back at the right margin
                # it must go inward or it will be clipped
                right_edge = max(bx + bw / 2 for bx, _, bw, _ in lay.boxes.values())
                mx += -0.30 if mx > right_edge - 0.05 else 0.16
        ax.text(mx, my, e.label, ha="center", va="center", fontsize=8.2, color=pal["ink"],
                bbox=dict(boxstyle="round,pad=0.16", facecolor="white", edgecolor="none",
                          alpha=0.94), zorder=7)


# ---------------------------------------------------------------------------
# helpers for the CLI / templates
# ---------------------------------------------------------------------------

def load_spec_file(path: Path) -> FlowSpec:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
    elif path.suffix.lower() in (".yaml", ".yml"):
        import yaml
        data = yaml.safe_load(text) or {}
    else:
        try:
            data = json.loads(text)
        except Exception:
            import yaml
            data = yaml.safe_load(text) or {}
    return parse_spec(data)


def demo_spec() -> dict[str, Any]:
    """Miniature of reference figure 1: layered framework + four-question pipeline."""
    return {
        "palette": "cumcm-lavender",
        "show_title": False,
        "grid": {"col_width": 2.80, "row_height": 1.00, "gap_x": 0.52, "gap_y": 0.52},
        "groups": [
            {"id": "g1", "label": "统一数据表征", "rows": [1, 2], "cols": [1, 2]},
        ],
        "nodes": [
            {"id": "goal", "label": "研究目标：在信息约束下形成购电–储能协同调度，以实际结算成本为统一主线",
             "kind": "primary", "row": 0, "col": 0, "span": 3},
            {"id": "load", "label": "负荷信息\n历史负荷 / 预测负荷", "kind": "process", "row": 1, "col": 0},
            {"id": "t1", "label": "10 min 时标统一", "kind": "pale", "row": 1, "col": 1},
            {"id": "t2", "label": "kW / kWh 量纲统一", "kind": "pale", "row": 1, "col": 2},
            {"id": "pv", "label": "光伏信息\n历史出力 / 多站点预报", "kind": "process", "row": 2, "col": 0},
            {"id": "t3", "label": "预测 / 实际分层存储", "kind": "pale", "row": 2, "col": 1},
            {"id": "t4", "label": "因果信息边界隔离", "kind": "pale", "row": 2, "col": 2},
            {"id": "phys", "label": "统一微网公共物理骨架", "kind": "primary", "row": 3, "col": 0, "span": 3},
            {"id": "q1", "label": "Q1 确定性基准\n次日负荷/光伏预测 + 固定电价\n线性规划得基准购电与储能计划",
             "kind": "process", "row": 4, "col": 0},
            {"id": "q2", "label": "Q2 日前风险决策\n预测误差建模\n风险修正 — 日前计划 — 因果执行",
             "kind": "branch", "row": 4, "col": 1},
            {"id": "q3", "label": "Q3 日内滚动优化\n6/12/18 时点新光伏信息\n在线校准 — 剩余区间重优化",
             "kind": "branch", "row": 4, "col": 2},
            {"id": "q4", "label": "Q4 动态电价决策\n未来动态电价预测\n识别调度 — 价格信息价值评估",
             "kind": "process", "row": 5, "col": 2},
            {"id": "eval", "label": "统一评价与验证", "kind": "primary", "row": 6, "col": 0, "span": 3},
            {"id": "e1", "label": "经济性\n实际结算成本 / 节省比例", "kind": "process", "row": 7, "col": 0},
            {"id": "e2", "label": "可靠性\n紧急购电 / 储能约束 / 满足度", "kind": "process", "row": 7, "col": 1},
            {"id": "e3", "label": "独立验证\n物理可行性校验 / 结果回溯", "kind": "process", "row": 7, "col": 2},
        ],
        "edges": [
            {"from": "goal", "to": "t1"},
            {"from": "load", "to": "t1", "route": "straight"},
            {"from": "pv", "to": "t3", "route": "straight"},
            {"from": "t1", "to": "phys"},
            {"from": "t4", "to": "phys"},
            {"from": "phys", "to": "q1"},
            {"from": "phys", "to": "q2"},
            {"from": "phys", "to": "q3"},
            {"from": "q1", "to": "q2", "label": "加预测"},
            {"from": "q2", "to": "q3", "label": "加新信息"},
            {"from": "q3", "to": "q4", "label": "加价格不确定性"},
            {"from": "q4", "to": "eval", "label": "统一回算"},
            {"from": "eval", "to": "e1"},
            {"from": "eval", "to": "e2"},
            {"from": "eval", "to": "e3"},
        ],
    }


def render_file(spec_path: Path, output: Path, formats: tuple[str, ...] = ("png", "pdf"),
                dpi: int = 300, plain: bool = False) -> FlowOutcome:
    try:
        spec = load_spec_file(spec_path)
    except Exception as exc:
        return FlowOutcome("INVALID", errors=[f"{type(exc).__name__}: {exc}"])
    return render(spec, output, formats=formats, dpi=dpi, plain=plain)


def style_summary() -> dict[str, Any]:
    """Machine-readable style guide (used by docs and the skill reference)."""
    return {
        "style_version": STYLE_VERSION,
        "default_palette": "cumcm-lavender",
        "inch_per_unit": INCH_PER_UNIT,
        "palettes": PALETTES,
        "node_kinds": KIND_STYLE,
        "layout": "grid (row/col/span) + automatic row-height fitting + orthogonal routing",
        "fonts": FONT_CANDIDATES,
        "outputs": ["png@300dpi", "pdf (vector)", "svg"],
    }
