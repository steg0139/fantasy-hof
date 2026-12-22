"""Playoff sections: which team-weeks count, playoff lineup efficiency, playoff power rankings and history."""
import copy
import json
from fixtures import OWNERS_MAP, game, make_raw
from hof import brackets, fetch, lineup, pipeline, playoff_power, playoffs, power_rankings as pr, writer
from hof.normalize import OwnerMatcher, normalize_season
from test_current_only import CURRENT, data_dir, mock_espn, run, snapshot  # noqa: F401
RB, FLEX, BENCH = 2, 23, 20
REG = 11  # playoff weeks 12 (round 1), 13 (round 2) and 14 (round 3)
def dual6_raw(played=14):
    """12 teams, league-rule brackets, with ESPN's meaningless second week of both 5th/6th place pairs."""
    raw = make_raw(12, REG, 6, "dual6")
    raw["schedule"].append(game(REG + 3, 5, 6, "WINNERS_CONSOLATION_LADDER"))
    raw["schedule"].append(game(REG + 3, 11, 12, "LOSERS_CONSOLATION_LADDER"))
    for g in raw["schedule"]:
        if g["matchupPeriodId"] > played and "away" in g:
            g["winner"] = "UNDECIDED"
            g["home"]["totalPoints"] = 0.0
            g["away"]["totalPoints"] = 0.0
    return raw
def with_lineups(raw, lineups=None):
    """Every team gets a 1-RB + 1-FLEX lineup each week (starters score the game score) and a bench RB.
    `lineups` overrides {(team, week): rows}."""
    raw = copy.deepcopy(raw)
    raw["settings"]["rosterSettings"] = {"lineupSlotCounts": {str(RB): 1, str(FLEX): 1, str(BENCH): 2}}
    weeks = {}
    scores = {}
    for g in raw["schedule"]:
        for side in ("home", "away"):
            if side in g:
                scores[(g[side]["teamId"], g["matchupPeriodId"])] = g[side]["totalPoints"]
    for (tid, w), pts in scores.items():
        rows = [{"playerId": 1000 * tid + w, "lineupSlotId": RB, "points": pts - 1, "position": "RB"},
                {"playerId": 2000 * tid + w, "lineupSlotId": FLEX, "points": 1.0, "position": "WR"},
                {"playerId": 3000 * tid + w, "lineupSlotId": BENCH, "points": 0.5, "position": "RB"}]
        rows = (lineups or {}).get((tid, w), rows)
        weeks.setdefault(str(w), {"lineups": {}, "transactions": []})["lineups"][str(tid)] = rows
    return fetch.merge_weekly(raw, {"weeks": weeks})
def model_of(raw, year=2025):
    m, _ = normalize_season(copy.deepcopy(raw), year, OwnerMatcher(OWNERS_MAP), CURRENT)
    return m
def bracket_of(model):
    return brackets.build_bracket(model)["bracket"]
# ---------------------------------------------------------------- which team-weeks count
def test_counted_games_skip_byes_and_the_second_week_of_the_5th_place_pairs():
    m = model_of(dual6_raw())
    counted = playoffs.counted_games(m, bracket_of(m))
    by_week = {}
    for c in counted:
        by_week.setdefault(c["week"], set()).update((c["game"]["home"], c["game"]["away"]))
    assert by_week[12] == {3, 4, 5, 6, 9, 10, 11, 12}  # seeds 1, 2, 7 and 8 are on a bye
    assert by_week[13] == set(range(1, 13))  # both brackets and both 5th place games
    assert by_week[14] == {1, 2, 3, 4, 7, 8, 9, 10}  # 5v6 and 11v12 again in week 14 do not count
    fifth = [c for c in counted if c["id"] in ("W-PLACE-5", "L-PLACE-5")]
    assert sorted((c["id"], c["week"]) for c in fifth) == [("L-PLACE-5", 13), ("W-PLACE-5", 13)]
def test_no_bracket_means_no_counted_games():
    m = model_of(dual6_raw())
    assert playoffs.counted_games(m, None) == []
