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

## Figures
- 数据图：`figures/*.pdf`（矢量）或 PNG ≥ 300 dpi。
- 结构图/流程图：`ommw flowchart --spec ... -o figures/x`（`pdf.fonttype = 42`，字体嵌入）。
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
