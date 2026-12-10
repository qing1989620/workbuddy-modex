# 2025 C 题论文返修失败案例（2026-12-10）

> 来源：2025 C 题项目工作区（NIPT 时点选择与胎儿异常判定；本机路径已略）
> 的评审返修过程。只记录症状/根因/处置/门禁，不复制论文原文、数值与结论。
> 规则落在 `src/ommw/paper/style.py`（v0.3 八门）与 `src/ommw/pdf.py`；
> 技能侧对应 `references/style-guide-cumcm.md` §0 与 `docs/style-conformance.md`。

---

## 1. 满篇下划线：`\emph` 被 ulem 变成横线

- **症状**：参考文献期刊名（`The Lancet`、`BMJ`）与正文 run-in 小标题全带下划线，
  读者以为整页都是超链接；评审要求"不要有划下划线的句子，重点字眼直接加粗"。
- **根因**：`cumcmthesis.cls` 有 `\RequirePackage{ulem}`（封面表单需要 `\uline`），
  未传 `normalem` 时 ulem 把 `\emph` 重定义为下划线。源码里一个 `\underline` 都没有，
  所以"显式下划线"lint 永远抓不到。
- **处置**：`main.tex` 首行 `\PassOptionsToPackage{normalem}{ulem}`；正文强调改
  `\textbf`（evaluation 5 处、data 3 处、models 6 个术语）。
- **门禁**：`style_emphasis` → `EMPH_AS_UNDERLINE_RISK`（HIGH）。
- **验证**：`ommw style-check` 该门 PASS；PDF 中期刊名为斜体、关键词为真粗体。

## 2. 数据预处理章一个公式都没有

- **症状**：数据章通篇文字描述"按 7 天折算孕周 / 按体重身高回算 BMI / 负值归零 /
  4% 达标指示 / 区间删失三元组"，评审原话"一个公式都没有吗，多体现公式"。
- **根因**：`formula_sufficiency_gate` 只检查 `classify_chapter()=="model"` 的章；
  `data.tex` 被判为 `support`，零公式也合法。
- **处置**：补 6 个编号公式（孕周换算、BMI 回算、浓度归零与达标指示、窗口指示、
  区间删失三元组、女胎聚合），并为数据章单独设门槛。
- **门禁**：`style_data_formula` → `DATA_CHAPTER_NO_FORMULA`（0 个=HIGH，<3=MEDIUM）。
- **验证**：当前数据章 6 个 display 公式；`NEG-021` 必被检出。

## 3. 框架图是手搓七框图

- **症状**：评审"这个流程图真丑"——七个圆角框 + 斜箭头，没有分层标题带、没有正交布线，
  配色与正文脱节。
- **根因**：图由临时 `matplotlib` patch 拼出，且 `state/figures.jsonl` 没记录生成者，
  没有任何检查能发现结构图被替换掉。
- **处置**：改用 `ommw.visualization.flowchart`（`work/code/framework_flowchart.yaml`
  + 运行时注入 `nipt-greenblue` 绿蓝 palette），并用 `ommw flowchart --register` 登记
  `generator/backend/spec/palette/output`。
- **门禁**：`style_figures` → `STRUCTURE_FIGURE_NOT_FROM_WORKFLOW`（HIGH）/
  `FIGURE_WITHOUT_GENERATOR`（MEDIUM）。
- **验证**：F-002 台账含 `backend=ommw.visualization.flowchart`；`NEG-020` 必被检出。

## 4. 参考文献全是英文、不够 20 条、还引了组委会文件

- **症状**：清单 10 条且全英文；其中两条是"全国大学生数学建模竞赛组委会"的赛题与
  格式规范。评审："不能全部都是英文文献；什么全国什么组委会这个不算文献"。
- **根因**：只做"单条文献是否可核验"（`sources.jsonl` 两层验证），没有检查
  **清单构成**：条数、语种分布、来源类型。
- **处置**：重建为 21 条（10 中 + 11 英），删除组委会条目，各章按论点补引用；
  中文作者写 `author = {{吴丽芳, 林小玲, 徐雪琴, 等}}` 防 BibTeX 拆名。
