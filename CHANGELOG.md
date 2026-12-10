# Changelog

All notable changes to Open Mathematical Modeling Workflow (OMMW) are documented
here. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

OMMW versioning contract:
- **MAJOR**: workflow contract / state-schema breaking change (old projects must `ommw migrate`).
- **MINOR**: new backward-compatible capability (new renderer, provider, competition profile).
- **PATCH**: bug fix.

## [1.2.0] - 2026-12-10

### Added — 2025 C 题评审返修回填：样式合规门（style-conformance）
- `ommw/paper/style.py`：新增 8 个确定性门禁，全部接入 `run_all_paper_gates`
  （`quality-gate` / `final-audit` / `judge` 自动生效）：
  `style_emphasis`（ulem 无 normalem 导致 `\emph` 变下划线、建模章无加粗重点词）、
  `style_tables`（`p{}` 窄列中文被两端对齐拉开、表宽超 16 cm、`\resizebox`）、
  `style_references`（条目 <15、<20、中英单语、引用组委会/竞赛规则、bib 条目未被引用、
  缺作者/年份）、`style_appendix`（附录代码未按问题覆盖、TODO 占位）、
  `style_figures`（结构图非 `ommw.visualization.flowchart` 渲染、图无 generator 溯源）、
  `style_data_formula`（数据预处理章 <3 个公式）、`style_notation`（符号表非独立章/
  排在模型章之后/被模型章 `\input`）、`style_pages`（按正文跨度而不是总页数判页数）。
- `ommw style-check` 子命令：一张表列出每门状态、级别、代码与"要改哪一行"；
  `--json` 落盘；存在 HIGH/CRITICAL 时退出码 1。
- `PaperContract` 新增样式字段：`emphasis_style`、`min_references`、`reference_target`、
  `reference_mix`、`require_appendix_code`、`min_appendix_code_blocks`、
  `min_data_equations`、`max_body_pages`、`text_width_cm`、`tabcolsep_pt`。
- `ommw/pdf.py`：`pdf_page_count`（解压对象流后统计，修掉现代 xelatex PDF 计页为 0 的
  静默漏洞）+ `body_page_span` / `pdf_page_texts`（pdftotext 优先、aux 兜底）。
- `CompetitionProfile.page_limit_scope`（`total|body`），CUMCM 预设为 `body`；
  `compliance_gate` 与 `final_audit` 按口径比较，不再拿总页数当正文页数。
- `ommw flowchart --register/--register-only/--palette`：把渲染（或已渲染）的结构图写入
  `state/figures.jsonl`，记 `generator/backend/spec/palette/output`，使"这张框架图是
  渲染器画的"成为可检事实。`FigureRecord` 增加 `backend/spec/palette` 字段。
- 基准负例 `NEG-020..NEG-024`：手搓框架图、无公式数据章、中文被拉开的表格、
  单语参考文献、附录代码未按问题覆盖；`tests/unit/test_style_gates.py` 22 例正反控制。

### Changed
- `MODEL_CH_MIN_EQUATIONS` 2 → 4，建模章"公式稀"判定收紧（合同可覆盖）。
- `hygiene.POINTER_HINTS` 增补"见支撑材料/见随附代码/见代码附件"等真实措辞。
- `scorecard`：`visualization` 计入结构图非工作流渲染；`citation_integrity` 计入参考文献
  清单缺陷；`latex_presentation` 计入样式门 HIGH/CRITICAL。

### Docs
- 新增 `docs/style-conformance.md`（八门清单、阈值、两条"不是普通 lint"的原因、登记流程）。
- 技能 `style-guide-cumcm.md` 顶部加"铁律 → 门禁代码"映射表，并把 run-in 小标题的
  `\emph` 写法纠正为 `\textbf`（这正是下划线缺陷的源头）；`math-density.md` 补数据章
  公式与"加公式后页数回涨"的处置顺序；`citations.md` 补清单结构检查；`flowchart.md`
  补图源登记与换色。

