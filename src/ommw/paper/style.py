"""Paper style-conformance gates (v0.3) -- lessons that shipped as defects.

Every gate in this module encodes a defect that actually reached a PDF in a
real submission and had to be fixed by hand. They are deterministic source
checks (no model inference), so a defect that was corrected once cannot come
back silently in the next paper.

Scope split with ``hygiene.py`` (R-201..R-208): explicit ``\\underline`` /
pointer-only appendix are already caught there. This module only adds the
defects that hygiene cannot see, so no single mistake is reported twice.

Origin table (problem -> gate -> code):
  * ``\\emph`` rendered as an underline because the class loads ``ulem``
    without ``normalem``; key terms were underlined instead of bold.
    -> emphasis_gate -> EMPH_AS_UNDERLINE_RISK / NO_BOLD_KEY_TERMS
  * narrow ``p{}`` columns justified CJK into "四 组 时 点";
    a table also overflowed the 16 cm text block.
    -> table_layout_gate -> CJK_STRETCHED_IN_FIXED_COLUMN / TABLE_OVERFLOW
  * references were all English, too few, and included a competition notice
    ("全国组委会/竞赛章程") treated as an academic citation.
    -> reference_gate -> REFERENCE_MONOLINGUAL / REFERENCE_TOO_FEW /
       OFFICIAL_NOTICE_CITED / UNCITED_REFERENCE
  * appendix only said "见支撑材料", no core code for Q1-Q4.
    -> appendix_code_gate -> APPENDIX_POINTERS_INSTEAD_OF_CODE /
       APPENDIX_WITHOUT_CODE / APPENDIX_CODE_COVERAGE
  * the framework figure was a hand-drawn seven-box sketch instead of the
    deterministic ``ommw.visualization.flowchart`` renderer.
    -> figure_source_gate -> STRUCTURE_FIGURE_NOT_FROM_WORKFLOW
  * the data-preprocessing chapter described cleaning in prose only, zero
    formulas, because the formula gate only inspected "model" chapters.
    -> data_formula_gate -> DATA_CHAPTER_NO_FORMULA
  * the notation table was moved into a later chapter while editing.
    -> notation_placement_gate -> NOTATION_NOT_OWN_CHAPTER / NOTATION_AFTER_MODELS
  * adding 13 display equations pushed the body over the page budget.
    -> page_budget_gate -> BODY_PAGE_OVER_BUDGET

Honesty rule: these gates check *form*, never meaning. They never decide
whether a formula is correct or a reference is relevant -- only whether the
paper still has the shape that the human reviewer already accepted.
"""
from __future__ import annotations

import re
from pathlib import Path

from .. import atomic
from ..paths import ProjectPaths
from ..verify import VerifyReport
from .density import (
    RE_ALGORITHM,
    RE_CITE,
    analyze_latex_dir,
    classify_chapter,
    strip_comments,
)

# ---------------------------------------------------------------------------
# defaults (a PaperContract may override every one of them)
# ---------------------------------------------------------------------------

DEFAULTS = {
    "emphasis_style": "bold",         # bold | italic | any
    "min_references": 15,             # hard floor; CUMCM target is ~20
    "reference_target": 20,
    "reference_mix": "mixed",         # mixed | zh | en | any
    "require_appendix_code": True,
    "min_appendix_code_blocks": 1,
    "min_data_equations": 3,
    "max_body_pages": 0,              # 0 = no budget enforced
    "text_width_cm": 16.0,            # A4 - 2 x 2.5 cm margins
    "tabcolsep_pt": 4.0,              # commons/preamble.tex sets 4pt
}

CJK = re.compile(r"[\u4e00-\u9fff]")

# A competition notice / rule book is not a scholarly source.
OFFICIAL_NOTICE_PAT = re.compile(
    r"全国大学生数学建模竞赛|全国组委会|竞赛组委会|组织委员会|组委会|"
    r"竞赛章程|竞赛规则|论文格式规范|评阅要点|赛题|高教社杯|"
    r"CUMCM|China\s+Undergraduate\s+Mathematical\s+Contesting|"
    r"全国大学生数学建模竞赛组委会",
    re.IGNORECASE,
)

# Captions/paths that identify a *structure* figure (belongs to the renderer).
STRUCTURE_FIG_PAT = re.compile(
    r"框架|流程|技术路线|路线图|结构图|建模流程|framework|flow\s*chart|"
    r"flowchart|pipeline|roadmap|workflow",
    re.IGNORECASE,
)

