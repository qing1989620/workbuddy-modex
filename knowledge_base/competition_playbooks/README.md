# 赛题命中库（Competition Playbooks）

## 这是什么

一个**可检索、可命中、可复用**的解题剧本库。每条剧本由真实获奖风格论文反推而来，包含：

- 题面解构（这道题到底在考什么）
- 建模主线（按顺序可执行的步骤链）
- 章节配置（章/节骨架 + 字数/图表预算）
- 语言范式（句式模板、术语表、禁语）
- 复用规则（哪些能直接照搬、哪些必须重算、非同构时如何降级）
- 失败模式（评阅扣分点）

## 命中机制

```
problem.md / 题目原文
        │
        ▼  ommw playbook match --problem problem.md
   指纹打分（strong/medium/negative 加权 + 显式年份题号加成）
        │
        ├─ score ≥ threshold 且 strong_hits ≥ min_strong_hits
        │        └─ 命中 → 激活对应剧本（思路/章节/语言直接沿用，数值全部重算）
        │                写入 state/playbook.yaml（含命中依据，可审计）
        │
        └─ 未命中 → 回落 _common.md（公共骨架），并降级声明
```

**强制规则**：命中剧本只复用**结构与语言**，绝不复用数值、结论、图表数据。
剧本里的每个数字都是原型论文的，必须用本次数据重算——这是反幻觉门禁的一部分。

## 文件

| 文件 | 内容 |
|---|---|
| `playbooks.json` | 机器可读注册表：id / 年份题号 / 指纹词 / 反例词 / 阈值 |
| `cumcm-2026-c.md` | 2026 国赛 C 题 · 微网购电–储能协同调度 |
| `cumcm-2025-c.md` | 2025 国赛 C 题 · NIPT 时点选择与异常判定 |
| `cumcm-2026-b.md` | 2026 国赛 B 题 · 机器狗干扰源搜索清除 |
| `_common.md` | 公共骨架（三篇论文的公共结构蒸馏），无命中时的回退 |

## 新增一条剧本

1. 把原型论文放到 `示例论文/<年份><题号>/`（**不提交到 git**，见 `.gitignore`）。
2. 写 `cumcm-20xx-x.md`，章节照抄本目录已有文件的六个小节（解构 / 主线 / 章节 / 语言 / 复用 / 失败模式）。
3. 在 `playbooks.json` 里登记：`strong` 指纹（题面必现的实体名，≥6 个）、`medium`（辅助词）、
   `negative`（用于排除相邻赛题的词，必填）、`threshold` 可沿用全局值。
4. 自测：
   ```bash
   ommw playbook match --text "<把该题摘要贴进来>"     # 应命中本剧本
   ommw playbook match --text "<另一赛题的摘要>"        # 不应命中
   ```

## 命令行

```bash
ommw playbook list                                   # 列出全部剧本（含指纹词数量）
ommw playbook show cumcm-2026-c                      # 查看剧本正文
ommw playbook match --problem problem.md             # 命中判定（可 --json）
ommw playbook match --text "微网 光伏 储能 购电 …"    # 贴文本直接判定
ommw playbook activate cumcm-2026-c -p ./proj        # 写入 state/playbook.yaml
```

## 维护

- 命中率下降：补 `strong` 指纹词，不要加 `medium`（medium 只影响排序，不决定命中）。
- 误命中：加 `negative` 词，或调高 `min_strong_hits`。
- 阈值调整写在 `playbooks.json` 的 `threshold`（默认 0.30），不要硬编码进代码。
