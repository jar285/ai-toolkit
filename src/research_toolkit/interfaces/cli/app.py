"""Research Toolkit CLI — Typer application with all commands.

Entry point: ``research`` (installed via pyproject.toml console_scripts).
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from research_toolkit.interfaces.cli.dependencies import (
    _build_settings,
    build_feedback_gateway,
    build_feedback_storage,
    build_index,
    build_logger,
    build_search_gateway,
    build_storage,
    build_summariser,
)

# ── Typer app ──────────────────────────────────────────────────────
app = typer.Typer(
    name="research",
    help="Autonomous Research CLI Toolkit for AI Agents",
    add_completion=False,
)
index_app = typer.Typer(help="Index management commands")
app.add_typer(index_app, name="index")
feedback_app = typer.Typer(help="Multimodal feedback evaluation commands")
app.add_typer(feedback_app, name="feedback")

console = Console(stderr=True)
out = Console()  # stdout for data output


def _json_out(data: object) -> None:
    """Write JSON to stdout, bypassing Rich formatting."""

    sys.stdout.write(json.dumps(data, indent=2, default=str) + "\n")
    sys.stdout.flush()


def _run(coro):  # noqa: ANN001, ANN202
    """Run an async coroutine from sync Typer commands."""
    return asyncio.run(coro)


# ── research query ─────────────────────────────────────────────────
@app.command()
def query(
    topic: str = typer.Argument(..., help="Research topic or question"),
    depth: int = typer.Option(3, "--depth", "-d", help="Number of results to process"),
    recency: str = typer.Option("30d", "--recency", "-r", help="Max age filter, e.g. 7d, 30d"),
    project: str = typer.Option("default", "--project", "-p", help="Project name"),
    output_json: bool = typer.Option(False, "--json", "-j", help="JSON output"),
) -> None:
    """Search the web, summarise, and store research results."""
    settings = _build_settings()
    build_logger(settings)

    recency_days = int(recency.rstrip("d")) if recency.endswith("d") else int(recency)

    from research_toolkit.application.execute_query import ExecuteQueryUseCase

    uc = ExecuteQueryUseCase(
        search_gateway=build_search_gateway(settings),
        summariser=build_summariser(settings),
        storage=build_storage(settings),
        index=build_index(settings),
    )

    try:
        items = _run(uc.execute(topic, project=project, depth=depth, recency_days=recency_days))
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    if output_json:
        _json_out([i.to_index_entry() for i in items])
    else:
        if not items:
            console.print("[yellow]No results found.[/yellow]")
            return
        table = Table(title=f"Research Results — {project}")
        table.add_column("ID", style="cyan", no_wrap=True)
        table.add_column("Title", style="bold")
        table.add_column("Confidence", justify="right")
        table.add_column("Freshness")
        for item in items:
            table.add_row(
                item.item_id,
                item.title[:60],
                f"{item.confidence.value:.2f}",
                item.freshness().value,
            )
        out.print(table)
        console.print(f"[green]✓ {len(items)} items stored in project '{project}'[/green]")


# ── research refresh ───────────────────────────────────────────────
@app.command()
def refresh(
    project: str = typer.Argument(..., help="Project name to refresh"),
    max_age: int = typer.Option(30, "--max-age", help="Days before staleness"),
    output_json: bool = typer.Option(False, "--json", "-j", help="JSON output"),
) -> None:
    """Refresh stale research items in a project."""
    settings = _build_settings()
    build_logger(settings)

    from research_toolkit.application.refresh import RefreshResearchUseCase

    uc = RefreshResearchUseCase(
        search_gateway=build_search_gateway(settings),
        summariser=build_summariser(settings),
        storage=build_storage(settings),
        index=build_index(settings),
    )

    try:
        items = _run(uc.execute(project, max_age_days=max_age))
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    if output_json:
        _json_out([i.to_index_entry() for i in items])
    else:
        if not items:
            console.print("[green]All items are fresh — nothing to refresh.[/green]")
        else:
            console.print(f"[green]✓ Refreshed {len(items)} items in '{project}'[/green]")


# ── research cite ──────────────────────────────────────────────────
@app.command()
def cite(
    item_id: str = typer.Argument(..., help="Item ID to get citation for"),
    output_json: bool = typer.Option(False, "--json", "-j", help="JSON output"),
) -> None:
    """Retrieve citation metadata for a stored research item."""
    settings = _build_settings()
    build_logger(settings)

    from research_toolkit.application.cite import RetrieveCitationUseCase

    uc = RetrieveCitationUseCase(storage=build_storage(settings))
    citation = uc.execute(item_id)

    if citation is None:
        console.print(f"[red]Citation not found for '{item_id}'[/red]")
        raise typer.Exit(code=1)

    if output_json:
        _json_out(citation.model_dump(mode="json"))
    else:
        out.print(f"[bold]APA:[/bold]  {citation.format_apa()}")
        out.print(f"[bold]MD:[/bold]   {citation.format_markdown()}")
        if citation.anchors:
            out.print(f"[bold]Anchors:[/bold] {len(citation.anchors)}")
            for a in citation.anchors:
                out.print(f"  • {a.text[:120]}")


# ── research index rebuild ─────────────────────────────────────────
@index_app.command("rebuild")
def index_rebuild(
    output_json: bool = typer.Option(False, "--json", "-j", help="JSON output"),
) -> None:
    """Rebuild the research library index."""
    settings = _build_settings()
    build_logger(settings)

    from research_toolkit.application.rebuild_index import RebuildIndexUseCase

    uc = RebuildIndexUseCase(storage=build_storage(settings), index=build_index(settings))
    report = uc.execute()

    if output_json:
        _json_out(report)
    else:
        msg = (
            f"[green]✓ Index rebuilt: {report['total_items']} items"
            f" across {len(report['projects'])} projects[/green]"
        )
        console.print(msg)
        for proj, count in report["projects"].items():
            console.print(f"  • {proj}: {count} items")


# ── research status ────────────────────────────────────────────────
@app.command()
def status(
    output_json: bool = typer.Option(False, "--json", "-j", help="JSON output"),
) -> None:
    """Show a summary of the research library."""
    settings = _build_settings()
    build_logger(settings)

    from research_toolkit.application.status import GetStatusUseCase

    uc = GetStatusUseCase(storage=build_storage(settings))
    report = uc.execute()

    if output_json:
        _json_out(report)
    else:
        if not report["projects"]:
            console.print("[yellow]Research library is empty.[/yellow]")
            return
        table = Table(title="Research Library Status")
        table.add_column("Project", style="cyan")
        table.add_column("Items", justify="right")
        table.add_column("Fresh", justify="right", style="green")
        table.add_column("Stale", justify="right", style="red")
        for p in report["projects"]:
            table.add_row(p["project"], str(p["total_items"]), str(p["fresh"]), str(p["stale"]))
        out.print(table)
        console.print(
            f"Total: {report['total_items']} items" f" in {report['library_projects']} projects"
        )


# ── research plan ──────────────────────────────────────────────────
@app.command()
def plan(
    topic: str = typer.Argument(..., help="High-level research topic"),
    queries: list[str] = typer.Option(  # noqa: B008
        None,
        "--query",
        "-q",
        help="Explicit sub-queries (repeat -q for each). If omitted, auto-generated from topic.",
    ),
    depth: int = typer.Option(5, "--depth", "-d", help="Results per sub-query"),
    recency: str = typer.Option("30d", "--recency", "-r", help="Max age filter, e.g. 7d, 30d"),
    project: str = typer.Option("default", "--project", "-p", help="Project name"),
    output_json: bool = typer.Option(False, "--json", "-j", help="JSON output"),
) -> None:
    """Execute a batch research plan: multiple queries under one project.

    Pass explicit sub-queries with repeated -q flags, or let the toolkit
    auto-generate a diverse set of queries from the topic.

    Example:
      research plan "Apple Intelligence LLM" -p apple \\
        -q "Apple on-device LLM architecture 2025" \\
        -q "Apple Intelligence Foundation Models tech report" \\
        -q "macOS Tahoe Apple Intelligence features developers"
    """
    settings = _build_settings()
    build_logger(settings)
    recency_days = int(recency.rstrip("d")) if recency.endswith("d") else int(recency)

    if not queries:
        # Auto-generate sub-queries from the topic
        queries = _auto_generate_queries(topic)

    from research_toolkit.application.research_plan import ResearchPlanUseCase

    uc = ResearchPlanUseCase(
        search_gateway=build_search_gateway(settings),
        summariser=build_summariser(settings),
        storage=build_storage(settings),
        index=build_index(settings),
    )

    try:
        report = _run(
            uc.execute(
                queries,
                project=project,
                depth_per_query=depth,
                recency_days=recency_days,
            )
        )
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    if output_json:
        _json_out(report)
    else:
        console.print(f"[bold green]✓ Research plan complete — project '{project}'[/bold green]")
        console.print(f"  Queries executed: {report['queries_executed']}")
        console.print(f"  Total items: {report['total_items']}")
        console.print(f"  Duplicates removed: {report['duplicates_removed']}")
        if report.get("errors"):
            console.print(f"  [red]Errors: {len(report['errors'])}[/red]")
            for err in report["errors"]:
                console.print(f"    • {err['query']}: {err['error']}")
        for q, count in report["items_per_query"].items():
            console.print(f"  • [cyan]{q[:60]}[/cyan]: {count} items")


def _auto_generate_queries(topic: str) -> list[str]:
    """Generate diverse sub-queries from a high-level topic.

    Uses simple template expansion — no AI needed.
    """
    base = topic.strip()
    return [
        f"{base} overview architecture 2025",
        f"{base} technical report research paper",
        f"{base} developer API integration guide",
        f"{base} on-device capabilities performance benchmarks",
        f"{base} latest news updates announcements",
        f"{base} open source community ecosystem",
    ]


# ── research export ────────────────────────────────────────────────
@app.command()
def export(
    project: str = typer.Argument(..., help="Project name to export"),
    fmt: str = typer.Option("markdown", "--format", "-f", help="Output format: markdown or json"),
    min_confidence: float = typer.Option(0.0, "--min-confidence", help="Filter below this score"),
    output_file: str = typer.Option("", "--output", "-o", help="Write to file instead of stdout"),
    output_json: bool = typer.Option(False, "--json", "-j", help="Force JSON output"),
) -> None:
    """Export a consolidated research report from a project library.

    Agents can use this to consume the entire research library for a
    project in one shot — either as structured markdown or JSON.

    Example:
      research export apple-intelligence --format json -o report.json
      research export apple-intelligence --min-confidence 0.3
    """
    settings = _build_settings()
    build_logger(settings)

    if output_json:
        fmt = "json"

    from research_toolkit.application.export_report import ExportReportUseCase

    uc = ExportReportUseCase(storage=build_storage(settings))
    report = uc.execute(project, fmt=fmt, min_confidence=min_confidence)

    content = report["content"]

    if output_file:
        Path(output_file).write_text(content, encoding="utf-8")
        console.print(
            f"[green]✓ Exported {report['item_count']} items to {output_file}[/green]"
        )
    else:
        out.print(content)
        console.print(
            f"[green]✓ Exported {report['item_count']} items ({fmt})[/green]"
        )


# ── research help ──────────────────────────────────────────────────
@app.command("help")
def show_help() -> None:
    """Display detailed help and usage guide."""
    help_text = """
