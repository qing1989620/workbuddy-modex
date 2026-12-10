r"""Typesetting hygiene gate (v0.3, regression rules R-201..R-208).

Every rule here corresponds to a defect a human reviewer actually caught in a
shipped paper. They are deterministic source-level checks -- no language model,
no heuristics about "quality". The gate exists so the *same* low-level mistake
never ships twice.

Rule inventory
--------------
R-201 DUPLICATE_QED_SYMBOL   proof env already auto-appends \qedsymbol;
                             a manual \square inside proof prints TWO boxes.
R-202 DUPLICATE_REFERENCE_HEADING  \section{参考文献} plus thebibliography's own
                             heading => the title prints twice.
R-203 PROBLEM_STATEMENT_AS_BIB   the competition problem statement is not a
                             citation; a \bibitem describing "X 题/赛题" is wrong.
R-204 APPENDIX_POINTER_ONLY  appendix says "见源码/详见附件" instead of carrying
                             the per-question core code it is supposed to hold.
R-205 UNDERLINE_EMPHASIS     \underline / \uline used as emphasis; house style is
                             bold (\textbf), underlines read as hyperlinks.
R-206 UNDERBRACE_CALLOUT     \underbrace{...}_{\text{...}} used as a labelled
                             "underline" under a formula; move the labels into
                             prose and bold them instead.
R-207 KEYWORDS_NOT_LEFT_ALIGNED  the 关键词 line keeps the paragraph indent;
                             it must start at the left margin (\noindent).
R-208 NOTATION_CHAPTER_HAS_SUMMARY  the symbols/notation chapter carries a
                             "本章小结" block it should not have.
R-209 MODEL_FORMULA_SPARSE   a model chapter explains the method in prose with
                             too few display equations to show the derivation.

Severity policy: a real typographic defect is HIGH (gate FAILs, author must
fix); cosmetic/ambiguous ones are MEDIUM/LOW so they surface without blocking.
"""
from __future__ import annotations

import re
from pathlib import Path

from ..verify import VerifyReport
from ..paths import ProjectPaths
from .density import analyze_latex_dir, classify_chapter, strip_comments

# R-201: a manual end-of-proof marker inside a proof environment.
RE_PROOF_ENV = re.compile(r"\\begin\{proof\}(.*?)\\end\{proof\}", re.DOTALL)
RE_MANUAL_QED = re.compile(r"\\(square|blacksquare|qedsymbol|qed)\b")

# R-202: a hand-written references heading in the same file as thebibliography.
RE_REF_SECTION = re.compile(r"\\(?:sub)?section\*?\{(?:参考文献|References?)\}")
RE_THEBIB = re.compile(r"\\begin\{thebibliography\}")

# R-203: bibitem whose text describes the problem statement itself.
RE_BIBITEM = re.compile(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}(.*?)(?=\\bibitem|\\end\{thebibliography\})",
                        re.DOTALL)
PROBLEM_STATEMENT_HINTS = ("竞赛题目", "赛题", "题目原文", "问题重述", "B 题", "B题",
                           "高教社杯", "全国大学生数学建模竞赛")

# R-204: appendix that only points elsewhere instead of carrying code.
RE_APPENDIX = re.compile(r"\\appendix\b")
RE_LISTING = re.compile(r"\\begin\{(lstlisting|minted|verbatim)\}")
# The support-pack wording is the one a real paper used ("代码见支撑材料"),
# so the pointer detector must not only recognise "源码/附件".
POINTER_HINTS = ("见源码", "详见源码", "见源代码", "详见附件", "见附件", "参见源码",
                 "见程序清单", "详见程序", "请自行查阅", "见代码目录",
                 "见支撑材料", "详见支撑材料", "见随附代码", "代码见附件",
                 "见代码附件", "见随材料")

# R-205/206: underline-style emphasis.
RE_UNDERLINE = re.compile(r"\\(underline|uline|underbar)\s*\{")
RE_UNDERBRACE_CALLOUT = re.compile(r"\\underbrace\s*\{.*?\}\s*_\s*\{\s*\\text\s*\{", re.DOTALL)

# R-207: keywords line missing \noindent.
RE_KEYWORDS = re.compile(r"(关键词|關鍵詞|Keywords?)\s*[:：]", re.IGNORECASE)

# R-208: notation chapter carrying a summary block.
RE_SUMMARY = re.compile(r"(本章小结|本章总结|小结\s*[:：])")
NOTATION_HINTS = ("notation", "symbol", "符号")


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _sections(pp: ProjectPaths) -> list[Path]:
    d = pp.latex_dir / "sections"
    return sorted(d.glob("*.tex")) if d.exists() else []


