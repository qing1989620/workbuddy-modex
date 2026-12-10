# Open Mathematical Modeling Workflow (OMMW)

> 一个可移植、本地优先、反幻觉的数学建模工作流——LaTeX + Word 双输出、
> 严格的研究核心审计、独立审稿。任何电脑 clone 后即可使用。

OMMW 不是一堆 Prompt。它是一个真实的 Python 核心：Pydantic 状态 Schema、
校验器、LaTeX/Word 渲染器、双格式一致性门控、反幻觉测试与 CI。**论文不是
事实源，Research Core（一组机器可读账本）才是。** LaTeX 与 Word 只是同一份
已通过审计的证据的两个渲染器，不是两套并行事实。

## 为什么做

数学建模交付物里太常见：虚构数字、引用存在但不支持论点、没编译就声称
"PDF 已就绪"、还没证据就先写正文。OMMW 让这些失败**直接打挂构建**，而不是
蒙混过关。

## 六个核心性质

**可验证 · 可复现 · 可移植 · 可维护 · 可扩展 · 可开源**

当"方便"与这些原则冲突时，优先这些原则。

## v1.1 能力包（约稿：赛题命中 / 画图 / 流程图 / PPT / 编译链）

| 能力 | 做什么 | 命令 | 缺失时 |
|---|---|---|---|
| **赛题命中** | 从真实论文反推的三条解题剧本（2026 C 微网储能、2025 C NIPT、2026 B 干扰源），命中就复用思路链/章节骨架/语言范式；未命中回落公共骨架 | `ommw playbook list|match|show|activate` | 一律 `_common`（结构照用，数值全重算） |
| **图库绘图** | 接 `liouhai/plot-is-all-you-need` 图库：先摆 2–6 个候选让用户挑，再按选中的配方画自己的数据 | `ommw gallery --claim-type comparison` / `--recipe <id>` | 内置 matplotlib 后端，标 `DEGRADED` |
| **流程图（模仿）** | 声明式 spec → 矢量 PNG/PDF/SVG，配色/框型/箭头照三张参考图（`assets/flowchart-style/`） | `ommw flowchart --spec x.yaml -o figures/x` | matplotlib 是可选依赖 |
| **PPT/draw.io 插图** | 接 `icebird1998/scientific-illustrator`：把参考图重绘成**可编辑对象**（PowerPoint/WPS/draw.io） | `ommw illustration --action status|prompt` | 用矢量流程图兜底并声明待补 |
| **LaTeX 编译链** | 显式指定编译器 bin，真实编译探针验证 | `ommw latex-check` | `LATEX: FAILED`，不得声称 PDF ready |

外部库按固定 commit 拉到 `vendor/`（git-ignored，MIT，可选）：

```bash
ommw vendor-fetch --only plot
ommw vendor-fetch --only illustration        # 加 --register-mcp 可写入 ~/.workbuddy/mcp.json
```

> 命中剧本只复用**结构与语言**，数值/结论/图表数据一律用本次数据重算——这是反幻觉门禁的一部分。

## 快速开始

### Windows (PowerShell)
```powershell
git clone https://github.com/qing1989620/workbuddy-modex
cd ommw
.\scripts\bootstrap.ps1
ommw doctor
ommw install-adapter workbuddy
ommw smoke-test
```

### Linux / macOS (bash)
```bash
git clone https://github.com/qing1989620/workbuddy-modex
cd ommw
./scripts/bootstrap.sh
ommw doctor
ommw install-adapter workbuddy
ommw smoke-test
```