DATA_CHAPTER_PAT = re.compile(
    r"数据预处理|数据清洗|数据准备|统一数据层|数据层构建|data\s*processing|"
    r"data\s*cleaning|preprocessing",
    re.IGNORECASE,
)

NOTATION_TITLE_PAT = re.compile(r"符号说明|符号表|notation|symbols?", re.IGNORECASE)


def _opt(options: dict | None, key: str):
    options = options or {}
    return options.get(key, DEFAULTS[key])


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _section_files(pp: ProjectPaths) -> list[Path]:
    d = pp.latex_dir / "sections"
    return sorted(d.glob("*.tex")) if d.exists() else []


def _line_of(text: str, idx: int) -> int:
    return text[:idx].count("\n") + 1


# ---------------------------------------------------------------------------
# 1. EMPHASIS GATE -- no underline; key terms are bold
# ---------------------------------------------------------------------------

def emphasis_gate(pp: ProjectPaths, options: dict | None = None) -> VerifyReport:
    """Emphasis must render as bold, not as a horizontal rule.

    The CUMCM class loads ``ulem`` (it needs ``\\uline`` for the cover form).
    Without ``normalem`` that package redefines ``\\emph`` to mean "underline",
    so every italic emphasis silently becomes a rule -- bibliography journal
    names and run-in headings included. Explicit ``\\underline`` is already
    caught by hygiene R-205; this gate covers the *invisible* variant plus the
    "key terms are bold" requirement.
    """
    rep = VerifyReport()
    style = str(_opt(options, "emphasis_style")).lower()
    main = _read(pp.latex_dir / "main.tex")

    # ulem loaded anywhere in the build, but normalem never passed?
    # Comments are stripped first: a file that merely *mentions* "normalem" in a
    # comment must not look as if the option were set (that bug made this gate
    # silently pass on a paper whose every \\emph was underlined).
    sources = [strip_comments(main),
               strip_comments(_read(pp.latex_dir / "commons" / "preamble.tex"))]
    sources += [strip_comments(_read(p)) for p in sorted(pp.latex_dir.rglob("*.cls"))[:6]]
    sources += [strip_comments(_read(p)) for p in sorted(pp.latex_dir.rglob("*.sty"))[:12]]
    loads_ulem = any(re.search(r"\\(?:RequirePackage|usepackage)(?:\[[^\]]*\])?\s*\{ulem\}",
                               s) for s in sources if s)
    has_normalem = any(
        re.search(r"\\PassOptionsToPackage\s*(?:\[[^\]]*\])?\s*\{\s*normalem\s*\}\s*\{\s*ulem\s*\}",
                  s)
        or re.search(r"\\(?:RequirePackage|usepackage)\s*\[[^\]]*\bnormalem\b[^\]]*\]\s*\{ulem\}", s)
        for s in sources if s)
    if loads_ulem and not has_normalem:
        rep.add("HIGH", "EMPH_AS_UNDERLINE_RISK",
                "the template loads ulem without the normalem option: every \\emph "
                "(bibliography journal names, run-in headings) renders as an underline; "
                "add \\PassOptionsToPackage{normalem}{ulem} before \\documentclass",
                "latex:main.tex")

    # Bold key terms in the modeling chapters (the "重点字眼加粗" requirement).
    if style == "bold":
        analysis = analyze_latex_dir(pp.latex_dir)
        for s in analysis["sections"]:
            if classify_chapter(s.file, s.title) != "model" or s.words < 400:
                continue
            text = strip_comments(_read(pp.latex_dir / "sections" / s.file))
            n_bold = len(re.findall(r"\\textbf\s*\{", text))
            if n_bold == 0:
                rep.add("MEDIUM", "NO_BOLD_KEY_TERMS",
                        f"{Path(s.file).stem}: no \\textbf in a {s.words}-word modeling "
                        "chapter -- key terms (model name, mechanism, constraint) should be "
                        "bold so a reviewer can skim", f"latex:{s.file}")
    return rep


# ---------------------------------------------------------------------------
# 2. TABLE LAYOUT GATE -- CJK in fixed-width justified columns; overflow
# ---------------------------------------------------------------------------