## [1.1.3] - 2026-12-10

### Added — 2026 B 题定稿排版返修回填
- `ommw/paper/hygiene.py`：新增 `typesetting_hygiene_gate`，9 条确定性排版回归规则
  R-201..R-209（重复证毕符、参考文献双标题、题面入参考文献、附录仅有指针、
  下划线强调、`\underbrace` 标注、关键词未左对齐、符号章带小结、建模公式过稀）。
  已注册进 `run_all_paper_gates`，`audit-paper` 与 `quality-gate` 自动生效。
- `ommw/visualization/flowchart.py`：新增 `clean-white` 调色板与 `plain` 参数；
  `ommw flowchart --plain` 输出白底、全部直角矩形（判定框亦为矩形），布局/文字/连线不变。
- 基准负例 `NEG-014..NEG-019`（`benchmarks/negative_cases.py`），覆盖上述 6 条可注入缺陷。

### Fixed
- `symbol_consistency_gate` 在缺 `state/notation.yaml` 时抛 `FileNotFoundError`，
  现按空表处理，门禁不再因可选文件缺失中断。
- `scorecard.py`：writing_quality 计入排版误用扣分；latex_presentation 计入结构性排版缺陷。
- 新增失败案例 `knowledge_base/failure_cases/2026-b-typesetting.md`（11 条症状/根因/处置/验证）。

## [1.1.2] - 2026-12-06

### Added — 2026 C 题定稿经验回填
- `knowledge_base/failure_cases/2026-c-final-build.md`：12 条定稿构建失败案例，
  每条含症状/根因/处置/证据/验证——中文路径编译、台账追加、图被覆盖、
  spec 被模板覆盖、章节文件名错位、旧 aux 页位、参考文献合并、WARN 取舍、
  旧快照、审计计数、citations 依赖、表宽与重复段落。
- `cumcm-2026-c.md` §9 **定稿实战补充**：页位以当前 PDF 为准（2/3/5/6/6/10/28/30，
  AI 31、参考 32–33、附录 34–36）；复现顺序 `run_all → run_sensitivity →
  extra_stats → make_paper_assets → make_figures → build_paper → package_all`；
  台账只读、参考文献合并、门控 9 PASS + 1 WARN 的取舍。
- 新增失败模式 9–12：重跑 `run_all.py` 污染台账、复现顺序颠倒覆盖图、
  只改本地 flowchart spec、把 `work/submission/` 旧 PDF 当终稿。

### Changed
- 页数口径由 **28–30** 改为 **28–31**（目标 30–31）；交付清单改为定稿实测：
  36 页 / 正文 31 / 13 图 + 34 个 table 环境 / 21 display + 497 inline /
  20 条参考文献 / 53 条台账 / zip 97 文件。
- `style-guide-cumcm.md` §4.1 页位表改为 2026 C 定稿实测；§5 图表计数修正；
  §6 明确单一 `references.bib` + `unsrtnat` + 中文作者 `and` 后处理；
  §7 自查清单新增复现顺序、图源、参考文献三项。
- `SKILL.md` 硬规则 11：正文 28–31 页，页位以当前 PDF 逐页抽取为准，
  不认 `paper/latex/output/main.aux` 旧快照。
- `docs/latex.md`：补充中文路径 aux 写入失败与中文作者 `and` 两条排错。

## [1.1.1] - 2026-12-05

### Added — 结构与篇幅对齐（2026 C 题返工后沉淀）
- `style-guide-cumcm.md` §4.1 **范文实测骨架**：按页给出八章骨架的页数预算
  （一 1 / 二 2 / 三+四 1 / 五 3 / 六 17 / 七 3 / 八 1.5 / AI 声明 0.3 / 参考 2 / 附录 17），
  明确"六章占全篇 57%、每问固定 4 页"。
- `style-guide-cumcm.md` §5.2 **高信息密度补页四种做法**（逐日费用分位表、季节画像表、
  边际价值两列对照表、日费用增减天数统计），全部由 artifacts 聚合、可挂 Result ID，
  替代"注水式扩写"。
