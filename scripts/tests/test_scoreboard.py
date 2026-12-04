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


def live_week_raw():
    """Shaped like ESPN's mMatchupScore during week 8: undecided games keep totalPoints at 0 and carry
    the running score in totalPointsLive (seen live on 2026-12-04 for week 13)."""
    raw = in_progress_raw(7)
    raw["status"] = {"currentMatchupPeriod": 8, "latestScoringPeriod": 8}
    raw["scoringPeriodId"] = 8
    week8 = [g for g in raw["schedule"] if g["matchupPeriodId"] == 8 and "away" in g]
    live = [(30.0, 0.0), (24.3, 0.0), (0.0, 10.15), (7.6, 0.0), (20.1, 22.45)]
    for g, (h, a) in zip(week8, live):
        g["home"].update({"totalPoints": 0.0, "totalPointsLive": h, "pointsByScoringPeriod": {"8": h}})
        g["away"].update({"totalPoints": 0.0, "totalPointsLive": a, "pointsByScoringPeriod": {"8": a}})
    for g in week8[len(live):]:
        g["home"].update({"totalPoints": 0.0, "totalPointsLive": 0.0})
        g["away"].update({"totalPoints": 0.0, "totalPointsLive": 0.0})
    return raw, week8, live


def test_in_progress_week_uses_live_points_and_final_weeks_use_totals():
    raw, week8, live = live_week_raw()
    week7 = next(g for g in raw["schedule"] if g["matchupPeriodId"] == 7 and "away" in g)
    final_home = week7["home"]["totalPoints"]
    week7["home"]["totalPointsLive"] = final_home + 50  # a final game ignores the live field
    m = model(raw)
    board = build_scoreboard(m, CURRENT)
    by_home = {x["home"]["team_id"]: x for x in board["matchups"]}
    for g, (h, a) in zip(week8, live):
        row = by_home[g["home"]["teamId"]]
        assert (row["home"]["score"], row["away"]["score"], row["status"]) == (h, a, "in_progress")
    for g in week8[len(live):]:
        assert by_home[g["home"]["teamId"]]["status"] == "scheduled"
    played = next(g for g in m["games"] if g["week"] == 7 and g["home"] == week7["home"]["teamId"])
    assert played["home_score"] == round(final_home, 2)
    # The unfinished week is not a completed week anywhere.
    assert m["weeks_played"] == 7 and m["status"] == "in_progress"
    from hof.power_rankings import completed_week
    assert completed_week(m) == 7


def test_current_only_commits_live_scores_but_not_as_a_played_week(data_dir, monkeypatch, capsys):  # noqa: F811
    raw, week8, live = live_week_raw()
    mock_espn(monkeypatch, raw)
    assert run(capsys)[0] == 0
    board = json.loads((data_dir / "scoreboard.json").read_text())
    assert board["week"] == 8
    scores = sorted((x["home"]["score"], x["away"]["score"]) for x in board["matchups"] if x["status"] == "in_progress")
    assert scores == sorted(live)
    seasons = json.loads((data_dir / "seasons.json").read_text())
    current = next(s for s in (seasons["seasons"] if isinstance(seasons, dict) else seasons) if s["year"] == CURRENT)
    assert max(w["week"] for w in current["weeks"]) == 7 and current["weeks_played"] == 7