_ENV_START = re.compile(r"\\begin\{(tabular|tabularx|longtable|longtabu)\*?\}")


def iter_tabular(text: str):
    """Yield (spec, body, line_no) for every tabular-like environment."""
    i = 0
    while True:
        m = _ENV_START.search(text, i)
        if not m:
            return
        env = m.group(1)
        j = m.end()
        while j < len(text) and text[j] in " \t\n":
            j += 1
        if j < len(text) and text[j] == "[":
            k = text.find("]", j)
            j = k + 1 if k != -1 else j
        groups = []
        while len(groups) < (2 if env == "tabularx" else 1) and j < len(text) and text[j] == "{":
            depth, k = 0, j
            while k < len(text):
                if text[k] == "{":
                    depth += 1
                elif text[k] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                k += 1
            groups.append(text[j + 1:k])
            j = k + 1
            while j < len(text) and text[j] in " \t\n":
                j += 1
        endm = re.search(r"\\end\{" + env + r"\*?\}", text[j:])
        if not endm:
            return
        spec = groups[-1] if groups else ""
        body = text[j:j + endm.start()]
        yield spec, body, _line_of(text, m.start())
        i = j + endm.end()


def _width_cm(value: str) -> float | None:
    m = re.fullmatch(r"([0-9.]+)\s*(cm|mm|pt|in)?", value.strip())
    if not m:
        return None
    num = float(m.group(1))
    unit = m.group(2) or "cm"
    return {"cm": num, "mm": num / 10.0, "pt": num / 28.4527, "in": num * 2.54}[unit]


def _column_count(spec: str) -> int:
    stripped = re.sub(r"\{[^{}]*\}", "", spec)          # drop p{2.4cm} payloads
    stripped = re.sub(r"[*@!<>|]", "", stripped)
    return len(re.findall(r"[lcrpmbLXCYSR]", stripped))


def table_layout_gate(pp: ProjectPaths, options: dict | None = None) -> VerifyReport:
    """Tables must not stretch CJK or overflow the text block."""
    rep = VerifyReport()
    text_width = float(_opt(options, "text_width_cm"))
    tabcolsep = float(_opt(options, "tabcolsep_pt"))
    for f in _section_files(pp):
        text = strip_comments(_read(f))
        for spec, body, line in iter_tabular(text):
            fixed = re.findall(r"[pmb]\{([0-9.]+\s*(?:cm|mm|pt|in)?)\}", spec)
            ragged = bool(re.search(r">\{\\raggedright|\\raggedright|\bL\{", spec))
            if fixed and CJK.search(body) and not ragged:
                rep.add("MEDIUM", "CJK_STRETCHED_IN_FIXED_COLUMN",
                        "narrow p{}/m{} column holds Chinese: justified CJK pads the "
                        "line into \"四 组 时 点\" spacing; use the ragged-right column "
                        "type L{} or add >{\\raggedright\\arraybackslash}",
                        f"latex:{f.name}:{line}")
            widths = [w for w in (_width_cm(v) for v in fixed) if w is not None]
            if widths:
                cols = max(_column_count(spec), len(widths))
                total = sum(widths) + cols * 2 * tabcolsep / 28.4527
                if total > text_width + 0.05:
                    rep.add("HIGH", "TABLE_OVERFLOW",
                            f"table needs ~{total:.1f} cm of a {text_width:.1f} cm text "
                            f"block ({len(widths)} fixed columns, tabcolsep {tabcolsep}pt): "
                            "shrink numeric columns instead of \\resizebox",
                            f"latex:{f.name}:{line}")
            if "\\resizebox" in body:
                rep.add("MEDIUM", "TABLE_RESIZEBOX",
                        "\\resizebox scales the table type, so its font no longer matches "
                        "the body; set column widths instead",
                        f"latex:{f.name}:{line}")
    return rep


# ---------------------------------------------------------------------------
# 3. REFERENCE GATE -- count, bilingual mix, no competition notices
# ---------------------------------------------------------------------------

_BIB_ENTRY = re.compile(r"@(\w+)\s*\{\s*([^,]+),")


