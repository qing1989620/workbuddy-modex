"""`ommw` CLI — the cross-platform control plane.

PowerShell/bash scripts are thin wrappers; canonical logic lives here.
Commands: doctor, init, status, verify, render, citations, results, parity,
install-adapter, provider, migrate, smoke-test, health, package.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from . import __version__, atomic
from .adapters import WorkbuddyAdapter
from .config import load_config
from .doctor import format_report, run as doctor_run
from .parity import parity_check
from .paths import ProjectPaths, core_dir, core_root
from .render import LatexRenderer, WordRenderer
from .schemas import OutputMode, ProjectYaml, Progress, Stage
from .verify import research_verify

app = typer.Typer(
    name="ommw",
    help="Open Mathematical Modeling Workflow: portable, anti-hallucination competition modeling.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_project(root: Path) -> tuple[ProjectPaths, ProjectYaml]:
    pp = ProjectPaths(root=root.resolve())
    data = atomic.read_yaml(pp.project_yaml) or {}
    return pp, ProjectYaml(**data)


def _save_project(pp: ProjectPaths, proj: ProjectYaml) -> None:
    atomic.write_yaml(pp.project_yaml, proj.model_dump(mode="json"))


def _init_state_files(pp: ProjectPaths, proj: ProjectYaml) -> None:
    atomic.write_yaml(pp.project_yaml, proj.model_dump(mode="json"))
    atomic.write_json(pp.progress_json, Progress(current_stage=Stage.received, last_updated=_now()).model_dump(mode="json"))
    for p in (pp.claims_path, pp.results_path, pp.sources_path, pp.experiments_path,
              pp.figures_index, pp.tables_index):
        if not p.exists():
            p.write_text("", encoding="utf-8")
    atomic.write_yaml(pp.assumptions_path, {"assumptions": []})
    atomic.write_yaml(pp.notation_path, {"entries": []})


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------

@app.command()
def doctor() -> None:
    """Layered environment diagnostics (PASS/WARN/FAIL)."""
    rep = doctor_run()
    console.print(format_report(rep))
    # Persist capabilities into core for reference.
    caps_path = core_root() / ".build" / "capabilities.json"
    atomic.write_json(caps_path, rep.capabilities())
    if rep.overall == "FAIL":
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# init
# ---------------------------------------------------------------------------

@app.command()
def init(
    name: str = typer.Argument(..., help="Project directory to create."),
    mode: str = typer.Option("latex", "--mode", "-m", help="latex | word | dual"),
    rigor: str = typer.Option("strict", "--rigor", help="quick|strict|competition|research"),
    competition: str = typer.Option("generic", "--competition", help="competition profile name"),
    title: str = typer.Option("", "--title", help="paper title"),
) -> None:
    """Scaffold a new modeling project workspace."""
    root = Path(name).expanduser().resolve()
    if root.exists() and any(root.iterdir()):
        raise typer.BadParameter(f"{root} is not empty")
    pp = ProjectPaths(root=root)
    pp.ensure_dirs()
    proj = ProjectYaml(
        title=title or name,
        competition=competition,
        output_mode=OutputMode(mode),
        rigor=rigor,  # type: ignore[arg-type]
        schema_version=1,
        workflow_version=__version__,
        created_at=_now(),
    )
    _init_state_files(pp, proj)
    _seed_templates(pp, proj)
    atomic.write_json(pp.capabilities_path, doctor_run().capabilities())
    console.print(f"[green]Initialized[/green] project at [bold]{root}[/bold]")
    console.print(f"  mode={mode} rigor={rigor} competition={competition}")
    console.print("Next: `ommw status` or `ommw smoke-test` to verify the pipeline.")


def _seed_templates(pp: ProjectPaths, proj: ProjectYaml) -> None:
    """Copy the competition/latex/word templates into the project."""
    tpl_root = core_dir("templates")
    # LaTeX skeleton
    latex_tpl = tpl_root / "latex" / "main.tex"
    if latex_tpl.exists():
        shutil.copy2(latex_tpl, pp.latex_dir / "main.tex")
    # Word reference.docx
    ref = tpl_root / "word" / "reference.docx"
    if ref.exists():
        shutil.copy2(ref, pp.word_dir / "reference.docx")
    # Seed one placeholder section per chapter to make the contract explicit.
    for ch in proj.chapters:
        (pp.latex_dir / "sections" / f"{ch}.tex").write_text(
            f"% {ch} -- placeholder. Evidence required before prose (no-prose-before-evidence).\n",
            encoding="utf-8",
        )
        (pp.word_dir / "sections" / f"{ch}.md").write_text(
            f"# {ch.replace('-', ' ').title()}\n\n<!-- placeholder -->\n",
            encoding="utf-8",
        )


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------

@app.command()
def status(
    project: Path = typer.Option(Path("."), "--project", "-p", help="project root"),
) -> None:
    """Show current Problem State Machine position and open findings."""
    pp, proj = _load_project(project)
    progress = Progress(**(atomic.read_json(pp.progress_json) or {}))
    tbl = Table(title=f"OMMW status — {proj.title}")
    tbl.add_column("field"); tbl.add_column("value")
    tbl.add_row("schema_version", str(proj.schema_version))
    tbl.add_row("workflow_version", proj.workflow_version)
    tbl.add_row("mode", proj.output_mode.value)
    tbl.add_row("rigor", proj.rigor.value)
    tbl.add_row("current_stage", progress.current_stage.value)
    tbl.add_row("completed", ", ".join(s.value for s in progress.completed_stages) or "(none)")
    tbl.add_row("degraded", ", ".join(progress.degraded) or "(none)")
    # ledger counts
    tbl.add_row("claims", str(len(atomic.read_jsonl(pp.claims_path))))
    tbl.add_row("results", str(len(atomic.read_jsonl(pp.results_path))))
    tbl.add_row("sources", str(len(atomic.read_jsonl(pp.sources_path))))
    tbl.add_row("experiments", str(len(atomic.read_jsonl(pp.experiments_path))))
    console.print(tbl)


# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------

@app.command()
def verify(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """Run Research Core linkage + renderer verification gates."""
    pp, _ = _load_project(project)
    rep = research_verify(pp)
    if rep.findings:
        for f in rep.findings:
            color = {"CRITICAL": "red", "HIGH": "red", "MEDIUM": "yellow", "LOW": "dim"}[f.severity]
            console.print(f"[{color}]{f.severity:<8}[/{color}] {f.code:<22} {f.message}  @{f.location}")
    state = "VERIFIED" if rep.passed else "FAILED"
    console.print(f"\nRESEARCH VERIFY: [bold {'green' if rep.passed else 'red'}]{state}[/bold {'green' if rep.passed else 'red'}]")
    if not rep.passed:
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# render
# ---------------------------------------------------------------------------

@app.command()
def render(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    mode: Optional[str] = typer.Option(None, "--mode", "-m", help="latex|word|dual (overrides project.yaml)"),
) -> None:
    """Render the paper in LaTeX and/or Word. Compile-or-not-done enforced."""
    pp, proj = _load_project(project)
    cfg = load_config()
    mode = mode or proj.output_mode.value
    summary: dict = {"mode": mode, "latex": None, "word": None, "degraded": []}

    if mode in ("latex", "dual"):
        lr = LatexRenderer(pp, cfg).compile_main()
        summary["latex"] = {
            "ok": lr.ok, "pdf": str(lr.pdf) if lr.pdf else None,
            "errors": lr.errors[:5], "undefined_citations": lr.undefined_citations[:10],
            "degraded": lr.degraded,
        }
        tag = "VERIFIED" if lr.ok else "FAILED"
        console.print(f"LATEX: [bold {'green' if lr.ok else 'red'}]{tag}[/bold {'green' if lr.ok else 'red'}]"
                      + (f"  pdf={lr.pdf}" if lr.pdf else ""))
        summary["degraded"].extend(lr.degraded)

    if mode in ("word", "dual"):
        wr = WordRenderer(pp, cfg).build()
        summary["word"] = {
            "ok": wr.ok, "docx": str(wr.docx) if wr.docx else None,
            "structural_qa": wr.structural_qa, "visual_qa": wr.visual_qa,
            "degraded": wr.degraded,
        }
        tag = "VERIFIED" if wr.ok else "FAILED"
        console.print(f"WORD:  [bold {'green' if wr.ok else 'red'}]{tag}[/bold {'green' if wr.ok else 'red'}]"
                      f"  structural={wr.structural_qa} visual={wr.visual_qa}")
        summary["degraded"].extend(wr.degraded)

    if mode == "dual":
        parity = parity_check(pp)
        console.print(f"PARITY: [bold {'green' if parity.passed else 'red'}]"
                      f"{'PASS' if parity.passed else 'MISMATCH'}[/bold {'green' if parity.passed else 'red'}]")

    # build-manifest (Rule 117)
    manifest = {
        "workflow_version": __version__,
        "mode": mode,
        "timestamp": _now(),
        "summary": summary,
    }
    pp.dist_dir.mkdir(parents=True, exist_ok=True)
    atomic.write_json(pp.dist_dir / "manifests" / "build-manifest.json", manifest)
    atomic.write_json(pp.state_dir / "capabilities.json", doctor_run().capabilities())


# ---------------------------------------------------------------------------
# citations / results / parity / install-adapter / provider / migrate / health / package
# ---------------------------------------------------------------------------

@app.command()
def citations(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    offline: bool = typer.Option(False, "--offline", help="use cache only; mark misses UNVERIFIED_OFFLINE"),
) -> None:
    """Verify source ledger (metadata vs claim verification)."""
    from .citations import CitationCache, fetch_doi
    pp, _ = _load_project(project)
    cache = CitationCache(pp.cache_dir / "citations.json")
    sources = atomic.read_jsonl(pp.sources_path)
    if not sources:
        console.print("No sources in ledger. Add sources first.")
        return
    tbl = Table(title="Citation verification")
    tbl.add_column("id"); tbl.add_column("doi"); tbl.add_column("metadata"); tbl.add_column("verification")
    for s in sources:
        doi = s.get("doi", "")
        if doi and not s.get("metadata_verified"):
            fetched = fetch_doi(doi, cache, offline=offline)
            if fetched:
                s["metadata_verified"] = True
                s["verification"] = fetched.verification.value
        tbl.add_row(s.get("source_id", "?"), doi or "-",
                    "ok" if s.get("metadata_verified") else "MISS",
                    s.get("verification", "UNVERIFIED"))
    atomic.write_jsonl(pp.sources_path, sources)
    console.print(tbl)


@app.command()
def results(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """List the result ledger (anti-hallucination: paper numbers must reference these)."""
    pp, _ = _load_project(project)
    rs = atomic.read_jsonl(pp.results_path)
    if not rs:
        console.print("No results recorded."); return
    tbl = Table(title="Results ledger")
    for col in ("result_id", "name", "value", "unit", "run_id", "verified"):
        tbl.add_column(col)
    for r in rs:
        tbl.add_row(*[str(r.get(c, "")) for c in ("result_id", "name", "value", "unit", "run_id", "verified")])
    console.print(tbl)


@app.command()
def parity(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """Dual-mode parity gate (LaTeX vs Word fingerprints)."""
    pp, _ = _load_project(project)
    rep = parity_check(pp)
    console.print(f"PARITY: {'PASS' if rep.passed else 'MISMATCH'}  ({len(rep.findings)} findings)")
    for f in rep.findings:
        console.print(f"  {f.severity}: {f.code} {f.message}")


@app.command(name="install-adapter")
def install_adapter(
    runtime: str = typer.Argument("workbuddy", help="agent runtime: workbuddy"),
) -> None:
    """Install a thin skill wrapper for an agent runtime."""
    if runtime != "workbuddy":
        raise typer.BadParameter("only 'workbuddy' adapter shipped in v0.1")
    res = WorkbuddyAdapter(load_config()).install()
    if res.ok:
        console.print(f"[green]Installed[/green] workbuddy adapter via {res.method} -> {res.skill_dir}")
    else:
        console.print(f"[red]FAILED[/red] {res.message}")
        raise typer.Exit(1)


@app.command()
def provider(
    action: str = typer.Argument("list", help="list|audit|check-updates"),
    name: str = typer.Option("", "--name", help="provider name"),
) -> None:
    """Manage optional external providers (MathModelAgent, scientific-skills)."""
    if action == "list":
        tbl = Table(title="Providers")
        tbl.add_column("name"); tbl.add_column("trust"); tbl.add_column("license")
        tbl.add_row("mathmodelagent", "EXTERNAL_OPTIONAL", "personal non-commercial")
        tbl.add_row("scientific-skills", "AUDITED_VENDOR", "MIT (per-skill varies)")
        console.print(tbl)
    elif action == "audit":
        target = name or "mathmodelagent"
        audit_path = core_dir("provenance", "audits", f"{target}.md")
        if audit_path.exists():
            console.print(audit_path.read_text(encoding="utf-8"))
        else:
            console.print(f"No audit record for {target}; see providers/{target}/README.md")
    else:
        console.print("check-updates: not implemented in v0.1 (pinned commits; manual update only)")


@app.command()
def migrate(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """Bring an older project's state schema forward (idempotent, backs up first)."""
    pp, proj = _load_project(project)
    backup = pp.state_dir / f".backup-{_now().replace(':','-')}"
    if pp.state_dir.exists():
        shutil.copytree(pp.state_dir, backup)
    proj.schema_version = 1
    proj.workflow_version = __version__
    _save_project(pp, proj)
    console.print(f"Migrated to schema_version=1, workflow={__version__}. Backup: {backup}")


