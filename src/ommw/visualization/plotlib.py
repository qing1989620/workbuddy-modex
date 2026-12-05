"""plot-is-all-you-need adapter (Layer 7, gallery-driven plotting).

The upstream library (liouhai/plot-is-all-you-need, MIT) is *agent-facing*: it
ships a gallery of annotated figures plus, for in-house figures, the plotting
recipes that produced them. We do not vendor its code into the core and we do
not call an LLM from here. What the core needs is deterministic:

  - locate the library (config / env / vendor / ~/.workbuddy/skills)
  - read the gallery cards (front-matter) and the generated INDEX.md
  - filter/rank candidates for a claim type (so the agent has 4-6 real options)
  - copy a recipe script as the starting point for the user's own data
  - report DEGRADED (never crash) when the library is absent

The rendering contract stays with `visualization.backend.render_figure` as the
deterministic fallback, so a paper can always be produced without the library.
"""
from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import detect_plot_lib

# claim/question type -> gallery purpose words used in the cards
PURPOSE_MAP: dict[str, list[str]] = {
    "distribution": ["分布"],
    "missingness": ["分布", "相关关系"],
    "correlation": ["相关关系", "模型性能"],
    "trend": ["趋势变化", "构成占比"],
    "comparison": ["组间比较", "多指标综合"],
    "multi-metric": ["多指标综合", "模型性能"],
    "composition": ["构成占比"],
    "spatial": ["空间分布"],
    "network": ["网络与流向"],
    "model-performance": ["模型性能", "模型解释"],
    "model-interpretation": ["模型解释", "特征重要性"],
    "uncertainty": ["不确定性"],
    "ranking": ["排序", "组间比较"],
    "workflow": ["流程示意", "层次结构"],
    "hierarchy": ["层次结构"],
    "convergence": ["趋势变化", "模型性能"],
    "sensitivity": ["相关关系", "模型性能"],
    "ablation": ["组间比较", "模型性能"],
    "scenario": ["趋势变化", "组间比较"],
}


def _parse_front_matter(text: str) -> dict[str, Any]:
    """Parse a simple YAML front-matter block without assuming full YAML."""
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    body = text[3:end]
    try:
        import yaml  # project dependency
        data = yaml.safe_load(body) or {}
        return data if isinstance(data, dict) else {}
    except Exception:  # pragma: no cover - minimal fallback
        out: dict[str, Any] = {}
        for line in body.splitlines():
            if ":" in line and not line.startswith(" "):
                k, v = line.split(":", 1)
                out[k.strip()] = v.strip()
        return out


@dataclass
class GalleryCard:
    id: str
    title: str = ""
    kind: str = ""
    purpose: list[str] = field(default_factory=list)
    data: str = ""
    loudness: int = 3
    caveat: str = ""
    low_quality: bool = False
    code: str = ""
    palettes: list[str] = field(default_factory=list)
    body: str = ""
    path: Path | None = None

    def has_recipe(self) -> bool:
        return bool(self.code) and self.path is not None and (self.path.parent / self.code).exists()


@dataclass
class LibraryStatus:
    available: bool
    root: str = ""
    cards: int = 0
    with_code: int = 0
    note: str = ""


