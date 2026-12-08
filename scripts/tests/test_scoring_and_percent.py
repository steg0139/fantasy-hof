"""Scoring settings per season and percent-of-season-average records."""
import copy

import pytest
import requests

import fetch_espn_history
from fixtures import OWNERS_MAP, make_raw
from hof import fetch, pipeline, writer
from hof.config import Config
from hof.normalize import OwnerMatcher, normalize_season
from hof.records import build_records, season_avg
from hof.scoring import scoring_map

CURRENT = 2026


def raw_with_scoring(items):
    raw = make_raw(8, 7, 8, "single8")
    raw["settings"]["scoringSettings"] = {"scoringItems": [
        {"statId": sid, "points": pts, "isReverseItem": False} for sid, pts in items]}
    return raw


def model_for(raw, year):
    model, _ = normalize_season(copy.deepcopy(raw), year, OwnerMatcher(OWNERS_MAP), CURRENT)
    return model


def team(manager, wins, losses, pf):
    return {"team_id": 1, "manager": manager, "team_name": manager, "wins": wins, "losses": losses,
            "ties": 0, "pf": pf}


def season(year, teams, games):
    return {"year": year, "status": "final", "teams": teams, "games": games}


def game(week, home, away, hs, as_):
    return {"week": week, "home": 1, "away": 2, "home_score": hs, "away_score": as_,
            "winner": "HOME" if hs > as_ else "AWAY", "tier": "NONE", "is_playoff": False,
            "home_periods": {}, "away_periods": {}}


def two_team(manager_a, manager_b, year, a_scores, b_scores):
    teams = [dict(team(manager_a, 0, 0, 0.0), team_id=1), dict(team(manager_b, 0, 0, 0.0), team_id=2)]
    games = []
    for week, (a, b) in enumerate(zip(a_scores, b_scores), start=1):
        games.append(game(week, 1, 2, a, b))
        teams[0]["wins"] += a > b
        teams[0]["losses"] += a < b
        teams[1]["wins"] += b > a
        teams[1]["losses"] += b < a
    teams[0]["pf"], teams[1]["pf"] = float(sum(a_scores)), float(sum(b_scores))
    return season(year, teams, games)


def test_scoring_map_keeps_nonzero_items_by_string_stat_id():
    raw = raw_with_scoring([(53, 1.0), (4, 6.0), (24, 0.0)])
    assert scoring_map(raw) == {"4": 6.0, "53": 1.0}
    assert scoring_map({}) == {}
    assert scoring_map({"settings": {}}) == {}


def test_normalize_season_records_scoring():
    assert model_for(raw_with_scoring([(53, 1.0)]), 2025)["scoring"] == {"53": 1.0}


def test_season_avg_is_pf_per_team_game():
    s = two_team("a", "b", 2016, [100.0, 80.0], [60.0, 120.0])
    assert season_avg(s) == pytest.approx(90.0)
    assert season_avg(season(2017, [], [])) == 0.0


def test_percent_ranks_low_scoring_year_above_higher_raw_score():
    low_year = two_team("a", "b", 2016, [150.0, 90.0], [60.0, 80.0])    # avg 95.0
    high_year = two_team("c", "d", 2023, [200.0, 250.0], [210.0, 240.0])  # avg 225
    seasons = {2016: low_year, 2023: high_year}
    rec = build_records(seasons, CURRENT)
    assert rec["highest_week"][0]["score"] == 250.0 and rec["highest_week"][0]["year"] == 2023
    top = rec["percent"]["highest_week"][0]
    assert (top["year"], top["score"]) == (2016, 150.0)
    assert top["pct"] == round(150.0 / 95.0 * 100, 1) and top["season_avg"] == 95.0
    assert rec["percent"]["lowest_week"][0]["pct"] == round(60.0 / 95.0 * 100, 1)
    assert rec["percent"]["biggest_blowout"][0]["year"] == 2016
    assert rec["percent"]["biggest_blowout"][0]["pct"] == round(90.0 / 95.0 * 100, 1)
    assert [r["year"] for r in rec["season_levels"]] == [2016, 2023]
    assert rec["season_levels"][0]["avg_weekly_score"] == 95.0


