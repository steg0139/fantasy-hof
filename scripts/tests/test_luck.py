from hof.luck import build_luck, season_luck


def team(tid, manager=None):
    return {"team_id": tid, "manager": manager or "m%d" % tid, "team_name": "T%d" % tid}


def game(week, home, away, hs, as_, playoff=False):
    winner = "HOME" if hs > as_ else "AWAY" if as_ > hs else "TIE"
    return {"week": week, "home": home, "away": away, "home_score": hs, "away_score": as_,
            "winner": winner, "is_playoff": playoff, "home_periods": {}, "away_periods": {}}


def season(games, teams=4, year=2024, status="final"):
    return {"year": year, "status": status, "teams": [team(i) for i in range(1, teams + 1)], "games": games}


def test_hand_computed_four_team_example():
    # Week 1 scores: t1 100, t2 90, t3 80, t4 70. Pairings 1v4 and 2v3: t1 and t2 win.
    # All-play expected wins (of 3 opponents): t1 3/3=1, t2 2/3, t3 1/3, t4 0.
    # Week 2 pairings 1v2 and 3v4 with scores 50-60, 70-70 (tie): t2 beats t1.
    # All-play: t3 and t4 tie at 70 -> t3 2.5/3? t3: beats t2? no. t2=60 t1=50 t3=70 t4=70.
    # t3 beats t1,t2 and ties t4 = 2.5; t4 same = 2.5; t2 beats t1 = 1; t1 = 0.
    games = [game(1, 1, 4, 100, 70), game(1, 2, 3, 90, 80),
             game(2, 1, 2, 50, 60), game(2, 3, 4, 70, 70)]
    rows = {r["team_id"]: r for r in season_luck(season(games))}
    assert rows[1]["actual_wins"] == 1.0 and rows[1]["expected_wins"] == 1.0 and rows[1]["luck"] == 0.0
    assert rows[2]["actual_wins"] == 2.0 and abs(rows[2]["expected_wins"] - (2 / 3 + 1 / 3)) < 1e-3
    assert rows[2]["luck"] == 1.0
    assert rows[3]["actual_wins"] == 0.5 and abs(rows[3]["expected_wins"] - (1 / 3 + 2.5 / 3)) < 1e-3
    assert abs(rows[3]["luck"] - (0.5 - 3.5 / 3)) < 1e-3
    assert rows[4]["actual_wins"] == 0.5 and abs(rows[4]["expected_wins"] - 2.5 / 3) < 1e-3
    assert abs(sum(r["luck"] for r in rows.values())) < 0.01


def test_all_tied_week_expects_half_a_win_each():
    rows = season_luck(season([game(1, 1, 2, 50, 50), game(1, 3, 4, 50, 50)]))
    assert all(r["expected_wins"] == 1.5 / 3 * 1.0 * 1 and r["luck"] == 0.0 for r in rows)


def test_bye_weeks_change_the_opponent_count_and_playoffs_are_ignored():
    # Week 1: three teams play (t3 on a bye is just absent); luck still nets to zero.
    games = [game(1, 1, 2, 100, 60), game(2, 1, 3, 70, 90), game(2, 2, 4, 10, 20),
             game(3, 1, 2, 999, 0, playoff=True)]
    rows = season_luck(season(games))
    by = {r["team_id"]: r for r in rows}
    assert by[1]["games"] == 2 and by[3]["games"] == 1  # playoff game not counted
    assert abs(sum(r["luck"] for r in rows)) < 0.01
    assert abs(by[1]["expected_wins"] - (1.0 + 2 / 3)) < 1e-3  # beats 1 of 1 in week 1, 2 of 3 in week 2


def test_unplayed_games_are_skipped():
    g = game(2, 1, 2, 0.0, 0.0)
    g["winner"] = "UNDECIDED"
    rows = season_luck(season([game(1, 1, 2, 80, 70), game(1, 3, 4, 60, 65), g]))
    assert {r["games"] for r in rows} == {1}


def test_luck_sums_to_zero_and_picks_extremes_from_final_seasons_only():
    s1 = season([game(1, 1, 2, 100, 50), game(1, 3, 4, 60, 70), game(2, 1, 3, 40, 90), game(2, 2, 4, 80, 20)],
                year=2023)
    s2 = season([game(1, 1, 2, 10, 50)], year=2024, status="in_progress")
    out = build_luck({2023: s1, 2024: s2})
    assert abs(sum(r["luck"] for r in out["seasons"]["2023"]["teams"])) < 0.01
    assert abs(sum(r["luck"] for r in out["seasons"]["2024"]["teams"])) < 0.01
    assert out["luckiest"]["year"] == 2023 and out["unluckiest"]["year"] == 2023
    assert out["luckiest"]["luck"] >= out["unluckiest"]["luck"]


def test_all_time_merges_a_manager_across_seasons():
    mk = lambda year: season([game(1, 1, 2, 100, 60)], teams=2, year=year)  # noqa: E731
    s_a, s_b = mk(2022), mk(2023)
    s_b["teams"][0]["manager"] = "m2"
    s_b["teams"][1]["manager"] = "m1"  # manager m1 now plays the team that loses
    out = build_luck({2022: s_a, 2023: s_b})
    by = {r["manager"]: r for r in out["all_time"]}
    assert by["m1"]["seasons"] == 2 and by["m1"]["games"] == 2 and by["m1"]["actual_wins"] == 1.0
    assert by["m1"]["expected_wins"] == 1.0 and by["m1"]["luck"] == 0.0
    assert by["m2"]["luck"] == 0.0


def test_unmapped_owners_stay_out_of_all_time():
    s = season([game(1, 1, 2, 100, 60)], teams=2)
    s["teams"][1]["manager"] = "unmapped-x"
    out = build_luck({2024: s})
    assert [r["manager"] for r in out["all_time"]] == ["m1"]