def _parse_bib(text: str) -> list[dict]:
    """Minimal BibTeX entry parser: type, key and the raw field text.

    The whole entry is brace-matched from its opening ``{``; scanning from the
    comma after the key instead stops at the first field's closing brace and
    silently drops every later field (year, journal, doi).
    """
    entries = []
    for m in _BIB_ENTRY.finditer(text):
        if m.group(1).lower() in ("comment", "string", "preamble"):
            continue
        open_idx = text.rfind("{", m.start(), m.end())
        if open_idx < 0:
            continue
        depth, k = 0, open_idx
        while k < len(text):
            if text[k] == "{":
                depth += 1
            elif text[k] == "}":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        entries.append({"type": m.group(1).lower(), "key": m.group(2).strip(),
                        "raw": text[m.end():k]})
    return entries


def _bib_field(raw: str, name: str) -> str:
    """Value of one BibTeX field, brace-balanced.

    A regex cannot do this: Chinese author lists are written as
    ``author = {{吴丽芳, 林小玲, 等}}`` to stop BibTeX splitting the names, so
    the value is a *nested* brace group and simple ``\\{([^{}]*)\\}`` matching
    reports "no author" for every correct Chinese entry.
    """
    m = re.search(r"(?<![A-Za-z])" + name + r"\s*=\s*", raw, re.IGNORECASE)
    if not m:
        return ""
    i = m.end()
    while i < len(raw) and raw[i] in " \t\n":
        i += 1
    if i >= len(raw):
        return ""
    if raw[i] == '"':
        j = raw.find('"', i + 1)
        return raw[i + 1:j] if j > i else ""
    if raw[i] != "{":
        j = i
        while j < len(raw) and raw[j] not in ",\n":
            j += 1
        return raw[i:j].strip()
    depth, k = 0, i
    while k < len(raw):
        if raw[k] == "{":
            depth += 1
        elif raw[k] == "}":
            depth -= 1
            if depth == 0:
                break
        k += 1
    value = raw[i + 1:k]
    while value.startswith("{") and value.endswith("}"):
        value = value[1:-1]
    return value.strip()


def _bib_files(pp: ProjectPaths) -> list[Path]:
    for d in (pp.latex_dir / "bibliography", pp.latex_dir):
        if d.exists():
            found = sorted(d.glob("*.bib"))
            if found:
                return found
    return []


def reference_gate(pp: ProjectPaths, options: dict | None = None) -> VerifyReport:
    """Reference list: enough entries, bilingual, scholarly, actually cited."""
    rep = VerifyReport()
    files = _bib_files(pp)
    if not files:
        rep.add("MEDIUM", "NO_BIB_FOUND",
                "no .bib file under paper/latex: reference quality cannot be audited",
                str(pp.latex_dir))
        return rep

    entries: list[dict] = []
    for f in files:
        entries += _parse_bib(_read(f))

    n = len(entries)
    min_refs = int(_opt(options, "min_references"))
    target = int(_opt(options, "reference_target"))
    if n < min_refs:
        rep.add("HIGH", "REFERENCE_TOO_FEW",
                f"{n} bibliography entries (< {min_refs}); a CUMCM paper needs ~{target} "
                "verifiable sources to carry the literature review and method provenance",
                str(files[0]))
    elif n < target:
        rep.add("MEDIUM", "REFERENCE_BELOW_TARGET",
                f"{n} entries (< target {target})", str(files[0]))

    zh, en = [], []
    for e in entries:
        blob = e["raw"]
        (zh if CJK.search(_bib_field(blob, "author")) or CJK.search(
            _bib_field(blob, "title")) else en).append(e)
    mix = str(_opt(options, "reference_mix")).lower()
    if mix == "mixed" and entries and (not zh or not en):
        missing = "Chinese" if not zh else "English"
        rep.add("HIGH", "REFERENCE_MONOLINGUAL",
                f"all {n} entries are monolingual: no {missing} source; CUMCM expects "
                "Chinese clinical/domain literature plus international method papers",
                str(files[0]))
    elif mix == "zh" and entries and not zh:
        rep.add("HIGH", "REFERENCE_MONOLINGUAL", "no Chinese entry", str(files[0]))
    elif mix == "en" and entries and not en:
        rep.add("HIGH", "REFERENCE_MONOLINGUAL", "no English entry", str(files[0]))

    for e in entries:
        blob = e["raw"]
        title = _bib_field(blob, "title")
        venue = (_bib_field(blob, "journal") or _bib_field(blob, "booktitle")
                 or _bib_field(blob, "publisher") or _bib_field(blob, "organization")
                 or _bib_field(blob, "howpublished"))
        author = _bib_field(blob, "author")
        hit = OFFICIAL_NOTICE_PAT.search(" ".join((title, venue, author, e["key"])))
        if hit:
            rep.add("HIGH", "OFFICIAL_NOTICE_CITED",
                    f"entry {e['key']} cites a competition notice / rule book "
                    f"(\"{hit.group(0)}\"); rules and organizer documents are not "
                    "scholarly sources -- cite the underlying literature instead",
                    f"{files[0].name}:{e['key']}")
        if not author:
            rep.add("MEDIUM", "REFERENCE_NO_AUTHOR",
                    f"entry {e['key']} has no author field", f"{files[0].name}:{e['key']}")
        if not _bib_field(blob, "year"):
            rep.add("LOW", "REFERENCE_NO_YEAR",
                    f"entry {e['key']} has no year", f"{files[0].name}:{e['key']}")

    # Every entry must actually appear in the text, otherwise the list is padded.
    cited: set[str] = set()
    for f in _section_files(pp):
        for m in RE_CITE.finditer(strip_comments(_read(f))):
            cited |= {k.strip() for k in m.group(1).split(",") if k.strip()}
    uncited = [e["key"] for e in entries if e["key"] not in cited]
    if uncited:
        rep.add("MEDIUM", "UNCITED_REFERENCE",
                f"{len(uncited)} bibliography entries are never cited in the body: "
                + ", ".join(uncited[:6]) + ("..." if len(uncited) > 6 else ""),
                str(files[0]))
    return rep


