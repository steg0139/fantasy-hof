"""Power rankings components, ranking history, and the Monte Carlo season predictions."""
import copy
import json
import time

import pytest

from fixtures import OWNERS_MAP, make_raw
from hof import pipeline, playoff_power, power_rankings as pr, predictions as pd, writer
from hof.normalize import OwnerMatcher, normalize_season
from test_current_only import CURRENT, data_dir, mock_espn, run  # noqa: F401

PAID_2026 = {"first", "second", "third", "regular_season_first", "highest_week"}


def season_raw(played_weeks, reg_weeks=11):
    """12 teams, 6-team dual bracket; only weeks 1..played_weeks are decided (playoffs included)."""
    raw = make_raw(12, reg_weeks, 6, "dual6")
    for g in raw["schedule"]:
        if g["matchupPeriodId"] > played_weeks and "away" in g:
            g["winner"] = "UNDECIDED"
            g["home"]["totalPoints"] = 0.0
            g["away"]["totalPoints"] = 0.0
    return raw


def model_of(raw, year=CURRENT):
    m, _ = normalize_season(copy.deepcopy(raw), year, OwnerMatcher(OWNERS_MAP), CURRENT)
    return m


def tiny_model(scores_by_week, schedule):
    """Hand-built model: scores_by_week {week: {team: score}}, schedule {week: [(home, away)]}."""
    teams = sorted({t for w in scores_by_week.values() for t in w})
    games = []
    for week, pairs in schedule.items():
        for h, a in pairs:
            s = scores_by_week.get(week)
            hs, as_ = (s[h], s[a]) if s else (0.0, 0.0)
            winner = "UNDECIDED" if not s else "HOME" if hs > as_ else "AWAY" if as_ > hs else "TIE"
            games.append({"week": week, "home": h, "away": a, "home_score": hs, "away_score": as_,
                          "winner": winner, "tier": "NONE", "is_playoff": False})
    return {"year": CURRENT, "teams": [{"team_id": t, "manager": "m%d" % t, "team_name": "T%d" % t} for t in teams],
            "games": games}


# ---------------------------------------------------------------- components
def test_all_play_counts_every_opponent_every_week_with_ties():
    scores = {1: {1: 100.0, 2: 90.0}, 2: {1: 80.0, 2: 90.0}, 3: {1: 60.0, 2: 70.0}}
    assert pr.all_play(scores) == {1: (3, 0, 1), 2: (2, 1, 1), 3: (0, 4, 0)}


def test_recent_form_uses_last_three_completed_weeks():
    scores = {1: {1: 10.0, 2: 20.0, 3: 30.0, 4: 40.0}, 2: {1: 50.0, 2: 50.0}}
    form = pr.recent_form(scores, 4)
    assert form[1] == (30.0, [20.0, 30.0, 40.0])
    assert form[2] == (50.0, [50.0])  # only week 2 is in the window
    assert pr.recent_form(scores, 2)[1] == (15.0, [10.0, 20.0])


def test_min_max_normalization():
    assert pr.normalize({1: 10.0, 2: 20.0, 3: 15.0}) == {1: 0.0, 2: 1.0, 3: 0.5}
    assert pr.normalize({1: 7.0, 2: 7.0}) == {1: 0.5, 2: 0.5}


def test_completed_week_stops_at_first_unfinished_week():
    m = tiny_model({1: {1: 1.0, 2: 2.0}, 2: {1: 3.0, 2: 1.0}}, {1: [(1, 2)], 2: [(1, 2)], 3: [(1, 2)]})
    assert pr.completed_week(m) == 2
    m["games"][0]["winner"] = "UNDECIDED"
    assert pr.completed_week(m) == 0


