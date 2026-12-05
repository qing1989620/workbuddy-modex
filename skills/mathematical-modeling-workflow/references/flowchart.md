# 流程图 / 结构图（模仿三张参考图）

论文里的"图"分两类，别混：

| 类型 | 承载什么 | 用什么画 |
|---|---|---|
| **数据图** | 数值、分布、趋势 | `references/plot-library.md`（图库 + matplotlib） |
| **结构图** | 研究框架、问题递进、算法流程、判定分支 | 本文件（矢量渲染器，`templates/flowchart/`） |

结构图**不承载结果数值**，只承载关系；数值进正文和表。

## 风格基准

三张参考图（`assets/flowchart-style/ref-01…03.png`）+ 规范 `assets/flowchart-style/STYLE.md`。
要点：

- 主紫 `#755F89` 横幅/标题带，正文紫 `#E0D4E6`，判定 `#DCD8E9` / 暖判定 `#F5D9C4`，
  分支粉 `#F9D8D4`，容器灰 `#F6F6F6`，箭头 `#4A4650`。
- 圆角矩形 = 动作；菱形 = 判定；深紫底白字 = 目标/层/传递；灰底虚线 = 注释。
- 连线**全部正交**，小实心箭头；`是/否` 压在线上方。
- 顶部一条目标横幅；中部一个带标题带的分组容器；底部一排评价格。

## 三种可复用版式

| 版式 | 何时用 | 模板 |
|---|---|---|
| 研究框架图（分层 + 四问并列 + 收敛） | 多问题递进、"信息/权限变化"型题目 | `templates/flowchart/framework.example.yaml` |
| 决策循环图（单列 + 判定 + 回流） | 逐时段/逐个体递推、算法主循环 | `templates/flowchart/decision-loop.example.yaml` |
| 分支验证图（双分支 + 漏斗 + 结论筛选） | 有"两套策略 + 后测 + 判据"的题（如 2026 B 的 Q4-2/Q4-3） | 以 decision-loop 为底，把中间两列改成并行分支 |

## 命令

```bash
ommw flowchart --style                                  # 打印风格指纹（调色板/框型/输出）
ommw flowchart --example framework -o figures/framework # 直接出示例
ommw flowchart --spec my.yaml --check                   # 只校验
ommw flowchart --spec my.yaml -o figures/flow --format png,pdf
```

## spec 最小可用写法

```yaml
palette: cumcm-lavender
nodes:
  - {id: a, label: "输入\n历史数据", kind: process, row: 0, col: 0}
  - {id: b, label: 是否满足约束?, kind: decision, row: 1, col: 0}
  - {id: c, label: "是：直接输出", kind: branch, row: 2, col: -?}
edges:
  - {from: a, to: b}
  - {from: b, to: c, label: 是}
```

字段：`kind` ∈ process / primary / header / pale / muted / decision / warm-decision /
branch / note / terminal / choice；`row/col` 是格点（从 0 起，`col` 不许为负）；
`span` 横跨列数、`hspan` 纵跨行数；`width/height` 只在你确知要固定尺寸时用；
`route` ∈ auto / straight / elbow / loop（回流）；`via` 给绝对拐点。

## 排版纪律

1. 一行不超过 3 个并列框；超过就拆层。
2. 框内文字先写动作、再写口径，最多 3 行（用 `\n` 手动断句，别指望自动）。
3. 判定之后必须有两条以上出口，且每条都标注条件。
4. 分组容器的 `rows/cols` 必须完整包住其中的框，否则标题带会压住第一行。
5. 回流走外侧（`route: loop`），不许穿过任何框。

## 出图自检（逐条过）

- [ ] 文字全在框内（渲染器自动缩字号，仍溢出说明该拆框）
- [ ] 只有一条深紫目标横幅
- [ ] 连线无斜线、无穿框、箭头齐全
- [ ] `是/否` 标签不与框内文字重叠
- [ ] 中文无方块（有 warning 就装字体：Microsoft YaHei / SimHei / Noto Sans CJK）
- [ ] 导出 PDF 供 LaTeX，PNG≥300dpi 供预览

## LaTeX 嵌入

```latex
\begin{figure}[htbp]\centering
  \includegraphics[width=\textwidth]{figures/framework.pdf}
  \caption{本文研究框架：分层表征—公共骨架—四问递进—统一评价}
  \label{fig:framework}
\end{figure}
```

正文必须有 `\ref{fig:framework}`；`ommw audit-paper` 会把"注册了图但正文没引用"判为
`ORPHAN_FIGURE_ASSET`。

## 与 PPT 插画的边界

- 要**期刊级机理图/示意图**（有渐变、有图标、要可编辑对象）→ `references/illustration-ppt.md`。
- 要**可复现、可 diff、进 LaTeX 的结构图** → 本文件。
- 同一个图不要两处都画：先定"这张图属于哪一类"，再选工具。