[bold cyan]Research Toolkit — Autonomous Research CLI for AI Agents[/bold cyan]

[bold]Commands:[/bold]
  query    Search the web, summarise, and store results
  plan     Execute a batch research plan (multiple queries in one command)
  export   Export a consolidated report (markdown or JSON) from a project
  refresh  Update stale items in a project
  cite     Get citation for a stored item
  index    Index management (rebuild)
  status   Show library summary
  feedback Multimodal artifact evaluation (eval, verify, summarize, doctor)
  help     This help message
  onboard  Generate onboarding docs for an agent

[bold]Quick Start (single query):[/bold]
  research query "topic" --depth 5 --project my-project
  research status --json
  research cite <item_id>
  research refresh my-project

[bold]Quick Start (batch plan):[/bold]
  research plan "Apple Intelligence LLM" --project apple -d 5
  research plan "topic" -q "sub-query 1" -q "sub-query 2" --project my-proj

[bold]Export:[/bold]
  research export my-project --format json
  research export my-project --min-confidence 0.3 -o report.md

[bold]Configuration:[/bold]
  Copy .env.example to .env and set your API keys.
  OPENAI_API_KEY is optional (enables AI summaries).
  DuckDuckGo search works without any API key.

[bold]Data Location:[/bold]
  research_library/{project}/{YYYY-MM-DD}/