# ---------------------------------------------------------------------------
# 4. APPENDIX CODE GATE -- the appendix must BE the core code
# ---------------------------------------------------------------------------

def appendix_code_gate(pp: ProjectPaths, options: dict | None = None) -> VerifyReport:
    """Appendix code must COVER the questions, not just exist once.

    hygiene R-204 already fails an appendix that only points elsewhere or has
    no listing at all. This gate answers the next question: is there one core
    routine per modeling chapter, and is the printed code real?
    """
    rep = VerifyReport()
    if not bool(_opt(options, "require_appendix_code")):
        return rep
    main = _read(pp.latex_dir / "main.tex")
    appendix_files = [p for p in _section_files(pp)
                      if "appendix" in p.stem.lower() or "\\appendix" in _read(p)]
    if not appendix_files and "\\appendix" in main:
        appendix_files = [pp.latex_dir / "main.tex"]
    analysis = analyze_latex_dir(pp.latex_dir)
    n_model = max(1, sum(1 for s in analysis["sections"]
                         if classify_chapter(s.file, s.title) == "model"))

    if not appendix_files:
        rep.add("MEDIUM", "NO_APPENDIX",
                "no appendix: the Q1-Q4 core code has no place in the paper",
                "latex:main.tex")
        return rep

    min_blocks = int(_opt(options, "min_appendix_code_blocks"))
    blocks = 0
    placeholders = []
    for f in appendix_files:
        text = strip_comments(_read(f))
        blocks += len(RE_ALGORITHM.findall(text))
        if re.search(r"#\s*TODO|\bpass\s*#\s*omitted|略\s*$", text, re.MULTILINE):
            placeholders.append(f.name)

    if blocks == 0:
        # hygiene R-204 owns the "no listing at all" verdict; stay silent here
        # so the author does not read the same defect twice.
        return rep
    if blocks < min_blocks * n_model:
        rep.add("HIGH", "APPENDIX_CODE_COVERAGE",
                f"{blocks} code listing(s) for {n_model} modeling chapters: each question "
                "needs its own core routine (grouping DP, AFT fit, calibration...), "
                "one blob is not enough", f"latex:{appendix_files[0].name}")
    if placeholders:
        rep.add("MEDIUM", "APPENDIX_CODE_PLACEHOLDER",
                f"code listing in {placeholders[0]} contains TODO/省略 marks",
                f"latex:{placeholders[0]}")
    return rep


# ---------------------------------------------------------------------------
# 5. FIGURE SOURCE GATE -- structure figures come from the renderer
# ---------------------------------------------------------------------------