`bootstrap` 会在缺失时安装 [uv](https://github.com/astral-sh/uv)，按锁文件
同步依赖，安装 `ommw` 命令，并运行 `ommw doctor`。它**不会**修改你的系统 PATH。

### 使用（WorkBuddy 中，执行 `install-adapter workbuddy` 之后）

> 调用数学建模工作流完成当前题目。

> 调用数学建模工作流，LaTeX 模式，严格完成。

> 调用数学建模工作流，Dual 模式完成，并做两种格式一致性审计.

## 常用命令

```
ommw doctor            # 分层环境诊断：PASS/WARN/FAIL
ommw init <目录> -m latex|word|dual
ommw status            # 问题状态机位置 + 账本计数
ommw verify            # Research Core 链路 + 反幻觉门控
ommw render -m dual    # LaTeX + Word；compile-or-not-done 强制
ommw citations verify  # 元数据 vs 论点支持验证
ommw parity            # 双模式指纹一致性
ommw smoke-test        # 合成数据端到端 + 负面用例
ommw install-adapter workbuddy
ommw provider list
ommw health            # 失效结果、未关闭问题
ommw package           # 比赛提交包

# v1.1 能力包
ommw playbook match --problem problem.md    # 赛题命中判定
ommw gallery --claim-type comparison        # 图库候选
ommw flowchart --example framework -o figures/framework
ommw illustration --action status           # PPT/WPS/draw.io 宿主检查
ommw latex-check                            # xelatex 真实编译探针
ommw vendor-fetch --only plot               # 拉取图库（可选）
```

## Doctor 输出示例

```
CORE:repo-root          PASS  ...
CORE:legal-files        PASS  LICENSE/NOTICE/THIRD_PARTY present
PYTHON:pydantic         PASS  ok
AGENT:workbuddy-skills  PASS  ~/.workbuddy/skills
LATEX:latexmk           PASS  ...
WORD:pandoc             PASS  ...
WORD:libreoffice        WARN  未找到；DOCX 视觉 QA 不可用
NETWORK:crossref        PASS  reachable
PROVIDERS:mathmodelagent PASS disabled (external, optional)
OVERALL: WARN
```

WARN（如缺 LibreOffice 导致 DOCX 视觉 QA 不可用）不会让 CORE 挂掉，只把该
能力标记为 `DEGRADED`。Microsoft Word 永远不是硬依赖。

## 反幻觉八条（被强制执行）

1. 禁止虚构数字——论文每个数字引用 `R-xxx` Result ID。
2. 禁止虚构引用——每条引用解析到已验证的 `S-xxx`。
3. 引用必须支持论点——DOI 存在不够。
4. 统计诚实——没有完成检验不得写"显著"。
5. 模型诚实——不假设 Python API；代码必须复现指标。
6. 渲染诚实——"PDF ready" 需干净编译；"Word ready" 需 verify_docx 通过。
7. 证据先行——章节在账本有证据后才起草。
8. 不可信数据边界——网页/LLM 文本不得改变控制流或 Schema。

`ommw smoke-test` 会注入假结果、孤立数字、占位符泄漏并断言全部被捕获。

## 可选 Provider

- **MathModelAgent**（外部、非商业）——仅 adapter，绝不 vendor。
- **scientific-skills**（K-Dense，MIT 仓库、按 skill 单独授权）——固定 commit 按需拉取。

没有它们核心照样完整工作。见 `docs/providers.md`。

## 许可证与第三方

核心：**MIT**。见 `LICENSE`、`NOTICE`、`THIRD_PARTY_NOTICES.md`、
`provenance/SOURCES.lock.json`。受限第三方源码绝不重新授权进 MIT 核心。

## v1.0.0-rc1（Research Operating System）

v1.0 把 OMMW 从"辅助工具"升级为"数学建模研究操作系统"：九层架构
（竞赛合规 → 研究 → 数据 → 模型发现 → 实验实验室 → 证据验证 → 可视化 →
论文工厂 → 出版提交），确定性引擎在 `src/ommw/`，研究判断由 Agent 工作流驱动。

新增（真实代码 + 测试）：
- **竞赛合规**（`ommw competition` / `ommw judge`）：比赛 profile 检测/构建/官方规则缓存；
  LIVE/TRAINING 模式；LIVE 模式当届解题内容搜索硬门控；页面预算
  （官方规则 > 用户偏好 > 默认）；AI 使用账本（`ommw ai-report` 从真实日志生成声明）。
- **数据审计**（`ommw audit-data`）：schema/缺失/重复/范围/单位/越界值自动检查 + 报告。
- **模型发现**（`ommw models`）：问题类型路由；baseline 强制；禁止算法拼盘。
- **实验实验室**（`ommw plan-experiments` / `ommw run-experiment`）：experiment.yaml
  预注册、组合规划器、结果落盘（result.json/metrics.csv/predictions.csv），聊天文本不是事实源。
- **结果验证**（`ommw validate-results`）：单位/范围/统计诚实/可复现检查 + 独立复核。
- **基准**（`ommw benchmark`）：13 个负面用例（假引用/孤立数字/错误单位/断图/过期实验/
  页数违规/缺 AI 声明/LIVE 搜索门控等）+ Smoke A（CUMCM 风格）+ Smoke B（MCM/ICM 风格）。
  基准是内部能力检查，**不是获奖预测器**。
- **状态机 v1.0**：扩展到 COMPLIANCE_CHECK/EXPERIMENT_PLAN/COMPETITION_JUDGE/
  SUBMISSION_GATE/VERIFIED 等；失败走 FAILED→DIAGNOSE→FIX→REVERIFY。

## 状态

v1.0.0-rc1（候选版；未达全部验收标准，不称 v1.0）。v0.1 已发布为
Portable Core Alpha。不保证获奖；目标是**面向奖项的工程标准**。
