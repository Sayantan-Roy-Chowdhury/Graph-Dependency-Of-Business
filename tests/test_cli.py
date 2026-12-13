from __future__ import annotations

from typer.testing import CliRunner

from changegraph.cli import app

runner = CliRunner()


def test_help():
    r = runner.invoke(app, ["--help"])
    assert r.exit_code == 0 and "demo" in r.stdout


def test_demo_then_show(tmp_path):
    r = runner.invoke(app, ["demo", "--offline", "--data-dir", str(tmp_path)])
    assert r.exit_code == 0, r.stdout
    assert "SYNTHETIC DEMO DATA" in r.stdout and "transitive" in r.stdout
    r2 = runner.invoke(app, ["show", "change-catering-1-r1", "--data-dir", str(tmp_path)])
    assert r2.exit_code == 0 and "Draft plan" in r2.stdout


def test_online_refused_and_bad_case_id(tmp_path):
    assert runner.invoke(app, ["demo", "--online", "--data-dir", str(tmp_path)]).exit_code == 2
    r = runner.invoke(app, ["show", "../../etc", "--data-dir", str(tmp_path)])
    assert r.exit_code != 0


def test_new_rejects_paths_outside_fixtures(tmp_path):
    r = runner.invoke(
        app,
        [
            "new",
            "--profile",
            "evals/gold/catering.json",
            "--change",
            "fixtures/catering/change.json",
            "--sources",
            "fixtures/catering/sources.json",
            "--data-dir",
            str(tmp_path),
        ],
    )
    assert r.exit_code != 0
