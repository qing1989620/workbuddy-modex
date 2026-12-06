# 2026 C 题定稿构建失败案例（2026-12-06）

> 来源：`D:/qing_zhuomian_/数学建模接单区/数学建模1-2026c` 的定稿与门控过程。
> 用途：只记录方法与反模式，不复制论文原文、数值或结论。
> 验证：每条均给出脚本/审计 JSON/当前 PDF 证据；"验证"一栏说明如何确认修好了。

---

## 1. 中文路径直接 `xelatex` 写不了 aux

- **症状**：在含中文的工程目录直接 `xelatex main.tex`，报 `! I can't write on file 'main.aux'`，
  后续引用/页码全空。
- **根因**：Windows 下 XeTeX 对非 ASCII 路径的 aux 写入不稳定；与 TeX Live 版本无关。
- **处置**：复制到 ASCII 临时目录编译，再回拷 PDF。`build_paper.sh` 固定用
  `/d/tmp/cumcm-rw`：`rm -rf` → `cp -r` → `xelatex` → `bibtex` → `xelatex ×2`。
- **证据**：`work/code/build_paper.sh`；`runtime_logs/preprocessing_*.log` 与
  `09_日志与可复现/latex_compile.log`。
- **验证**：`grep "Output written on main.pdf" main.log` 有页数；`main.aux` 非空。

## 2. 重跑 `run_all.py` 追加重复 R-ID

- **症状**：定稿后重跑主求解，`state/results.jsonl` 从 53 条变成 100+ 条，同一 R-ID 出现两次；
  正文锚点与 `verify` 的 orphan-number 检查开始漂移。
- **根因**：`run_all.py:log_result()` 用 `open("a")` 追加；没有按 R-ID 去重。
  `extra_stats.py` 只对 R-016–R-025 做幂等去重，修不了 R-001–R-015。
- **处置**：定稿后台账只读；确需重算，先复制整个 `work/` 到临时目录跑，diff 通过后再回填。
- **证据**：`work/code/run_all.py` 的 `log_result`；`work/state/results.jsonl` 53 条；
  `extra_stats.py` 的 `seen` 去重段。
- **验证**：`grep -c "" state/results.jsonl` = 53；R-ID 无重复。

## 3. `make_paper_assets.py` 会覆盖 `make_figures.py` 的复合图

- **症状**：结果图刚重绘成复合面板，重跑一次资产脚本后又退回旧朴素柱状图。
- **根因**：`make_paper_assets.py` 自带 `plot_figures()`，对同一批 11 张结果图 `savefig`；
  `main()` 末尾会调用它。`make_figures.py` 是后加的独立重绘脚本。
- **处置**：固定顺序 `run_all → run_sensitivity → extra_stats → make_paper_assets →
  make_figures → build_paper → package_all`。只补结构图时单独跑
  `ommw flowchart`，不要整脚本重跑 `make_paper_assets.py`。
- **证据**：`make_paper_assets.py` 第 202–344 行与 `main()` 第 735 行；
  `make_figures.py`；`figures/*.pdf` mtime（结果图 10:53–10:54，结构图 11:27）。
- **验证**：重绘后 `figures/q1_dispatch.pdf` 等为双轴/边际直方复合面板，而非单列柱状。

## 4. 只改本地 flowchart spec 会被模板覆盖

- **症状**：按交接卡改了 `figures/specs/framework.yaml`，重跑后结构图又变回旧版。
- **根因**：`make_paper_assets.py` 第 348–350 行把工作流
  `templates/flowchart/*.example.yaml` 复制到 `figures/specs/*.yaml`，本地文件不是真源。
- **处置**：改结构改工作流模板，或改这段复制逻辑；本地 spec 只作副本阅读。
- **证据**：`make_paper_assets.py:346-356`；两份本地 spec 与模板 `cmp` 一致。
- **验证**：改模板后重渲染，`framework.pdf` / `loop.pdf` 的节点数与边数符合 spec。

## 5. 章节文件名与章名语义错位

- **症状**：按文件名找"问题重述"却打开 `problem-restatement.tex`，里面是"问题分析"；
  按文件名删/改章节导致 `quality-gate` 角色分类错误（曾从 100.0 掉到 83.0）。
- **根因**：`introduction.tex` 放"一、问题重述"，`problem-restatement.tex` 放"二、问题分析"，
  是迁移时留下的命名；早期 gate 按文件名判角色。
- **处置**：改标题先读 `\section{}` 实际文字；已在工作流侧修为按标题回落
  （`2b58d10 fix(gates): classify chapter role by title, not filename`），但文件名仍会误导人。
- **证据**：`sections/introduction.tex:1`、`sections/problem-restatement.tex:1`；
  `work/audits/paper-quality-scorecard.json`；`work/audits/chapter-density-report.json`。
- **验证**：`audit-paper` 仍 9 PASS + 1 WARN；章节角色与标题一致。

## 6. 旧 `output/main.aux` 冒充当前页位

- **症状**：`work/paper/latex/output/main.aux` 显示"实验设计与基线 / 计算结果 /
  模型评价与敏感性分析"等旧章名与旧页位，和当前 PDF 完全不符。
- **根因**：`output/` 是旧编译快照，未随最后一次 `build_paper.sh` 回拷更新。
- **处置**：页位以当前 PDF 逐页抽取为准：
  `pdftotext -f <p> -l <p> -layout deliverables/CUMCM2026C.pdf -`；
  或重新编译后的 `main.aux`。不要把 `output/main.aux` 当证据。
