# 绘图库调用（plot-is-all-you-need）

上游：`https://github.com/liouhai/plot-is-all-you-need`（MIT，图库 + 四阶段 agent 协议）。
本工作流把它当**审美来源与候选生成器**，把内置 matplotlib 后端当**可复现兜底**。

## 铁律

1. **先摆图，再画图**：任何数据图，先给用户 4–6 个候选画法（图库里的真实样例，或
   用用户数据画的草图），再定稿。不要用文字描述"要什么图"。
2. **图库是选美的，不是规则库**：风格来自 `gallery/` 里被用户认可的那些图。
3. **定稿必须可复现**：最终图由脚本产出（PNG≥300dpi + 矢量 PDF），脚本进 `code/`，
   图进 `figures/`，并登记 `state/figures.jsonl`（附 R-ID、来源卡片 id）。
4. **库缺失不阻塞论文**：`VIZ:plotlib` WARN 时用内置后端，状态标 `DEGRADED` 并在
   终态报告里写出来，不许假装用了图库。

## 环境

```bash
# 一次性：把库拉到 vendor/（不入 git，见 .gitignore）
ommw vendor-fetch --only plot

# 或在 config.local.toml 指定已有克隆
# [visualization]
# plot_lib_path = "D:/qing_zhuomian_/工作流/modex/vendor/plot-is-all-you-need"

ommw doctor | grep VIZ        # VIZ:plotlib PASS 95 cards / 14 recipes
```

## 四个阶段（照上游协议，落到本工作流）

| 阶段 | 本工作流动作 | 命令 |
|---|---|---|
| **Appreciation 鉴赏** | 读卡片（front-matter + 评价），确认这张图适合"我这类 claim" | `ommw gallery --claim-type model-performance` |
| **Resonance 共鸣** | 摆样板册给用户挑（贴 id + 标题 + 一句话适配理由），支持"A 的布局 + B 的配色" | `ommw gallery --purpose 组间比较 --json` |
| **Rendition 演绎** | 复制参考脚本 → 换成本次数据 → 出 PNG+PDF | `ommw gallery --recipe <id> --dest code/` |
| **Appraisal 品评** | 与样例并排自检（结构/配色/标注/字号），记录选择 | 写入 `figures.jsonl` + 一行 taste 记录 |

claim 类型 → 用途词映射（`src/ommw/visualization/plotlib.py`）：

| claim/用途 | 图库用途词 | 典型图 |
|---|---|---|
| 组间比较 / ablation | 组间比较 | 分组柱、箱线+散点、小提琴 |
| 分布 / missingness | 分布 | 山脊密度、雨云、分位曲线 |
| 趋势 / 情景 | 趋势变化 | 折线族、堆积面积、分位带 |
| 相关 / 敏感性 | 相关关系 | 散点+拟合、热图、pair-plot |
| 模型性能 | 模型性能 | 指标柱+混淆矩阵+ROC 组合页 |
| 模型解释 | 模型解释 / 特征重要性 | SHAP 蜂群、依赖图、重要性排序 |
| 构成占比 | 构成占比 | 堆叠柱、百分比带、镜像面积 |
| 不确定性 | 不确定性 | 区间图、误差棒、集合成员图 |

## 反面清单（数学建模场景特有）

- 双 Y 轴滥用：两列量纲不可比时才用，且左右轴都要标单位。
- 3D 柱/饼：默认禁止；确需占比用堆叠条或点阵。
- 彩虹色连续映射：换成单色渐变或发散色（正负对称）。
- 一页塞 6 张以上小图：单栏宽度字会小于 7pt，改通栏或拆两图。
- 无单位坐标轴 / 无图注 / 正文不 `\ref`。

## 兜底渲染（无图库时）

```bash
ommw plot --project . --figure F-001 -q "Q1 费用对比" -c R-001 \
  --data "results/fee.csv" --why "比较基准与储能方案" --claim-type comparison \
  --render --data-csv results/fee.csv --xlabel 方案 --ylabel 费用 --unit 元 \
  --outdir figures
```

内置后端支持 line/bar/histogram/box/scatter/heatmap 等基础族，仅保证"有图、正确、
可复现"，不保证"好看"——好看的事交给图库。

## LaTeX 引用

图注写"数据来源 + 参数"；矢量优先：

```latex
\begin{figure}[htbp]\centering
  \includegraphics[width=0.92\textwidth]{figures/q1_fee.pdf}
  \caption{Q1 基准与储能方案的费用对比（单位：元；数据：\texttt{results/fee.csv}，结果 R-001）}
  \label{fig:q1-fee}
\end{figure}
```
