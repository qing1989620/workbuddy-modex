# Playbooks（赛题命中）

把"看过的好论文"变成"可命中的解题剧本"，并在没命中时诚实回落到公共骨架。

## 数据结构

```
knowledge_base/competition_playbooks/
├── playbooks.json          # 机器可读：id / 年份题号 / 强中弱指纹 / 反例 / 阈值
├── cumcm-2026-c.md         # 微网购电–储能协同调度（运筹 + 滚动优化）
├── cumcm-2025-c.md         # NIPT 时点选择与异常判定（统计 + 生存分析）
├── cumcm-2026-b.md         # 干扰源搜索清除（几何 + 路径调度）
├── _common.md              # 三篇公共骨架（未命中时的回退）
└── README.md               # 机制说明 + 新增剧本的步骤
```

每条剧本固定六节：题面解构 / 建模主线 / 章节配置 / 语言范式 / 复用与改写规则 / 失败模式。

## 命中算法（可解释，无 ML）

```
score = 0.15·|strong| + 0.05·|medium| + 0.45·(显式年份题号)
score *= 1 − min(0.6, 0.30·|negative|)
hit  ⟺  score ≥ threshold(默认 0.30) 且 |strong| ≥ 2
```

- 文本先归一化：小写、去空白与标点（所以"定 向 源"＝"定向源"）。
- `negative` 是邻题特征（如 2026C 的 `NIPT/干扰源`），命中会大幅扣分，防串台。
- 排序按 `score`，再按强指纹数；只取第一条满足条件者。

## 命令

```bash
ommw playbook list                         # 剧本清单 + 指纹词数 + 文件是否齐全
ommw playbook show cumcm-2026-c            # 读全文（写作前必读）
ommw playbook match --problem problem.md   # 判定（可 --json）
ommw playbook match --text "微网 光伏 …"    # 直接贴文本
ommw playbook activate --id cumcm-2026-c -p ./proj   # 写 state/playbook.yaml
```

`state/playbook.yaml` 记录：mode / playbook / score / strong_hits / negative_hits /
reason / reuse_policy / must_recompute / candidates / matched_at。终态审计用它证明
"判过命中"，而不是"声称用了某种思路"。

用户直接点名某个剧本时用 `ommw playbook activate --id <id>`（不需要题面文本）：
写出的 yaml 带 `forced: true`，表示"人工指定、无指纹证据"，审计时与自动命中可区分；
`reuse_policy` 仍是 `structure-and-language-only`。

## 契约

- 命中只复用**结构与语言**：问题解构顺序、建模主线、章节骨架、字数/图表预算、
  句式模板、术语表、失败模式清单。
- **禁复用**：数字、百分比、结论、图表数据、参数取值、文献编号。
- 论文里用一句话声明同构关系与重算范围；差异超过 2 处时写 `deviations` 并降级使用。
- 未命中：`mode: common`，按 `_common.md`（两套章节版式二选一），不得硬套专项剧本。

## 扩展剧本

1. 论文原文放 `示例论文/<年份><题号>/`（本地，`.gitignore` 已排除，不公开）。
2. 写 `cumcm-20xx-x.md`（照抄六节结构）。
3. 在 `playbooks.json` 登记：≥6 个 `strong`、若干 `medium`、**必填** `negative`。
4. 自测两条：本题摘要应命中；邻题摘要不应命中。

## 与反幻觉的关系

剧本是"结构模板"，不是"事实来源"。命中后论文里的每个数字仍必须锚定 `R-xxx`，
"PDF ready" 仍必须真实编译通过——命中不会放宽任何一条门禁。

## 为什么不用向量检索/LLM 分类

- 判定必须**可复现、可审计**：同一份题面每次给出同一个 id 与同一组命中词。
- 题库只有个位数条目，关键词加权比嵌入更准且零依赖。
- 条目变多（>30）再考虑分层（先年份题号，再指纹），接口不变。