def test_rankings_weights_components_and_writes_reason():
    m = model_of(season_raw(6))
    r = pr.compute_rankings(m)
    assert r["week"] == 6 and len(r["rankings"]) == 12
    top = r["rankings"][0]
    # Team 1 scores the most every week: best at everything, so the full 100.
    assert top["team_id"] == 1 and top["score"] == 100.0 and top["rank"] == 1
    assert top["all_play"]["wins"] == 66 and top["record"] == {"wins": 6, "losses": 0, "ties": 0}
    assert top["reason"] == "1st in points, 66-0 all-play, hottest last 3"
    assert r["rankings"][-1]["score"] == 0.0
    assert r["rankings"][-1]["reason"].endswith("coldest last 3")
    for row in r["rankings"]:
        n = row["normalized"]
        expect = 100 * (0.4 * n["points_for"] + 0.3 * n["all_play"] + 0.2 * n["recent_form"] + 0.1 * n["win_pct"])
        assert abs(row["score"] - expect) < 0.02


def test_no_rankings_before_a_week_is_complete():
    assert pr.compute_rankings(model_of(season_raw(0))) is None


# ---------------------------------------------------------------- history
def ranking_for(week):
    return {"week": week, "rankings": [{"team_id": t, "manager": "m%d" % t, "rank": t, "score": 10.0 - t}
                                       for t in (1, 2)]}


def test_history_appends_dedupes_and_preserves_other_seasons():
    old = {"2025": [pr.history_entry(ranking_for(14))]}
    h = pr.merge_history(old, 2026, ranking_for(3))
    assert [e["week"] for e in h["2026"]] == [3] and h["2025"] == old["2025"]
    changed = ranking_for(3)
    changed["rankings"][0]["rank"] = 2
    h2 = pr.merge_history(h, 2026, changed)
    assert h2 == h  # the stored week is never overwritten
    h3 = pr.merge_history(h2, 2026, ranking_for(4))
    assert [e["week"] for e in h3["2026"]] == [3, 4]
    h4 = pr.merge_history(h3, 2027, ranking_for(1))  # new season: fresh list, old seasons kept
    assert [e["week"] for e in h4["2027"]] == [1] and h4["2026"] == h3["2026"] and h4["2025"] == old["2025"]
    assert pr.merge_history(h4, 2027, None) == h4


def test_change_compares_with_latest_earlier_week():
    entries = [pr.history_entry(ranking_for(2))]
    now = {"week": 3, "rankings": [{"team_id": 1, "rank": 2}, {"team_id": 2, "rank": 1}]}
    pr.apply_previous(now, entries)
    assert now["rankings"][0]["previous_rank"] == 1 and now["rankings"][0]["change"] == -1
    assert now["rankings"][1]["change"] == 1


def test_current_only_reads_and_preserves_history(data_dir, monkeypatch, capsys):  # noqa: F811
    old = {"2025": [{"week": 14, "teams": [{"team_id": 1, "manager": "alpha-a", "rank": 1, "score": 99.0}]}]}
    (data_dir / "power_rankings_history.json").write_text(writer.dumps(
        {"meta": {"generated_at": "T", "is_mock": False, "current_year": CURRENT, "source": "espn"},
         "seasons": old}))
    mock_espn(monkeypatch, season_raw(5))
    assert run(capsys)[0] == 0
    hist = json.loads((data_dir / "power_rankings_history.json").read_text())["seasons"]
    assert hist["2025"] == old["2025"] and [e["week"] for e in hist[str(CURRENT)]] == [5]
    mock_espn(monkeypatch, season_raw(6))
    assert run(capsys)[0] == 0
    hist = json.loads((data_dir / "power_rankings_history.json").read_text())["seasons"]
    assert [e["week"] for e in hist[str(CURRENT)]] == [5, 6] and hist["2025"] == old["2025"]
    ranks = json.loads((data_dir / "power_rankings.json").read_text())
    assert ranks["week"] == 6 and all(r["change"] == 0 for r in ranks["rankings"])
    before = {p.name: p.read_bytes() for p in data_dir.glob("*.json") if p.name != "last_refresh.json"}
    assert run(capsys)[0] == 0  # same ESPN data again: no file changes, no duplicate week
    assert {p.name: p.read_bytes() for p in data_dir.glob("*.json") if p.name != "last_refresh.json"} == before


