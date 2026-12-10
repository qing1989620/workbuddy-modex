"""PDF measurement helpers: real page count and body page span.

Why this module exists
----------------------
The naive counter ``data.count(b"/Type /Page")`` returns 0 on every PDF written
by a modern xelatex, because page objects live inside compressed object
streams. A page-limit gate built on that counter therefore passes *silently*
on a 36-page paper -- which is exactly what happened before a human measured
the PDF by hand. Same for the body/total distinction: "正文 ≤ 30 页" cannot be
checked against a total page count that includes references and appendix.

Both helpers are dependency-free. ``pdf_page_texts`` uses poppler's
``pdftotext`` when it is installed (TeX Live ships it) and degrades to an empty
list, so callers fall back to their own heuristic instead of guessing.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import zlib
from pathlib import Path

RE_STREAM_START = re.compile(rb"stream\r?\n")

# Headings that mark the start of back matter (not part of the graded body).
BACK_MATTER_PAT = re.compile(
    r"^\s*(参考文献|參考文獻|References|Bibliography|附录|附錄|Appendix|"
    r"AI\s*工具使用声明|AI\s*使用声明|AI\s*Usage\s*Statement)",
    re.MULTILINE,
)

BODY_START_PAT = re.compile(r"^\s*(一\s*[、.]?\s*问题重述|1\s+问题重述|问题重述|Introduction)", re.MULTILINE)


def pdf_page_count(pdf: Path) -> int:
    """Page count that survives object-stream compression. 0 = unknown."""
    try:
        data = pdf.read_bytes()
    except OSError:
        return 0

    # 1) uncompressed page objects (older writers)
    n = data.count(b"/Type /Page") - data.count(b"/Type /Pages")
    if n > 0:
        return n

    # 2) page objects inside FlateDecode object streams (any modern writer)
    n = 0
    for m in RE_STREAM_START.finditer(data):
        start = m.end()
        end = data.find(b"endstream", start)
        if end < 0:
            continue
        try:
            chunk = zlib.decompress(data[start:end])
        except zlib.error:
            continue
        n += chunk.count(b"/Type /Page") - chunk.count(b"/Type /Pages")
    if n > 0:
        return n

    # 3) page-tree /Count as a last resort (uncompressed trailers only)
    counts = [int(x) for x in re.findall(rb"/Count\s+(\d+)", data)]
    return max(counts) if counts else 0


def pdf_page_texts(pdf: Path) -> list[str]:
    """Per-page plain text via pdftotext; [] when poppler is unavailable."""
    exe = shutil.which("pdftotext")
    if not exe or not pdf.exists():
        return []
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "paper.txt"
        try:
            subprocess.run([exe, "-layout", str(pdf), str(out)],
                           check=True, capture_output=True, timeout=180)
        except (OSError, subprocess.SubprocessError):
            return []
        if not out.exists():
            return []
        text = out.read_text(encoding="utf-8", errors="ignore")
    return text.split("\f")


def body_page_span(latex_dir: Path) -> tuple[int, int, str] | None:
    """(first_body_page, last_body_page, method) or None when undecidable.

    Body = everything the reviewers score: it starts at the first numbered
    chapter (the abstract page is separate) and ends where references / AI
    statement / appendix begin -- unless body prose still occupies the top of
    that same page, in which case the page belongs to the body.
    """
    pdf = latex_dir / "output" / "main.pdf"
    texts = pdf_page_texts(pdf)
    if texts:
        pages = [(i + 1, t) for i, t in enumerate(texts) if t.strip()]
        start = next((i for i, t in pages if BODY_START_PAT.search(t)), 1)
        if start == 1 and len(pages) > 1:
            start = pages[1][0]  # abstract page is page 1 by rule; body starts after
        back = [(i, t) for i, t in pages if i > start and BACK_MATTER_PAT.search(t)]
        if back:
            page_no, text = back[0]
            m = BACK_MATTER_PAT.search(text)
            before = text[:m.start()] if m else ""
            ends_here = len(re.sub(r"\s", "", before)) > 40
            end = page_no if ends_here else max(page_no - 1, start)
            return start, end, "pdftotext"
    return _aux_body_span(latex_dir)


_AUX_TOC = re.compile(r"\\contentsline\s*\{section\}\{(.*?)\}\{(\d+)\}")


def _aux_body_span(latex_dir: Path) -> tuple[int, int, str] | None:
    aux = latex_dir / "output" / "main.aux"
    if not aux.exists():
        return None
    marks: dict[str, int] = {}
    text = aux.read_text(encoding="utf-8", errors="ignore")
    for line in text.splitlines():
        m = _AUX_TOC.search(line)
        if not m:
            continue
        label = re.sub(r"\\numberline\s*\{[^}]*\}|\\[a-zA-Z]+\s*|[{}]", "", m.group(1)).strip()
        marks.setdefault(label, int(m.group(2)))
    if not marks:
        return None
    start = min(marks.values())
    if start <= 1:
        start = min((p for p in marks.values() if p > start), default=start)
    back_pages = [p for label, p in marks.items() if BACK_MATTER_PAT.search(label)]
    if back_pages:
        back = min(back_pages)
        # A body chapter that *starts* on the back-matter page means the page is
        # shared by body and back matter -> count it as body (conservative).
        shared = any(p == back and not BACK_MATTER_PAT.search(label)
                     for label, p in marks.items())
        end = back if shared else max(back - 1, start)
    else:
        end = max(marks.values())
    return start, end, "aux"
