"""Competition playbook routing — the "hit mechanism" (Layer 2 research intelligence).

A playbook is a *structure + language* template distilled from a real award-style
paper. Routing decides, deterministically and auditable, whether the current task
is isomorphic to a known competition problem:

    hit      -> reuse the playbook's idea chain / chapter skeleton / phrasing
    no hit   -> fall back to `_common.md` (the public skeleton)

Hard rule: a hit NEVER licenses reusing numbers, conclusions or figure data.
Only structure and language are reusable; every value must be recomputed on the
current data (anti-hallucination Rule 1/2).

Scoring is intentionally simple and explainable (no ML):
    score = 0.15*|strong| + 0.05*|medium| + 0.45*explicit
    score *= (1 - min(0.6, 0.30*|negative|))
    hit requires score >= threshold AND |strong| >= min_strong_hits
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .paths import core_root

REGISTRY_NAME = "playbooks.json"
FALLBACK_ID = "_common"
STRONG_WEIGHT = 0.15
MEDIUM_WEIGHT = 0.05
EXPLICIT_BONUS = 0.45
NEGATIVE_PENALTY = 0.30


def default_dir(cfg: Any = None) -> Path:
    """Resolve the playbook directory (config override > core default)."""
    if cfg is not None and getattr(cfg.playbooks, "dir", ""):
        return Path(cfg.playbooks.dir).expanduser()
    return core_root() / "knowledge_base" / "competition_playbooks"


@dataclass
class Playbook:
    id: str
    label: str = ""
    file: str = ""
    year: int = 0
    problem: str = ""
    problem_types: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    strong: list[str] = field(default_factory=list)
    medium: list[str] = field(default_factory=list)
    negative: list[str] = field(default_factory=list)
    evidence: str = ""

    def path(self, base: Path) -> Path:
        return base / (self.file or f"{self.id}.md")


@dataclass
class Registry:
    base: Path
    threshold: float
    min_strong_hits: int
    fallback: str
    playbooks: list[Playbook]

    def get(self, playbook_id: str) -> Playbook | None:
        for p in self.playbooks:
            if p.id == playbook_id:
                return p
        return None


@dataclass
class Match:
    playbook_id: str
    label: str
    score: float
    strong_hits: list[str]
    medium_hits: list[str]
    negative_hits: list[str]
    explicit: bool
    hit: bool

    def reason(self) -> str:
        parts = []
        if self.explicit:
            parts.append("题面显式给出年份/题号")
        if self.strong_hits:
            parts.append("强指纹 " + "、".join(self.strong_hits[:6]))
        if self.negative_hits:
            parts.append("反例词 " + "、".join(self.negative_hits[:4]) + "（已扣分）")
        return "；".join(parts) or "无指纹命中"

    def as_dict(self) -> dict[str, Any]:
        return {
            "playbook": self.playbook_id,
            "label": self.label,
            "score": round(self.score, 3),
            "hit": self.hit,
            "strong_hits": self.strong_hits,
            "medium_hits": self.medium_hits,
            "negative_hits": self.negative_hits,
            "explicit": self.explicit,
            "reason": self.reason(),
        }


def normalize(text: str) -> str:
    """Lowercase + drop whitespace/punctuation so '定 向 源' matches '定向源'."""
    t = text.lower()
    t = re.sub(r"[\s\u3000]+", "", t)
    t = re.sub(r"[，。、；：？！“”‘’（）《》【】\-—_/\\|·,.;:!?()\[\]{}\"'`~]", "", t)
    return t


def load_registry(base: Path | None = None) -> Registry:
    base = base or default_dir()
    reg_file = base / REGISTRY_NAME
    if not reg_file.exists():
        return Registry(base=base, threshold=0.30, min_strong_hits=2,
                        fallback=FALLBACK_ID, playbooks=[])
    data = json.loads(reg_file.read_text(encoding="utf-8"))
    items: list[Playbook] = []
    for raw in data.get("playbooks", []):
        fp = raw.get("fingerprints", {})
        items.append(Playbook(
            id=raw.get("id", ""),
            label=raw.get("label", ""),
            file=raw.get("file", ""),
            year=int(raw.get("year") or 0),
            problem=str(raw.get("problem") or ""),
            problem_types=list(raw.get("problem_types") or []),
            aliases=list(raw.get("aliases") or []),
            strong=list(fp.get("strong") or []),
            medium=list(fp.get("medium") or []),
            negative=list(fp.get("negative") or []),
            evidence=raw.get("evidence", ""),
        ))
    return Registry(
        base=base,
        threshold=float(data.get("threshold", 0.30)),
        min_strong_hits=int(data.get("min_strong_hits", 2)),
        fallback=data.get("fallback", FALLBACK_ID),
        playbooks=items,
    )


def _explicit_hint(problem: Playbook, text: str) -> bool:
    """True when the task text names this playbook's year+problem letter."""
    if not problem.year or not problem.problem:
        return False
    t = normalize(text)
    year_ok = str(problem.year) in t or f"{str(problem.year)[2:]}年" in t
    letter = problem.problem.lower()
    problem_ok = any(k in t for k in (f"{letter}题", f"{letter}问", f"{problem.year}{letter}"))
    return year_ok and problem_ok


def score_one(problem: Playbook, text: str) -> Match:
    t = normalize(text)
    strong = [k for k in problem.strong if normalize(k) and normalize(k) in t]
    medium = [k for k in problem.medium if normalize(k) and normalize(k) in t]
    negative = [k for k in problem.negative if normalize(k) and normalize(k) in t]
    explicit = _explicit_hint(problem, text)
    raw = STRONG_WEIGHT * len(strong) + MEDIUM_WEIGHT * len(medium)
    if explicit:
        raw += EXPLICIT_BONUS
    score = min(1.0, raw) * (1.0 - min(0.6, NEGATIVE_PENALTY * len(negative)))
    return Match(
        playbook_id=problem.id,
        label=problem.label,
        score=round(score, 4),
        strong_hits=strong,
        medium_hits=medium,
        negative_hits=negative,
        explicit=explicit,
        hit=False,
    )