- `SKILL.md` 硬规则 11：章节标题逐字对齐、每问三小节、正文 28–30 页、结论五项汇总表、
  AI 声明位置；附 `main.aux` 章节页位自检命令。
- `cumcm-2026-c.md` §8 交付清单：记录实做硬指标（34 页 / 正文 30 / 章节页位
  2·3·5·6·6·9·27·29 / 13 图 30 表 / 240 公式）与五种标准补页顺序；
  新增失败模式 7（自造章节名）、8（评价期不声明预热窗）。

### Changed
- 排版自查清单：页数口径由"25–30 紧凑档"改为"28–30（严禁 <28）"，并新增
  结构对齐、结论汇总表、Result ID 锚点三项检查。

## [1.1.0] - 2026-12-05

### Added — v1.1 capability pack（赛题命中 · 图库绘图 · 流程图模仿 · PPT 插画 · 编译链）
- **赛题命中（playbook routing）**：`knowledge_base/competition_playbooks/` 里放三条
  从真实论文反推的解题剧本（2026 C 微网储能 / 2025 C NIPT / 2026 B 干扰源），
  外加 `_common.md` 公共骨架与机器可读的 `playbooks.json`（强/中/反例指纹 + 阈值）。
  `src/ommw/playbook.py` 实现可解释打分（0.15·strong + 0.05·medium + 0.45·显式年份题号，
  反例扣分），命中只复用结构/语言，数值一律重算。CLI：`ommw playbook list|show|match|activate`。
- **图库绘图（plot-is-all-you-need 适配）**：`src/ommw/visualization/plotlib.py` 解析
  gallery 卡片与 INDEX、按 claim 类型推荐 2–6 个候选、支持把带代码的图配方复制进项目。
  CLI：`ommw gallery --claim-type/--purpose/--recipe`。库缺失时回落到内置 matplotlib
  后端并标 `DEGRADED`。
- **流程图矢量渲染器（模仿参考图）**：`src/ommw/visualization/flowchart.py` 声明式
  spec（nodes/edges/groups + row/col/span）→ PNG/PDF/SVG，固定 `cumcm-lavender` 调色板
  （从三张参考图取样：#755F89 / #E0D4E6 / #DCD8E9 / #F9D8D4）、自动行高拟合（文字不溢出）、
  正交连线 + `是/否` 标签 + `route: loop` 回流。模板：`templates/flowchart/*.yaml`；
  风格规范：`skills/.../assets/flowchart-style/STYLE.md`（含三张参考图）。CLI：`ommw flowchart`。
- **PPT/draw.io 科学插图（scientific-illustrator 适配）**：`src/ommw/illustration.py`
  定位插件、如实报告宿主可用性（PowerPoint/WPS/draw.io/node）、生成标准提示词、
  可选注册三个 MCP 服务器（`--register`，写 `~/.workbuddy/mcp.json`）。
  CLI：`ommw illustration --action status|prompt|install`。
- **LaTeX 编译器路径可显式指定**：`[latex] bin_dir` / `TEXLIVE_BIN`（优先级最高），
  doctor 新增 `LATEX:bin` 行；新增 `ommw latex-check`（真实编译最小 `ctexart` 探针，
  `LATEX PASS` 才允许声称可编译）。本机验证：TeX Live 2026 @
  `D:/zhuomian_app/latex/texlive/2026`，xelatex 编译含中文与公式的探针成功。
- **外部库拉取**：`ommw vendor-fetch [--only plot|illustration] [--dry-run]` 按固定
  commit 克隆到 `vendor/`（git-ignored，MIT，可选）。
- **doctor 新行**：`VIZ:plotlib`、`VIZ:flowchart`、`PPT:illustration`、`PLAYBOOKS:registry`，
  并写入 `capabilities`（`plotlib/flowchart/illustration/playbooks`）。