# ---------------------------------------------------------------- simulation
def sim_for(played, n=2000, reg_weeks=11):
    m = model_of(season_raw(played, reg_weeks))
    week = pr.completed_week(m)
    return m, pd.simulate(m, pr.weekly_scores(m, week), week, PAID_2026, n_sims=n)


def test_simulation_is_deterministic_and_probabilities_add_up():
    _m, a = sim_for(6)
    _m, b = sim_for(6)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    for i in range(12):
        assert abs(sum(t["seed_odds"][i] for t in a["teams"]) - 1) < 1e-3
        assert abs(sum(t["draft_odds"][i] for t in a["teams"]) - 1) < 1e-3
    assert abs(sum(t["champion_odds"] for t in a["teams"]) - 1) < 1e-3
    assert abs(sum(t["winners_bracket_odds"] for t in a["teams"]) - 6) < 1e-2


def test_seed_changes_with_input_data():
    assert sim_for(6)[1]["seed"] != sim_for(7)[1]["seed"]


def test_known_final_games_are_not_simulated():
    m, out = sim_for(11, n=500)  # regular season over: seeds are fixed
    assert out["remaining_games"] == 0
    by_id = {t["team_id"]: t for t in out["teams"]}
    for t in range(1, 13):
        assert by_id[t]["seed_odds"][t - 1] == 1.0
        assert by_id[t]["projected_record"]["wins"] == m["teams"][t - 1]["wins"]
    # Every playoff game is final too: the real results decide everything.
    m, out = sim_for(14, n=300)
    by_id = {t["team_id"]: t for t in out["teams"]}
    assert by_id[1]["champion_odds"] == 1.0 and by_id[7]["losers_champion_odds"] == 1.0
    assert all(g["known"] for g in out["most_likely"]["games"])
    # Real playoff results override a simulated favorite: make seed 6 beat seed 3 in round 1.
    raw = season_raw(12)
    g = next(x for x in raw["schedule"] if x["matchupPeriodId"] == 12 and {x["home"]["teamId"], x.get("away", {}).get("teamId")} == {3, 6})
    g["winner"] = "AWAY" if g["away"]["teamId"] == 6 else "HOME"
    m = model_of(raw)
    out = pd.simulate(m, pr.weekly_scores(m, 11), 11, PAID_2026, n_sims=300)
    assert {t["team_id"]: t for t in out["teams"]}[3]["champion_odds"] == 0.0


def test_remaining_regular_season_games_come_from_schedule():
    m, out = sim_for(8, n=200)
    assert out["remaining_games"] == 18  # weeks 9-11, 6 games each


def fixed_decide(a, b, week, gid):
    return a  # the better seed always wins


def test_bracket_byes_reseeding_and_placement_games():
    order = list(range(101, 113))  # team 101 is seed 1 ... 112 is seed 12
    log = []
    winners, losers = pd.run_bracket(order, 15, fixed_decide, log)
    games = {g["id"]: g for g in log}
    played_week1 = {t for g in log if g["week"] == 15 for t in (g["top"], g["bottom"])}
    assert not {101, 102, 107, 108} & played_week1  # byes
    assert (games["W-R1-3v6"]["top"], games["W-R1-3v6"]["bottom"]) == (103, 106)
    assert (games["L-R1-9v12"]["top"], games["L-R1-9v12"]["bottom"]) == (109, 112)
    assert (games["L-R1-10v11"]["top"], games["L-R1-10v11"]["bottom"]) == (110, 111)
    assert games["W-R2-1"]["bottom"] == 104 and games["W-R2-2"]["bottom"] == 103
    assert games["L-R2-7"]["bottom"] == 110 and games["L-R2-8"]["bottom"] == 109
    assert games["W-PLACE-5"]["week"] == 16 and {games["W-PLACE-5"]["top"], games["W-PLACE-5"]["bottom"]} == {105, 106}
    assert games["L-PLACE-5"]["week"] == 16 and {games["L-PLACE-5"]["top"], games["L-PLACE-5"]["bottom"]} == {111, 112}
    assert games["W-PLACE-3"]["week"] == 17 and games["L-PLACE-3"]["week"] == 17
    assert winners == [101, 102, 103, 104, 105, 106]
    assert losers == [107, 108, 109, 110, 111, 112]