def figure_source_gate(pp: ProjectPaths, options: dict | None = None) -> VerifyReport:
    """A framework/flow figure must be produced by ommw.visualization.flowchart."""
    rep = VerifyReport()
    records = atomic.read_jsonl(pp.figures_index)
    if not records:
        return rep
    for r in records:
        fid = r.get("figure_id", "?")
        caption = " ".join(str(r.get(k, "")) for k in ("caption", "path", "output", "purpose"))
        generator = str(r.get("generator", ""))
        backend = str(r.get("backend", ""))
        spec = str(r.get("spec", ""))
        if not generator:
            rep.add("MEDIUM", "FIGURE_WITHOUT_GENERATOR",
                    f"{fid} has no generator recorded: provenance unverifiable "
                    "(register with `ommw plot --register` or `ommw flowchart --register`)",
                    fid)
        if not (STRUCTURE_FIG_PAT.search(caption) or STRUCTURE_FIG_PAT.search(fid)):
            continue
        from_renderer = ("flowchart" in generator.lower()
                         or "flowchart" in backend.lower()
                         or "ommw.visualization" in backend.lower())
        if not from_renderer:
            rep.add("HIGH", "STRUCTURE_FIGURE_NOT_FROM_WORKFLOW",
                    f"structure figure {fid} (\"{caption.strip()[:40]}\") was not produced by "
                    "ommw.visualization.flowchart: hand-drawn box diagrams lose the palette, "
                    "orthogonal routing and CJK safety of the renderer -- re-render from a "
                    "spec yaml and register it",
                    fid)
        elif not spec:
            rep.add("LOW", "FLOWCHART_SPEC_NOT_RECORDED",
                    f"{fid} came from the flowchart renderer but its spec file is not "
                    "recorded, so the figure cannot be re-rendered reproducibly", fid)
    return rep


# ---------------------------------------------------------------------------
# 6. DATA CHAPTER FORMULA GATE -- cleaning is modeling too
# ---------------------------------------------------------------------------

def is_data_chapter(section_file: str, title: str = "") -> bool:
    stem = Path(section_file).stem.lower()
    if stem in ("data", "data-processing", "preprocessing", "cleaning"):
        return True
    return bool(DATA_CHAPTER_PAT.search(title or "") or DATA_CHAPTER_PAT.search(stem))


def data_formula_gate(pp: ProjectPaths, options: dict | None = None) -> VerifyReport:
    """The preprocessing chapter must state its transforms as formulas."""
    rep = VerifyReport()
    req = int(_opt(options, "min_data_equations"))
    analysis = analyze_latex_dir(pp.latex_dir)
    found = False
    for s in analysis["sections"]:
        if not is_data_chapter(s.file, s.title):
            continue
        found = True
        if s.is_placeholder or s.words < 150:
            continue
        if s.display_equations >= req:
            continue
        sev = "HIGH" if s.display_equations == 0 else "MEDIUM"
        rep.add(sev, "DATA_CHAPTER_NO_FORMULA",
                f"{Path(s.file).stem}: {s.display_equations} display equation(s) in a "
                f"{s.words}-word preprocessing chapter (< {req}); week rounding, unit "
                "conversion, threshold indicator, censoring interval and aggregation "
                "are equations, not prose",
                f"latex:{s.file}")
    if not found:
        rep.add("MEDIUM", "NO_DATA_CHAPTER",
                "no data-preprocessing chapter detected: cleaning has no written "
                "specification and downstream numbers lose their provenance", "latex")
    return rep


# ---------------------------------------------------------------------------
# 7. NOTATION PLACEMENT GATE -- the symbol table stays its own chapter
# ---------------------------------------------------------------------------

