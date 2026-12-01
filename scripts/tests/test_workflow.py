"""The refresh workflow runs Monday, Tuesday and Friday and derives the season from the date."""
from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parent.parent.parent / ".github" / "workflows" / "refresh-data.yml"


def load():
    return yaml.safe_load(WORKFLOW.read_text())


def test_cron_runs_monday_tuesday_and_friday():
    triggers = load()[True]  # PyYAML reads the bare key `on` as boolean True
    crons = [c["cron"] for c in triggers["schedule"]]
    assert crons == ["0 11 * * 1,2,5"]
    assert "workflow_dispatch" in triggers


def test_no_current_year_env_remains():
    wf = load()
    assert "CURRENT_YEAR" not in wf["jobs"]["refresh"]["env"]
    assert "${CURRENT_YEAR}" not in WORKFLOW.read_text()