def test_losers_reseed_puts_lowest_remaining_seed_against_seven():
    order = list(range(101, 113))

    def upset(a, b, week, gid):
        return b if gid == "L-R1-9v12" else a  # 12 beats 9, 10 beats 11
    log = []
    pd.run_bracket(order, 15, upset, log)
    games = {g["id"]: g for g in log}
    assert games["L-R2-7"]["bottom"] == 112 and games["L-R2-8"]["bottom"] == 110


def test_draft_mapping_and_non_money_rule():
    winners = [1, 2, 3, 4, 5, 6]
    losers = [7, 8, 9, 10, 11, 12]
    assert pd.draft_choices(winners, losers, 2026, PAID_2026) == [7, 8, 9, 10, 11, 12, 5, 6, 4, 3, 2, 1]
    assert pd.draft_choices(winners, losers, 2025, PAID_2026) == [7, 8, 9, 10, 11, 12, 6, 5, 4, 3, 2, 1]
    assert pd.draft_choices(winners, losers, 2026, {"fifth"} | PAID_2026) == [7, 8, 9, 10, 11, 12, 5, 6, 4, 3, 2, 1]


def test_seeding_ties_break_on_points_for():
    m, out = sim_for(11, n=50)
    ids = [t["team_id"] for t in sorted(m["teams"], key=lambda t: t["regular_season_rank"])]
    assert out["most_likely"]["seeds"] == ids
    # Teams 4 and 5 tied on record: the higher points for takes the better seed (as in the standings).
    by_id = {t["team_id"]: t for t in m["teams"]}
    by_id[5]["wins"], by_id[5]["losses"] = by_id[4]["wins"], by_id[4]["losses"]
    by_id[5]["pf"] = by_id[4]["pf"] + 1
    out = pd.simulate(m, pr.weekly_scores(m, 11), 11, PAID_2026, n_sims=50)
    assert out["most_likely"]["seeds"][3:5] == [5, 4]


def test_full_simulation_runs_fast():
    m = model_of(season_raw(5, reg_weeks=14))
    week = pr.completed_week(m)
    start = time.time()
    out = pd.simulate(m, pr.weekly_scores(m, week), week, PAID_2026)
    assert out["simulations"] == 10000
    assert time.time() - start < 30


def test_final_season_shows_results_not_odds():
    m = model_of(season_raw(14))
    m["status"] = "final"
    for t in m["teams"]:
        t["final_rank"] = t["team_id"]
    body = pd.build_predictions(m, {}, 11, PAID_2026, [{"choice": 12, "manager": m["teams"][0]["manager"]}])
    assert body["status"] == "final" and body["teams"] == [] and body["most_likely"] is None
    assert body["final"][0]["final_rank"] == 1 and body["final"][0]["draft_choice"] == 12


def test_power_files_keep_carried_when_current_season_absent():
    carried = {"power_history": {"2026": [{"week": 3, "teams": []}]}, "power_rankings": {"season": 2026, "week": 3},
               "predictions": {"season": 2026}}
    r, h, _poh, p, _ph = pipeline.build_power_files(None, 2026, carried, {})
    assert r == {"season": 2026, "week": 3, "regular_season_final": False, "playoffs": playoff_power.empty()}
    assert h == carried["power_history"] and p == {"season": 2026}