- **文档**：`docs/playbooks.md`、`docs/figures.md`、`docs/latex.md`（本机路径与自检）、
  `docs/workflow.md`（新增 `PLAYBOOK_ROUTING`、`FIGURES` 阶段）；
  skill 新增四个 reference：`playbook-routing.md`、`plot-library.md`、`flowchart.md`、
  `illustration-ppt.md`；`SKILL.md` 增加硬规则 9/10 与能力表。
- **测试**：`tests/unit/test_playbook.py`（命中/未命中/反例抑制）、
  `test_flowchart.py`（spec 校验 + 真实渲染 + 确定性）、`test_plotlib.py`
  （图库解析，缺库时优雅降级）、`test_illustration.py`（状态/提示词）。

### Changed
- `.gitignore` 排除 `vendor/` 与 `示例论文/`（第三方论文不公开，仅提交蒸馏出的剧本）。
- `config.example.toml` / `.env.example` 增加 `[visualization] [illustration] [playbooks]`
  与 `TEXLIVE_BIN` / `PLOT_LIB_HOME` / `ILLUSTRATION_HOME` / `OMMW_PLAYBOOK_DIR`。
- 第三方声明与 provenance 锁新增两个 `EXTERNAL_OPTIONAL` 条目（均不 vendor）。

## [1.0.0-rc2] - 2026-08-26

### Added — v0.2 Paper Production Kernel (quality upgrade layer)
- `paper/` package: `contract.py` (QuestionContract/PaperContract + gate options),
  `density.py` (CJK-aware chapter density: prose word counts, formula/figure/
  table/ref counts, AI-phrase + bidirectional formula anomalies),
  `gates.py` (9 content gates returning `VerifyReport`: abstract hard gate,
  placeholder, formula sufficiency, visual evidence, figure-text coupling,
  experiment sufficiency, narrative continuity, symbol consistency, LaTeX
  layout audit; `run_all_paper_gates`/`has_critical`/`write_audit_bundle`),
  `scorecard.py` (12-dim 100-pt scorecard, COMPETITION_READY=88, critical veto).
- CLI: `paper-contract`, `audit-paper`, `quality-gate`, `template-import`,
  `template-list`, `template-select`.
- `templates_local.py`: real template intake pipeline (raw read-only + sha256,
  GBK zip-name repair, zip-slip guard, engine detection, REAL xelatex compile
  smoke, ASCII entry-name fallback, bibtex completion pass, registry).
- `evals/paper-production/`: 10 regression cases (missing abstract / thin
  chapter / prose-only algorithm / unreferenced figure / unsupported claim /
  disconnected questions / real-compile overfull / formula inflation / no
  visuals / excellent-compact control) — ALL PASS.
- `scripts/make_template_demos.py` (§73 stress demos, real compile),
  `scripts/finalize_template_registry.py` (roles + comparison report),
  `scripts/audit_paper.sh` (§74 wrapper).
- State machine: EVIDENCE_FREEZE / PAPER_CONTRACT / NARRATIVE_BACKBONE /
  VISUAL_PLAN / ABSTRACT_SYNTHESIS / ABSTRACT_GATE / CHAPTERS_VERIFIED /
  CHAPTER_BLOCKED / EVIDENCE_GAP / LATEX_VERIFIED / PDF_VISUAL_QA /
  CITATION_AUDIT / RESULT_CONSISTENCY / FINAL_PAPER_GATE / COMPETITION_READY /
  BLOCKED stages.
- Master skill: Paper Production Kernel routing + 6 new references
  (paper-production/abstract/math-density/experiment-evidence/visualization/
  judge-policy).

### Fixed — anti-vacuous-pass and gate bugs
- `verify.py`: stub-section scan + comment-stripped word counting (empty-ledger
  vacuous pass eliminated; demo4 now fails 4 CRITICALs).
- `paper/gates.py`: narrative token set now includes `\label` definitions
  (definition→use coupling was invisible); overfull hbox fractional pts no
  longer silently zeroed by `isdigit()`; `%` claims match escaped `\%`
  (standard LaTeX writing).