# ---------------------------------------------------------------- playoff lineup efficiency
def test_playoff_section_is_separate_and_uses_only_counting_team_weeks():
    m = model_of(with_lineups(dual6_raw()))
    out = lineup.build_season(m, bracket_of(m))
    assert out["weeks"] == list(range(1, REG + 1))  # the regular season is unchanged
    p = out["playoffs"]
    assert p["available"] is True and p["weeks"] == [12, 13, 14]
    keys = {(r["team_id"], r["week"]) for r in p["rows"]}
    assert len(keys) == 8 + 12 + 8
    assert (1, 12) not in keys and (7, 12) not in keys  # byes
    assert (5, 14) not in keys and (12, 14) not in keys  # ignored second week
    assert p["score_mismatch_weeks"] == 0
    team1 = [t for t in p["teams"] if t["team_id"] == 1][0]
    assert team1["weeks"] == 2
    assert lineup.build_season(m)["playoffs"]["available"] is False  # no bracket, no playoff section
def test_optimal_lineup_in_a_playoff_week_uses_the_flex_and_reports_the_blunder():
    rows = [{"playerId": 1, "lineupSlotId": RB, "points": 10.0, "position": "RB"},
            {"playerId": 2, "lineupSlotId": FLEX, "points": 2.0, "position": "WR"},
            {"playerId": 3, "lineupSlotId": BENCH, "points": 25.0, "position": "TE"},
            {"playerId": 4, "lineupSlotId": BENCH, "points": 12.0, "position": "RB"}]
    m = model_of(with_lineups(dual6_raw(), {(3, 12): rows}))
    p = lineup.build_season(m, bracket_of(m))["playoffs"]
    r = [r for r in p["rows"] if (r["team_id"], r["week"]) == (3, 12)][0]
    assert (r["actual"], r["optimal"], r["bench_left"]) == (12.0, 37.0, 25.0)  # RB 12 and the TE in the flex
    blunder = [b for b in p["weekly_blunders"] if b["week"] == 12][0]
    assert blunder["team_id"] == 3 and blunder["top_bench"]["points"] == 25.0
    assert p["score_mismatch_weeks"] == 1  # the starters no longer match the fixture's game score
    assert p["worst_setters"] == [m["teams"][2]["manager"]]
def test_all_time_playoff_table_and_blunder_never_mix_in_the_regular_season():
    def blunder(bench):
        return [{"playerId": 1, "lineupSlotId": RB, "points": 1.0, "position": "RB"},
                {"playerId": 2, "lineupSlotId": BENCH, "points": bench, "position": "RB"}]
    m = model_of(with_lineups(dual6_raw(), {(1, 3): blunder(30.0), (1, 13): blunder(20.0)}))
    season = lineup.build_season(m, bracket_of(m))
    out = lineup.build_all_time({"2025": season})
    assert out["biggest_blunder"]["week"] == 3 and out["biggest_blunder"]["bench_left"] == 30.0
    assert out["biggest_playoff_blunder"]["week"] == 13 and out["biggest_playoff_blunder"]["bench_left"] == 20.0
    reg = {a["manager"]: a for a in out["all_time"]}
    po = {a["manager"]: a for a in out["all_time_playoffs"]}
    alpha = m["teams"][0]["manager"]
    assert reg[alpha]["weeks"] == REG and po[alpha]["weeks"] == 2
    out = lineup.build_all_time({"2025": season}, qualifying=set())
    assert out["all_time_playoffs"] == []
# ---------------------------------------------------------------- playoff power rankings
def test_no_playoff_ranking_before_the_first_playoff_week_is_complete():
    m = model_of(dual6_raw(REG), CURRENT)
    out = playoff_power.compute_playoff_rankings(m, bracket_of(m))
    assert out["started"] is False and out["rankings"] == [] and out["next_week"] == 12
