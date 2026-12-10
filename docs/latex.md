# LaTeX Mode

## Pipeline
- Agent writes `paper/latex/sections/*.tex` directly (not a one-shot conversion).
- Per-chapter incremental: draft -> audit -> add to LaTeX -> compile -> inspect
  log -> fix -> recompile -> chapter pass (Rule 37).
- Engine: `xelatex` default (CJK-safe via `xeCJK`). Configurable in
  `config.local.toml [latex] engine`.
- TeX Live bin is auto-detected and prepended to PATH **for the subprocess only**
  (never mutates global PATH, Rule 39).

## Compile-or-not-done
"PDF ready" requires a clean build with **zero undefined citations**. `ommw render`
parses the `.log` for fatal errors, undefined references, and undefined citations;
any of those fails the render (Rule 109).

## This machine (verified 2026-12)

| 项 | 值 |
|---|---|
| TeX Live 根 | `D:/zhuomian_app/latex/texlive/2026` |
| bin | `D:/zhuomian_app/latex/texlive/2026/bin/windows` |
| 引擎 | `xelatex`（XeTeX 3.141592653-2.6-0.999998, TeX Live 2026） |
| 验证 | `ommw latex-check` → `LATEX PASS`（`ctexart` + 中文 + 公式编译出 12.9 KB PDF） |

`config.local.toml`（git-ignored）写：

```toml
[latex]
texlive_root = "D:/zhuomian_app/latex/texlive/2026"
bin_dir      = "D:/zhuomian_app/latex/texlive/2026/bin/windows"
engine       = "xelatex"
```

或用环境变量（优先级更高）：`TEXLIVE_BIN=...`、`TEXLIVE_HOME=...`。

> 机器上同时存在 MiKTeX（`D:/zhuomian_app/latex/MiKTeX`）时，`bin_dir` 可确保
> 一定用到 TeX Live 2026，而不是 PATH 上先出现的 MiKTeX。

## CJK
`xeCJK` + `SimSun`/`SimHei`/`FangSong`。The generic template
(`templates/latex/main.tex`) is CJK-safe. Competition profiles may override.

## TeX Live detection
`ommw doctor` looks for `latexmk`/`xelatex` in:
1. `config.local.toml [latex] bin_dir` (explicit, most reliable on Windows)
2. `[latex] texlive_root` / `TEXLIVE_HOME` — supports both `<root>/bin/<arch>` and
   `<root>/2026/bin/<arch>` layouts
3. common install roots (`/usr/local/texlive`, `/usr`, `/opt/homebrew`, Windows defaults)
4. PATH fallback

`ommw doctor` prints `LATEX:bin` so you can see exactly which bin dir is in use.

## Self-check before claiming "PDF ready"

```bash
ommw latex-check                 # 最小 CJK 文档真实编译；PASS 才允许声称可编译
ommw doctor | grep LATEX         # 看 bin / engine
ommw render -m latex             # 正式编译，解析 log（undefined refs/citations 即 FAIL）
```

`latex-check` 会临时生成 `\documentclass{ctexart}` 的探针文档并 `xelatex` 编译，
失败时打印 log 中的 `!` 行。它证明的是**工具链可用**，不是"论文已通过"。

## 排版卫生（`ommw/paper/hygiene.py`，R-201..R-209）

`audit-paper` 新增 `typesetting_hygiene` 门，自动查这些**已发生过的低级错误**：

| code | 症状 | 正确做法 |
|---|---|---|
| `DUPLICATE_QED_SYMBOL` | 证明末尾两个方框 | proof 环境自带证毕符，删掉手写 `\square` |
| `DUPLICATE_REFERENCE_HEADING` | "参考文献"打印两次 | 删手写 `\section{参考文献}`，只留 `thebibliography` |
| `PROBLEM_STATEMENT_AS_BIB` | 竞赛题面进参考文献 | 题面不是文献，删除该 bibitem |
| `APPENDIX_POINTER_ONLY` | 附录只写"见源码" | 附录放各问核心代码（lstlisting） |
| `UNDERLINE_EMPHASIS` | 下划线强调 | 改 `\textbf{}` |
| `UNDERBRACE_CALLOUT` | 公式下方 `\underbrace` 标签像下划线 | 标签移到正文并加粗 |
| `KEYWORDS_NOT_LEFT_ALIGNED` | 关键词带首行缩进 | 关键词行前加 `\noindent` |
| `NOTATION_CHAPTER_HAS_SUMMARY` | 符号说明带本章小结 | 删除该小结 |
| `MODEL_FORMULA_SPARSE` | 建模章公式太稀 | 补推导链，公式间用一句话衔接 |

