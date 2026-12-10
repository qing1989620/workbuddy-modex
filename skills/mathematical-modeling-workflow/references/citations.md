# Citations: Metadata vs Claim Verification

## Two tiers (Rule 26)
1. **Metadata verification** — the source actually exists (Crossref/OpenAlex/arXiv).
2. **Claim verification** — the source actually supports the cited claim.

A DOI existing is NOT sufficient. Both tiers must pass for a citation to back a
conclusion.

## Retrieval order
Crossref, OpenAlex, arXiv, PubMed (when applicable), publisher, official
reports. Google Scholar may help discovery but is NOT sole scientific evidence.
Search-result snippets are never the only evidence.

## Source schema fields
`source_id, title, authors, year, venue, doi, url, retrieved_at,
metadata_verified, content_verified, verification, claims_supported`

`verification` enum: `UNVERIFIED | METADATA_VERIFIED | CLAIM_VERIFIED |
UNVERIFIED_OFFLINE`.

## Local cache
Metadata cached with `retrieved_at` to reduce repeated network calls.

## Offline mode
Cache miss -> `UNVERIFIED_OFFLINE`. Never fabricate a source.

## CSL vs BibTeX
- Word mode: CSL citation style.
- LaTeX mode: BibTeX/BibLaTeX per competition profile.
- Both bibliography metadata come from the SAME `sources.jsonl` ledger.

---

## 参考文献清单本身也是可检对象（v0.3 `reference_gate`）

文献"每条都可核验"只解决了单个条目的真伪，另一类事故出现在**整份清单的构成**上：
20 条英文文献、零中文文献；条目数不够支撑综述；把竞赛章程/组委会通知当学术文献；
bib 里躺着一堆正文从未 `\cite` 的"凑数条目"。这些由 `paper/style.py::reference_gate`
（`ommw style-check`）机械检查：

| 检查 | 触发 | 级别 |
|---|---|---|
| `REFERENCE_TOO_FEW` | 条目 < `min_references`（默认 15） | HIGH |
| `REFERENCE_BELOW_TARGET` | 条目 < `reference_target`（默认 20） | MEDIUM |
| `REFERENCE_MONOLINGUAL` | `reference_mix: mixed` 时缺中文或英文 | HIGH |
| `OFFICIAL_NOTICE_CITED` | 标题/期刊/作者/出版方命中"全国组委会/竞赛章程/论文格式规范/赛题/CUMCM" | HIGH |
| `UNCITED_REFERENCE` | bib 条目从未在正文 `\cite` | MEDIUM |
| `REFERENCE_NO_AUTHOR` / `NO_YEAR` | 缺作者 / 缺年份 | MEDIUM / LOW |

### 为什么组委会文件不算文献

"全国大学生数学建模竞赛组委会. 竞赛论文格式规范"不是学术来源：它不可被独立验证、
不支撑任何方法论断，写进参考文献只会让评审看到"拿规则凑条目"。题目与规则应在
正文写成"依据赛题附件"或直接引用规则条款，**不得进入 `references.bib`**。

### 中英混排的两个技术坑

1. **中文作者必须整体加花括号**：`author = {{吴丽芳, 林小玲, 徐雪琴, 等}}`。
   否则 BibTeX 会把中文姓名按英文规则拆开，输出 `{吴丽芳}, {林小玲}, and {等}`。
2. 中文条目解析必须**括号配平**（`style._bib_field`），正则 `\{([^{}]*)\}` 会把
   `{{...}}` 判成"没有 author 字段"，导致双语检测假阳性。

### 与 sources.jsonl 的关系

`sources.jsonl` 管"每条文献是否核验过"（元数据 + 论断两层），`reference_gate` 管
"清单结构是否合规"。两者都要过：前者防伪造，后者防凑数与跑偏。
