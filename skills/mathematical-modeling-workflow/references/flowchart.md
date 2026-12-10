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

## 图源登记：让"这张图是渲染器画的"变成可检事实（v0.3）

事故：框架图被手搓成七个圆角框 + 斜箭头（`matplotlib` patch），既没有模板的分层
标题带，也没有正交布线，配色还和正文脱节。评审一句"这个流程图真丑"就是全部代价。
根因不是不会画，而是**图台账里没写是谁画的**，所以没有任何检查能发现它被换掉。

现在结构图必须登记溯源（`paper/style.py::figure_source_gate`）：

```bash
ommw flowchart --spec work/code/framework_flowchart.yaml \
  --out work/paper/latex/figures/framework \
  --register F-002 --caption "四问递进的总体框架" --section problem-analysis \
  --project work
```

- 已渲染好、只想补登记：加 `--register-only`（不重渲染，只写台账）。
- 自定义色板由项目在运行时注册（`flow.PALETTES["nipt-greenblue"] = {...}`）时，
  登记用 `--palette nipt-greenblue` 记录实际用色；`--register-only` 允许未知色板名
  （它只影响渲染，不影响登记）。
- 台账记录字段：`generator="ommw flowchart"`、`backend="ommw.visualization.flowchart"`、
  `spec=<spec 相对路径>`、`palette=<色板名>`、`output=<pdf 相对路径>`。

门禁后果：

| 情形 | 结果 |
|---|---|
| 标题/文件名含 框架/流程/技术路线/结构图/framework，但 `generator`/`backend` 不是 flowchart | HIGH `STRUCTURE_FIGURE_NOT_FROM_WORKFLOW`（并在 `visualization` 评分项扣分） |
| 任何图缺 `generator` | MEDIUM `FIGURE_WITHOUT_GENERATOR`（溯源不可验） |
| 出自 flowchart 但没记 `spec` | LOW `FLOWCHART_SPEC_NOT_RECORDED`（无法复现重渲染） |

## 换色：只改 spec / 运行时注入，不改渲染器

模板自带 `cumcm-lavender`、`academic-blue`、`mono`、`clean-white`。要绿蓝双色时在项目
脚本里注入自定义 palette 再赋给 spec，**不要**去改 `flowchart.py` 的默认配色：

```python
flow.PALETTES["nipt-greenblue"] = {
    "ink": "#17324D", "primary": "#1E6B52", "primary_text": "#FFFFFF",
    "body": "#DCEFE9", "body_alt": "#D6E4F0", "pale": "#F1F8F6",
    "decision": "#D8EBF5", "warm": "#FCE8D5", "branch": "#E3F1E8",
    "container": "#F5FAF9", "container_edge": "#9DBCB4", "note": "#EEF3F2",
    "arrow": "#2F4858", "grid": "#FFFFFF",
}
spec = flow.load_spec_file(Path(__file__).parent / "framework_flowchart.yaml")
spec.palette = "nipt-greenblue"
flow.render(spec, FIG / "framework", formats=("pdf", "png"), dpi=300)
```

登记时把 `palette="nipt-greenblue"` 一并写入台账，避免"图上是绿蓝、台账写 lavender"。
