# 2026 B 题定稿排版失败案例（2026-12-10）

> 来源：2026 B 题项目工作区（本机路径已略）的定稿返修过程。
> 用途：只记录方法与反模式，不复制论文原文、数值或结论。
> 验证：每条给出脚本/门禁代码与复现方式；规则落在 `ommw/paper/hygiene.py`（R-201..R-209）。

---

## 1. 证明环境里手写 `\square`，证毕符出现两个

- **症状**：定理证明末尾并排两个空方框（读者当成乱码）。
- **根因**：`amsthm` 的 `proof` 环境已自动追加 `\qedsymbol`；正文又手写 `$\square$`。
- **处置**：删除 proof 环境内所有手写证毕符，只保留环境自带的。
- **门禁**：`DUPLICATE_QED_SYMBOL`（HIGH）——扫描 `\begin{proof}...\end{proof}` 体内是否出现
  `\square|\blacksquare|\qedsymbol|\qed`。
- **验证**：`NEG-014` 必被检出；当前论文 `typesetting_hygiene` 0 findings。

## 2. 参考文献标题打印两次

- **症状**：PDF 中连续出现两个"参考文献"标题。
- **根因**：章节文件手写 `\section{参考文献}`，同一文件又有 `thebibliography` 环境，
  该环境自身会生成标题。
- **处置**：删手写 `\section{参考文献}`，只留 `thebibliography`；如需目录条目用
  `\phantomsection\addcontentsline`。
- **门禁**：`DUPLICATE_REFERENCE_HEADING`（HIGH）。
- **验证**：`NEG-018`；编译后全文"参考文献"标题计数 = 1。

## 3. 把竞赛题面当参考文献

- **症状**：参考文献列表最后一条是"2026 年…竞赛 B 题：无线电干扰源…"。
- **根因**：把题面当作可引用文献写进 `\bibitem`。
- **处置**：题面不是文献，删除该 `\bibitem`；题面来源在正文/AI 声明中说明即可。
- **门禁**：`PROBLEM_STATEMENT_AS_BIB`（HIGH）——bibitem 文本命中"竞赛题目/赛题/题目原文/
  B 题/高教社杯/全国大学生数学建模竞赛"等。
- **验证**：`NEG-015`。

## 4. 附录只有一句"见源码"，没有核心代码

- **症状**：附录仅写"完整代码见源码目录，请自行查阅"，评审无法直接看到实现。
- **根因**：把附录当索引，而不是正文的代码证据。
- **处置**：附录按问题一/二/三/四组织，直接放 `geometry.py`/`strategy.py`/`experiments.py` 的
  核心函数（`lstlisting`），每问一段，附参数种子与复现步骤。
- **门禁**：`APPENDIX_POINTER_ONLY`（HIGH，指针且无 listing）、`APPENDIX_WITHOUT_CODE`
  （MEDIUM，有附录但无 listing）。
- **验证**：`NEG-016`。

## 5. 用下划线强调重点

- **症状**：关键句被 `\underline{}` 划下划线，打印后像超链接。
- **根因**：把"强调"误用成下划线。
- **处置**：删除下划线，改为 `\textbf{}` 加粗关键词。
- **门禁**：`UNDERLINE_EMPHASIS`（HIGH）——`\underline|\uline|\underbar`。
- **验证**：`NEG-017`。

## 6. 公式下方的 `\underbrace` 标签看起来也像下划线

- **症状**：成本公式用 `\underbrace{...}_{\text{移动}}` 把四个词标在公式下方，视觉上是下划线。
- **根因**：用数学标注代替正文说明。
- **处置**：公式保持常规形式，四项含义移到正文并用 `\textbf{}` 加粗。
- **门禁**：`UNDERBRACE_CALLOUT`（MEDIUM）——`\underbrace{...}_{\text{...}}`。
- **验证**：当前论文该模式计数 = 0。

## 7. 关键词行保留首行缩进，没有左对齐

- **症状**：`关键词：` 行比摘要正文缩进 2em，未贴左边界。
- **根因**：摘要环境继承 `\parindent`。
- **处置**：关键词行前加 `\noindent`。
- **门禁**：`KEYWORDS_NOT_LEFT_ALIGNED`（MEDIUM）。
- **验证**：`NEG-019`。

## 8. 符号说明章带了"本章小结"

- **症状**：符号说明末尾出现"本章小结：统一符号后…"。
- **根因**：全篇套用"每章小结"模板，未区分符号章。
- **处置**：符号说明不写小结，直接进正文。
- **门禁**：`NOTATION_CHAPTER_HAS_SUMMARY`（LOW）——文件名含 notation/symbol/符号且含"本章小结"。

## 9. 建模章公式太稀，只有文字叙述

- **症状**：模型章大段文字描述方法，显示公式不足，推导过程看不见。
- **根因**：先写叙述后补公式，公式没有承担推导。
- **处置**：每个建模节点补推导链（定义→等价变形→判据），公式之间用一句话衔接。
- **门禁**：`MODEL_FORMULA_SPARSE`（MEDIUM）——模型章 ≥600 词而显示公式 <5。
- **验证**：当前论文 05_models 显示公式远超阈值，0 findings。

## 10. 结构图是紫色圆角"幻灯片风"，数据图是默认柱状图

- **症状**：框架图/流程图深紫底、圆角、菱形；数据柱状图单色无标注，评审嫌丑。
- **根因**：直接用了 flowchart 默认 lavender 风格与裸 matplotlib。
- **处置**：
  - 结构图：`ommw flowchart --spec ... --plain` → `clean-white` 调色板，所有节点（含判定）
    直角矩形，布局/文字/连线不变（R-209 渲染侧）。
  - 数据图：走 `ommw.visualization.backend`（中文探测 + 统一样式）或
    `ommw gallery --recipe <id>` 复制配方，再换成本项目数据；数值仍从 `out/*.json` 读。
- **验证**：`--plain` 渲染结果白底全矩形；`fig05` 重绘后带数值标注与柔和三色。

## 11. 门禁遇到缺失 `notation.yaml` 直接崩

- **症状**：跑 `audit-paper` 抛 `FileNotFoundError: state/notation.yaml`，整个门禁中断。
- **根因**：`symbol_consistency_gate` 无条件 `read_yaml`。
- **处置**：文件不存在时按空表处理；门禁不应因可选文件缺失而崩溃。
- **验证**：`NEG-014..019` 合成的无 notation 项目全部跑通。
