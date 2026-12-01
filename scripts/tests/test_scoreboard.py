"""The current-week scoreboard: matchups, statuses and when the card is hidden."""
import copy
import json

from fixtures import OWNERS_MAP
from hof import writer
from hof.normalize import OwnerMatcher, normalize_season
from hof.scoreboard import build_scoreboard
from test_current_only import CURRENT, ENV, data_dir, in_progress_raw, mock_espn, run  # noqa: F401


def model(raw, current_week=None):
    if current_week is not None:
        raw["status"] = {"currentMatchupPeriod": current_week}
    m, _ = normalize_season(copy.deepcopy(raw), CURRENT, OwnerMatcher(OWNERS_MAP), CURRENT)
    return m


def test_current_week_matchups_with_status():
    raw = in_progress_raw(3)
    week4 = [g for g in raw["schedule"] if g["matchupPeriodId"] == 4 and "away" in g]
    week4[0]["home"]["totalPoints"] = 101.5
    week4[0]["away"]["totalPoints"] = 88.25
    week4[1]["winner"] = "HOME"
    board = build_scoreboard(model(raw, 4), CURRENT)
    assert board["season"] == CURRENT and board["week"] == 4
    assert len(board["matchups"]) == len(week4)
    by_home = {m["home"]["team_id"]: m for m in board["matchups"]}
    first = by_home[week4[0]["home"]["teamId"]]
    assert first["status"] == "in_progress" and first["home"]["score"] == 101.5 and first["away"]["score"] == 88.25
    assert by_home[week4[1]["home"]["teamId"]]["status"] == "final"
    assert any(m["status"] == "scheduled" for m in board["matchups"])
    assert first["home"]["manager"] and first["home"]["team_name"]
    assert [m["home"]["team_id"] for m in board["matchups"]] == sorted(by_home)


def test_hidden_without_current_week_or_when_season_is_final():
    assert build_scoreboard(model(in_progress_raw(3)), CURRENT)["week"] is None  # ESPN sent no status
    assert build_scoreboard(model(in_progress_raw(3), 99), CURRENT)["matchups"] == []
    final = model(in_progress_raw(3), 4)
    final["status"] = "final"
    assert build_scoreboard(final, CURRENT) == {"season": CURRENT, "week": None, "matchups": []}
    assert build_scoreboard(None, CURRENT)["matchups"] == []


def test_current_only_writes_scoreboard_and_rerun_has_no_diff(data_dir, monkeypatch, capsys):  # noqa: F811
    raw = in_progress_raw(7)
    raw["status"] = {"currentMatchupPeriod": 8}
    mock_espn(monkeypatch, raw)
    assert run(capsys)[0] == 0
    first = (data_dir / "scoreboard.json").read_bytes()
    board = json.loads(first)
    assert board["week"] == 8 and board["season"] == CURRENT and board["matchups"]
    assert run(capsys)[0] == 0
    assert (data_dir / "scoreboard.json").read_bytes() == first
    assert json.loads(first) == json.loads(writer.dumps(board))