def match_text(text: str, base: Path | None = None, cfg: Any = None,
               threshold: float | None = None, min_strong_hits: int | None = None) -> dict[str, Any]:
    """Score every playbook; return the routing decision (ready to persist)."""
    reg = load_registry(base or (default_dir(cfg) if cfg is not None else None))
    th = threshold if threshold is not None else (
        getattr(cfg.playbooks, "threshold", 0.0) if cfg is not None else 0.0) or reg.threshold
    need = min_strong_hits if min_strong_hits is not None else reg.min_strong_hits

    ranked = sorted((score_one(p, text) for p in reg.playbooks),
                    key=lambda m: (m.score, len(m.strong_hits)), reverse=True)
    best: Match | None = None
    for m in ranked:
        if m.score >= th and len(m.strong_hits) >= need and not (m.negative_hits and len(m.strong_hits) < need + 1):
            m.hit = True
            best = m
            break

    if best is not None:
        pb = reg.get(best.playbook_id)
        doc = {
            "mode": "hit",
            "playbook": best.playbook_id,
            "label": best.label,
            "score": best.score,
            "threshold": th,
            "strong_hits": best.strong_hits,
            "medium_hits": best.medium_hits,
            "negative_hits": best.negative_hits,
            "explicit": best.explicit,
            "reason": best.reason(),
            "playbook_file": str(pb.path(reg.base)) if pb else "",
            "reuse_policy": "structure-and-language-only",
            "must_recompute": True,
            "note": "命中只复用思路链/章节骨架/语言范式；数值、结论、图表数据一律重算。",
            "candidates": [m.as_dict() for m in ranked[:5]],
            "matched_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
    else:
        doc = {
            "mode": "common",
            "playbook": reg.fallback,
            "label": "公共骨架（未命中专项剧本）",
            "score": ranked[0].score if ranked else 0.0,
            "threshold": th,
            "strong_hits": ranked[0].strong_hits if ranked else [],
            "medium_hits": ranked[0].medium_hits if ranked else [],
            "negative_hits": ranked[0].negative_hits if ranked else [],
            "explicit": ranked[0].explicit if ranked else False,
            "reason": ("最强候选 " + (ranked[0].playbook_id if ranked else "-")
                       + f" 得分 {ranked[0].score if ranked else 0.0:.2f} 未达阈值 {th:.2f}"),
            "playbook_file": str((reg.base / f"{reg.fallback}.md")),
            "reuse_policy": "public-skeleton-only",
            "must_recompute": True,
            "note": "无命中：按 _common.md 公共骨架推进，并在报告中声明未命中。",
            "candidates": [m.as_dict() for m in ranked[:5]],
            "matched_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
    return doc


def load_playbook(playbook_id: str, base: Path | None = None) -> tuple[Playbook | None, str]:
    """Return (meta, markdown body). `_common` returns (None, body)."""
    reg = load_registry(base)
    if playbook_id in ("", FALLBACK_ID):
        path = reg.base / f"{FALLBACK_ID}.md"
        return None, path.read_text(encoding="utf-8") if path.exists() else ""
    pb = reg.get(playbook_id)
    if pb is None:
        return None, ""
    p = pb.path(reg.base)
    return pb, p.read_text(encoding="utf-8") if p.exists() else ""


def list_playbooks(base: Path | None = None) -> list[dict[str, Any]]:
    reg = load_registry(base)
    out = []
    for p in reg.playbooks:
        out.append({
            "id": p.id,
            "label": p.label,
            "year": p.year,
            "problem": p.problem,
            "types": p.problem_types,
            "strong": len(p.strong),
            "medium": len(p.medium),
            "negative": len(p.negative),
            "file": str(p.path(reg.base)),
            "exists": p.path(reg.base).exists(),
        })
    return out

def forced_activation(playbook_id: str, base: Path | None = None) -> dict[str, Any]:
    """Explicit user choice: mark the playbook as hit without fingerprint evidence.

    Still recorded honestly (`reason` says user-forced), so audits can tell an
    automatic hit from a deliberate one.
    """
    reg = load_registry(base)
    pb = reg.get(playbook_id)
    if pb is None:
        return {"mode": "common", "playbook": reg.fallback,
                "label": "未找到剧本，回落公共骨架", "score": 0.0,
                "threshold": reg.threshold, "strong_hits": [], "medium_hits": [],
                "negative_hits": [], "explicit": False,
                "reason": f"playbook '{playbook_id}' not found",
                "playbook_file": str(reg.base / f"{reg.fallback}.md"),
                "reuse_policy": "public-skeleton-only", "must_recompute": True,
                "candidates": [], "matched_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    return {
        "mode": "hit",
        "playbook": pb.id,
        "label": pb.label,
        "score": 1.0,
        "threshold": reg.threshold,
        "strong_hits": [],
        "medium_hits": [],
        "negative_hits": [],
        "explicit": True,
        "forced": True,
        "reason": "用户显式指定（无指纹打分；审计可见 forced=true）",
        "playbook_file": str(pb.path(reg.base)),
        "reuse_policy": "structure-and-language-only",
        "must_recompute": True,
        "note": "强制激活仍只复用结构/语言；数值、结论、图表数据一律重算。",
        "candidates": [],
        "matched_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
