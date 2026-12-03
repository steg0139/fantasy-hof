from hof.weekly_awards import build_weekly_awards


def team(tid):
    return {"team_id": tid, "manager": "m%d" % tid, "team_name": "T%d" % tid}


def game(week, home, away, hs, as_, playoff=False, hp=None, ap=None):
    winner = "HOME" if hs > as_ else "AWAY" if as_ > hs else "TIE"
    return {"week": week, "home": home, "away": away, "home_score": hs, "away_score": as_,
            "winner": winner, "is_playoff": playoff, "home_periods": hp or {}, "away_periods": ap or {}}


def run(games, teams=6):
    s = {"year": 2024, "status": "final", "teams": [team(i) for i in range(1, teams + 1)], "games": games}
    return {w["week"]: w for w in build_weekly_awards({2024: s})["2024"]["weeks"]}


def names(entries):
    return [e["manager"] for e in entries]


def test_six_awards_for_a_simple_week():
    wk = run([game(1, 1, 2, 120, 100), game(1, 3, 4, 90, 60), game(1, 5, 6, 80, 79)])[1]["awards"]
    assert names(wk["high_score"]) == ["m1"] and wk["high_score"][0]["score"] == 120
    assert names(wk["low_score"]) == ["m4"]
    assert names(wk["biggest_blowout"]) == ["m3"]  # margin 30 vs 20 and 1
    assert names(wk["closest_game"]) == ["m5"]
    assert names(wk["most_points_in_loss"]) == ["m2"]  # loser with 100
    assert names(wk["fewest_points_in_win"]) == ["m5"]  # winner with 80


def test_ties_return_every_tied_entry():
    wk = run([game(1, 1, 2, 100, 50), game(1, 3, 4, 100, 50), game(1, 5, 6, 70, 60)])[1]["awards"]
    assert names(wk["high_score"]) == ["m1", "m3"]
    assert names(wk["low_score"]) == ["m2", "m4"]
    assert names(wk["biggest_blowout"]) == ["m1", "m3"]
    assert names(wk["most_points_in_loss"]) == ["m6"]


def test_tied_game_has_no_winner_or_loser_but_still_scores():
    wk = run([game(1, 1, 2, 90, 90), game(1, 3, 4, 70, 60)])[1]["awards"]
    assert names(wk["high_score"]) == ["m1", "m2"]
    assert names(wk["closest_game"]) == ["m3"]
    assert names(wk["biggest_blowout"]) == ["m3"]


def test_two_week_playoff_game_counts_each_period_for_scores_and_totals_for_games():
    # One matchup spanning weeks 15 and 16: totals 230 vs 190, periods 100/130 and 90/100.
    g = game(15, 1, 2, 230, 190, playoff=True, hp={15: 100.0, 16: 130.0}, ap={15: 90.0, 16: 100.0})
    weeks = run([g, game(16, 3, 4, 110, 105, playoff=True)])
    assert names(weeks[15]["awards"]["high_score"]) == ["m1"]
    assert weeks[15]["awards"]["high_score"][0]["score"] == 100
    assert names(weeks[16]["awards"]["high_score"]) == ["m1"]  # 130 beats 110
    assert weeks[16]["awards"]["high_score"][0]["score"] == 130
    assert names(weeks[16]["awards"]["low_score"]) == ["m2"]  # period score 100 beats m4's 105 for lowest
    assert weeks[15]["awards"]["biggest_blowout"][0]["score"] == 230  # matchup total, under its own week
    assert weeks[15]["is_playoff"] and weeks[16]["is_playoff"]


def test_single_bye_is_ignored():
    games = [game(1, 1, 2, 100, 80), {"week": 1, "home": 3, "away": None, "home_score": 0.0, "away_score": 0.0,
                                      "winner": "UNDECIDED", "is_playoff": True, "home_periods": {},
                                      "away_periods": {}}]
    wk = run(games)[1]["awards"]
    assert names(wk["high_score"]) == ["m1"] and names(wk["low_score"]) == ["m2"]


def test_undecided_week_is_absent():
    g = game(2, 1, 2, 0.0, 0.0)
    g["winner"] = "UNDECIDED"
    assert sorted(run([game(1, 1, 2, 90, 80), g])) == [1]
