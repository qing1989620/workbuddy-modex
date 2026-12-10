"""Unit tests for the v0.3 style-conformance gates (paper/style.py).

Each test injects exactly one defect that once shipped in a real paper and
asserts the gate reports the documented code -- and, for the control case, that
a corrected source passes. No test asserts on wording.
"""
from __future__ import annotations

import zlib
from pathlib import Path

from ommw.paths import ProjectPaths
from ommw.pdf import pdf_page_count
from ommw.paper.style import (
    appendix_code_gate,
    data_formula_gate,
    emphasis_gate,
    figure_source_gate,
    notation_placement_gate,
    page_budget_gate,
    reference_gate,
    table_layout_gate,
)


def _pp(tmp_path: Path) -> ProjectPaths:
    pp = ProjectPaths(root=tmp_path / "proj")
    pp.ensure_dirs()
    return pp


def _write(pp: ProjectPaths, name: str, text: str) -> Path:
    p = pp.latex_dir / "sections" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _codes(rep) -> set[str]:
    return {f.code for f in rep.findings}


# ---------------------------------------------------------------------------
# 1. emphasis
# ---------------------------------------------------------------------------

def test_emph_underline_risk_without_normalem(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    (pp.latex_dir / "main.tex").write_text(
        "\\documentclass{paper}\n\\begin{document}x\\end{document}\n", encoding="utf-8")
    (pp.latex_dir / "commons").mkdir(exist_ok=True)
    (pp.latex_dir / "commons" / "paper.cls").write_text(
        "\\RequirePackage{ulem}\n", encoding="utf-8")
    assert "EMPH_AS_UNDERLINE_RISK" in _codes(emphasis_gate(pp))


def test_emph_underline_risk_cleared_by_normalem(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    (pp.latex_dir / "main.tex").write_text(
        "\\PassOptionsToPackage{normalem}{ulem}\n\\documentclass{paper}\n", encoding="utf-8")
    (pp.latex_dir / "commons").mkdir(exist_ok=True)
    (pp.latex_dir / "commons" / "paper.cls").write_text(
        "\\RequirePackage{ulem}\n", encoding="utf-8")
    assert "EMPH_AS_UNDERLINE_RISK" not in _codes(emphasis_gate(pp))


def test_model_chapter_without_bold_terms_is_flagged(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    _write(pp, "models.tex",
           "\\section{模型建立与问题求解}\n" + "本文给出模型与求解过程，结论稳定。" * 60 + "\n")
    assert "NO_BOLD_KEY_TERMS" in _codes(emphasis_gate(pp))


# ---------------------------------------------------------------------------
# 2. tables
# ---------------------------------------------------------------------------

def test_cjk_in_justified_fixed_column_is_flagged(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    _write(pp, "data.tex",
           "\\begin{tabular}{p{3cm}p{3cm}}\n问题 & 四组时点 \\\\\n\\end{tabular}\n")
    assert "CJK_STRETCHED_IN_FIXED_COLUMN" in _codes(table_layout_gate(pp))


def test_ragged_column_type_passes(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    _write(pp, "data.tex",
           "\\begin{tabular}{L{3cm}L{3cm}}\n问题 & 四组时点 \\\\\n\\end{tabular}\n")
    assert "CJK_STRETCHED_IN_FIXED_COLUMN" not in _codes(table_layout_gate(pp))


def test_table_wider_than_text_block_is_high(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    _write(pp, "data.tex",
           "\\begin{tabular}{p{6cm}p{6cm}p{6cm}}\na & b & c \\\\\n\\end{tabular}\n")
    rep = table_layout_gate(pp)
    assert "TABLE_OVERFLOW" in _codes(rep)
    assert any(f.severity == "HIGH" for f in rep.findings if f.code == "TABLE_OVERFLOW")


def test_resizebox_is_flagged(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    _write(pp, "data.tex",
           "\\begin{tabular}{p{3cm}}\n\\resizebox{\\textwidth}{!}{a}\\\\\n\\end{tabular}\n")
    assert "TABLE_RESIZEBOX" in _codes(table_layout_gate(pp))


# ---------------------------------------------------------------------------
# 3. references
# ---------------------------------------------------------------------------

def _bib(entries: str) -> str:
    return entries


def test_reference_gate_flags_too_few_monolingual_and_official(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    (pp.latex_dir / "bibliography").mkdir(exist_ok=True)
    (pp.latex_dir / "bibliography" / "refs.bib").write_text(_bib(
        "@article{a, author={A. Smith}, title={T}, journal={J}, year={2020}}\n"
        "@article{c, author={B. Jones}, title={U}, journal={K}, year={2021}}\n"
        "@misc{b, author={{全国组委会}}, title={全国大学生数学建模竞赛论文格式规范}, year={2025}}\n"
    ), encoding="utf-8")
    _write(pp, "models.tex", "\\section{模型}\n文本 \\cite{a,c}。\n")
    codes = _codes(reference_gate(pp))
    assert "REFERENCE_TOO_FEW" in codes
    assert "OFFICIAL_NOTICE_CITED" in codes
    assert "REFERENCE_MONOLINGUAL" not in codes   # the official entry is Chinese


def test_chinese_author_braces_are_parsed_as_author(tmp_path: Path) -> None:
    """Chinese entries are written as {{吴丽芳, 等}}; naive regex drops the author."""
    pp = _pp(tmp_path)
    (pp.latex_dir / "bibliography").mkdir(exist_ok=True)
    (pp.latex_dir / "bibliography" / "refs.bib").write_text(
        "@article{zh, author={{吴丽芳, 林小玲, 等}}, title={孕周与浓度}, "
        "journal={中华围产医学杂志}, year={2016}}\n"
        "@article{en, author={A. Smith}, title={Methods}, journal={J}, year={2019}}\n",
        encoding="utf-8")
    _write(pp, "models.tex", "\\section{模型}\n\\cite{zh,en}\n")
    codes = _codes(reference_gate(pp))
    assert "REFERENCE_MONOLINGUAL" not in codes
    assert "REFERENCE_NO_AUTHOR" not in codes


def test_uncited_entry_is_flagged(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    (pp.latex_dir / "bibliography").mkdir(exist_ok=True)
    (pp.latex_dir / "bibliography" / "refs.bib").write_text(
        "@article{a, author={A}, title={T}, year={2020}}\n"
        "@article{b, author={B}, title={U}, year={2021}}\n", encoding="utf-8")
    _write(pp, "models.tex", "\\section{模型}\n\\cite{a}\n")
    assert "UNCITED_REFERENCE" in _codes(reference_gate(pp))


# ---------------------------------------------------------------------------
# 4. appendix code coverage
# ---------------------------------------------------------------------------

def test_appendix_code_coverage_needs_one_listing_per_question(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    _write(pp, "models.tex", "\\section{模型建立与问题求解}\n正文。\n")
    _write(pp, "question1.tex", "\\section{问题一}\n正文。\n")
    _write(pp, "appendix.tex",
           "\\appendix\n\\section{附录}\n"
           "\\begin{lstlisting}\nprint(1)\n\\end{lstlisting}\n")
    rep = appendix_code_gate(pp, {"min_appendix_code_blocks": 1})
    assert "APPENDIX_CODE_COVERAGE" in _codes(rep)


def test_appendix_code_placeholder_is_flagged(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    _write(pp, "models.tex", "\\section{模型}\n正文。\n")
    _write(pp, "appendix.tex",
           "\\appendix\n\\begin{lstlisting}\n# TODO: paste DP here\n\\end{lstlisting}\n")
    assert "APPENDIX_CODE_PLACEHOLDER" in _codes(
        appendix_code_gate(pp, {"min_appendix_code_blocks": 0}))


# ---------------------------------------------------------------------------
# 5. structure-figure provenance
# ---------------------------------------------------------------------------

def test_hand_drawn_structure_figure_is_flagged(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    (pp.figures_index).write_text(
        '{"figure_id": "F-002", "caption": "四问递进的总体框架", '
        '"generator": "code/sketch.py", "output": "figures/framework.pdf"}\n',
        encoding="utf-8")
    rep = figure_source_gate(pp)
    assert "STRUCTURE_FIGURE_NOT_FROM_WORKFLOW" in _codes(rep)


def test_flowchart_registered_figure_passes(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    (pp.figures_index).write_text(
        '{"figure_id": "F-002", "caption": "四问递进的总体框架", '
        '"generator": "ommw flowchart", "backend": "ommw.visualization.flowchart", '
        '"spec": "code/framework_flowchart.yaml", "output": "figures/framework.pdf"}\n',
        encoding="utf-8")
    codes = _codes(figure_source_gate(pp))
    assert "STRUCTURE_FIGURE_NOT_FROM_WORKFLOW" not in codes
    assert "FIGURE_WITHOUT_GENERATOR" not in codes


def test_figure_without_generator_is_flagged(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    (pp.figures_index).write_text(
        '{"figure_id": "F-001", "caption": "数据总览", "output": "figures/a.pdf"}\n',
        encoding="utf-8")
    assert "FIGURE_WITHOUT_GENERATOR" in _codes(figure_source_gate(pp))


# ---------------------------------------------------------------------------
# 6. data chapter formulas
# ---------------------------------------------------------------------------

def test_data_chapter_without_formulas_is_high(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    _write(pp, "data.tex",
           "\\section{数据预处理与统一数据层构建}\n" + "清洗按三步执行，丢弃与回填规则如下。" * 20)
    rep = data_formula_gate(pp)
    assert "DATA_CHAPTER_NO_FORMULA" in _codes(rep)
    assert any(f.severity == "HIGH" for f in rep.findings
               if f.code == "DATA_CHAPTER_NO_FORMULA")


def test_data_chapter_with_formulas_passes(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    eqs = "".join(f"\\begin{{equation}}a_{i}=b_{i}\\end{{equation}}\n" for i in range(3))
    _write(pp, "data.tex", "\\section{数据预处理与统一数据层构建}\n" + "清洗说明。" * 20 + "\n" + eqs)
    assert "DATA_CHAPTER_NO_FORMULA" not in _codes(data_formula_gate(pp))


# ---------------------------------------------------------------------------
# 7. notation placement
# ---------------------------------------------------------------------------

def test_notation_folded_into_model_chapter_is_flagged(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    _write(pp, "notation.tex",
           "\\subsection{符号说明}\n\\begin{tabular}{L{2cm}L{4cm}}符号 & 含义 \\\\\n\\end{tabular}\n")
    _write(pp, "models.tex", "\\section{模型}\n\\input{sections/notation}\n")
    (pp.latex_dir / "main.tex").write_text(
        "\\input{sections/models}\n\\input{sections/notation}\n", encoding="utf-8")
    codes = _codes(notation_placement_gate(pp))
    assert "NOTATION_NOT_OWN_CHAPTER" in codes
    assert "NOTATION_IN_MODEL_CHAPTER" in codes
    assert "NOTATION_AFTER_MODELS" in codes


def test_notation_as_own_chapter_before_models_passes(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    _write(pp, "notation.tex",
           "\\section{符号说明}\n\\begin{tabular}{L{2cm}L{4cm}}符号 & 含义 \\\\\n\\end{tabular}\n")
    _write(pp, "models.tex", "\\section{模型}\n正文。\n")
    (pp.latex_dir / "main.tex").write_text(
        "\\input{sections/notation}\n\\input{sections/models}\n", encoding="utf-8")
    assert _codes(notation_placement_gate(pp)) == set()


# ---------------------------------------------------------------------------
# 8. body page budget + the PDF counter it depends on
# ---------------------------------------------------------------------------

def test_body_budget_counts_from_aux_and_fails_over_limit(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    aux = pp.latex_dir / "output" / "main.aux"
    aux.parent.mkdir(parents=True, exist_ok=True)
    lines = [r"\@writefile{toc}{\contentsline {section}{\numberline {一、}问题重述}{2}{}}"]
    lines += [r"\@writefile{toc}{\contentsline {section}{\numberline {六、}模型}{%d}{}}" % p
              for p in range(8, 42, 4)]
    lines.append(r"\@writefile{toc}{\contentsline {section}{参考文献}{41}{}}")
    aux.write_text("\n".join(lines) + "\n", encoding="utf-8")
    rep = page_budget_gate(pp, {"max_body_pages": 30})
    assert "BODY_PAGE_OVER_BUDGET" in _codes(rep)


def test_body_budget_passes_when_within_limit(tmp_path: Path) -> None:
    pp = _pp(tmp_path)
    aux = pp.latex_dir / "output" / "main.aux"
    aux.parent.mkdir(parents=True, exist_ok=True)
    aux.write_text(
        r"\@writefile{toc}{\contentsline {section}{\numberline {一、}问题重述}{2}{}}" "\n"
        r"\@writefile{toc}{\contentsline {section}{参考文献}{10}{}}" "\n",
        encoding="utf-8")
    rep = page_budget_gate(pp, {"max_body_pages": 30})
    assert "BODY_PAGE_OVER_BUDGET" not in _codes(rep)


def test_pdf_page_count_reads_object_streams(tmp_path: Path) -> None:
    """The byte-pattern counter returns 0 on modern xelatex PDFs; this must not."""
    pdf = tmp_path / "main.pdf"
    stream = zlib.compress(b"<< /Type /Pages /Kids [1 0 R] >>\n"
                           b"<< /Type /Page >>\n<< /Type /Page >>\n")
    pdf.write_bytes(b"%PDF-1.5\n1 0 obj\n<< /Filter /FlateDecode >>\nstream\n"
                    + stream + b"\nendstream\nendobj\n%%EOF\n")
    assert pdf_page_count(pdf) == 2