- `paper/density.py`: prose words exclude math bodies; `RE_DISPLAY_EQ` matches
  whole environments (formula-inflation detector no longer self-defeating).
- `templates_local.py`: non-ASCII main-tex name fallback + output-dir anchored
  next to main tex (CUMCM CJK-named template now really compiles);
  hardcoded-path audit for third-party template scripts.
- `smoke.py`: sandbox-safe run isolation (archive-by-rename), stub injection
  stubs an existing chapter and restores it (no create-then-delete).

## [1.0.0-rc1] - 2026-08-26 (contents before the v0.2 upgrade)

### Added — Mathematical Modeling Research Operating System
- `competition/`: competition profile detect/build/cache, LIVE/TRAINING/REVIEW/
  RESEARCH modes, LIVE current-contest search hard gate, AI usage ledger + report,
  page budget engine (official > user > default), compliance gate.
- `data_engine/`: data audit (schema/missing/duplicates/range/unit/outliers) with
  auto spec inference.
- `modeling.py`: problem-type router (8 families), mandatory baseline, no
  algorithm-soup guard.
- `experiment_lab/`: experiment.yaml pre-registration, portfolio planner, runner
  persisting result.json/metrics.csv/predictions.csv.
- `validation/`: result validator (unit/range/statistical/reproducibility) +
  independent sanity checks.
- `visualization/`: figure planner (Q/C/D/Why gate) + real matplotlib backend
  (`ommw plot --render`, PNG@200dpi/PDF/SVG, CJK font probe, graceful DEGRADED).
- `paper_factory/`: dynamic blueprint, chapter contracts, consistency graph +
  stale propagation, table factory from Result Manifest.
- `knowledge/`: structured award-paper extraction + verbatim-copy detector.
- `benchmarks/`: 13 negative cases + Smoke A (CUMCM) + Smoke B (MCM/ICM).
- `health`, `final-audit` (13 dimensions), paper-manifest.json,
  supporting-material-manifest; CLI now 33 commands; doctor v2; 46-stage state machine.
- Template provider audits (2026-08-26): cumcm-template-2026 = CC BY-NC-SA 4.0
  (never vendored into MIT core) + OFL 1.1 fonts + LPPL 1.3c bst; mcmthesis =
  LPPL 1.3c+; sci-box = reference only.
- CI: benchmark job added; PR #3 (Ubuntu + Windows) green.

## [Unreleased]

### Added
- Initial portable core: config loading, state schemas (Pydantic), atomic writes.
- `ommw` CLI: `doctor`, `init`, `status`, `verify`, `render`, `citations`,
  `results`, `parity`, `install-adapter`, `provider`, `migrate`, `smoke-test`,
  `health`, `package`.
- Master Skill `mathematical-modeling-workflow` as orchestrator/control-plane.
- LaTeX renderer (xelatex/latexmk, CJK, incremental build, compile diagnosis).
- Word renderer (pandoc + reference.docx + python-docx postprocessor + verify-docx
  + LibreOffice headless visual QA with graceful degradation).
- WorkBuddy adapter (thin wrapper, symlink/junction/wrapper fallback).
- Provider system: MathModelAgent (external, non-commercial) and
  scientific-skills (pinned-commit provenance) adapters.
- JSON Schemas for project/claim/result/source/progress state.
- Test suites: unit, integration, e2e, hallucination, rendering, portability
  (absolute-path scan + Chinese-path).
- GitHub Actions CI (Windows + Ubuntu), Dependabot, issue/PR templates.
- Smoke example: synthetic city-delivery demand-forecasting-and-routing project.
- Docs: architecture, workflow, workbuddy, latex, word, providers, portability,
  troubleshooting, plus README (en) and README.zh-CN.

[Unreleased]: https://github.com/qing1989620/workbuddy-modex/compare/v0.1.0...HEAD
