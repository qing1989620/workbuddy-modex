"""Configuration loading with strict precedence:

    CLI flag > environment variable > config.local.toml > auto-detect > defaults

No machine-specific paths are hardcoded. Empty values mean "auto-detect".
"""
from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]

from .paths import core_root


@dataclass
class LatexConfig:
    texlive_root: str = ""
    bin_dir: str = ""  # e.g. <texlive>/2026/bin/windows
    engine: str = "xelatex"


@dataclass
class WordConfig:
    pandoc_path: str = ""
    libreoffice_path: str = ""


@dataclass
class WorkbuddyConfig:
    skills_dir: str = ""


@dataclass
class VisualizationConfig:
    """Layer 7 plotting: gallery-driven library + deterministic core backend."""

    plot_lib_path: str = ""  # clone of liouhai/plot-is-all-you-need
    library: str = "plot-is-all-you-need"
    flowchart_style: str = "cumcm-lavender"
    max_candidates: int = 6


@dataclass
class IllustrationConfig:
    """Layer 7/9 illustration: scientific-illustrator (PPT / WPS / draw.io)."""

    repo_path: str = ""  # clone of icebird1998/scientific-illustrator
    host_application: str = "powerpoint"  # powerpoint | wps | drawio
    node_path: str = ""


@dataclass
class PlaybookConfig:
    """Competition playbook routing (hit mechanism)."""

    dir: str = ""  # default: <core>/knowledge_base/competition_playbooks
    threshold: float = 0.0  # 0 = use registry value


@dataclass
class ProviderConfig:
    enabled: bool = False
    path: str = ""
    commit: str = ""


@dataclass
class OutputConfig:
    default_mode: str = "latex"  # latex | word | dual
    default_rigor: str = "strict"  # quick | strict | competition | research


@dataclass
class Config:
    latex: LatexConfig = field(default_factory=LatexConfig)
    word: WordConfig = field(default_factory=WordConfig)
    workbuddy: WorkbuddyConfig = field(default_factory=WorkbuddyConfig)
    visualization: VisualizationConfig = field(default_factory=VisualizationConfig)
    illustration: IllustrationConfig = field(default_factory=IllustrationConfig)
    playbooks: PlaybookConfig = field(default_factory=PlaybookConfig)
    providers: dict[str, ProviderConfig] = field(default_factory=dict)
    output: OutputConfig = field(default_factory=OutputConfig)
    source: str = "defaults"  # where the loaded config came from

    def provider(self, name: str) -> ProviderConfig:
        return self.providers.get(name, ProviderConfig())


def _config_path() -> Path | None:
    """Resolve the local config path: OMMW_CONFIG env, else config.local.toml in core root."""
    env = os.environ.get("OMMW_CONFIG")
    if env:
        return Path(env).expanduser()
    candidate = core_root() / "config.local.toml"
    return candidate if candidate.exists() else None


def load_config() -> Config:
    """Load configuration honoring the documented precedence."""
    cfg = Config(source="defaults")

    # 1. local config file (lowest non-default layer)
    path = _config_path()
    if path and path.exists():
        with path.open("rb") as f:
            data = tomllib.load(f)
        cfg.source = str(path)
        if "latex" in data:
            cfg.latex = LatexConfig(**_known(data["latex"], LatexConfig))
        if "word" in data:
            cfg.word = WordConfig(**_known(data["word"], WordConfig))
        if "workbuddy" in data:
            cfg.workbuddy = WorkbuddyConfig(**_known(data["workbuddy"], WorkbuddyConfig))
        if "visualization" in data:
            cfg.visualization = VisualizationConfig(**_known(data["visualization"], VisualizationConfig))
        if "illustration" in data:
            cfg.illustration = IllustrationConfig(**_known(data["illustration"], IllustrationConfig))
        if "playbooks" in data:
            cfg.playbooks = PlaybookConfig(**_known(data["playbooks"], PlaybookConfig))
        if "output" in data:
            cfg.output = OutputConfig(**_known(data["output"], OutputConfig))
        for pname, pdata in data.get("providers", {}).items():
            cfg.providers[pname] = ProviderConfig(**_known(pdata, ProviderConfig))

    # 2. environment variables override file values
    if v := os.environ.get("TEXLIVE_HOME"):
        cfg.latex.texlive_root = v
    if v := os.environ.get("TEXLIVE_BIN"):
        cfg.latex.bin_dir = v
    if v := os.environ.get("PANDOC_PATH"):
        cfg.word.pandoc_path = v
    if v := os.environ.get("LIBREOFFICE_PATH"):
        cfg.word.libreoffice_path = v
    if v := os.environ.get("WORKBUDDY_SKILLS_DIR"):
        cfg.workbuddy.skills_dir = v
    if v := os.environ.get("PLOT_LIB_HOME"):
        cfg.visualization.plot_lib_path = v
    if v := os.environ.get("ILLUSTRATION_HOME"):
        cfg.illustration.repo_path = v
    if v := os.environ.get("OMMW_PLAYBOOK_DIR"):
        cfg.playbooks.dir = v

    return cfg


def _known(data: dict, cls: type) -> dict:
    """Drop unknown keys so a newer config file never bricks an older core."""
    allowed = set(getattr(cls, "__dataclass_fields__", {}))
    return {k: v for k, v in data.items() if k in allowed}


