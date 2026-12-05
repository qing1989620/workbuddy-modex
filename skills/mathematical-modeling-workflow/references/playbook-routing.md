# 赛题剧本命中（Playbook Routing）

## 什么时候跑

**在 `PROBLEM_INGESTION` 完成、`PROBLEM_DECOMPOSITION` 开始之前**必须跑一次：

```bash
ommw playbook match --problem problem.md --json
ommw playbook activate --id <命中id> -p .        # 命中才 activate
```

产物：`state/playbook.yaml`。没有这个文件，说明你没做命中判定——写作阶段不得声称
"已按专项思路组织"。

## 判定语义

| 字段 | 含义 |
|---|---|
| `mode: hit` | 与某个剧本同构：**思路链 / 章节骨架 / 语言范式直接沿用** |
| `mode: common` | 未命中：按 `knowledge_base/competition_playbooks/_common.md` 公共骨架推进 |
| `score` | 强指纹×0.15 + 中指纹×0.05 + 显式年份题号 0.45，再按反例词扣分，上限 1.0 |
| `strong_hits` | 命中的强指纹词（题面必现实体名） |
| `negative_hits` | 命中反例词（邻题特征），命中后大幅扣分 |
| `reuse_policy` | 永远是 `structure-and-language-only`，**永不包含数值** |

阈值默认 0.30 且要求 ≥2 个强指纹；在 `playbooks.json` 里调，不写死在代码里。

## 命中之后（强制契约）

1. **先读剧本全文**：`ommw playbook show <id>`，不要凭记忆。
2. **抄结构，不抄内容**：
   - 可抄：问题解构顺序、建模主线步骤、章节骨架、字数/图表预算、句式模板、术语表、失败模式清单。
   - 禁抄：任何数字、百分比、结论、图表数据、参数取值、引用文献编号。
3. **在论文里声明**："本题与 20XX 年 X 题同构，本文沿用其'…—…—…'的组织方式，并在
   （数据/参数/口径）上按本题重算。" —— 声明一句，不写整段。
4. **差异表**：若本题与剧本有 1–2 处关键差异（如没有授权时点、没有储能），
   在 `state/playbook.yaml` 旁记一条 `deviations:`，并在对应章节开头一句话说明降级方式。
5. **数值重算**：论文里每个数字仍必须锚定 `R-xxx`（反幻觉第 1 条不变）。

## 未命中的情况

- 不许"硬套"某个剧本；`mode: common` 就用公共骨架。
- 公共骨架里已经给出两套章节版式（标准国赛版 / 工程精密版），按题目气质二选一。
- 仍然要写 `state/playbook.yaml`（`mode: common`），这样终态审计能证明你判过。

## 四个剧本的适用边界

| id | 命中信号（强） | 不适用 |
|---|---|---|
| `cumcm-2026-c` | 微网/储能/购电/弃光/光伏/分时电价/紧急购电/日前/滚动优化 | 无时序、无调度决策的纯统计题 |
| `cumcm-2025-c` | NIPT/胎儿/孕周/染色体/BMI/无创产前/检测时点/达标 | 无个体重复测量、无删失的题 |
| `cumcm-2026-b` | 干扰源/机器狗/测向/示向度/清除/频谱/定位区域/覆盖 | 无几何定位、无覆盖保证要求的题 |

**注意**：命中是"结构同构"，不是"题目相同"。2027 年若出"无人机巡检+覆盖保证"，
会命中 2026 B 的几何保证结构，但模型、参数、结论全部要重做。

## 自测

```bash
ommw playbook match --text "$(cat 摘要.txt)" --json | jq '.mode, .playbook, .score'
ommw playbook list          # 三个剧本 + 指纹词数量，file ok 必须为 YES
ommw playbook show _common  # 公共骨架可读
```
