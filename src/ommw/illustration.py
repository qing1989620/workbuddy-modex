"""scientific-illustrator adapter (Layer 7/9: journal-grade editable figures).

Upstream: icebird1998/scientific-illustrator (MIT) — a Codex plugin that redraws
a reference image as *editable objects* inside Microsoft PowerPoint, WPS
Presentation or draw.io, driven by three MCP servers.

What the core does here (deterministic, no guessing):
  - locate the checkout and validate the plugin bundle
  - report which host applications are actually available (node / draw.io / PowerPoint / WPS)
  - emit the canonical prompt for the chosen host, pre-filled with the task context
  - optionally clone the repo at a pinned commit and register its MCP servers
  - fall back honestly: when no host is available, the caller must use the
    vector flowchart renderer instead and mark the figure DEGRADED

We never claim "connected" without evidence: PowerPoint/WPS live control needs
COM (Windows) or the Office.js bridge; draw.io needs its desktop binary.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import detect_illustration_repo
from .paths import core_root

REPO_URL = "https://github.com/icebird1998/scientific-illustrator.git"
PINNED_COMMIT = "3a44435da8715b7d380d5b594259e3f495c5b336"  # v1.5.4
PLUGIN_REL = Path("plugins") / "scientific-illustrator"

PROMPTS: dict[str, str] = {
    "powerpoint": (
        "使用 Scientific Illustrator，在当前 Microsoft PowerPoint 中复刻我上传的参考图。\n"
        "先连接 PowerPoint，检查状态、可用能力、backend 和当前幻灯片；如果没有演示文稿就新建。\n"
        "只有 COM 或 officejs-context-sync 才能声称连接当前窗口；如果使用 OOXML，明确说明正在编辑工作副本。\n"
        "默认在后台绘制，不要反复抢占窗口。优先使用可编辑的文字、形状、连接线、表格和图表。\n"
        "只有无法可靠绘制的最小区域，例如显微照片或复杂纹理，才裁剪为图片插入。\n"
        "按区域逐步绘制，每完成一个区域就检查结构和预览图，有问题先修正再继续。\n"
        "完成后做全图对比检查，保存 PPTX 并导出最终预览图。"
    ),
    "wps": (
        "使用 Scientific Illustrator，在 WPS 演示中复刻我上传的参考图。\n"
        "请将 host_application 明确设为 wps，不要连接 Microsoft PowerPoint；先检查状态和可用能力，\n"
        "确认 target_application=wps 且 microsoft_powerpoint_used=false。如果没有指定要编辑的 PPTX 路径，\n"
        "就新建一个 WPS 可编辑工作副本，不要声称已连接任意未保存的当前窗口。默认在后台按检查点绘制。\n"
        "优先使用可编辑的文字、形状、连接线、表格和图表。只有无法可靠绘制的最小区域，\n"
        "例如显微照片或复杂纹理，才裁剪为图片插入。按区域逐步绘制；每个区域完成后调用刷新，\n"
        "分别检查 open_dispatched、document_open_verified 和 refresh_verified，有问题先修正再继续。\n"
        "完成后做全图对比检查，保存 PPTX 并导出最终预览图。"
    ),
    "drawio": (
        "使用 Scientific Illustrator，连接实时 draw.io 画布并复刻我上传的参考图。\n"
        "优先使用可编辑的文字、图形、连接线、表格、图表和分组对象。\n"
        "只有无法可靠绘制的最小区域，例如显微照片或复杂纹理，才裁剪为图片插入。\n"
        "按区域逐步绘制，每完成一个区域就检查结构和画布截图，有问题先修正再继续。\n"
        "完成后做全图对比检查，保存可编辑 .drawio，并导出宽度为 2000 px 的 PNG 预览图。"
    ),
}

MCP_SERVERS = {
    "drawio-live": {"command": "node", "args": ["scripts/live-server.mjs"]},
    "drawio-file-utils": {"command": "node", "args": ["scripts/server.mjs"]},
    "powerpoint-live": {"command": "node", "args": ["scripts/powerpoint-server.mjs"]},
}


@dataclass
class IllustrationStatus:
    available: bool
    repo: str = ""
    plugin_dir: str = ""
    node: str = ""
    node_version: str = ""
    drawio: str = ""
    powerpoint: str = "unknown"  # present | absent | unknown
    wps: str = "unknown"
    mcp_registered: bool = False
    mcp_config: str = ""
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "available": self.available,
            "repo": self.repo,
            "plugin_dir": self.plugin_dir,
            "node": self.node,
            "node_version": self.node_version,
            "drawio": self.drawio,
            "powerpoint": self.powerpoint,
            "wps": self.wps,
            "mcp_registered": self.mcp_registered,
            "mcp_config": self.mcp_config,
            "notes": self.notes,
        }


def _which(name: str) -> str:
    return shutil.which(name) or ""


def _node_version(node: str) -> str:
    if not node:
        return ""
    try:
        r = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=8)
        return (r.stdout or "").strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _find_drawio() -> str:
    for name in ("draw.io", "drawio", "draw.io.exe"):
        p = _which(name)
        if p:
            return p
    candidates = [
        Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "draw.io" / "draw.io.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "draw.io" / "draw.io.exe",
        Path("/Applications/draw.io.app/Contents/MacOS/draw.io"),
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return ""


def _find_office() -> tuple[str, str]:
    """Return (powerpoint, wps) presence: present | absent | unknown."""
    if not sys.platform.startswith("win"):
        if sys.platform == "darwin":
            pp = Path("/Applications/Microsoft PowerPoint.app")
            wps = Path("/Applications/wpsoffice.app")
            return ("present" if pp.exists() else "absent",
                    "present" if wps.exists() else "absent")
        return ("unknown", "unknown")
    pp = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Microsoft Office" / "root" / "Office16" / "POWERPNT.EXE"
    pp86 = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft Office" / "root" / "Office16" / "POWERPNT.EXE"
    wps = (Path(os.environ.get("LOCALAPPDATA", "")) / "Kingsoft" / "WPS Office" / "ksolaunch.exe")
    return ("present" if (pp.exists() or pp86.exists()) else "absent",
            "present" if wps.exists() else "unknown")


def mcp_config_path() -> Path:
    return Path(os.path.expanduser("~")) / ".workbuddy" / "mcp.json"


def status(cfg: Any = None) -> IllustrationStatus:
    repo = detect_illustration_repo(cfg) if cfg is not None else None
    node = (getattr(getattr(cfg, "illustration", None), "node_path", "") or "") if cfg is not None else ""
    node = node or _which("node")
    pp, wps = _find_office()
    drawio = _find_drawio()
    mcp_file = mcp_config_path()
    registered = False
    if mcp_file.exists():
        try:
            data = json.loads(mcp_file.read_text(encoding="utf-8"))
            servers = data.get("mcpServers", {})
            registered = any(k.startswith(("drawio", "scientific-illustrator", "powerpoint-live"))
                             for k in servers)
        except Exception:
            registered = False

    notes: list[str] = []
    if repo is None:
        notes.append("未找到 scientific-illustrator 仓库；运行 `ommw illustration install` 拉取到 vendor/。")
    if not node:
        notes.append("未找到 node（>=22）；上游 MCP 服务器无法启动。")
    if not drawio:
        notes.append("未找到 draw.io Desktop；draw.io 实时画布不可用。")
    if pp == "absent" and wps == "absent":
        notes.append("未检测到 PowerPoint/WPS；PPT 实时刻绘不可用，将回落到矢量流程图渲染。")

    return IllustrationStatus(
        available=bool(repo and node),
        repo=str(repo) if repo else "",
        plugin_dir=str(repo / PLUGIN_REL) if repo else "",
        node=node,
        node_version=_node_version(node),
        drawio=drawio,
        powerpoint=pp,
        wps=wps,
        mcp_registered=registered,
        mcp_config=str(mcp_file),
        notes=notes,
    )


def prompt_for(host: str = "powerpoint", *, title: str = "", figure_goal: str = "",
               reference_images: list[str] | None = None,
               output_path: str = "", palette: str = "与论文流程图一致（紫系低饱和）") -> str:
    """Build the canonical prompt with the task context filled in."""
    host = (host or "powerpoint").lower()
    if host not in PROMPTS:
        host = "powerpoint"
    head = PROMPTS[host]
    lines = [head, ""]
    lines.append("—— 本次任务上下文 ——")
    if title:
        lines.append(f"图名：{title}")
    if figure_goal:
        lines.append(f"图的目的：{figure_goal}")
    lines.append(f"配色：{palette}；线宽与字号需与论文正文一致，导出后按 300 dpi 使用。")
    if reference_images:
        lines.append("参考图：" + "、".join(reference_images))
    if output_path:
        lines.append(f"保存路径：{output_path}（PPTX 与导出的 PNG/PDF 同名）。")
    lines.append("硬要求：全部文字、箭头、框、表格必须是可编辑对象；不得把整图当图片贴入。")
    lines.append("完成后报告：连接方式（COM / Office.js / OOXML 工作副本）、对象数、导出文件路径。")
    return "\n".join(lines)


def install(cfg: Any = None, *, commit: str = PINNED_COMMIT, dest: Path | None = None,
            register_mcp: bool = False, dry_run: bool = False) -> dict[str, Any]:
    """Clone the upstream repo into vendor/ at a pinned commit (opt-in)."""
    target = dest or (core_root() / "vendor" / "scientific-illustrator")
    result: dict[str, Any] = {
        "target": str(target), "url": REPO_URL, "commit": commit,
        "cloned": False, "registered": False, "dry_run": dry_run, "errors": [],
    }
    if dry_run:
        result["plan"] = [f"git clone {REPO_URL} {target}", f"git -C {target} checkout {commit}"]
        if register_mcp:
            result["plan"].append(f"merge 3 MCP servers into {mcp_config_path()}")
        return result
    if target.exists() and any(target.iterdir()):
        result["errors"].append(f"{target} already exists and is not empty")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run(["git", "clone", "--quiet", REPO_URL, str(target)],
                           check=True, capture_output=True, text=True, timeout=600)
            if commit:
                subprocess.run(["git", "-C", str(target), "checkout", "--quiet", commit],
                               check=True, capture_output=True, text=True, timeout=120)
            result["cloned"] = True
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
            result["errors"].append(f"clone failed: {type(exc).__name__}: {exc}")
    if register_mcp and result["cloned"]:
        result.update(_register_mcp(target))
    return result


def _register_mcp(repo: Path) -> dict[str, Any]:
    """Merge the plugin's MCP servers into ~/.workbuddy/mcp.json (opt-in)."""
    mcp_file = mcp_config_path()
    plugin = repo / PLUGIN_REL
    entries = {}
    for name, spec in MCP_SERVERS.items():
        args = [str(plugin / a) for a in spec["args"]]
        entries[name] = {"command": "node", "args": args,
                         "env": {"SCIENTIFIC_ILLUSTRATOR_HOME": str(plugin)}}
    try:
        data = json.loads(mcp_file.read_text(encoding="utf-8")) if mcp_file.exists() else {}
    except Exception:
        data = {}
    data.setdefault("mcpServers", {}).update(entries)
    try:
        mcp_file.parent.mkdir(parents=True, exist_ok=True)
        mcp_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"registered": True, "mcp_config": str(mcp_file),
                "servers": sorted(entries), "note": "重启 WorkBuddy 后在连接器页信任新服务器"}
    except OSError as exc:
        return {"registered": False, "errors": [f"mcp write failed: {exc}"]}