def notation_placement_gate(pp: ProjectPaths, options: dict | None = None) -> VerifyReport:
    """Symbol table: own chapter, before the model chapter, present as a table."""
    rep = VerifyReport()
    main = _read(pp.latex_dir / "main.tex")
    notation = None
    for p in _section_files(pp):
        text = _read(p)
        if "notation" in p.stem.lower():
            notation = p
            break
        # Match the chapter TITLE only: a model chapter that merely does
        # \input{sections/notation} must not be mistaken for the symbol chapter.
        m = re.search(r"\\(?:sub)?section\*?\{([^}]*)\}", text)
        if m and NOTATION_TITLE_PAT.search(m.group(1)):
            notation = p
            break
    if notation is None:
        rep.add("MEDIUM", "NO_NOTATION_CHAPTER",
                "no notation chapter: symbols are then defined ad hoc in each chapter",
                "latex")
        return rep

    text = strip_comments(_read(notation))
    if not re.match(r"\s*\\section\*?\{", text):
        rep.add("MEDIUM", "NOTATION_NOT_OWN_CHAPTER",
                f"{notation.name} does not start with \\section: the symbol table was "
                "folded into another chapter (it must stay its own chapter so the "
                "reviewer finds it where the prompt expects it)",
                f"latex:{notation.name}")
    if not list(iter_tabular(text)):
        rep.add("MEDIUM", "NOTATION_NOT_TABLE",
                f"{notation.name} has no tabular: symbols must be a 3-column table "
                "(symbol / meaning / unit)", f"latex:{notation.name}")

    # Order: notation must be \input before the model chapter.
    def _pos(needle: str) -> int:
        i = main.find(needle)
        return i if i >= 0 else 10 ** 9

    note_pos = _pos(f"sections/{notation.stem}")
    model_pos = min(_pos("sections/models"), _pos("sections/model"))
    if note_pos > model_pos:
        rep.add("MEDIUM", "NOTATION_AFTER_MODELS",
                "notation is \\input after the modeling chapter: symbols must be declared "
                "before first use", "latex:main.tex")

    # Nested inclusion: models.tex pulling notation in is the same defect.
    for f in _section_files(pp):
        if f.stem == notation.stem:
            continue
        if re.search(r"\\input\{[^}]*" + re.escape(notation.stem) + r"[^}]*\}",
                     _read(f)):
            rep.add("MEDIUM", "NOTATION_IN_MODEL_CHAPTER",
                    f"{f.name} \\input{{}}s the notation chapter: the symbol table was "
                    "moved inside another chapter", f"latex:{f.name}")
    return rep


# ---------------------------------------------------------------------------
# 8. PAGE BUDGET GATE -- body pages, not total pages
# ---------------------------------------------------------------------------

def page_budget_gate(pp: ProjectPaths, options: dict | None = None) -> VerifyReport:
    """Body pages (abstract page and back matter excluded) vs the budget.

    Total page count is the wrong measurement for "正文 ≤ 30 页": references and
    appendix are explicitly unlimited. This gate measures the span the
    reviewers actually score, and therefore also catches the regression where
    adding display equations pushed the body over the limit while the total
    looked unchanged.
    """
    rep = VerifyReport()
    limit = int(_opt(options, "max_body_pages"))
    if not limit:
        try:
            from ..competition import load_profile

            profile = load_profile(pp)
        except Exception:  # profile support is optional
            profile = None
        if profile and profile.page_limit and getattr(
                profile, "page_limit_scope", "total") == "body":
            limit = int(profile.page_limit)
    if not limit:
        return rep

    from ..pdf import body_page_span

    span = body_page_span(pp.latex_dir)
    if not span:
        rep.add("LOW", "PAGE_BUDGET_UNVERIFIED",
                "could not locate the body span (no pdftotext, no main.aux marks); "
                f"body page budget {limit} not checked", str(pp.latex_dir))
        return rep
    start, end, method = span
    pages = max(end - start + 1, 0)
    if pages > limit:
        rep.add("HIGH", "BODY_PAGE_OVER_BUDGET",
                f"body spans p{start}-p{end} = {pages} pages > budget {limit} "
                f"(measured by {method}): tighten display-math skips, drop duplicated "
                "paragraphs or shrink whitespace -- do not delete evidence tables",
                str(pp.latex_dir / "output" / "main.pdf"))
    else:
        rep.add("LOW", "BODY_PAGES",
                f"body p{start}-p{end} = {pages} pages (budget {limit}, {method})",
                str(pp.latex_dir / "output" / "main.pdf"))
    return rep


# ---------------------------------------------------------------------------
# aggregate
# ---------------------------------------------------------------------------

STYLE_GATES = {
    "style_emphasis": emphasis_gate,
    "style_tables": table_layout_gate,
    "style_references": reference_gate,
    "style_appendix": appendix_code_gate,
    "style_figures": figure_source_gate,
    "style_data_formula": data_formula_gate,
    "style_notation": notation_placement_gate,
    "style_pages": page_budget_gate,
}


def run_style_gates(pp: ProjectPaths, options: dict | None = None) -> dict[str, VerifyReport]:
    """Run the eight conformance gates; {gate_name: report}."""
    return {name: fn(pp, options) for name, fn in STYLE_GATES.items()}
