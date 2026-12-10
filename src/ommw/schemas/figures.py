"""Figure & table registries (workspace/state/figures.jsonl, tables.jsonl)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class FigureRecord(BaseModel):
    figure_id: str  # e.g. F-001
    generator: str = ""  # script under code/ that produced it
    data: str = ""  # source data path/hash
    result_ids: list[str] = Field(default_factory=list)  # Result IDs plotted
    caption: str = ""
    purpose: str = ""
    section: str = ""
    output: str = ""  # relative path to the figure file
    # Provenance for reproducible re-rendering. A structure figure must name the
    # renderer (backend) and the spec it came from, otherwise the style gate
    # cannot tell a workflow-rendered diagram from a hand-drawn sketch.
    backend: str = ""   # e.g. ommw.visualization.flowchart | matplotlib
    spec: str = ""      # spec/notebook path the figure was rendered from
    palette: str = ""   # named palette used by the renderer


class TableRecord(BaseModel):
    table_id: str  # e.g. T-001
    generator: str = ""
    data: str = ""
    result_ids: list[str] = Field(default_factory=list)
    section: str = ""
    caption: str = ""
    output: str = ""