回归用例：`ommw benchmark` 的 `NEG-014..NEG-019`。


## 强调与下划线的坑（v0.3）

`cumcmthesis.cls` 里有 `\RequirePackage{ulem}`（封面表单需要 `\uline`）。**没有
`normalem` 选项时，`ulem` 把 `\emph` 重定义成下划线**，于是参考文献期刊名、run-in
小标题全部变成横线，而源码里一个 `\underline` 都搜不到。两条修法（都要做）：

```latex
% main.tex 首行，必须在 \documentclass 之前
\PassOptionsToPackage{normalem}{ulem}
```

```latex
% 正文强调一律加粗
\textbf{分层验证。}…   % 而不是 \emph{分层验证。}
```

检查：`ommw style-check -p work` → `style_emphasis` / `EMPH_AS_UNDERLINE_RISK`。

## 表格列宽与中文（v0.3）

- 固定列宽防 overfull，但列类型用**左对齐**的 `L{}`：

```latex
\usepackage{array}
\newcolumntype{L}[1]{>{\raggedright\arraybackslash}p{#1}}
\begin{tabular}{L{1.8cm}L{4.2cm}L{5.0cm}L{3.2cm}}
```

裸 `p{}` 里放中文会被两端对齐拉开成「四 组 时 点」；门禁报
`CJK_STRETCHED_IN_FIXED_COLUMN`（MEDIUM），表宽超正文块报 `TABLE_OVERFLOW`（HIGH）。

- 不要用 `\resizebox` 整表缩放（字号与正文不一致，字会变形）——`TABLE_RESIZEBOX`。

## 页数与公式密度

正文加公式后页数会回涨，优先收紧公式间距而不是删证据表格：

```latex
\AtBeginDocument{%
  \setlength{\abovedisplayskip}{5pt plus 1pt minus 1pt}%
  \setlength{\belowdisplayskip}{5pt plus 1pt minus 1pt}%
  \setlength{\abovedisplayshortskip}{3pt plus 1pt}%
  \setlength{\belowdisplayshortskip}{3pt plus 1pt}%
}
```

页数按**正文跨度**判定（`ommw.pdf.body_page_span`，pdftotext 优先、aux 兜底），
不是总页数。详见 [style-conformance.md](style-conformance.md)。

## Figures
- 数据图：`figures/*.pdf`（矢量）或 PNG ≥ 300 dpi。
- 结构图/流程图：`ommw flowchart --spec ... -o figures/x`（`pdf.fonttype = 42`，字体嵌入）；
  正式论文加 `--plain` 输出白底直角矩形。
- 每张图必须被正文 `\ref` 引用，并在 `state/figures.jsonl` 登记。

## Troubleshooting
- `! I can't write on file 'main.aux'` on a CJK path -> copy the project to an ASCII
  temp dir (e.g. `/d/tmp/cumcm-rw`) and compile there; Windows `xelatex` cannot
  reliably write aux files under 中文路径.
- Chinese author names get an English `and` after `bibtex` -> post-process `main.bbl`
  (`,\s+and\s+(?=[\u4e00-\u9fff])` -> `, `) and add
  `\AtBeginEnvironment{thebibliography}{\raggedright}` so justified text does not
  stretch CJK author names.
- `LATEX:texlive FAIL` -> set `TEXLIVE_BIN` / `[latex] bin_dir`（或 `texlive_root`）.
- `latex-check` 报 `! LaTeX Error: File 'ctexart.cls' not found` -> TeX Live 缺
  `ctex` 宏包：`tlmgr install ctex`（或用 `article` + `xeCJK` 的模板）。
- Undefined citation -> the `\cite{}` key has no verified `S-xxx` source. Run
  `ommw citations verify`.
- `LATEX FAILED` but `RESEARCH VERIFIED` -> a renderer failure, not a research
  failure. Fix the `.tex`; the evidence is still valid.
