# 公式充分性 — 双向密度检测（v0.2）

> 实现：`paper/density.py`（统计）+ `paper/gates.py::formula_sufficiency_gate`。
> 词数口径：**散文词数**（先剔除 display/inline 数学环境再计词，防止公式堆砌
> 自我抬高词数）。

## 阈值

| 检查 | 触发条件 | 级别 |
|---|---|---|
| 纯文字模型章 | display+inline == 0 且 words > 100 | HIGH `FORMULA_DENSITY_WARNING` |
| 公式不足 | display < `min_display_equations`（默认 **4**，v0.3 由 2 上调）且 words > 150 | HIGH `FORMULA_DENSITY_WARNING` |
| 墙式文字 | words / effective_equations > WORDS_PER_EQ_ANOMALY | MEDIUM `FORMULA_DENSITY_ANOMALY` |
| **公式堆砌** | display > 40 且 words < 200 | MEDIUM `FORMULA_INFLATION_SUSPECTED` |

`min_display_equations` 可经 `state/paper-contract.yaml` 按章定制；豁免章
写入 `justified_low_formula_density`（须人工审阅签字，见 contract）。

## 工程陷阱（已修复，回归锁定）

1. 词数必须剔除数学 token：修复前公式越多 words 越大，`words < 200` 的
   堆砌检测永远不触发（自我抵消）。
2. `RE_DISPLAY_EQ` 必须匹配**整个环境体**（含 `\end{...}` 反向引用），仅匹配
   `\begin{...}` 标记会导致剔除无效。

## 数据预处理章同样要公式（v0.3）

`data_formula_gate`（`paper/style.py`）要求**数据章**（标题含"数据预处理/数据清洗/
统一数据层"，或文件名为 `data.tex`）至少 `min_data_equations=3` 个编号公式，
否则 HIGH `DATA_CHAPTER_NO_FORMULA`。

> 事故来源：2025C 的数据章曾全用文字描述"按 7 天折算孕周、按体重身高回算 BMI、
> 负值归零、4% 达标指示、区间删失三元组"，评审看到的是一章没有公式的"流水账"。
> 清洗口径本身就是函数变换，必须写成公式：

| 变换 | 公式形态 |
|---|---|
| 孕周换算 | `w_{ij}=k_{ij}+d_{ij}/7` |
| BMI 回算 | `B_i=m_i/(h_i/100)^2` |
| 浓度归零 + 达标指示 | `y=max{y_raw,0}`, `M=1{y>=0.04}` |
| 区间删失三元组 | 分段定义 `(L,U)` 与左右删失标记 |
| 个体聚合 | 均值特征 + 最严重标签 |

## 加公式后正文页数会回涨（v0.3 新增）

补 13 个 display 公式把正文从 29 页顶到 31 页（超 30 页上限），是真实发生过的回归。
处置顺序：**先收紧公式间距，再删重复段落，最后才考虑删证据表格**。
`main.tex` 里可用（不改类文件）：

```latex
\AtBeginDocument{%
  \setlength{\abovedisplayskip}{5pt plus 1pt minus 1pt}%
  \setlength{\belowdisplayskip}{5pt plus 1pt minus 1pt}%
  \setlength{\abovedisplayshortskip}{3pt plus 1pt}%
  \setlength{\belowdisplayshortskip}{3pt plus 1pt}%
}
```

页数口径由 `style_pages` 门用 `ommw.pdf.body_page_span()` 实测（pdftotext 优先，
aux 兜底），**正文**（不含摘要页、参考文献、附录）对比 `page_limit`；不再拿总页数
冒充正文页数。

## agent 义务

- 算法/模型章至少 2 个 display 公式（推导、定义、估计式），并给标签
  `eq:*` 供正文 `\eqref`。
- 禁止"凑公式"：同式多次复制、无释义的公式 dump 会触发堆砌标记。
- 公式要解释：每个公式后应有 1-3 句"它为什么长这样"。

## 诚实边界

门验证"公式存在且成体系"，不验证"公式推导正确"。推导正确性由台账
（符号定义、实验复现）与人审负责。
