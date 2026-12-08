"""The refresh workflow is gated on Central time and derives the season from the date."""
from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parent.parent.parent / ".github" / "workflows" / "refresh-data.yml"


def load():
    return yaml.safe_load(WORKFLOW.read_text())


def test_cron_lines_and_central_time_guard():
    triggers = load()[True]  # PyYAML reads the bare key `on` as boolean True
    crons = [c["cron"] for c in triggers["schedule"]]
    assert len(crons) == 9 and all(c.split()[0] in ("7", "17", "37") for c in crons)
    assert "workflow_dispatch" in triggers
    steps = load()["jobs"]["refresh"]["steps"]
    assert steps[1]["id"] == "guard"
    assert all(s.get("if") == "steps.guard.outputs.run == 'true'" for s in steps[2:])
def test_no_current_year_env_remains():
    wf = load()
    assert "CURRENT_YEAR" not in wf["jobs"]["refresh"]["env"]
    assert "${CURRENT_YEAR}" not in WORKFLOW.read_text()


def test_commit_step_stages_all_of_src_data_and_never_runs_when_guard_skipped():
    """src/data holds last_refresh.json, so every real refresh commits; a skipped guard runs no step."""
    commit = load()["jobs"]["refresh"]["steps"][-1]
    assert commit["if"] == "steps.guard.outputs.run == 'true'"
    assert "git add src/data " in commit["run"]