"""
    out.print(help_text)


# ── research onboard ──────────────────────────────────────────────
@app.command()
def onboard(
    agent_name: str = typer.Option("Agent", "--agent-name", "-n", help="Name of the agent"),
    output_json: bool = typer.Option(False, "--json", "-j", help="JSON output"),
) -> None:
    """Generate onboarding documentation for an AI agent."""
    from research_toolkit.application.onboard import OnboardAgentUseCase

    docs_dir = Path.cwd()
    uc = OnboardAgentUseCase(docs_dir=docs_dir)
    files = uc.execute(agent_name=agent_name)

    if output_json:
        _json_out({"files": files})
    else:
        console.print(f"[green]✓ Generated {len(files)} onboarding documents:[/green]")
        for f in files:
            console.print(f"  • {f}")


# ── feedback eval ──────────────────────────────────────────────────
@feedback_app.command("eval")
def feedback_eval(
    artifact_path: str = typer.Argument(..., help="Path to artifact to evaluate"),
    rubric: str = typer.Option("general_quality", "--rubric", "-r", help="Rubric name"),
    project: str = typer.Option("default", "--project", "-p", help="Project name"),
    model: str = typer.Option("", "--model", "-m", help="Override model ID"),
    output_json: bool = typer.Option(False, "--json", "-j", help="JSON output"),
) -> None:
    """Evaluate an artifact with a multimodal rubric (Pass 1)."""
    settings = _build_settings()
    build_logger(settings)

    from research_toolkit.application.evaluate_artifact import EvaluateArtifactUseCase

    uc = EvaluateArtifactUseCase(
        feedback_gateway=build_feedback_gateway(settings),
        feedback_storage=build_feedback_storage(settings),
    )

    try:
        result = _run(
            uc.execute(artifact_path, rubric_name=rubric, project=project, model_id=model)
        )
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    if output_json:
        _json_out(result.model_dump(mode="json"))
    else:
        console.print(f"[green]✓ Evaluation complete — run_id: {result.run_id}[/green]")
        console.print(f"  Score: {result.weighted_score():.1f}/10")
        console.print(f"  Issues: {len(result.issues)} ({result.critical_count()} critical)")
        console.print(f"  Recommendations: {len(result.recommendations)}")


# ── feedback verify ────────────────────────────────────────────────
@feedback_app.command("verify")
def feedback_verify(
    run_id: str = typer.Argument(..., help="Feedback run ID to verify"),
    project: str = typer.Option("default", "--project", "-p", help="Project name"),
    with_web: bool = typer.Option(True, "--with-web/--no-web", help="Enable web search"),
    output_json: bool = typer.Option(False, "--json", "-j", help="JSON output"),
) -> None:
    """Web-ground recommendations from a feedback run (Pass 2)."""
    settings = _build_settings()
    build_logger(settings)

    from research_toolkit.application.verify_feedback import VerifyFeedbackUseCase

    uc = VerifyFeedbackUseCase(
        feedback_gateway=build_feedback_gateway(settings),
        feedback_storage=build_feedback_storage(settings),
        search_gateway=build_search_gateway(settings),
    )

    try:
        result = _run(uc.execute(run_id, project=project, with_web=with_web))
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    if output_json:
        _json_out(result.model_dump(mode="json"))
    else:
        current = sum(1 for v in result.verifications if v.still_current)
        total = len(result.verifications)
        console.print(
            f"[green]✓ Verification complete: "
            f"{current}/{total} recommendations still current[/green]"
        )


# ── feedback summarize ─────────────────────────────────────────────
@feedback_app.command("summarize")
def feedback_summarize(
    run_id: str = typer.Argument(..., help="Feedback run ID to summarise"),
    output_json: bool = typer.Option(False, "--json", "-j", help="JSON output"),
) -> None:
    """Summarise a feedback run with aggregate scores and actionable issues."""
    settings = _build_settings()
    build_logger(settings)

    from research_toolkit.application.summarize_feedback import SummarizeFeedbackUseCase

    uc = SummarizeFeedbackUseCase(
        feedback_storage=build_feedback_storage(settings),
    )

    try:
        report = uc.execute(
            run_id,
            min_score=settings.gemini_feedback_min_score,
        )
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    if output_json:
        _json_out(report)
    else:
        status = "[green]PASS[/green]" if report["passes_threshold"] else "[red]FAIL[/red]"
        console.print(f"Run: {report['run_id']}  Status: {status}")
        console.print(
            f"  Score: {report['weighted_score']:.1f}/10 " f"(min: {report['min_score']})"
        )
        console.print(
            f"  Issues: {report['total_issues']} total, "
            f"{report['critical']} critical, "
            f"{report['actionable_issues']} actionable"
        )
        if report.get("verification"):
            v = report["verification"]
            console.print(
                f"  Verification: {v['still_current']}/{v['total_recommendations']} current"
            )


# ── feedback help ──────────────────────────────────────────────────
@feedback_app.command("help")
def feedback_help() -> None:
    """Display detailed help for the feedback module."""
    help_text = """
