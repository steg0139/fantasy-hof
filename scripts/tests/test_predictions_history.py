"""Append-only predictions history: playoff and title odds by week."""
import json

from hof import pipeline, predictions as pd, writer
from test_current_only import CURRENT, data_dir, mock_espn, run  # noqa: F401
from test_power_rankings import season_raw


def preds_for(week, playoff=0.5, title=0.1, status="in_progress"):
    return {"status": status, "week": week, "teams": [
        {"team_id": t, "manager": "m%d" % t, "winners_bracket_odds": playoff, "champion_odds": title,
         "wins": 1} for t in (2, 1)]}


def test_entry_keeps_playoff_and_title_odds_sorted_by_team():
    e = pd.history_entry(preds_for(3, 0.75, 0.2))
    assert e == {"week": 3, "teams": [
        {"team_id": 1, "manager": "m1", "playoff_odds": 0.75, "title_odds": 0.2},
        {"team_id": 2, "manager": "m2", "playoff_odds": 0.75, "title_odds": 0.2}]}


def test_append_dedupe_keeps_first_stored_entry_and_old_seasons():
    old = {"2025": [pd.history_entry(preds_for(14))]}
    h = pd.merge_history(old, 2026, preds_for(3))
    assert [e["week"] for e in h["2026"]] == [3] and h["2025"] == old["2025"]
    h2 = pd.merge_history(h, 2026, preds_for(3, playoff=0.9))  # same week: first entry stays
    assert h2 == h
    h3 = pd.merge_history(h2, 2026, preds_for(4, playoff=0.9))
    assert [e["week"] for e in h3["2026"]] == [3, 4] and h3["2026"][0]["teams"][0]["playoff_odds"] == 0.5
    h4 = pd.merge_history(h3, 2027, preds_for(1))  # new season: new series, no back-fill
    assert [e["week"] for e in h4["2027"]] == [1] and h4["2026"] == h3["2026"] and h4["2025"] == old["2025"]


def test_nothing_recorded_without_in_progress_predictions():
    h = {"2025": [pd.history_entry(preds_for(14))]}
    assert pd.merge_history(h, 2026, None) == h
    assert pd.merge_history(h, 2026, preds_for(None, status="none")) == h
    assert pd.merge_history(h, 2026, preds_for(15, status="final")) == h
    assert "2026" not in pd.merge_history(h, 2026, preds_for(15, status="final"))


def test_build_power_files_carries_history_when_current_season_absent():
    carried = {"predictions_history": {"2026": [{"week": 3, "teams": []}]}}
    *_rest, ph = pipeline.build_power_files(None, 2026, carried, {})
    assert ph == carried["predictions_history"]


def test_current_only_preserves_and_appends_history(data_dir, monkeypatch, capsys):  # noqa: F811
    meta = {"generated_at": "T", "is_mock": False, "current_year": CURRENT, "source": "espn"}
    old = {"2025": [pd.history_entry(preds_for(14, 0.3, 0.05))]}
    (data_dir / "predictions_history.json").write_text(writer.dumps({"meta": meta, "seasons": old}))
    path = data_dir / "predictions_history.json"
    mock_espn(monkeypatch, season_raw(5))
    assert run(capsys)[0] == 0
    hist = json.loads(path.read_text())["seasons"]
    assert hist["2025"] == old["2025"] and [e["week"] for e in hist[str(CURRENT)]] == [5]
    first = hist[str(CURRENT)][0]
    assert all(set(t) == {"team_id", "manager", "playoff_odds", "title_odds"} for t in first["teams"])
    mock_espn(monkeypatch, season_raw(6))
    assert run(capsys)[0] == 0
    hist = json.loads(path.read_text())["seasons"]
    assert [e["week"] for e in hist[str(CURRENT)]] == [5, 6] and hist[str(CURRENT)][0] == first
    assert hist["2025"] == old["2025"]
    before = {p.name: p.read_bytes() for p in data_dir.glob("*.json") if p.name != "last_refresh.json"}
    assert run(capsys)[0] == 0  # same data again: no new entry, no diff
    assert {p.name: p.read_bytes() for p in data_dir.glob("*.json") if p.name != "last_refresh.json"} == before