def test_after_round_1_every_team_is_still_playing_and_byes_are_not_punished():
    m = model_of(dual6_raw(12), CURRENT)
    out = playoff_power.compute_playoff_rankings(m, bracket_of(m))
    assert out["week"] == 12 and out["round"] == 1 and out["next_week"] == 13 and not out["complete"]
    assert len(out["rankings"]) == 12 and out["eliminated"] == []
    by_team = {r["team_id"]: r for r in out["rankings"]}
    assert by_team[1]["games"] == REG and by_team[3]["games"] == REG + 1  # seed 1 had a bye
    assert [r["team_id"] for r in out["rankings"]][0] == 1  # the fixture's best team stays on top
    assert all(0 <= r["score"] <= 100 for r in out["rankings"])
def test_after_round_2_the_5th_place_games_eliminate_four_teams_with_their_finish():
    m = model_of(dual6_raw(13), CURRENT)
    out = playoff_power.compute_playoff_rankings(m, bracket_of(m))
    assert out["week"] == 13 and out["round"] == 2
    assert sorted(r["team_id"] for r in out["rankings"]) == [1, 2, 3, 4, 7, 8, 9, 10]
    assert [(e["team_id"], e["finish"]) for e in out["eliminated"]] == [(5, 5), (6, 6), (11, 11), (12, 12)]
    assert out["eliminated"][0]["eliminated_week"] == 13
def test_all_play_only_counts_teams_that_played_that_week():
    m = model_of(dual6_raw(12), CURRENT)
    out = playoff_power.compute_playoff_rankings(m, bracket_of(m))
    by_team = {r["team_id"]: r for r in out["rankings"]}
    reg_games = 11 * REG
    assert sum(by_team[1]["all_play"][k] for k in ("wins", "losses", "ties")) == reg_games  # bye: no week 12
    assert sum(by_team[3]["all_play"][k] for k in ("wins", "losses", "ties")) == reg_games + 7  # 8 teams played
def test_final_week_lists_everyone_eliminated_in_finish_order():
    m = model_of(dual6_raw(14), CURRENT)
    out = playoff_power.compute_playoff_rankings(m, bracket_of(m))
    assert out["complete"] is True and out["rankings"] == [] and out["next_week"] is None
    assert [e["finish"] for e in out["eliminated"]] == list(range(1, 13))
    assert [e["team_id"] for e in out["eliminated"]] == list(range(1, 13))
def test_previous_rank_is_re_ranked_among_the_teams_still_playing():
    ranking = {"week": 13, "rankings": [{"team_id": t, "rank": i + 1, "previous_rank": None, "change": None}
                                        for i, t in enumerate([2, 1, 4, 3])]}
    regular = [{"week": 11, "teams": [{"team_id": t, "rank": t} for t in range(1, 13)]}]
    playoff_power.apply_previous(ranking, [], regular)
    assert [(r["team_id"], r["previous_rank"], r["change"]) for r in ranking["rankings"]] == \
        [(2, 2, 1), (1, 1, -1), (4, 4, 1), (3, 3, -1)]
    stored = [{"week": 12, "teams": [{"team_id": t, "rank": r} for t, r in ((4, 1), (3, 2), (2, 3), (1, 4), (9, 5))]}]
    playoff_power.apply_previous(ranking, stored, regular)
    assert [(r["team_id"], r["previous_rank"]) for r in ranking["rankings"]] == [(2, 3), (1, 4), (4, 1), (3, 2)]
def test_non_dual6_seasons_have_no_playoff_ranking():
    m = model_of(make_raw(8, 7, 8, "single8"), CURRENT)
    assert playoff_power.compute_playoff_rankings(m, bracket_of(m)) == playoff_power.empty()
# ---------------------------------------------------------------- history: append, dedupe, preserve
def power_files(played, carried):
    m = model_of(dual6_raw(played), CURRENT)
    return pipeline.build_power_files(m, CURRENT, carried, {"bracket": bracket_of(m)})
