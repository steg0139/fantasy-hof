from hof.head_to_head import MIN_GAMES_RIVALRY, build_head_to_head


def game(week, home, away, hs, as_, playoff=False, decided=True):
    winner = ("HOME" if hs > as_ else "AWAY" if as_ > hs else "TIE") if decided else "UNDECIDED"
    return {"week": week, "home": home, "away": away, "home_score": hs, "away_score": as_,
            "winner": winner, "is_playoff": playoff, "home_periods": {}, "away_periods": {}}


def season(games, managers):
    return {"status": "final", "games": games,
            "teams": [{"team_id": i + 1, "manager": m, "team_name": "T"} for i, m in enumerate(managers)]}


def rep(n, home, away, hs, as_, start=1):
    return [game(start + i, home, away, hs, as_) for i in range(n)]


def test_threshold_four_games_is_not_enough_but_five_is():
    two = build_head_to_head({2024: season(rep(MIN_GAMES_RIVALRY - 1, 1, 2, 10, 5), ["a", "b"])})
    assert two["managers"]["a"]["favorite_victim"] is None and two["managers"]["a"]["nemesis"] is None
    three = build_head_to_head({2024: season(rep(MIN_GAMES_RIVALRY, 1, 2, 10, 5), ["a", "b"])})
    assert three["managers"]["a"]["favorite_victim"]["opponent"] == "b"
    assert three["managers"]["b"]["nemesis"]["opponent"] == "a"
    assert three["managers"]["b"]["nemesis"]["win_pct"] == 0.0


def test_ties_count_half_and_undecided_games_and_byes_are_skipped():
    games = [game(1, 1, 2, 5, 5), game(2, 1, 2, 9, 3), game(3, 1, 2, 3, 9),
             game(4, 1, 2, 1, 0, decided=False), game(5, 1, None, 9, 0)]
    out = build_head_to_head({2024: season(games, ["a", "b"])})
    line = out["managers"]["a"]["opponents"][0]
    assert (line["games"], line["wins"], line["losses"], line["ties"], line["win_pct"]) == (3, 1, 1, 1, 0.5)


def test_playoff_games_count_and_scores_are_summed():
    games = rep(2, 1, 2, 10, 5) + [game(15, 2, 1, 7, 20, playoff=True)]
    line = build_head_to_head({2024: season(games, ["a", "b"])})["managers"]["a"]["opponents"][0]
    assert (line["games"], line["wins"], line["pf"], line["pa"]) == (3, 3, 40.0, 17.0)


def test_nemesis_and_victim_tie_break_by_more_games_then_slug():
    # a vs b: 5 games 5-0. a vs c: 6 games 6-0. a vs d: 6 games 6-0. Victim: most games, then slug -> c.
    games = (rep(5, 1, 2, 9, 1) + rep(6, 1, 3, 9, 1, start=6) + rep(6, 1, 4, 9, 1, start=12))
    out = build_head_to_head({2024: season(games, ["a", "b", "c", "d"])})
    assert out["managers"]["a"]["favorite_victim"]["opponent"] == "c"
    # c, d and b all have a 0-n record against a; with equal pct c and d (6 games) each have one opponent.
    assert out["managers"]["b"]["nemesis"]["opponent"] == "a"


def test_merged_owners_and_two_accounts_count_as_one_manager_across_seasons():
    # Season 1: team 1 (Kathleen, mapped to tg) and season 2: team 1 (Thomas George) face "x" five times total.
    s1 = season(rep(3, 1, 2, 10, 5), ["tg", "x"])
    s2 = season(rep(2, 1, 2, 10, 5), ["tg", "x"])
    out = build_head_to_head({2023: s1, 2024: s2})
    assert out["managers"]["tg"]["opponents"][0]["games"] == 5
    assert out["managers"]["tg"]["favorite_victim"]["opponent"] == "x"


def test_unmapped_and_self_games_are_skipped():
    games = rep(5, 1, 2, 9, 1) + rep(5, 1, 3, 9, 1, start=6)
    s = season(games, ["a", "unmapped-77", "a"])
    out = build_head_to_head({2024: s})
    assert out["managers"] == {}