[bold cyan]Feedback Module — Multimodal Artifact Evaluation[/bold cyan]

[bold]Commands:[/bold]
  eval       Evaluate an artifact against a rubric (Pass 1)
  verify     Web-ground recommendations (Pass 2)
  summarize  Aggregate scores and produce a summary report
  doctor     Check environment readiness
  help       This help message

[bold]Quick Start:[/bold]
  research feedback eval screenshot.png --rubric ui_design
  research feedback verify <run_id> --with-web
  research feedback summarize <run_id> --json

[bold]Built-in Rubrics:[/bold]
  general_quality    General-purpose quality assessment
  ui_design          UI screenshots and design mockups
  code_output        Code files and terminal output
  document_report    PDF reports and documentation

[bold]Two-Pass Pipeline:[/bold]
  Pass 1 (eval):   Gemini multimodal scores artifact + rubric → JSON
  Pass 2 (verify): Web-search grounds each recommendation for freshness
"""
    out.print(help_text)


# ── feedback doctor ────────────────────────────────────────────────
@feedback_app.command("doctor")
def feedback_doctor(
    output_json: bool = typer.Option(False, "--json", "-j", help="JSON output"),
) -> None:
    """Check environment readiness for the feedback module."""
    settings = _build_settings()
    build_logger(settings)

    from research_toolkit.application.doctor_feedback import DoctorFeedbackUseCase

    uc = DoctorFeedbackUseCase(settings=settings)
    report = uc.execute()

    if output_json:
        _json_out(report)
    else:
        status_icon = "✓" if report["status"] == "healthy" else "✗"
        color = "green" if report["status"] == "healthy" else "red"
        console.print(f"[{color}]{status_icon} {report['status'].upper()}[/{color}]")
        for check in report["checks"]:
            icon = {"ok": "✓", "warning": "⚠", "error": "✗", "info": "ℹ"}
            style = {"ok": "green", "warning": "yellow", "error": "red", "info": "blue"}
            i = icon.get(check["status"], "?")
            s = style.get(check["status"], "white")
            console.print(f"  [{s}]{i}[/{s}] {check['name']}: {check['detail']}")


# ── Entry point ────────────────────────────────────────────────────
def main() -> None:
    """CLI entry point."""
    import warnings

    warnings.filterwarnings("ignore", category=ResourceWarning)
    app()
