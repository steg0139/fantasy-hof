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


def _league():
    # Only a and b play in 2024. a vs old: 6-0, a vs c: 0-5, a vs b: 2-3 (2-0 in 2023, 0-3 in 2024).
    s23 = season(rep(6, 1, 4, 9, 1) + rep(5, 3, 1, 9, 1, start=7) + rep(2, 1, 2, 9, 1, start=12),
                 ["a", "b", "c", "old"])
    s24 = season(rep(3, 2, 1, 9, 1), ["a", "b"])
    return {2023: s23, 2024: s24}


def test_active_manager_picks_only_from_current_members_but_table_keeps_everyone():
    a = build_head_to_head(_league(), None, 2024)["managers"]["a"]
    assert a["rival_pool"] == "current_members"
    # old (6-0) and c (0-5) are former members, so b at 2-3 is both nemesis and favorite victim.
    assert a["nemesis"]["opponent"] == "b" and a["favorite_victim"]["opponent"] == "b"
    assert (a["nemesis"]["wins"], a["nemesis"]["losses"], a["nemesis"]["games"]) == (2, 3, 5)
    assert {r["opponent"] for r in a["opponents"]} == {"b", "c", "old"}


def test_former_manager_keeps_picking_from_every_opponent():
    out = build_head_to_head(_league(), None, 2024)["managers"]
    assert out["old"]["rival_pool"] == "all" and out["old"]["nemesis"]["opponent"] == "a"
    assert out["c"]["rival_pool"] == "all" and out["c"]["favorite_victim"]["opponent"] == "a"


def test_active_manager_whose_only_rival_is_a_former_member_has_none():
    seasons = {2023: season(rep(5, 1, 2, 9, 1), ["a", "old"]), 2024: season([], ["a", "b"])}
    a = build_head_to_head(seasons, None, 2024)["managers"]["a"]
    assert a["nemesis"] is None and a["favorite_victim"] is None
    assert [r["opponent"] for r in a["opponents"]] == ["old"]


def test_rollover_recomputes_active_members_from_the_current_season():
    league = _league()
    # In 2023 everyone is active: old is a's victim and c the nemesis.
    pre = build_head_to_head({2023: league[2023]}, None, 2023)["managers"]["a"]
    assert pre["favorite_victim"]["opponent"] == "old" and pre["nemesis"]["opponent"] == "c"
    # In 2025 old and c return and b is gone, so b drops out and old and c are candidates again.
    league[2025] = season([], ["a", "old", "c"])
    post = build_head_to_head(league, None, 2025)["managers"]["a"]
    assert post["favorite_victim"]["opponent"] == "old" and post["nemesis"]["opponent"] == "c"
    # A current year with no season yet makes nobody active, so the former-manager rule applies.
    none = build_head_to_head(league, None, 2026)["managers"]["a"]
    assert none["rival_pool"] == "all" and none["favorite_victim"]["opponent"] == "old"


def test_qualifying_filter_still_applies_for_active_managers():
    # b is active but not qualifying, so the active manager a falls back to nothing (old is former).
    a = build_head_to_head(_league(), {"a", "c", "old"}, 2024)["managers"]["a"]
    assert a["nemesis"] is None and a["favorite_victim"] is None
