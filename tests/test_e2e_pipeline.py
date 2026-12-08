"""End-to-end CLI pipeline tests executing sync -> reconcile -> alerts -> build-dashboard."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from semi_osint.cli import app
from semi_osint.config import find_project_root

runner = CliRunner()


def test_full_cli_replay_pipeline(tmp_path: Path) -> None:
    db_file = tmp_path / "e2e.sqlite"

    res = runner.invoke(app, ["run", "--mode", "replay", "--db", str(db_file)])
    assert res.exit_code == 0, res.output
    assert "Dashboard snapshot built" in res.output

    status_res = runner.invoke(app, ["status", "--db", str(db_file)])
    assert status_res.exit_code == 0, status_res.output
    assert "mops_monthly_revenue" in status_res.output
    assert "satellite_observations" in status_res.output

    root = find_project_root()
    snap_json = root / "docs" / "data" / "snapshot.json"
    snap_js = root / "docs" / "data" / "snapshot.js"
    brief_md = root / "data" / "reports" / "latest_brief.md"

    assert snap_json.exists()
    assert snap_js.exists()
    assert brief_md.exists()

    payload = json.loads(snap_json.read_text(encoding="utf-8"))
    assert len(payload["connector_runs"]) == 10
    assert len(payload["mops"]) == 18
    assert len(payload["satellite"]) == 12
    assert len(payload["global_chokepoints_18"]) == 18
    assert payload["robotics_supply"]["counts"]["node_count"] == 40
    assert len(payload["alerts"]) >= 5
    assert "window.__SEMI_OSINT_SNAPSHOT__ =" in snap_js.read_text(encoding="utf-8")