def test_playoff_history_appends_dedupes_and_never_rewrites_stored_weeks():
    stored = {"week": 12, "teams": [{"team_id": 1, "manager": "x", "rank": 1, "score": 1.0}]}
    carried = {"power_history": {}, "playoff_history": {"2025": [{"week": 14, "teams": []}], "2026": [stored]}}
    ranking, history, playoff_history, _p, _ph = power_files(13, carried)
    assert playoff_history["2026"][0] == stored  # stored week kept as it was
    assert [e["week"] for e in playoff_history["2026"]] == [12, 13]
    assert playoff_history["2025"] == [{"week": 14, "teams": []}]  # other seasons untouched
    assert len(playoff_history["2026"][1]["teams"]) == 8
    assert [e["week"] for e in history["2026"]] == [REG]  # the regular-season series stays separate
    assert ranking["week"] == REG and ranking["regular_season_final"] is True
    assert ranking["playoffs"]["week"] == 13
    again = power_files(13, {"power_history": history, "playoff_history": playoff_history})
    assert again[2] == playoff_history  # same week twice: no duplicate
def test_a_new_season_starts_a_new_playoff_series_and_the_final_week_is_not_stored():
    _r, _h, playoff_history, _p, _ph = power_files(12, {"playoff_history": {"2025": [{"week": 15, "teams": []}]}})
    assert sorted(playoff_history) == ["2025", "2026"] and [e["week"] for e in playoff_history["2026"]] == [12]
    _r, _h, playoff_history, _p, _ph = power_files(14, {"playoff_history": playoff_history})
    assert [e["week"] for e in playoff_history["2026"]] == [12]  # nobody left to rank after the last week
def test_regular_season_ranking_is_frozen_during_the_playoffs():
    r12 = power_files(12, {})[0]
    r13 = power_files(13, {})[0]
    strip = lambda r: {k: v for k, v in r.items() if k != "playoffs"}  # noqa: E731
    assert strip(r12) == strip(r13) and r12["week"] == REG
# ---------------------------------------------------------------- current-only carry-over
def test_carried_lineup_season_without_a_playoff_section_gets_a_placeholder():
    m = model_of(with_lineups(dual6_raw()), 2025)
    entry = lineup.build_season(m, bracket_of(m))
    old = {k: v for k, v in entry.items() if k != "playoffs"}
    cur = model_of(dual6_raw(REG), CURRENT)
    first, _ = pipeline.build_outputs({2025: m}, OWNERS_MAP, {"seasons": {}}, CURRENT, "T", [])
    carried = {"seasons": {str(e["year"]): e for e in first["seasons"]["seasons"]},
               "lineup_efficiency": {"2025": old}, "period_scores": []}
    out, _ = pipeline.build_outputs({CURRENT: cur}, OWNERS_MAP, {"seasons": {}}, CURRENT, "T", [], carried=carried)
    assert out["lineup_efficiency"]["seasons"]["2025"]["playoffs"]["reason"] == lineup.NOT_COMPUTED
    carried["lineup_efficiency"] = {"2025": entry}
    out, _ = pipeline.build_outputs({CURRENT: cur}, OWNERS_MAP, {"seasons": {}}, CURRENT, "T", [], carried=carried)
    assert out["lineup_efficiency"]["seasons"]["2025"] == entry
    assert writer.validate_outputs(out) == []
def test_current_only_run_fills_the_playoff_sections_and_keeps_past_seasons(data_dir, monkeypatch, capsys):
    before = snapshot(data_dir)
    mock_espn(monkeypatch, dual6_raw(13))
    code, log = run(capsys)
    assert code == 0, log
    after = snapshot(data_dir)
    rankings = json.loads(after["power_rankings.json"])
    assert rankings["week"] == REG and rankings["regular_season_final"] is True
    assert rankings["playoffs"]["week"] == 13 and len(rankings["playoffs"]["rankings"]) == 8
    history = json.loads(after["power_rankings_history.json"])
    assert [e["week"] for e in history["playoff_seasons"][str(CURRENT)]] == [13]
    old_lineups = json.loads(before["lineup_efficiency.json"])["seasons"]
    new_lineups = json.loads(after["lineup_efficiency.json"])["seasons"]
    for y in ("2024", "2025"):
        assert new_lineups[y] == old_lineups[y]
    code, log = run(capsys)  # a second run with the same ESPN data changes nothing
    assert code == 0 and snapshot(data_dir) == after
