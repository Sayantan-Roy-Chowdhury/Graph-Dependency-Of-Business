"""Typer CLI. No domain logic here; everything goes through service.py."""

from __future__ import annotations

from pathlib import Path

import typer

from .config import DEFAULT_FIXTURE_DIR, Settings
from .models import check_id
from .reports import to_markdown
from .service import load_report, run_analysis, save_report
from .skills import SkillRegistry

app = typer.Typer(
    help="ChangeGraph: evidence-backed change-impact analysis (offline demo).", no_args_is_help=True
)


def _settings(data_dir: Path | None) -> Settings:
    return Settings(data_dir=data_dir) if data_dir else Settings()


def _run(
    profile: Path, change: Path, sources: Path, offline: bool, data_dir: Path | None, as_json: bool
) -> None:
    if not offline:
        typer.echo("Only --offline is supported before Milestone 3.", err=True)
        raise typer.Exit(2)
    settings = _settings(data_dir)
    report = run_analysis(profile, change, sources, settings)
    out = save_report(report, settings.data_dir)
    typer.echo(to_markdown(report) if not as_json else (out / "report.json").read_text())
    typer.echo(f"Saved: {out}/report.md and report.json")


@app.command()
def demo(
    offline: bool = typer.Option(True, "--offline/--online"),
    data_dir: Path | None = typer.Option(None, "--data-dir"),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Run the synthetic catering case end to end with the offline fake model."""
    d = DEFAULT_FIXTURE_DIR
    _run(d / "business.json", d / "change.json", d / "sources.json", offline, data_dir, json_out)


@app.command()
def new(
    profile: Path = typer.Option(..., "--profile"),
    change: Path = typer.Option(..., "--change"),
    sources: Path = typer.Option(..., "--sources"),
    offline: bool = typer.Option(True, "--offline/--online"),
    data_dir: Path | None = typer.Option(None, "--data-dir"),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Analyse a change from fixture files (paths must be under fixtures/)."""
    _run(profile, change, sources, offline, data_dir, json_out)


@app.command()
def show(case_id: str, data_dir: Path | None = typer.Option(None, "--data-dir")) -> None:
    """Print a saved draft report."""
    try:
        check_id(case_id)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(to_markdown(load_report(case_id, _settings(data_dir).data_dir)))


@app.command()
def skills() -> None:
    """List the runtime skill catalog (name, version, description)."""
    reg = SkillRegistry(Settings().skills_dir)
    for m in reg.catalog.values():
        typer.echo(f"{m.name} {m.version}: {m.description}")


if __name__ == "__main__":
    app()