@app.command()
def health(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """Project health (v1.0, Rule 131): stale/claims/figures/citations/AI log."""
    from .health import health_check
    pp, _ = _load_project(project)
    rep = health_check(pp)
    high = [f for f in rep.findings if f.severity in ("CRITICAL", "HIGH")]
    console.print(f"Open CRITICAL/HIGH findings: [bold {'red' if high else 'green'}]{len(high)}[/bold {'red' if high else 'green'}]")
    for f in high:
        console.print(f"  {f.severity} {f.code}: {f.message} @{f.location}")
    if rep.findings:
        console.print(f"total findings: {len(rep.findings)}")


@app.command()
def package(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """Build a competition submission pack (dist -> submission/) per profile rules."""
    pp, proj = _load_project(project)
    sub = pp.root / "submission"
    if sub.exists():
        shutil.rmtree(sub)
    sub.mkdir(parents=True)
    # Copy final PDF/DOCX from dist, applying competition-named files (Rule 178).
    latex_pdf = pp.latex_dir / "output" / "main.pdf"
    word_docx = pp.dist_dir / "word" / "paper.docx"
    versioned = f"paper-v{proj.workflow_version}-build-{time.strftime('%Y%m%d')}"
    if latex_pdf.exists():
        shutil.copy2(latex_pdf, sub / f"{versioned}.pdf")
    if word_docx.exists():
        shutil.copy2(word_docx, sub / f"{versioned}.docx")
    # Submission gate (Rule 180): anonymization check, forbidden files.
    forbidden = [".env", "config.local.toml", ".cache", ".build"]
    leaked = [f for f in forbidden if (sub / f).exists()]
    atomic.write_json(sub / "submission-manifest.json", {
        "versioned_name": versioned, "leaked_forbidden": leaked, "ok": not leaked,
    })
    console.print(f"Submission pack -> {sub}  ({'OK' if not leaked else 'LEAK: '+str(leaked)})")


# ---------------------------------------------------------------------------
# v0.2 Paper Production Kernel: contract / audit-paper / quality-gate
# ---------------------------------------------------------------------------

@app.command(name="paper-contract")
def paper_contract(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    questions: int = typer.Option(0, "--questions", "-q", help="number of subproblems"),
    template_id: str = typer.Option("", "--template", help="registry template id"),
    page_limit: int = typer.Option(0, "--page-limit", help="0 = from competition profile"),
) -> None:
    """Scaffold state/paper-contract.yaml (spec §11). Idempotent per question."""
    from .paper import load_contract, save_contract, scaffold_contract
    pp, proj = _load_project(project)
    existing = load_contract(pp)
    n_q = questions or len(existing.questions) if existing else questions
    n_q = n_q or 3
    c = scaffold_contract(pp, competition=proj.competition, problem=proj.title,
                          language=proj.language, n_questions=n_q,
                          page_limit=page_limit, template_id=template_id)
    # keep refined fields when re-running on an existing contract
    if existing:
        for old in existing.questions:
            for new in c.questions:
                if new.question_id == old.question_id:
                    for f in ("objective", "model_family", "mathematical_formulation",
                              "solution_algorithm", "experiments", "figures",
                              "tables", "answer", "depends_on"):
                        val = getattr(old, f)
                        if val and (not getattr(new, f) or str(getattr(new, f)).startswith("(fill")):
                            setattr(new, f, val)
        if existing.template_id:
            c.template_id = existing.template_id or template_id
    p = save_contract(pp, c)
    console.print(f"[green]PaperContract[/green] -> {p}")
    for q in c.questions:
        console.print(f"  {q.question_id}: min_eq={q.min_display_equations} "
                      f"experiments={q.requires_experiments} depends_on={q.depends_on}")


@app.command(name="audit-paper")
def audit_paper(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    outdir: Path = typer.Option(Path("audits"), "--outdir", "-o"),
) -> None:
    """Run ALL content gates + density analysis; persist audit bundle."""
    from .paper import gate_status, has_critical, load_contract, run_all_paper_gates
    from .paper.density import build_density_report
    from .paper.gates import write_audit_bundle
    pp, _ = _load_project(project)
    contract = load_contract(pp)
    options = contract.gate_options() if contract else None
    reports = run_all_paper_gates(pp, options)
    density = build_density_report(pp.latex_dir)
    out = write_audit_bundle(pp, reports, density, project / outdir)
    tbl = Table(title="Paper Production Gates")
    tbl.add_column("gate"); tbl.add_column("status"); tbl.add_column("findings")
    for g, r in reports.items():
        st = gate_status(r)
        color = {"PASS": "green", "WARN": "yellow", "FAIL": "red"}[st]
        tbl.add_row(g, f"[{color}]{st}[/{color}]", str(len(r.findings)))
    console.print(tbl)
    crit = has_critical(reports)
    for g, code in crit:
        console.print(f"  [red]CRITICAL[/red] {g}: {code}")
    console.print(f"bundle -> {out}")
    if crit:
        raise typer.Exit(1)


@app.command(name="quality-gate")
def quality_gate(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    out: Path = typer.Option(Path("audits/paper-quality-scorecard.json"), "--out"),
) -> None:
    """Deterministic 100-point scorecard; BLOCKED on any critical failure."""
    from .paper import score_paper
    from .paper.scorecard import write_scorecard
    pp, _ = _load_project(project)
    sc = score_paper(pp)
    p = write_scorecard(sc, project / out)
    tbl = Table(title=f"Paper Quality Scorecard — verdict [bold]{sc.verdict}[/bold]")
    tbl.add_column("dimension"); tbl.add_column("score"); tbl.add_column("/"); tbl.add_column("evidence")
    for s in sc.subscores:
        tbl.add_row(s.dimension, str(s.score), str(s.weight), s.evidence[:70])
    console.print(tbl)
    console.print(f"total: [bold]{sc.total}/100[/bold]  verdict: "
                  f"[bold {'green' if sc.verdict.startswith(('COMPETITION', 'APPROVED')) else 'red'}]"
                  f"{sc.verdict}[/bold {'green' if sc.verdict.startswith(('COMPETITION', 'APPROVED')) else 'red'}]")
    for g, code in sc.critical:
        console.print(f"  [red]critical override:[/red] {g}:{code}")
    console.print(f"saved -> {p}")
    if sc.verdict == "BLOCKED":
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# v0.2 Template Intake Pipeline
# ---------------------------------------------------------------------------

@app.command(name="template-import")
def template_import(
    archive: Path = typer.Argument(..., help="path to .zip/.7z/.rar template archive"),
    templates_dir: Path = typer.Option(Path("templates"), "--templates-dir"),
    role: str = typer.Option("", "--role", help="role hint: PRIMARY|SECONDARY"),
) -> None:
    """Import a LaTeX template archive: extract/audit/compile/normalize/register."""
    from .templates_local import import_archive
    cfg = load_config()
    rec, report = import_archive(archive.expanduser().resolve(),
                                 templates_dir.expanduser().resolve(), cfg, role_hint=role)
    color = {"PASS": "green", "WARN": "yellow"}.get(rec.compile_status, "red")
    console.print(f"Template [bold]{rec.template_id}[/bold]: engine={rec.required_engine} "
                  f"class={rec.document_class}")
    console.print(f"compile: [{color}]{rec.compile_status}[/{color}]  "
                  f"main={rec.main_tex or 'NOT FOUND'}")
    for w in rec.compile_warnings[:5]:
        console.print(f"  warn: {w}")
    for issue in rec.known_issues[:5]:
        console.print(f"  issue: {issue}")
    console.print(f"report -> {report}")
    if rec.compile_status not in ("PASS", "WARN"):
        raise typer.Exit(1)


@app.command(name="template-list")
def template_list(
    templates_dir: Path = typer.Option(Path("templates"), "--templates-dir"),
) -> None:
    """Show the machine-readable template registry."""
    from .templates_local import load_registry
    reg = load_registry(templates_dir.expanduser().resolve())
    if not reg:
        console.print("Registry empty. Import archives via `ommw template-import`.")
        return
    tbl = Table(title="Template registry")
    for col in ("id", "engine", "class", "compile", "zh", "role"):
        tbl.add_column(col)
    for tid, d in sorted(reg.items()):
        zh = d.get("competition_fit", {}).get("chinese_support")
        tbl.add_row(tid, d.get("required_engine", ""), d.get("document_class", ""),
                    d.get("compile_status", ""), "yes" if zh else "no", d.get("role", ""))
    console.print(tbl)


@app.command(name="template-select")
def template_select(
    competition: str = typer.Option("", "--competition", help="cumcm|mcm_icm|..."),
    language: str = typer.Option("", "--language", help="zh|en"),
    templates_dir: Path = typer.Option(Path("templates"), "--templates-dir"),
) -> None:
    """Pick a compiled-verified template from the registry (no hardcoded paths)."""
    from .templates_local import select_template
    rec = select_template(templates_dir.expanduser().resolve(),
                          competition=competition, language=language)
    if not rec:
        console.print("[red]No compiled-verified template matches; import one first.[/red]")
        raise typer.Exit(1)
    console.print(f"SELECTED: [bold]{rec.template_id}[/bold] ({rec.role or 'available'})")
    console.print(f"  main_tex={rec.main_tex} engine={rec.required_engine}")
    console.print(f"  usage: {rec.recommended_usage}")


# ---------------------------------------------------------------------------
# smoke-test
# ---------------------------------------------------------------------------

@app.command(name="smoke-test")
def smoke_test(
    dest: Path = typer.Option(Path(".") / "_smoke", "--dest", help="temp dir for the smoke project"),
    mode: str = typer.Option("dual", "--mode", help="latex|word|dual"),
) -> None:
    """Run a tiny end-to-end pipeline on synthetic data (incl. negative cases)."""
    from .smoke import run_smoke
    ok = run_smoke(dest.resolve(), mode=mode)
    if not ok:
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# v1.0 Research Operating System commands (deterministic parts; complex
# research judgment remains in the agent workflow — Rule 112)
# ---------------------------------------------------------------------------

@app.command()
def competition(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    text: str = typer.Option("", "--text", help="problem text for detection"),
    live: bool = typer.Option(False, "--live", help="mark as LIVE contest mode"),
    name: str = typer.Option("", "--competition", help="force competition name (cumcm/mcm_icm/graduate/generic)"),
) -> None:
    """Detect / build / save the competition profile (Layer 1)."""
    from .competition import build_profile, detect_competition, save_profile
    pp, _ = _load_project(project)
    det = detect_competition(text, live=live)
    if name:
        det.competition = name
    profile = build_profile(det)
    save_profile(pp, profile)
    tbl = Table(title="Competition profile")
    tbl.add_column("field"); tbl.add_column("value")
    for k, v in profile.model_dump().items():
        tbl.add_row(k, v.value if hasattr(v, "value") else str(v))
    console.print(tbl)
    console.print(f"\nSaved: {pp.state_dir / 'competition-profile.yaml'}")
    console.print("[yellow]WARNING: detection is heuristic. Verify against official rules "
                  "before locking (fetch official sources).[/yellow]")


@app.command(name="audit-data")
def audit_data(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    data: str = typer.Option("", "--data", help="CSV path (default: first file in data/raw)"),
) -> None:
    """Run the Data Audit Engine (Layer 3, Rule 21)."""
    from .data_engine import DataAuditSpec, audit_csv, infer_spec, write_report
    pp, _ = _load_project(project)
    if not data:
        raws = sorted(pp.data_raw.glob("*.csv"))
        if not raws:
            console.print("[red]No CSV found in data/raw.[/red]")
            raise typer.Exit(1)
        data = str(raws[0])
    # Auto-infer common constraints (counts>=0, rates in [0,1]); agent refines later.
    import csv as _csv
    with open(data, encoding="utf-8", newline="") as _f:
        cols = next(_csv.reader(_f))
    spec = infer_spec(cols)
    rep = audit_csv(Path(data), spec)
    for f in rep.findings:
        color = {"CRITICAL": "red", "HIGH": "red", "MEDIUM": "yellow", "LOW": "dim"}[f.severity]
        console.print(f"[{color}]{f.severity:<8}[/{color}] {f.code:<24} {f.message}")
    out = pp.data_processed / "data-audit-report.md"
    write_report(rep, out)
    console.print(f"\nDATA AUDIT: {'PASS' if rep.passed else 'FINDINGS'}  report={out}")


@app.command()
def models(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    problem_type: str = typer.Option("prediction", "--problem-type", help="problem family for routing"),
    show: bool = typer.Option(True, "--show/--no-show"),
) -> None:
    """Model discovery routing: candidate families per problem type (Rule 29)."""
    from .modeling import route_candidates
    pp, _ = _load_project(project)
    candidates = route_candidates(problem_type)
    if show:
        tbl = Table(title=f"Model candidates: {problem_type}")
        tbl.add_column("model"); tbl.add_column("family"); tbl.add_column("fit")
        tbl.add_column("cost"); tbl.add_column("reason_to_test")
        for c in candidates:
            tbl.add_row(c.model, c.family, c.theoretical_fit, c.computational_cost, c.reason_to_test)
        console.print(tbl)
    atomic.write_json(pp.state_dir / "model-candidates.json",
                      [c.model_dump() for c in candidates])


@app.command(name="plan-experiments")
def plan_experiments(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    problem_type: str = typer.Option("prediction", "--problem-type"),
    n_models: int = typer.Option(2, "--models"),
    complexity: str = typer.Option("medium", "--complexity", help="low|medium|high"),
    stochastic: bool = typer.Option(False, "--stochastic"),
    time_series: bool = typer.Option(False, "--timeseries"),
    has_data: bool = typer.Option(True, "--data/--no-data"),
) -> None:
    """Plan the experiment portfolio (Rule 35)."""
    from .experiment_lab import portfolio_for_problem
    pp, _ = _load_project(project)
    plans = portfolio_for_problem(problem_type, n_models=n_models,
                                  has_data=has_data, stochastic=stochastic,
                                  time_series=time_series, complexity=complexity)
    tbl = Table(title=f"Experiment portfolio ({len(plans)} experiments)")
    tbl.add_column("id"); tbl.add_column("family"); tbl.add_column("model")
    tbl.add_column("metric"); tbl.add_column("seed")
    for p in plans:
        tbl.add_row(p.experiment_id, p.family, p.model, p.metric, str(p.seed or ""))
    console.print(tbl)
    atomic.write_json(pp.state_dir / "experiment-plan.json",
                      [p.model_dump(mode="json") for p in plans])


@app.command(name="run-experiment")
def run_experiment(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    experiment_id: str = typer.Option("E-001", "--experiment", "-e"),
    model: str = typer.Option("linear-trend", "--model", help="built-in demo executor"),
) -> None:
    """Execute a planned experiment and PERSIST artifacts to disk (Rule 34)."""
    from .experiment_lab import run_experiment as _run
    from .schemas.experiment_lab import ExperimentPlan, ExperimentStatus
    pp, _ = _load_project(project)
    plan = ExperimentPlan(
        experiment_id=experiment_id, model=model, metric="mae",
        family="comparison", status=ExperimentStatus.planned,
        success_condition="metric recorded and validated")

    def _demo_execute(p: ExperimentPlan) -> dict:
        """Built-in deterministic demo executor (for CLI/benchmark use)."""
        import math
        mae = round(abs(math.sin(hash(p.experiment_id) % 97)) / 10 + 0.2, 4)
        return {"metrics": {"mae": mae}, "predictions": [{"t": 0, "yhat": 10.0}],
                "result": {"mae": mae, "model": p.model}}

    artifacts = _run(pp, plan, _demo_execute)
    console.print(f"EXPERIMENT {experiment_id}: COMPLETED")
    for a in (artifacts.result_json, artifacts.metrics_csv, artifacts.predictions_csv):
        console.print(f"  artifact: {pp.root / a}")


@app.command(name="validate-results")
def validate_results(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """Validate core results in the ledger (Rule 40)."""
    from .validation import ResultToValidate, validate_result
    pp, _ = _load_project(project)
    results = atomic.read_jsonl(pp.results_path)
    if not results:
        console.print("No results in ledger."); return
    total = 0
    for r in results:
        rv = ResultToValidate(result_id=r.get("result_id", "?"), name=r.get("name", ""),
                              value=r.get("value", ""), unit=r.get("unit", ""),
                              run_id=r.get("run_id", ""), data_hash=r.get("source_data_hash", ""))
        rep = validate_result(pp, rv)
        for f in rep.findings:
            total += 1
            console.print(f"  {f.severity}: {f.code} {f.message} ({r.get('result_id')})")
    console.print(f"RESULT VALIDATION: {'PASS' if total == 0 else f'{total} findings'}")


@app.command(name="ai-report")
def ai_report(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """Generate the AI-usage declaration + detail report from the REAL ledger."""
    from .competition import generate_ai_report, list_usage, summarize
    pp, _ = _load_project(project)
    s = summarize(pp)
    console.print(f"AI usage records: {s.total_records} (accepted {s.accepted}, human-reviewed {s.human_reviewed})")
    decl, _ = generate_ai_report(pp)
    console.print(f"Declaration: {pp.paper_dir / 'ai-usage-declaration.md'}")
    console.print(f"Detail:      {pp.dist_dir / 'AI工具使用详情.md'}")
    console.print("\n" + decl)


@app.command()
def judge(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """Competition-judge simulation: compliance gate + research verify summary."""
    from .competition import compliance_gate, load_profile
    from .schemas import CompetitionProfile
    pp, _ = _load_project(project)
    profile = load_profile(pp) or CompetitionProfile()
    c_rep = compliance_gate(pp, profile)
    r_rep = research_verify(pp)
    findings = c_rep.findings + r_rep.findings
    critical = [f for f in findings if f.severity == "CRITICAL"]
    high = [f for f in findings if f.severity == "HIGH"]
    console.print(f"JUDGE SIMULATION: CRITICAL={len(critical)} HIGH={len(high)} total={len(findings)}")
    for f in findings[:15]:
        console.print(f"  {f.severity}: {f.code} {f.message} @{f.location}")
    console.print("Note: internal review only; not an official scoring model.")


@app.command()
def benchmark(
    only: str = typer.Option("", "--only", help="run only this case id (e.g. NEG-001, SMOKE-A)"),
) -> None:
    """Run the internal benchmark suite (negative cases + smoke projects)."""
    from .benchmarks import full_suite, run_benchmark
    cases = full_suite()
    if only:
        cases = [c for c in cases if c.case_id == only]
        if not cases:
            console.print(f"[red]Unknown case {only}[/red]"); raise typer.Exit(1)
    rep = run_benchmark(cases)
    console.print(rep.table())
    if not rep.overall:
        raise typer.Exit(1)


@app.command()
def reproduce(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """Re-run the deterministic pipeline: audit-data -> research-verify -> validate."""
    pp, _ = _load_project(project)
    console.print("[yellow]reproduce: re-running deterministic pipeline[/yellow]")
    raws = sorted(pp.data_raw.glob("*.csv"))
    if raws:
        from .data_engine import audit_csv, write_report
        rep = audit_csv(raws[0])
        write_report(rep, pp.data_processed / "data-audit-report.md")
        console.print(f"  data-audit: {len(rep.findings)} findings")
    else:
        console.print("  data-audit: no raw CSV (skip)")
    r_rep = research_verify(pp)
    console.print(f"  research-verify: {'PASS' if r_rep.passed else 'FAIL'} ({len(r_rep.findings)} findings)")
    from .validation import ResultToValidate, validate_result
    n = 0
    for r in atomic.read_jsonl(pp.results_path):
        vrep = validate_result(pp, ResultToValidate(
            result_id=r.get("result_id", "?"), value=r.get("value", ""),
            unit=r.get("unit", ""), run_id=r.get("run_id", ""),
            data_hash=r.get("source_data_hash", "")))
        n += len(vrep.findings)
    console.print(f"  result-validation: {n} findings")
    console.print("REPRODUCE: done")


# ---------------------------------------------------------------------------
# v1.0 Layer 7/8: visualization, paper factory, knowledge, final audit
# ---------------------------------------------------------------------------

@app.command()
def plot(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    figure_id: str = typer.Option("F-001", "--figure", "-f"),
    question: str = typer.Option("", "--question", "-q"),
    claim: str = typer.Option("", "--claim", "-c"),
    data: str = typer.Option("", "--data", "-d"),
    why: str = typer.Option("", "--why", "-w"),
    context: str = typer.Option("data", "--context", help="data|model|experiment"),
    claim_type: str = typer.Option("comparison", "--claim-type"),
    gallery: str = typer.Option("", "--gallery",
                                help="gallery card id used as the visual reference (plot-is-all-you-need)"),
    render: bool = typer.Option(False, "--render", help="actually render with matplotlib"),
    data_csv: str = typer.Option("", "--data-csv", help="CSV for rendering (col1=category, rest=series)"),
    xlabel: str = typer.Option("", "--xlabel"),
    ylabel: str = typer.Option("", "--ylabel"),
    unit: str = typer.Option("", "--unit"),
    outdir: str = typer.Option("", "--outdir", help="render output dir (default: project root)"),
) -> None:
    """Figure planner: pre-register a figure with Q/C/D/Why (Rule 50)."""
    from .visualization import plan_figure, render_figure, validate_figure_plan
    pp, _ = _load_project(project)
    fp = plan_figure(figure_id=figure_id, question=question, claim=claim,
                     data=data, why=why, context=context, claim_type=claim_type)
    rep = validate_figure_plan(fp)
    for f in rep.findings:
        console.print(f"  {f.severity}: {f.code} {f.message}")
    console.print(f"FigurePlan: {fp.figure_id} type={fp.figure_type} output={fp.output}  "
                  f"valid={'YES' if rep.passed else 'NO (fill missing fields)'}")
    if rep.passed:
        from .schemas import FigureRecord
        from . import atomic
        out_path = fp.output
        if render:
            od = Path(outdir) if outdir else pp.root
            target = od / out_path
            outcome = render_figure(
                figure_type=fp.figure_type, output=target,
                data_csv=Path(data_csv) if data_csv else None,
                xlabel=xlabel, ylabel=ylabel, unit=unit, title=question[:60],
                formats=("png", "pdf"),
            )
            console.print(f"  render[{outcome.status}]: {outcome.output or outcome.note}")
            if outcome.status == "RENDERED":
                out_path = outcome.output
        atomic.append_jsonl(pp.figures_index, FigureRecord(
            figure_id=fp.figure_id,
            generator="ommw plot" + ("+matplotlib" if render else "")
                      + (f"+gallery:{gallery}" if gallery else ""),
            data=fp.data, result_ids=[fp.claim], caption="", section="", output=out_path,
        ).model_dump(mode="json"))
        console.print("registered to figures.jsonl")


@app.command(name="paper-plan")
def paper_plan(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    problem_types: str = typer.Option("prediction", "--problem-types", help="comma-separated"),
    title: str = typer.Option("", "--title"),
) -> None:
    """Paper architect: build a dynamic blueprint + chapter contracts (Rule 64, 67)."""
    from .paper_factory import build_blueprint, make_chapter_contract
    from . import atomic
    pp, proj = _load_project(project)
    bp = build_blueprint(title=title or proj.title, competition=proj.competition,
                         language=proj.language,
                         problem_types=[t.strip() for t in problem_types.split(",")],
                         page_limit=0)
    console.print(f"Blueprint: {bp.title} [{bp.competition}] {len(bp.chapters)} chapters")
    for ch in bp.chapter_ids():
        contract = make_chapter_contract(ch, question=f"Q: {ch}", purpose=f"covers {ch}")
        bp.contracts[ch] = contract
        console.print(f"  - {ch}")
    atomic.write_json(pp.state_dir / "paper-blueprint.json",
                      {"chapters": bp.chapters,
                       "contracts": {k: v.__dict__ for k, v in bp.contracts.items()}})
    console.print("saved: state/paper-blueprint.json")


@app.command()
def chapter(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    chapter_id: str = typer.Argument(..., help="chapter id"),
    question: str = typer.Option("", "--question"),
    claims: str = typer.Option("", "--claims", help="comma-separated claim ids"),
    results: str = typer.Option("", "--results", help="comma-separated result ids"),
) -> None:
    """Chapter contract: bind evidence to a chapter (Rule 67)."""
    from .paper_factory import make_chapter_contract
    from . import atomic
    pp, _ = _load_project(project)
    contract = make_chapter_contract(
        chapter_id, question=question,
        claims=[c for c in claims.split(",") if c],
        results=[r for r in results.split(",") if r],
    )
    atomic.write_json(pp.state_dir / f"chapter-{chapter_id}.json", contract.__dict__)
    console.print(f"Chapter contract {chapter_id}: claims={contract.claims} results={contract.results}")


@app.command()
def knowledge(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    action: str = typer.Option("list", "--action", help="list|extract"),
    source: str = typer.Option("", "--source", help="paper id/path"),
    problem_type: str = typer.Option("", "--problem-type"),
    model_family: str = typer.Option("", "--model-family"),
    why: str = typer.Option("", "--why"),
    baseline: str = typer.Option("", "--baseline"),
    innovation: str = typer.Option("", "--innovation"),
) -> None:
    """Knowledge base: list patterns or extract structured knowledge (Rule 16-17)."""
    from .knowledge import extract_knowledge
    from .paths import core_root
    pp, _ = _load_project(project)
    kb = core_root() / "knowledge_base"
    if action == "list":
        patterns = sorted(p.stem for p in (kb / "problem_patterns").glob("*.json")) if (kb / "problem_patterns").exists() else []
        models = sorted(p.stem for p in (kb / "model_patterns").glob("*.md")) if (kb / "model_patterns").exists() else []
        console.print(f"knowledge_base patterns: {patterns or '(none extracted yet)'}")
        console.print(f"model_patterns docs: {models}")
    else:
        if not all((source, problem_type, model_family)):
            console.print("[red]extract requires --source --problem-type --model-family[/red]")
            raise typer.Exit(1)
        entry = extract_knowledge(source=source, problem_type=problem_type,
                                  model_family=model_family, why_model_selected=why,
                                  baseline=baseline, innovation=innovation)
        from .knowledge import save_knowledge_entry
        out = save_knowledge_entry(kb, entry)
        console.print(f"knowledge extracted -> {out}")


@app.command(name="final-audit")
def final_audit(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """Run the 13-dimension Final Audit (Rule 138) + paper manifest (Rule 136)."""
    from .final_audit import final_audit as _audit, paper_manifest
    pp, _ = _load_project(project)
    rep = _audit(pp)
    for f in rep.findings:
        color = {"CRITICAL": "red", "HIGH": "red", "MEDIUM": "yellow", "LOW": "dim"}[f.severity]
        console.print(f"[{color}]{f.severity:<8}[/{color}] {f.code:<30} {f.message}")
    critical = [f for f in rep.findings if f.severity == "CRITICAL"]
    high = [f for f in rep.findings if f.severity == "HIGH"]
    console.print(f"\nFINAL AUDIT: CRITICAL={len(critical)} HIGH={len(high)} "
                  f"{'PAPER VERIFIED' if not critical and not high else 'NOT VERIFIED'}")
    manifest = paper_manifest(pp)
    console.print(f"paper-manifest.json written ({len(manifest)} fields)")
    if critical or high:
        raise typer.Exit(1)


@app.command(name="material-manifest")
def material_manifest(
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """Supporting-material manifest: every referenced artifact must exist (Rule 100)."""
    from .final_audit import supporting_material_manifest
    pp, _ = _load_project(project)
    m = supporting_material_manifest(pp)
    missing = [f for f in m["figures"] if not f["exists"]]
    missing_r = [r for r in m["results"] if not r["artifact_exists"]]
    console.print(f"supporting-material-manifest.json: {len(m['code'])} code, {len(m['data'])} data, "
                  f"{len(m['figures'])} figures, {len(m['results'])} results")
    console.print(f"  missing figure outputs: {len(missing)}  missing result artifacts: {len(missing_r)}")


# ---------------------------------------------------------------------------
# 赛题剧本命中（playbook routing）
# ---------------------------------------------------------------------------

@app.command()
def playbook(
    action_arg: str = typer.Argument("", help="list|show|match|activate (positional form)"),
    target: str = typer.Argument("", help="playbook id for `show`"),
    action: str = typer.Option("", "--action", "-a", help="list|show|match|activate"),
    playbook_id: str = typer.Option("", "--id", help="playbook id, e.g. cumcm-2026-c"),
    problem: Path = typer.Option(None, "--problem", help="problem statement file (.md/.txt)"),
    text: str = typer.Option("", "--text", help="problem text inline"),
    json_out: bool = typer.Option(False, "--json", help="machine-readable output"),
    project: Path = typer.Option(Path("."), "--project", "-p"),
    threshold: float = typer.Option(0.0, "--threshold", help="override registry threshold"),
) -> None:
    """Competition playbook routing: hit a known problem, or fall back to the common skeleton."""
    from . import playbook as pb
    cfg = load_config()
    base = pb.default_dir(cfg)
    ACTIONS = ("list", "show", "match", "activate")
    if not action and action_arg and action_arg not in ACTIONS:
        action = "show"
    action = action or action_arg or "list"
    playbook_id = playbook_id or target or (action_arg if action_arg not in ACTIONS else "")

    if action == "list":
        rows = pb.list_playbooks(base)
        if json_out:
            console.print_json(data=rows)
            return
        t = Table(title=f"playbooks @ {base}")
        for col in ("id", "year/problem", "types", "fingerprint(s/m/n)", "file ok"):
            t.add_column(col, overflow="fold")
        for r in rows:
            t.add_row(r["id"], f'{r["year"]}/{r["problem"]}', ",".join(r["types"]),
                      f'{r["strong"]}/{r["medium"]}/{r["negative"]}',
                      "YES" if r["exists"] else "MISSING")
        console.print(t)
        return

    if action == "show":
        if not playbook_id:
            console.print("[red]--id required[/red]"); raise typer.Exit(1)
        meta, body = pb.load_playbook(playbook_id, base)
        if not body:
            console.print(f"[red]playbook '{playbook_id}' not found in {base}[/red]"); raise typer.Exit(1)
        console.print(body)
        return

    if action in ("match", "activate"):
        source = ""
        if problem is not None:
            source = Path(problem).read_text(encoding="utf-8", errors="replace")
        elif text:
            source = text
        elif action == "activate" and playbook_id:
            # explicit user choice: no text needed, recorded as forced=true
            source = ""
        else:
            problem_file = Path("problem.md")
            if problem_file.exists():
                source = problem_file.read_text(encoding="utf-8", errors="replace")
            else:
                console.print("[red]provide --problem <file> or --text[/red]"); raise typer.Exit(1)
        doc = (pb.forced_activation(playbook_id, base) if not source
               else pb.match_text(source, base, cfg, threshold=threshold or None))
        if json_out:
            console.print_json(data=doc)
        else:
            color = "green" if doc["mode"] == "hit" else "yellow"
            console.print(f"[{color}]MODE: {doc['mode']}[/{color}]  playbook={doc['playbook']}  "
                          f"score={doc['score']:.2f} (threshold {doc['threshold']:.2f})")
            console.print(f"  reason: {doc['reason']}")
            console.print(f"  reuse:  {doc['reuse_policy']} / must_recompute={doc['must_recompute']}")
            if doc.get("candidates"):
                t = Table(title="candidates")
                for col in ("playbook", "score", "strong", "negative", "hit"):
                    t.add_column(col, overflow="fold")
                for c in doc["candidates"]:
                    t.add_row(c["playbook"], f'{c["score"]:.2f}',
                              "、".join(c["strong_hits"][:4]) or "-",
                              "、".join(c["negative_hits"][:3]) or "-",
                              "YES" if c["hit"] else "")
                console.print(t)
        if action == "activate":
            pp, _ = _load_project(project)
            pp.state_dir.mkdir(parents=True, exist_ok=True)
            target = pp.state_dir / "playbook.yaml"
            atomic.write_yaml(target, doc)
            console.print(f"activated -> {target}")
        return

    console.print(f"[red]unknown action '{action}' (list|show|match|activate)[/red]")
    raise typer.Exit(1)


# ---------------------------------------------------------------------------
# Layer 7: gallery-driven plotting (plot-is-all-you-need adapter)
# ---------------------------------------------------------------------------

@app.command()
def gallery(
    search: str = typer.Option("", "--search", "-s", help="keyword in title/data/caveat"),
    purpose: str = typer.Option("", "--purpose", help="用途词，如 组间比较 / 分布 / 趋势变化"),
    claim_type: str = typer.Option("", "--claim-type", help="claim 类型 → 自动映射用途"),
    max_loudness: int = typer.Option(0, "--max-loudness", help="张扬度上限 1-5"),
    code_only: bool = typer.Option(False, "--code-only", help="只看带可复用脚本的图"),
    limit: int = typer.Option(12, "--limit"),
    json_out: bool = typer.Option(False, "--json"),
    recipe: str = typer.Option("", "--recipe", help="复制该图的绘图脚本到项目 code/"),
    dest: str = typer.Option("", "--dest", help="recipe destination dir (default: project/code)"),
    project: Path = typer.Option(Path("."), "--project", "-p"),
) -> None:
    """List/search the plotting gallery, or copy a recipe as the starting point."""
    from .visualization.plotlib import PlotLibrary
    cfg = load_config()
    lib = PlotLibrary(cfg=cfg)

    if recipe:
        pp, _ = _load_project(project)
        target = Path(dest) if dest else pp.code_dir
        path, note = lib.copy_recipe(recipe, target)
        console.print(f"{'OK' if path else 'SKIP'}: {note}")
        if path:
            console.print(f"  -> {path}")
        elif not lib.available:
            console.print(lib.status().note)
        return

    if not lib.available:
        console.print(f"[yellow]DEGRADED[/yellow] {lib.status().note}")
        console.print("内置 matplotlib 后端仍可用：ommw plot --render --data-csv <csv>")
        return

    if claim_type:
        cards = lib.recommend(claim_type, limit=limit)
    else:
        cards = lib.search(query=search, purpose=purpose, max_loudness=max_loudness,
                           code_only=code_only, limit=limit)
    if json_out:
        console.print_json(data=[{
            "id": c.id, "title": c.title, "purpose": c.purpose, "loudness": c.loudness,
            "code": c.code, "caveat": c.caveat, "data": c.data,
        } for c in cards])
        return
    st = lib.status()
    t = Table(title=f"gallery @ {st.root}  ({st.cards} cards, {st.with_code} with recipe)")
    for col in ("id", "标题", "用途", "张扬度", "脚本"):
        t.add_column(col, overflow="fold")
    for c in cards:
        t.add_row(c.id, c.title[:34], "、".join(c.purpose), str(c.loudness),
                  c.code or "-")
    console.print(t)
    console.print("用法：挑 2-6 张当样板册给用户选；定稿后 "
                  "`ommw gallery --recipe <id> --dest code/` 复制脚本，再换成自己的数据。")


# ---------------------------------------------------------------------------
# Layer 7: vector flowchart renderer (house style)
# ---------------------------------------------------------------------------

@app.command()
def flowchart(
    spec: Path = typer.Option(None, "--spec", help="spec file (.yaml/.json)"),
    example: str = typer.Option("", "--example", help="framework | decision-loop"),
    style: bool = typer.Option(False, "--style", help="print the style fingerprint"),
    check: bool = typer.Option(False, "--check", help="validate the spec only"),
    out: Path = typer.Option(None, "--out", "-o", help="output path (suffix ignored)"),
    fmt: str = typer.Option("png,pdf", "--format", help="png,pdf,svg"),
    dpi: int = typer.Option(300, "--dpi"),
    plain: bool = typer.Option(False, "--plain",
                               help="clean-white palette, all nodes square rectangles (no rounding/diamonds)"),
    project: Path = typer.Option(Path("."), "--project", "-p",
                                 help="project root (only used with --register)"),
    register: str = typer.Option("", "--register",
                                 help="figure id to record in state/figures.jsonl, e.g. F-002"),
    register_only: bool = typer.Option(False, "--register-only",
                                       help="record an already-rendered figure (no re-render)"),
    palette: str = typer.Option("", "--palette",
                                help="palette name to apply (only when rendering) / record"),
    caption: str = typer.Option("", "--caption", help="caption stored with --register"),
    section: str = typer.Option("", "--section", help="chapter/section stored with --register"),
) -> None:
    """Render a deterministic structure figure in the CUMCM lavender style."""
    from .visualization import flowchart as fc

    if style:
        console.print_json(data=fc.style_summary())
        return

    if example:
        data = fc.demo_spec() if example == "framework" else None
        if data is None:
            candidate = core_dir("templates", "flowchart", f"{example}.example.yaml")
            if not candidate.exists():
                console.print(f"[red]unknown example '{example}'[/red]"); raise typer.Exit(1)
            spec = candidate
        else:
            spec = None
            if check:
                console.print("check: built-in demo spec is valid")
                return
            target = out or Path(example)
            outcome = fc.render(fc.parse_spec(data), target,
                                formats=tuple(f.strip() for f in fmt.split(",") if f.strip()),
                                dpi=dpi, plain=plain)
            _report_flow(outcome)
            return

    if spec is None:
        console.print("[red]provide --spec, --example, or --style[/red]"); raise typer.Exit(1)
    if check:
        try:
            parsed = fc.load_spec_file(Path(spec))
        except Exception as exc:
            console.print(f"[red]parse failed: {type(exc).__name__}: {exc}[/red]"); raise typer.Exit(1)
        errs = fc.validate(parsed)
        if errs:
            for e in errs:
                console.print(f"[red]INVALID[/red] {e}")
            raise typer.Exit(1)
        console.print(f"spec OK: {len(parsed.nodes)} nodes, {len(parsed.edges)} edges, "
                      f"{len(parsed.groups)} groups, palette={parsed.palette}")
        return

    target = out or Path(Path(spec).stem)
    parsed = fc.load_spec_file(Path(spec))
    if palette:
        parsed.palette = palette

    if register_only:
        # A project may register a custom palette at runtime (flow.PALETTES[...]),
        # so an unknown palette name is not a defect when we are only recording
        # an already-rendered figure.
        errs = [e for e in fc.validate(parsed) if "palette" not in e.lower()]
        if errs:
            for e in errs:
                console.print(f"[red]INVALID[/red] {e}")
            raise typer.Exit(1)
        cands = [target.with_suffix(sfx) for sfx in (".pdf", ".png", ".svg")]
        produced = [p for p in cands if p.exists()]
        if not produced:
            console.print(f"[red]no rendered file at {target}.(pdf|png|svg)[/red]")
            raise typer.Exit(1)
        if not register:
            console.print("[red]--register-only needs --register <figure-id>[/red]")
            raise typer.Exit(1)
        _register_structure_figure(project, register, produced, spec, parsed,
                                   caption=caption, section=section)
        return

    outcome = fc.render(parsed, target,
                        formats=tuple(f.strip() for f in fmt.split(",") if f.strip()),
                        dpi=dpi, plain=plain)
    _report_flow(outcome)
    if register:
        _register_structure_figure(project, register, outcome.produced, spec, parsed,
                                   caption=caption, section=section)


def _register_structure_figure(project: Path, figure_id: str, produced, spec: Path,
                               parsed, *, caption: str = "", section: str = "") -> None:
    """Record the structure figure in state/figures.jsonl with full provenance.

    Without this record the style gate cannot distinguish a workflow-rendered
    framework diagram from a hand-drawn box sketch, and the figure cannot be
    re-rendered from its spec later.
    """
    from .schemas import FigureRecord

    pp, _ = _load_project(project)
    produced = [Path(p) for p in produced]
    preferred = next((p for p in produced if p.suffix.lower() == ".pdf"), None) \
        or (produced[0] if produced else None)
    rel = ""
    if preferred:
        try:
            rel = str(preferred.resolve().relative_to(pp.root.resolve())).replace("\\", "/")
        except ValueError:
            rel = str(preferred)
    try:
        spec_rel = str(Path(spec).resolve().relative_to(pp.root.resolve())).replace("\\", "/")
    except ValueError:
        spec_rel = str(spec)

    records = [r for r in atomic.read_jsonl(pp.figures_index)
               if r.get("figure_id") != figure_id]
    old = next((r for r in atomic.read_jsonl(pp.figures_index)
                if r.get("figure_id") == figure_id), {})
    rec = FigureRecord(
        figure_id=figure_id,
        generator="ommw flowchart",
        backend="ommw.visualization.flowchart",
        spec=spec_rel,
        palette=str(getattr(parsed, "palette", "") or ""),
        caption=caption or old.get("caption", ""),
        section=section or old.get("section", ""),
        result_ids=old.get("result_ids", []) or [],
        data=old.get("data", ""),
        output=rel or old.get("output", ""),
    ).model_dump(mode="json")
    # keep whichever output key the project already used (`path` in older ledgers)
    if old.get("path") and "path" not in rec:
        rec["path"] = old["path"]
    records.append(rec)
    records.sort(key=lambda r: str(r.get("figure_id", "")))
    atomic.write_jsonl(pp.figures_index, records)
    console.print(f"registered {figure_id} -> {pp.figures_index.name} "
                  f"(backend=ommw.visualization.flowchart, spec={spec_rel})")


def _report_flow(outcome) -> None:
    for e in outcome.errors:
        console.print(f"[red]{outcome.status}[/red] {e}")
    for w in outcome.warnings:
        console.print(f"[yellow]WARN[/yellow] {w}")
    if outcome.status == "RENDERED":
        for p in outcome.produced:
            console.print(f"[green]RENDERED[/green] {p}")
    else:
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# Layer 7/9: scientific-illustrator (editable PPT / WPS / draw.io figures)
# ---------------------------------------------------------------------------

@app.command()
def illustration(
    action: str = typer.Option("status", "--action", "-a", help="status|prompt|install"),
    host: str = typer.Option("", "--host", help="powerpoint | wps | drawio"),
    title: str = typer.Option("", "--title", help="figure title for the prompt"),
    goal: str = typer.Option("", "--goal", help="what the figure must show"),
    output: str = typer.Option("", "--output", help="target pptx/drawio path"),
    register: bool = typer.Option(False, "--register", help="register MCP servers into ~/.workbuddy/mcp.json"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Check the illustration host stack, emit the canonical prompt, or install the plugin."""
    from . import illustration as ill
    cfg = load_config()

    if action == "status":
        st = ill.status(cfg)
        if json_out:
            console.print_json(data=st.as_dict())
            return
        t = Table(title="scientific-illustrator status")
        t.add_column("item"); t.add_column("value", overflow="fold")
        t.add_row("repo", st.repo or "-")
        t.add_row("node", f"{st.node} {st.node_version}".strip() or "-")
        t.add_row("draw.io", st.drawio or "-")
        t.add_row("PowerPoint", st.powerpoint)
        t.add_row("WPS", st.wps)
        t.add_row("MCP registered", "YES" if st.mcp_registered else "no")
        console.print(t)
        for n in st.notes:
            console.print(f"[yellow]note[/yellow] {n}")
        if not st.available:
            console.print("回退方案：`ommw flowchart --spec ...` 输出矢量流程图（可编辑性差，但可复现）。")
        return

    if action == "prompt":
        host = host or cfg.illustration.host_application
        console.print(ill.prompt_for(host, title=title, figure_goal=goal, output_path=output))
        return

    if action == "install":
        res = ill.install(cfg, register_mcp=register, dry_run=dry_run)
        console.print_json(data=res)
        return

    console.print(f"[red]unknown action '{action}' (status|prompt|install)[/red]")
    raise typer.Exit(1)


# ---------------------------------------------------------------------------
# LaTeX capability proof + external library fetch
# ---------------------------------------------------------------------------

@app.command(name="latex-check")
def latex_check(
    keep: bool = typer.Option(False, "--keep", help="keep the temporary project"),
) -> None:
    """Compile a minimal CJK document with the configured engine (compile-or-not-done proof)."""
    from .config import detect_texlive_bin
    import subprocess
    import tempfile

    cfg = load_config()
    bin_dir = detect_texlive_bin(cfg)
    if bin_dir is None:
        console.print("[red]LATEX FAIL[/red] TeX Live not found; set [latex] bin_dir / TEXLIVE_BIN")
        raise typer.Exit(1)
    engine = cfg.latex.engine or "xelatex"
    tmp = Path(tempfile.mkdtemp(prefix="ommw-latex-"))
    tex = tmp / "probe.tex"
    tex.write_text(
        "\\documentclass{ctexart}\n"
        "\\begin{document}\n"
        "OMMW LaTeX probe：中文排版正常，公式 $E=mc^2$。\n"
        "\\end{document}\n",
        encoding="utf-8",
    )
    exe = bin_dir / (engine + (".exe" if __import__("os").name == "nt" else ""))
    console.print(f"engine: {exe}")
    try:
        proc = subprocess.run([str(exe), "-interaction=nonstopmode", "-halt-on-error", tex.name],
                              cwd=str(tmp), capture_output=True, text=True, errors="replace",
                              timeout=180)
    except subprocess.TimeoutExpired:
        console.print("[red]LATEX FAIL[/red] timeout")
        raise typer.Exit(1)
    pdf = tmp / "probe.pdf"
    log = tmp / "probe.log"
    if pdf.exists() and proc.returncode == 0:
        size = pdf.stat().st_size
        console.print(f"[green]LATEX PASS[/green] {engine} -> {pdf} ({size} bytes)")
        if keep:
            console.print(f"kept: {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)
        return
    tail = ""
    if log.exists():
        text = log.read_text(encoding="utf-8", errors="ignore")
        errs = [ln for ln in text.splitlines() if ln.startswith("!") or "Error" in ln]
        tail = "\n".join(errs[-8:])
    console.print(f"[red]LATEX FAIL[/red] rc={proc.returncode}\n{tail}")
    if keep:
        console.print(f"kept: {tmp}")
    raise typer.Exit(1)


@app.command(name="style-check")
def style_check(
    project: Path = typer.Option(Path("."), "--project", "-p"),
    json_out: Path = typer.Option(None, "--json", help="write findings as JSON"),
) -> None:
    """Style-conformance gates: underline/bold, table CJK, refs, appendix code,
    structure-figure provenance, data-chapter formulas, notation placement,
    body page budget. Runs the same gates as quality-gate, but tells you which
    single line to fix."""
    from .paper.contract import load_contract
    from .paper.hygiene import typesetting_hygiene_gate
    from .paper.style import run_style_gates

    pp, _ = _load_project(project)
    contract = load_contract(pp)
    options = contract.gate_options() if contract else None
    reports = run_style_gates(pp, options)
    # Explicit underline / pointer-only appendix live in the hygiene gate; they
    # are typographic defects too, so `style-check` reports them in one table
    # instead of making the author run two commands.
    reports["typesetting_hygiene"] = typesetting_hygiene_gate(pp)

    tbl = Table(title="Style conformance")
    tbl.add_column("gate")
    tbl.add_column("status")
    tbl.add_column("sev")
    tbl.add_column("code")
    tbl.add_column("what to fix")
    hard = 0
    dump = {}
    for name, rep in reports.items():
        status = "FAIL" if not rep.passed else ("WARN" if rep.findings else "PASS")
        dump[name] = {"status": status,
                      "findings": [dict(severity=f.severity, code=f.code,
                                        message=f.message, location=f.location)
                                   for f in rep.findings]}
        if not rep.findings:
            tbl.add_row(name, status, "-", "-", "-")
        for f in rep.findings:
            if f.severity in ("HIGH", "CRITICAL"):
                hard += 1
            sev = {"HIGH": "[red]HIGH[/red]", "CRITICAL": "[red]CRITICAL[/red]",
                   "MEDIUM": "[yellow]MED[/yellow]", "LOW": "low"}.get(f.severity, f.severity)
            tbl.add_row(name, status, sev, f.code,
                        (f.message + (f"  @{f.location}" if f.location else ""))[:110])
    console.print(tbl)
    if json_out:
        atomic.write_json(json_out, dump)
        console.print(f"saved -> {json_out}")
    console.print(f"HIGH/CRITICAL findings: [bold]{hard}[/bold]")
    if hard:
        raise typer.Exit(1)


@app.command(name="vendor-fetch")
def vendor_fetch(
    only: str = typer.Option("", "--only", help="plot | illustration"),
    register_mcp: bool = typer.Option(False, "--register-mcp"),
    dry_run: bool = typer.Option(False, "--dry-run"),
) -> None:
    """Clone the external libraries at pinned commits into vendor/ (opt-in, MIT)."""
    from .config import detect_plot_lib, detect_illustration_repo
    from .illustration import install as ill_install
    import subprocess

    cfg = load_config()
    results = []

    if only in ("", "plot"):
        target = core_root() / "vendor" / "plot-is-all-you-need"
        if detect_plot_lib(cfg):
            results.append({"lib": "plot-is-all-you-need", "status": "already present",
                            "path": str(detect_plot_lib(cfg))})
        elif dry_run:
            results.append({"lib": "plot-is-all-you-need", "status": "dry-run",
                            "plan": f"git clone {PLOT_URL} {target}"})
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                subprocess.run(["git", "clone", "--quiet", PLOT_URL, str(target)],
                               check=True, capture_output=True, text=True, timeout=600)
                results.append({"lib": "plot-is-all-you-need", "status": "cloned",
                                "path": str(target)})
            except Exception as exc:
                results.append({"lib": "plot-is-all-you-need", "status": "failed",
                                "error": f"{type(exc).__name__}: {exc}"})

    if only in ("", "illustration"):
        if detect_illustration_repo(cfg):
            results.append({"lib": "scientific-illustrator", "status": "already present",
                            "path": str(detect_illustration_repo(cfg))})
        else:
            results.append({"lib": "scientific-illustrator",
                            **ill_install(cfg, register_mcp=register_mcp, dry_run=dry_run)})

    console.print_json(data=results)


PLOT_URL = "https://github.com/liouhai/plot-is-all-you-need.git"


if __name__ == "__main__":
    app()
