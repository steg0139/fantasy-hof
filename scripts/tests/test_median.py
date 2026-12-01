from fixtures import OWNERS_MAP, make_raw
from hof.median import all_time_from, median_season, median_seasons_out, week_credits
from hof.normalize import OwnerMatcher, normalize_season


def test_week_credits_top_half_wins():
    credits = week_credits({1: 100.0, 2: 90.0, 3: 80.0, 4: 70.0})
    assert credits == {1: 1.0, 2: 1.0, 3: 0.0, 4: 0.0}


def test_week_credits_tie_at_cutoff_splits_half():
    credits = week_credits({1: 100.0, 2: 90.0, 3: 90.0, 4: 70.0})
    assert credits == {1: 1.0, 2: 0.5, 3: 0.5, 4: 0.0}
    assert sum(credits.values()) == 2  # exactly half of the teams get the extra win


def test_week_credits_all_tied():
    credits = week_credits({1: 50.0, 2: 50.0, 3: 50.0, 4: 50.0})
    assert all(abs(v - 0.5) < 1e-9 for v in credits.values())


def _season(playoffs="none", n=10, reg=9, k=8):
    raw = make_raw(n, reg, k, playoffs)
    model, _ = normalize_season(raw, 2021, OwnerMatcher(OWNERS_MAP), 2026)
    return model


def test_median_season_adds_per_week_credit():
    season = _season()
    rows = {r["team_id"]: r for r in median_season(season)}
    # team 1 is always in the top half: actual wins 9 plus 9 extra
    assert rows[1]["aw"] == 9 and rows[1]["mw"] == 18 and rows[1]["ml"] == 0
    # team 10 is always in the bottom half: no wins either way
    assert rows[10]["aw"] == 0 and rows[10]["mw"] == 0 and rows[10]["ml"] == 18
    assert [rows[i]["mrank"] for i in range(1, 11)] == list(range(1, 11))


def test_playoff_shift_uses_season_playoff_count():
    season = _season()
    # make team 6 a late riser by flipping its median credit through a high score in every week
    for g in season["games"]:
        if g["home"] == 6:
            g["home_score"] = 500.0
        if g["away"] == 6:
            g["away_score"] = 500.0
    season["playoff_team_count"] = 6
    # Actual record counts as-is (team 6 stays at its original rank 6), so no shift expected
    out = median_seasons_out({2021: season})["2021"]["teams"]
    row = [t for t in out if t["team_id"] == 6][0]
    assert row["median"]["rank"] == 5 and row["actual"]["rank"] == 6  # 4 actual wins + 9 extra = 13
    assert row["rank_change"] == 1
    assert row["playoff_shift"] == "none"  # inside the top 6 under both systems
    # with K = 5 team 6 would only make it under the median system
    season["playoff_team_count"] = 5
    out = median_seasons_out({2021: season})["2021"]["teams"]
    row = [t for t in out if t["team_id"] == 6][0]
    assert row["playoff_shift"] == "gained"


def test_all_time_leaderboard():
    out = median_seasons_out({2021: _season()})
    all_time, totals = all_time_from(out)
    assert totals["alpha-a"]["mw"] == 18
    top = all_time[0]
    assert top["manager"] == "alpha-a" and top["median_win_pct"] == 1.0