def test_percent_season_pf_is_per_game_so_season_lengths_compare():
    long_year = two_team("a", "b", 2016, [110.0] * 4, [90.0] * 4)  # avg 100, a averages 110
    short_year = two_team("c", "d", 2017, [130.0, 110.0], [90.0, 90.0])  # avg 105, c averages 120
    rows = build_records({2016: long_year, 2017: short_year}, CURRENT)["percent"]["highest_season_pf"]
    assert rows[0]["manager"] == "c" and rows[0]["pct"] == round(120.0 / 105.0 * 100, 1)


def test_seasons_without_games_are_skipped():
    empty = season(2016, [team("a", 0, 0, 0.0)], [])
    rec = build_records({2016: empty}, CURRENT)
    assert rec["season_levels"] == [] and rec["percent"]["highest_week"] == []


def test_carried_season_keeps_scoring():
    models = {2025: model_for(raw_with_scoring([(53, 1.0), (4, 6.0)]), 2025)}
    first, _ = pipeline.build_outputs(models, OWNERS_MAP, {"seasons": {}}, CURRENT, "T", [])
    entry = first["seasons"]["seasons"][0]
    assert entry["scoring"] == {"4": 6.0, "53": 1.0}
    again, _ = pipeline.build_outputs(
        {2026: model_for(raw_with_scoring([(53, 1.0)]), 2026)}, OWNERS_MAP, {"seasons": {}}, CURRENT, "T", [],
        carried={"seasons": {"2025": entry}})
    by_year = {s["year"]: s for s in again["seasons"]["seasons"]}
    assert by_year[2025]["scoring"] == {"4": 6.0, "53": 1.0}
    assert by_year[2026]["scoring"] == {"53": 1.0}
    assert writer.validate_outputs(again) == []


def test_from_cache_makes_no_network_call(monkeypatch, tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    raw = raw_with_scoring([(53, 1.0)])
    for year in (2025, 2026):
        fetch.write_cache(year, raw, cache)
    out = tmp_path / "data"
    out.mkdir()
    real_write = writer.write_outputs
    monkeypatch.setattr(fetch, "CACHE_DIR", cache)
    monkeypatch.setattr(writer, "DATA_DIR", out)
    real_carried, real_owners = writer.load_carried, writer.write_owners_map
    monkeypatch.setattr(writer, "write_owners_map", lambda updated: real_owners(updated, out))
    monkeypatch.setattr(writer, "write_outputs", lambda outputs: real_write(outputs, out))
    monkeypatch.setattr(writer, "load_carried", lambda: real_carried(out))
    monkeypatch.setattr(fetch_espn_history, "DISCREPANCY_PATH", tmp_path / "discrepancies.md")
    monkeypatch.setattr(fetch_espn_history, "load_config", lambda: Config(
        {"LEAGUE_ID": "123", "START_YEAR": "2025", "END_YEAR": "2026", "CURRENT_YEAR": "2026"}))
    (out / "owners_map.json").write_text(writer.dumps_owners_map(OWNERS_MAP))

    def no_network(*a, **k):
        raise AssertionError("network used")

    monkeypatch.setattr(requests, "Session", no_network)
    monkeypatch.setattr(requests, "get", no_network)
    seeded = writer.dumps({"fetched_at": "2026-12-08T14:43:07Z"})
    (out / "last_refresh.json").write_text(seeded)
    assert fetch_espn_history.main(["--from-cache"]) == 0
    assert (out / "last_refresh.json").read_text() == seeded  # rebuilding from the cache is not a fetch
    seasons = writer.read_json(out / "seasons.json")["seasons"]
    assert [s["scoring"] for s in seasons] == [{"53": 1.0}, {"53": 1.0}]


@pytest.mark.parametrize("flag", [["--year", "2025"], ["--refresh"], ["--current-only"]])
def test_from_cache_rejects_other_modes(flag, capsys):
    assert fetch_espn_history.main(["--from-cache"] + flag) == 2
