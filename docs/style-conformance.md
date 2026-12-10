# Style conformance: defects that shipped once and must never ship again

`ommw style-check` runs eight deterministic source checks in
`src/ommw/paper/style.py`. Each one exists because the defect reached a PDF in a
real submission and had to be fixed by hand. Nothing here judges *meaning* —
only whether the paper still has the form the reviewer already accepted.

| gate | answers | main codes |
|---|---|---|
| `style_emphasis` | does emphasis render as bold, or as a horizontal rule? | `EMPH_AS_UNDERLINE_RISK`, `NO_BOLD_KEY_TERMS` |
| `style_tables` | are Chinese cells stretched or the table wider than the text block? | `CJK_STRETCHED_IN_FIXED_COLUMN`, `TABLE_OVERFLOW`, `TABLE_RESIZEBOX` |
| `style_references` | enough entries, bilingual, scholarly, actually cited? | `REFERENCE_TOO_FEW`, `REFERENCE_MONOLINGUAL`, `OFFICIAL_NOTICE_CITED`, `UNCITED_REFERENCE` |
| `style_appendix` | one core routine per question, and real code? | `APPENDIX_CODE_COVERAGE`, `APPENDIX_CODE_PLACEHOLDER` |
| `style_figures` | was the structure figure rendered by the workflow? | `STRUCTURE_FIGURE_NOT_FROM_WORKFLOW`, `FIGURE_WITHOUT_GENERATOR` |
| `style_data_formula` | does the preprocessing chapter state formulas? | `DATA_CHAPTER_NO_FORMULA` |
| `style_notation` | is the symbol table its own chapter, before the model chapter? | `NOTATION_NOT_OWN_CHAPTER`, `NOTATION_AFTER_MODELS`, `NOTATION_IN_MODEL_CHAPTER` |
| `style_pages` | does the *body* stay inside the page budget? | `BODY_PAGE_OVER_BUDGET` |

Usage:

```bash
ommw style-check -p work                        # table: gate / status / severity / code / what to fix
ommw style-check -p work --json audits/style.json
```

Exit code is 1 when any HIGH/CRITICAL finding remains, so it can gate CI.

## Configuration

Every threshold is a `PaperContract` field (`state/paper-contract.yaml`), so a
competition with different habits changes data, not code:

```yaml
emphasis_style: bold            # bold | italic | any
min_references: 15
reference_target: 20
reference_mix: mixed            # mixed | zh | en | any
require_appendix_code: true
min_appendix_code_blocks: 1     # per modeling chapter
min_data_equations: 3
max_body_pages: 0               # 0 = inherit competition profile (scope=body)
text_width_cm: 16.0             # A4 - 2 x 2.5 cm
tabcolsep_pt: 4.0
```

## Why some of these are not "just lint"

**`EMPH_AS_UNDERLINE_RISK`.** The CUMCM class loads `ulem` for the cover form.
Without `normalem`, `\emph` becomes "underline" — bibliography journal names and
run-in headings turn into rules, and no `\underline` appears anywhere in the
source, so an explicit-command lint cannot see it. The gate reads the package
configuration instead.

**`BODY_PAGE_OVER_BUDGET`.** "正文 ≤ 30 页" excludes the abstract page,
references and appendix. Measuring a 36-page PDF against 30 produces a
false alarm; measuring nothing produces a silent pass. `ommw.pdf.body_page_span`
locates the graded span (pdftotext first, `main.aux` fallback) and reports which
method was used.

**PDF page counting.** Before `ommw/pdf.py`, both the compliance gate and the
layout gate counted `b"/Type /Page"` occurrences — which is **0** for every PDF
written by a modern xelatex, because page objects live in compressed object
streams. The page-limit check therefore passed on any paper. The new counter
inflates object streams with `zlib` first.

## Registers: provenance beats prose

Structure figures must be registered so the gate can tell a rendered diagram
from a hand-drawn sketch:

```bash
ommw flowchart --spec work/code/framework_flowchart.yaml \
  --out work/paper/latex/figures/framework \
  --register F-002 --caption "四问递进的总体框架" --section problem-analysis \
  --palette nipt-greenblue --project work
# already rendered? record only:
ommw flowchart --spec ... --out ... --register F-002 --register-only --project work
```

The ledger record carries `generator`, `backend`, `spec`, `palette` and `output`
(`schemas/figures.py:FigureRecord`). `ommw plot` records `generator` too.

## Relationship to `hygiene.py` (R-201..R-208)

`hygiene` owns the explicit typographic regressions (manual QED, duplicate
reference heading, `\underline`, pointer-only appendix, unaligned keywords,
notation summary). `style.py` deliberately does **not** re-report those: it adds
the invisible variants and the list-level/provenance checks. One defect, one
finding.

## Tests

- `tests/unit/test_style_gates.py` — positive and control case for every gate.
- `ommw benchmark` — NEG-020..NEG-024 inject the five upstream defects
  (hand-drawn framework, formula-free preprocessing chapter, stretched CJK
  column, monolingual bibliography, appendix code without per-question coverage)
  and assert they are caught.