def typesetting_hygiene_gate(pp: ProjectPaths) -> VerifyReport:
    rep = VerifyReport()
    files = _sections(pp)
    if not files:
        return rep

    for f in files:
        raw = _read(f)
        text = strip_comments(raw)
        name = f.name

        # R-201 duplicate QED inside proof
        for m in RE_PROOF_ENV.finditer(text):
            if RE_MANUAL_QED.search(m.group(1)):
                rep.add("HIGH", "DUPLICATE_QED_SYMBOL",
                        "proof environment already prints a QED symbol; the manual "
                        "\\square inside it produces a second box", f"latex:{name}")
                break

        # R-202 duplicate references heading
        if RE_REF_SECTION.search(text) and RE_THEBIB.search(text):
            rep.add("HIGH", "DUPLICATE_REFERENCE_HEADING",
                    "a hand-written 参考文献 heading coexists with thebibliography's own "
                    "heading -- the title will print twice", f"latex:{name}")

        # R-203 problem statement used as a reference
        for key, body in RE_BIBITEM.findall(text):
            plain = re.sub(r"\\[a-zA-Z]+|[{}]", " ", body)
            if any(h in plain for h in PROBLEM_STATEMENT_HINTS):
                rep.add("HIGH", "PROBLEM_STATEMENT_AS_BIB",
                        f"bibitem '{key}' describes the competition problem statement, "
                        "which is not a citable reference", f"latex:{name}")
                break

        # R-205 underline emphasis
        if RE_UNDERLINE.search(text):
            rep.add("HIGH", "UNDERLINE_EMPHASIS",
                    "\\underline/\\uline used for emphasis; house style is bold "
                    "(\\textbf) -- underlines read as hyperlinks", f"latex:{name}")

        # R-206 underbrace callout used as a labelled underline
        if RE_UNDERBRACE_CALLOUT.search(text):
            rep.add("MEDIUM", "UNDERBRACE_CALLOUT",
                    "\\underbrace{...}_{\\text{...}} puts labels under a formula like an "
                    "underline; state the labels in prose and bold the key word instead",
                    f"latex:{name}")

        # R-207 keywords line keeps the paragraph indent
        abs_file = f.name.lower().startswith("abstract")
        if abs_file and re.search(r"[\u4e00-\u9fff]", text):
            for line in text.splitlines():
                if RE_KEYWORDS.search(line):
                    if not line.lstrip().startswith("\\noindent"):
                        rep.add("MEDIUM", "KEYWORDS_NOT_LEFT_ALIGNED",
                                "the 关键词 line inherits the paragraph indent; start it with "
                                "\\noindent so it sits on the left margin", f"latex:{name}")
                    break

        # R-208 notation chapter carrying a summary
        low = name.lower()
        if any(h in low for h in NOTATION_HINTS) and RE_SUMMARY.search(text):
            rep.add("LOW", "NOTATION_CHAPTER_HAS_SUMMARY",
                    "the symbols/notation chapter has a 本章小结 block; it should not",
                    f"latex:{name}")

    # R-209 model chapter too sparse in displayed derivation
    try:
        analysis = analyze_latex_dir(pp.latex_dir)
    except Exception:  # never let an analysis hiccup crash the gate
        analysis = {"sections": []}
    for s in analysis.get("sections", []):
        if classify_chapter(s.file, s.title) != "model":
            continue
        if s.words >= 600 and s.display_equations < 5:
            rep.add("MEDIUM", "MODEL_FORMULA_SPARSE",
                    f"{Path(s.file).stem}: {s.display_equations} display equations for "
                    f"{s.words} words of modeling prose -- show the derivation with formulae",
                    f"latex:{s.file}")

    # R-204 appendix carries code, not a pointer
    all_text = "\n".join(strip_comments(_read(f)) for f in files)
    if RE_APPENDIX.search(all_text):
        has_listing = bool(RE_LISTING.search(all_text))
        pointer = next((h for h in POINTER_HINTS if h in all_text), "")
        if pointer and not has_listing:
            rep.add("HIGH", "APPENDIX_POINTER_ONLY",
                    f"appendix says '{pointer}' but carries no code listing; the appendix "
                    "must hold the per-question core code itself", "latex:appendix")
        elif not has_listing:
            rep.add("MEDIUM", "APPENDIX_WITHOUT_CODE",
                    "appendix has no lstlisting/minted block; competition appendices are "
                    "expected to carry the core program code", "latex:appendix")

    return rep
