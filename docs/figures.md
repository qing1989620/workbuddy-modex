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

- 固定调色板 `cumcm-lavender`（紫系低饱和），三张参考图见
  `skills/mathematical-modeling-workflow/assets/flowchart-style/`。
- spec 是声明式 YAML：`nodes(row/col/kind)` + `edges(route)` + `groups(rows/cols)`。
- 输出 PDF（矢量，进 LaTeX）；PNG 300 dpi 供预览。
- 自检清单在 `references/flowchart.md`，出图后逐条过。

```bash
ommw flowchart --style
ommw flowchart --example framework -o figures/framework
ommw flowchart --spec my.yaml --check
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