# ---------------------------------------------------------------------------
# Auto-detection helpers (used by doctor). Empty config values fall through
# to these. They never mutate global state.
# ---------------------------------------------------------------------------


def which(name: str) -> str | None:
    """shutil.which wrapper returning a native string or None."""
    found = shutil.which(name)
    return found if found else None


def detect_texlive_bin(cfg: Config) -> Path | None:
    """Locate a TeX Live bin directory containing latexmk/xelatex.

    Precedence: explicit `[latex] bin_dir` > `texlive_root` (any layout) >
    common install roots > PATH.
    """
    # 0. explicit bin dir (most reliable on Windows: .../texlive/2026/bin/windows)
    if cfg.latex.bin_dir:
        b = Path(cfg.latex.bin_dir)
        if b.is_dir() and ((b / "latexmk.exe").exists() or (b / "latexmk").exists()):
            return b

    candidates: list[Path] = []
    if cfg.latex.texlive_root:
        root = Path(cfg.latex.texlive_root)
        # A root may itself be the bin dir (user passed .../bin/windows).
        if (root / "latexmk.exe").exists() or (root / "latexmk").exists():
            candidates.insert(0, root)
        candidates.extend(_texlive_bin_subdirs(root))
    # Common install locations (auto-detect only; never hardcoded into core logic).
    if sys.platform.startswith("win"):
        candidates += [
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "TeX Live",
            Path("C:/texlive"),
        ]
        # Machine-specific roots come from the environment, never from source.
        if os.environ.get("TEXLIVE_ROOT"):
            candidates.insert(0, Path(os.environ["TEXLIVE_ROOT"]))
        # `tlmgr --version` location
    else:
        candidates += [Path("/usr/local/texlive"), Path("/usr"), Path("/opt/homebrew")]

    for c in candidates:
        for b in _texlive_bin_subdirs(c):
            if (b / "latexmk").exists() or (b / "latexmk.exe").exists():
                return b
    # Fallback: PATH lookup
    for tool in ("latexmk", "xelatex"):
        found = which(tool)
        if found:
            return Path(found).resolve().parent
    return None


def _texlive_bin_subdirs(root: Path) -> list[Path]:
    """Given a TeX Live root, return candidate bin dirs (year/bin/<arch>)."""
    out: list[Path] = []
    if not root.exists():
        return out
    if (root / "bin").is_dir():
        # Layout: <root>/bin/windows, <root>/bin/x86_64-linux ...
        for sub in (root / "bin").iterdir():
            if sub.is_dir():
                out.append(sub)
    else:
        # Layout: <root>/2026/bin/windows
        for year in sorted(root.iterdir(), reverse=True):
            if year.is_dir() and (year / "bin").is_dir():
                for sub in (year / "bin").iterdir():
                    if sub.is_dir():
                        out.append(sub)
    return out


def detect_pandoc(cfg: Config) -> str | None:
    if cfg.word.pandoc_path:
        p = Path(cfg.word.pandoc_path)
        return str(p) if p.exists() else None
    return which("pandoc")


def detect_libreoffice(cfg: Config) -> str | None:
    if cfg.word.libreoffice_path:
        p = Path(cfg.word.libreoffice_path)
        return str(p) if p.exists() else None
    for n in ("soffice", "libreoffice"):
        found = which(n)
        if found:
            return found
    if sys.platform.startswith("win"):
        for base in (Path(os.environ.get("ProgramFiles", "C:/Program Files")),
                     Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)"))):
            cand = base / "LibreOffice" / "program" / "soffice.exe"
            if cand.exists():
                return str(cand)
    return None


def detect_workbuddy_skills_dir(cfg: Config) -> Path | None:
    if cfg.workbuddy.skills_dir:
        p = Path(cfg.workbuddy.skills_dir)
        return p if p.exists() else None
    # Auto-detect user-level then project-level.
    home = Path(os.path.expanduser("~")) / ".workbuddy" / "skills"
    if home.exists():
        return home
    proj = core_root() / ".workbuddy" / "skills"
    return proj if proj.exists() else None


def detect_plot_lib(cfg: Config) -> Path | None:
    """Locate the plot-is-all-you-need library (gallery + scripts)."""
    if cfg.visualization.plot_lib_path:
        p = Path(cfg.visualization.plot_lib_path).expanduser()
        if (p / "gallery").is_dir():
            return p
    candidates = [
        core_root() / "vendor" / "plot-is-all-you-need",
        Path(os.path.expanduser("~")) / ".workbuddy" / "skills" / "plot-is-all-you-need",
        Path(os.path.expanduser("~")) / ".claude" / "skills" / "plot-is-all-you-need",
        Path(os.path.expanduser("~")) / ".agents" / "skills" / "plot-is-all-you-need",
    ]
    for c in candidates:
        if (c / "gallery").is_dir():
            return c
    return None


def detect_illustration_repo(cfg: Config) -> Path | None:
    """Locate a scientific-illustrator clone containing the plugin bundle."""
    marker = Path("plugins") / "scientific-illustrator" / ".mcp.json"
    if cfg.illustration.repo_path:
        p = Path(cfg.illustration.repo_path).expanduser()
        if (p / marker).exists():
            return p
    candidates = [
        core_root() / "vendor" / "scientific-illustrator",
        Path(os.path.expanduser("~")) / ".codex" / "plugins" / "scientific-illustrator",
    ]
    for c in candidates:
        if (c / marker).exists():
            return c
    return None