class PlotLibrary:
    """Read-only adapter over a plot-is-all-you-need checkout."""

    def __init__(self, root: Path | str | None = None, cfg: Any = None) -> None:
        if cfg is None and root is None:
            # keep the bare constructor useful: honour config.local.toml / env / vendor
            try:
                from ..config import load_config
                cfg = load_config()
            except Exception:  # pragma: no cover
                cfg = None
        resolved = Path(root).expanduser() if root else (detect_plot_lib(cfg) if cfg is not None else None)
        self.root: Path | None = resolved if resolved and (Path(resolved) / "gallery").is_dir() else None
        self._cards: list[GalleryCard] | None = None

    # -- status -----------------------------------------------------------
    @property
    def available(self) -> bool:
        return self.root is not None

    def status(self) -> LibraryStatus:
        if not self.available:
            return LibraryStatus(
                available=False,
                note="未找到 plot-is-all-you-need；设置 PLOT_LIB_HOME 或运行 `ommw vendor-fetch`。"
                     "绘图将回落到内置 matplotlib 后端（DEGRADED，不阻塞论文）。",
            )
        cards = self.cards()
        return LibraryStatus(
            available=True,
            root=str(self.root),
            cards=len(cards),
            with_code=sum(1 for c in cards if c.has_recipe()),
            note="gallery 可用" + ("；gallery-local 亦存在" if (self.root / "gallery-local").is_dir() else ""),
        )

    # -- cards ------------------------------------------------------------
    def cards(self) -> list[GalleryCard]:
        if self._cards is not None:
            return self._cards
        out: list[GalleryCard] = []
        if not self.available:
            self._cards = out
            return out
        for gal in (self.root / "gallery", self.root / "gallery-local"):
            if not gal.is_dir():
                continue
            for md in sorted(gal.glob("*.md")):
                if md.name.upper().startswith("INDEX"):
                    continue
                try:
                    text = md.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                fm = _parse_front_matter(text)
                if not fm.get("title"):
                    continue
                purpose = fm.get("purpose") or []
                if isinstance(purpose, str):
                    purpose = [p.strip() for p in purpose.split(",") if p.strip()]
                out.append(GalleryCard(
                    id=md.stem,
                    title=str(fm.get("title", "")),
                    kind=str(fm.get("kind", "")),
                    purpose=[str(p) for p in purpose],
                    data=str(fm.get("data", "")),
                    loudness=int(fm.get("loudness") or 3),
                    caveat=str(fm.get("caveat", "")),
                    low_quality=bool(fm.get("low_quality")),
                    code=str(fm.get("code") or ""),
                    palettes=[str(p) for p in (fm.get("palettes") or [])],
                    body=text,
                    path=md,
                ))
        self._cards = out
        return out

    def card(self, card_id: str) -> GalleryCard | None:
        for c in self.cards():
            if c.id == card_id:
                return c
        return None

    def index_rows(self) -> list[dict[str, str]]:
        """Parse the generated INDEX.md table (id/title/purpose/data/loudness/mark)."""
        if not self.available:
            return []
        idx = self.root / "gallery" / "INDEX.md"
        if not idx.exists():
            return []
        rows: list[dict[str, str]] = []
        for line in idx.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.startswith("|"):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) < 5 or cells[0] in ("id", "") or set(cells[0]) <= {"-"}:
                continue
            rows.append({
                "id": cells[0], "title": cells[1], "purpose": cells[2],
                "data": cells[3], "loudness": cells[4],
                "mark": cells[5] if len(cells) > 5 else "",
            })
        return rows

    # -- search -----------------------------------------------------------
    def search(self, query: str = "", purpose: str = "", max_loudness: int = 0,
               code_only: bool = False, limit: int = 20) -> list[GalleryCard]:
        q = query.strip().lower()
        out: list[GalleryCard] = []
        for c in self.cards():
            if c.low_quality:
                continue
            if purpose and not any(purpose in p for p in c.purpose):
                continue
            if max_loudness and c.loudness > max_loudness:
                continue
            if code_only and not c.has_recipe():
                continue
            if q:
                hay = (c.id + " " + c.title + " " + c.kind + " " + c.data + " "
                       + " ".join(c.purpose) + " " + c.caveat).lower()
                if not _loose_contains(hay, q):
                    continue
            out.append(c)
        out.sort(key=lambda c: (c.has_recipe(), -c.loudness))
        return out[:limit]

    def recommend(self, claim_type: str, context: str = "data", limit: int = 6) -> list[GalleryCard]:
        """Candidates for a claim type — the agent shows these, the user picks."""
        key = (claim_type or "comparison").lower()
        purposes = PURPOSE_MAP.get(key)
        if not purposes:
            purposes = next((v for k, v in PURPOSE_MAP.items() if k in key or key in k), ["组间比较"])
        seen: set[str] = set()
        out: list[GalleryCard] = []
        for p in purposes:
            for c in self.search(purpose=p, limit=10_000):
                if c.id in seen:
                    continue
                seen.add(c.id)
                out.append(c)
        # paper-friendly order: reusable recipes first, then moderate loudness (≈3)
        # — the loudest gallery figures are rarely right for a competition paper.
        out.sort(key=lambda c: (not c.has_recipe(), abs(c.loudness - 3), c.loudness))
        return out[:limit]

    # -- recipes ----------------------------------------------------------
    def copy_recipe(self, card_id: str, dest_dir: Path) -> tuple[Path | None, str]:
        """Copy a gallery recipe .py (and its card) into the project's code dir."""
        card = self.card(card_id)
        if card is None:
            return None, f"gallery card '{card_id}' not found"
        if not card.has_recipe():
            return None, (f"card '{card_id}' has no recipe script (it is an open-access paper figure); "
                          "use its card as a style reference instead")
        dest_dir.mkdir(parents=True, exist_ok=True)
        src = card.path.parent / card.code
        dst = dest_dir / f"fig_{card_id.replace('-', '_')}.py"
        shutil.copyfile(src, dst)
        if card.path:
            (dest_dir / f"fig_{card_id.replace('-', '_')}.card.md").write_text(
                card.path.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
        return dst, "copied recipe + card (rewrite the data block with your own data)"


def _loose_contains(hay: str, needle: str) -> bool:
    if needle in hay:
        return True
    # tolerate the library's spaced/thin-space variants
    compact_hay = re.sub(r"[\s\u3000]+", "", hay)
    compact_needle = re.sub(r"[\s\u3000]+", "", needle)
    return compact_needle in compact_hay


def library_status(root: Path | str | None = None, cfg: Any = None) -> dict[str, Any]:
    st = PlotLibrary(root, cfg).status()
    return {"available": st.available, "root": st.root, "cards": st.cards,
            "with_code": st.with_code, "note": st.note}