- **证据**：当前 PDF 实测 一 2 / 二 3 / 三 5 / 四 6 / 五 6 / 六 10 / 七 28 / 八 30 /
  AI 31 / 参考 32–33 / 附录 34–36；旧 aux 为 2/3/5/6/7/7/11/13/22/24。
- **验证**：逐页标题与 `main.aux` 的 `contentsline` 一致（以新编译为准）。

## 7. 参考文献拆两段 / 中文作者插 `and`

- **症状**：早期把参考文献拆成"中文文献 / 外文文献"两段；`bibtex` 后在中文作者间出现
  "刘一欣, 郭力, and 王成山"；两端对齐把中文作者拉成"全 国 大 学"式字距。
- **根因**：分组 `bib` + `plainnat` 字母序；`unsrtnat` 默认两端对齐；bibtex 的 `and`
  连接符对中文作者不适用。
- **处置**：合并为单一 `references.bib`（20 条中英混排）+ `unsrtnat` 首引编号；
  构建脚本在 `bibtex` 后正则去掉紧邻汉字的 `and`；`thebibliography` 加 `\raggedright`。
- **证据**：`work/paper/latex/references.bib`；`build_paper.sh` 第 22–41 行；
  `commons/preamble.tex` 的 `\AtBeginEnvironment{thebibliography}{\raggedright}`。
- **验证**：PDF 参考文献 [1]–[20] 连续，中文条目无 `and`、无异常字距。

## 8. 为清零 WARN 往正文塞数字

- **症状**：`result_consistency` 报 32 条 `RESULT_NOT_IN_PAPER`（LOW），想靠扩写正文逐条覆盖。
- **根因**：这 32 条是区间级/逐日级/敏感性明细，本就不适合逐条进正文；强行覆盖会突破页预算。
- **处置**：作为已知限制保留；在结论章与 `支撑材料说明.md` 声明"明细随工作簿与台账提交，
  正文不逐条罗列"，用 R-ID 区间概括。
- **证据**：`work/audits/paper-gate-report.json`（32 条 LOW）；`sections/conclusions.tex`；
  `deliverables/支撑材料说明.md`。
- **验证**：`audit-paper` 仍 9 PASS + 1 WARN；`quality-gate` 100.0；正文不超 31 页。

## 9. 打包脚本删 zip、但不更新旧快照

- **症状**：`package_all.sh` 重建 `支撑材料.zip` 后，`work/submission/` 里仍是
  `paper-v1.1.0-build-20261205.pdf`（480 KB）与旧 manifest，两套 PDF 并存。
- **根因**：`package_all.sh` 只回拷 `deliverables/`，从不写 `work/submission/`；
  该目录是早期快照。
- **处置**：终稿只认 `deliverables/CUMCM2026C.pdf`；`work/submission/` 需人工决定
  归档/删除，不能当交付物。运行 `package_all.sh` 前确认没有未入包的改动
  （它会 `rm -f 支撑材料.zip` 再重建）。
- **证据**：`work/code/package_all.sh` 第 36–38 行；`work/submission/` 两个文件。
- **验证**：`pdfinfo deliverables/CUMCM2026C.pdf` = 36 页；zip 97 文件；旧快照未被引用。

## 10. 审计计数不是 PDF 实际计数

- **症状**：评分卡写 `equations=240`、`tables=10`，与 PDF 的 21 个 display 公式、
  34 个 `table` 环境不一致，对外报数容易说错。
- **根因**：评分卡/章节密度用启发式统计（公式行、手写 table 环境），不数 `\input`
  进来的生成表，也不区分 display/inline。
- **处置**：对外报数用源码/PDF 实际计数：
  `grep -c "\\begin{table" sections/*.tex generated/*.tex`、
  `grep -c "\\begin{equation" ...`、`pdftotext` 查表号。
- **证据**：`paper-quality-scorecard.json`；`chapter-density-report.json`；
  当前 PDF 表号至 33、图 13、display 21。
- **验证**：报数口径在正文、交付说明、交接卡三处一致。

## 11. `ommw citations` 缺依赖，引文核验只能手工

- **症状**：`python -m ommw citations` 报 `ModuleNotFoundError: requests`。
- **根因**：运行环境未安装 `requests`；该命令不是核心门控，缺依赖时不会自动降级。
- **处置**：要么 `pip install requests` 后重跑；要么如实记录"引文为手工核验"，
  不声称跑过 `citations`。环境变更需用户授权。
- **证据**：交接卡 §5.5；`work/state/sources.jsonl` 20 条均 `CLAIM_VERIFIED`（手工）。
- **验证**：`ommw citations` 能跑通，或交付说明明确写"手工核验"。

## 12. 表宽超预算与相邻重复段落

- **症状**：6–7 列表格出现 8–16 pt overfull；批量扩写后相邻段落完全重复，白占半页。
- **根因**：`tabular` 宽度 = Σ列宽 + (列数−1)×2×`\tabcolsep`，默认 6pt；A4/2.5cm
  边距下正文宽 16 cm，列宽和超过 13.6 cm（6 列）必溢出。生成式扩写会复制段尾。
- **处置**：列宽和控制在 13.6 cm（6 列）/13.2 cm（7 列）；优先缩 `p{}` 数值列，
  不用 `\resizebox`；出 PDF 前跑相邻段落查重（长度 >60 且完全相同即 DUP）。
- **证据**：`style-guide-cumcm.md` §5.1/§5.3；`main.log` 0 overfull；
  `chapter-density-report.json` 无 placeholder。
- **验证**：`grep -oE "Overfull \\hbox \([0-9.]+pt" main.log` 无输出；查重脚本无 DUP。