- **门禁**：`style_references` → `REFERENCE_TOO_FEW` / `REFERENCE_MONOLINGUAL` /
  `OFFICIAL_NOTICE_CITED` / `UNCITED_REFERENCE`；解析中文作者必须括号配平
  （正则 `\{([^{}]*)\}` 会把 `{{...}}` 判成"缺 author"，产生假阳性）。
- **验证**：`NEG-023` 必被检出；本项目该门 PASS（21 条、双语、0 未引用）。

## 5. 附录只写"见支撑材料"

- **症状**：附录一段话让老师"自己找代码"。评审："附录应该有对应的主程序核心代码"。
- **根因**：附录被当成"文件清单"，而不是 Q1–Q4 的核心例程载体。
- **处置**：附录 A–G 改为 4 个 `lstlisting` 节（DP 分组 + 风险曲线、AFT 区间删失、
  LR/RF/GB + GroupKFold + isotonic + 阈值），并补 `extra_stats4/5.py` 到复现顺序。
- **门禁**：hygiene R-204（指针/无代码）+ `style_appendix` →
  `APPENDIX_CODE_COVERAGE`（每个建模章至少 1 个 listing）、`APPENDIX_CODE_PLACEHOLDER`。
- **验证**：`NEG-016`/`NEG-024` 必被检出。

## 6. 符号表险些被挪进第五章

- **症状**：修订时"顺手"把符号表并入数据章，破坏"符号在第四章先声明"的约定。
- **根因**：没有任何检查约束章节角色与顺序；`notation.tex` 从 `\section` 改成
  `\subsection` 后编译仍然通过。
- **处置**：符号表保持独立一章（`\section{符号说明}` + 三列表），`\input` 位置在模型章之前。
- **门禁**：`style_notation` → `NOTATION_NOT_OWN_CHAPTER` / `NOTATION_AFTER_MODELS` /
  `NOTATION_IN_MODEL_CHAPTER`（模型章 `\input` 符号章）/ `NOTATION_NOT_TABLE`。
- **验证**：单测覆盖三种折叠方式。

## 7. 补 13 个公式后正文顶破 30 页

- **症状**：公式 10 → 23 个后正文 29 → 31 页，超"正文 ≤30 页"。
- **根因**：默认 `\abovedisplayskip/\belowdisplayskip` 是 10pt，50 多个 display 环境
  白吃约 1 页；而原先的页数检查拿**总页数**（36）比 30，或干脆因计页函数返回 0 而静默放行。
- **处置**：(1) `main.tex` 里 `\AtBeginDocument` 把公式上下距收到 5pt（短公式 3pt）；
  (2) 删 `models.tex` 14 处重复段落；(3) 表列改 `L{}` 顺带省行。正文回到 30 页。
- **门禁**：`style_pages` → `BODY_PAGE_OVER_BUDGET`（HIGH），页数由
  `ommw.pdf.body_page_span()` 实测（pdftotext 优先、aux 兜底），只算正文跨度。
- **验证**：`style-check` 输出 `body p2-p31 = 30 pages (budget 30, pdftotext)`。

## 8. 页数检查静默失效（顺带发现的工具缺陷）

- **症状**：36 页的 PDF 对 30 页上限，`final-audit` 仍报 HIGH=0。
- **根因**：`compliance_gate` 与 `latex_layout_gate` 都用
  `data.count(b"/Type /Page")` 计页；现代 xelatex 把页对象放进压缩对象流，
  该计数恒为 **0**，`if n > limit` 永不成立。
- **处置**：新增 `ommw/pdf.py::pdf_page_count`（先解压 FlateDecode 对象流再统计），
  两处调用统一；`CompetitionProfile.page_limit_scope`（`total|body`）明确"30 页"指正文。
- **验证**：单测 `test_pdf_page_count_reads_object_streams`；本项目实测 36 页、
  正文 30 页（`scope=body` 通过，`scope=total` 会正确报超限）。

---

## 归纳：这类返修的共同点

1. **"没写下来"的要求等于没要求**：8 条里有 7 条在评审前没有任何脚本能发现。
2. **能靠配置表达的，不要靠记忆**：`normalem`、列类型 `L{}`、公式间距、页数口径
   全部变成 `paper-contract.yaml` 字段或 `main.tex` 首行常量。
3. **检查要落在"事实"上**：图源看台账 `backend`，页数看 PDF 实测跨度，
   参考文献看 bib 解析结果——不靠"我记得改过"。
