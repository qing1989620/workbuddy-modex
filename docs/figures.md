# Figures（三类图，三条路径）

论文配图不是一类东西。混着画，就会出现"流程图是 PPT 截图、数据图是彩虹色、期刊图
不可编辑"这种典型失败。

| 类型 | 例子 | 工具 | 命令 |
|---|---|---|---|
| 数据图 | 费用对比、残差分布、灵敏度热图、ROC | gallery 库（plot-is-all-you-need）+ 内置 matplotlib 兜底 | `ommw gallery` / `ommw plot --render` |
| 结构图 | 研究框架、四问递进、决策循环、分支验证 | 矢量流程图渲染器（本仓库，固定风格） | `ommw flowchart --spec` |
| 质感插图 | 机理示意、装置图、技术路线（进 PPT/期刊） | scientific-illustrator（PPT/WPS/draw.io） | `ommw illustration --prompt` |

## 数据图（Layer 7）

- 定稿前先摆 2–6 个候选（图库真实样例或用本次数据画的草图），由用户选。
- 定稿必须脚本产出：`code/fig_*.py` → `figures/*.pdf` + `*.png`(≥300dpi)。
- 登记：`state/figures.jsonl` 里 `generator` 写脚本名，`result_ids` 写 R-ID，
  `data` 写数据文件与哈希。
- 库缺失：`VIZ:plotlib WARN` → 用内置后端，终态标 `DEGRADED`。

详见 `skills/mathematical-modeling-workflow/references/plot-library.md`。

## 结构图（Layer 7）

- 默认调色板 `cumcm-lavender`（紫系低饱和），三张参考图见
  `skills/mathematical-modeling-workflow/assets/flowchart-style/`。
- **打印/评审偏好用 `--plain`**：切到 `clean-white` 调色板，所有节点（含判定菱形）
  画成白底直角矩形，布局、文字、连线完全不变。正式论文建议默认 `--plain`，
  除非模板明确要求彩色。
- spec 是声明式 YAML：`nodes(row/col/kind)` + `edges(route)` + `groups(rows/cols)`。
- 输出 PDF（矢量，进 LaTeX）；PNG 300 dpi 供预览。
- 自检清单在 `references/flowchart.md`，出图后逐条过。

```bash
ommw flowchart --style
ommw flowchart --example framework -o figures/framework
ommw flowchart --spec my.yaml --check
ommw flowchart --spec my.yaml --plain -o figures/framework   # 白底直角矩形
```

## 质感插图（Layer 7/9）

- 用 scientific-illustrator 在 PowerPoint / WPS / draw.io 里**重绘为可编辑对象**。
- 交付：`figures/xxx.pptx`（可编辑源）+ `figures/xxx.pdf|png`（论文用），同名登记。
- 连接方式必须如实报告：COM / Office.js / OOXML 工作副本 / draw.io live。
- 宿主不可用：用流程图渲染器兜底，并声明"机理图待补"，不许贴截图冒充。

详见 `references/illustration-ppt.md`。

## 三类图的共同硬门

1. 图注自足（数据来源 + 参数 + 单位），正文 `\ref` 引用。
2. 注册表有、论文没有 → `ORPHAN_FIGURE_ASSET`；论文有、注册表没有 → 未登记资产。
3. 全篇 0 图 → `PAPER_WITHOUT_VISUALS`（CRITICAL）。
4. 中文字体必须内嵌（`pdf.fonttype=42`），否则投稿端缺字。
5. 同一张图不许两处各画一遍（PPT 画完又用 matplotlib 重画）。

## 图源溯源（v0.3）

每条 `state/figures.jsonl` 记录除了 `figure_id/caption/result_ids`，还应写清
**谁生成的**，否则"结构图被手搓替换"这件事无法被发现：

| 字段 | 含义 | 例 |
|---|---|---|
| `generator` | 生成脚本/命令 | `ommw flowchart`、`code/make_figures.py` |
| `backend` | 渲染后端 | `ommw.visualization.flowchart`、`matplotlib` |
| `spec` | 可复现的声明式输入 | `code/framework_flowchart.yaml` |
| `palette` | 实际用色板 | `nipt-greenblue` |
| `output` | 相对路径（旧台账用 `path`，两种都兼容） | `paper/latex/figures/framework.pdf` |

登记命令：

```bash
ommw flowchart --spec work/code/framework_flowchart.yaml --out work/paper/latex/figures/framework \
  --register F-002 --caption "四问递进的总体框架" --section problem-analysis \
  --palette nipt-greenblue -p work
ommw flowchart ... --register F-002 --register-only -p work   # 已渲染，只补登记
```

门禁：结构图（标题/文件名含 框架/流程/技术路线/结构图/framework）若 `generator`
或 `backend` 不含 flowchart → HIGH `STRUCTURE_FIGURE_NOT_FROM_WORKFLOW`；
任何图缺 `generator` → MEDIUM `FIGURE_WITHOUT_GENERATOR`。
