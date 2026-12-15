"""League-rules brackets (2024 on): Winners 5th place game and the 6-team single-elimination Losers Bracket."""
from fixtures import OWNERS_MAP, game, make_raw
from hof.brackets import build_bracket
from hof.normalize import OwnerMatcher, normalize_season
from hof.pipeline import assign_ranks

LOSERS = "LOSERS_CONSOLATION_LADDER"
WCL = "WINNERS_CONSOLATION_LADDER"


def _flip(g):
    """Swap the scores so the other side wins."""
    g["home"]["totalPoints"], g["away"]["totalPoints"] = g["away"]["totalPoints"], g["home"]["totalPoints"]
    g["winner"] = "AWAY" if g["winner"] == "HOME" else "HOME"
    return g


def _model(year, losers_games=None, extra_winners=(), drop_placement=False):
    """dual6 fixture (11 regular-season weeks, playoffs in weeks 12-14). Lower team id wins every game.
    With `losers_games` the fixture's own Losers games are replaced by those."""
    raw = make_raw(12, 11, 6, "dual6")
    if losers_games is not None:
        raw["schedule"] = [g for g in raw["schedule"] if g["playoffTierType"] != LOSERS] + list(losers_games)
    if drop_placement:  # ESPN never played the 3rd and 5th place pairings
        pairs = [{5, 6}, {9, 10}, {11, 12}]
        raw["schedule"] = [g for g in raw["schedule"] if g["matchupPeriodId"] not in (13, 14)
                           or {g["home"]["teamId"], (g.get("away") or {}).get("teamId")} not in pairs]
    raw["schedule"] += list(extra_winners)
    model, _ = normalize_season(raw, year, OwnerMatcher(OWNERS_MAP), 2026)
    return model


def _round(tree, index):
    return [(m["id"], m["top"] and m["top"]["seed"], m["bottom"] and m["bottom"]["seed"], m["winner_team_id"])
            for m in tree["rounds"][index]["matchups"]]


def test_byes_reseed_and_placement_mapping():
    # 9 beats 12 and 11 beats 10, so 11 is the lowest remaining seed and meets seed 7; 9 meets seed 8.
    games = [game(12, 9, 12, LOSERS), _flip(game(12, 10, 11, LOSERS)),
             game(13, 7, 11, LOSERS), game(13, 8, 9, LOSERS),
             game(14, 7, 8, LOSERS), game(14, 9, 11, LOSERS), game(13, 10, 12, LOSERS)]
    info = build_bracket(_model(2024, games))
    lo = info["bracket"]["losers"]
    assert [s["seed"] for s in lo["seeds"]] == [7, 8, 9, 10, 11, 12]
    assert [s["bye"] for s in lo["seeds"]] == [True, True, False, False, False, False]
    r1 = lo["rounds"][0]["matchups"]
    assert [m.get("bye", False) for m in r1] == [True, False, False, True]
    assert [m["top"]["seed"] for m in r1] == [7, 10, 9, 8]  # the 10 v 11 game feeds seed 7's game
    assert _round(lo, 1) == [("L-R2-M1", 7, 11, 7), ("L-R2-M2", 8, 9, 8)]
    assert _round(lo, 2) == [("L-R3-M1", 7, 8, 7)]
    third, fifth = lo["placement_games"]
    assert (third["label"], third["overall_places"], third["winner_team_id"]) == ("3rd place game", [9, 10], 9)
    assert (fifth["label"], fifth["overall_places"], fifth["winner_team_id"]) == ("5th place game", [11, 12], 10)
    assert {p["team_id"]: (p["place"], p["overall_place"]) for p in lo["placements"]} == {
        7: (1, 7), 8: (2, 8), 9: (3, 9), 11: (4, 10), 10: (5, 11), 12: (6, 12)}
    assert lo["notes"] == [] and not any("Losers" in n for n in info["notes"])
    assert r1[1]["top"]["score"] is not None and r1[1]["bottom"]["score"] is not None  # real ESPN scores


def test_reseed_uses_the_highest_seed_number():
    # 12 beats 9 and 10 beats 11: 12 is the lowest remaining seed and plays seed 7.
    games = [_flip(game(12, 9, 12, LOSERS)), game(12, 10, 11, LOSERS),
             game(13, 7, 12, LOSERS), game(13, 8, 10, LOSERS)]
    lo = build_bracket(_model(2024, games))["bracket"]["losers"]
    assert _round(lo, 1) == [("L-R2-M1", 7, 12, 7), ("L-R2-M2", 8, 10, 8)]
    assert [m["top"]["seed"] for m in lo["rounds"][0]["matchups"]] == [7, 9, 10, 8]  # 9 v 12 feeds seed 7


def test_unfinished_rounds_are_empty_not_invented():
    lo = build_bracket(_model(2024, [game(12, 9, 12, LOSERS)]))["bracket"]["losers"]
    assert _round(lo, 1) == [("L-R2-M1", 7, None, None), ("L-R2-M2", 8, None, None)]


def test_non_matching_espn_games_are_flagged_not_invented():
    info = build_bracket(_model(2024, drop_placement=True))
    lo = info["bracket"]["losers"]
    third, fifth = lo["placement_games"]
    for g in (third, fifth):
        assert g["no_espn_game"] is True and g["winner_team_id"] is None
        assert g["top"]["score"] is None and g["bottom"]["score"] is None
    assert any("no matching ESPN game" in n and "3rd place game" in n for n in lo["notes"])
    assert any("5th place game" in n for n in lo["notes"])
    assert info["notes"] and all(n.startswith("2024: ") for n in info["notes"])
    # Placements stay complete: unplayed pairs fall back to ESPN's own final rank.
    assert {p["place"]: p["team_id"] for p in lo["placements"]} == {1: 7, 2: 8, 3: 9, 4: 10, 5: 11, 6: 12}


def test_game_in_the_wrong_week_does_not_match():
    games = [game(13, 9, 12, LOSERS), game(12, 10, 11, LOSERS)]
    lo = build_bracket(_model(2024, games))["bracket"]["losers"]
    g912 = next(m for m in lo["rounds"][0]["matchups"] if m["id"] == "L-R1-9v12")
    assert g912["no_espn_game"] is True and g912["top"]["score"] is None


def test_losers_fifth_place_game_uses_the_first_week_of_the_pair():
    games = [game(12, 9, 12, LOSERS), game(12, 10, 11, LOSERS), game(13, 7, 10, LOSERS),
             game(13, 8, 9, LOSERS), game(14, 7, 8, LOSERS), game(14, 9, 10, LOSERS),
             _flip(game(13, 11, 12, LOSERS)),  # week 1 of the pair: 12 wins and counts
             game(14, 11, 12, LOSERS)]         # week 2: 11 wins and is meaningless
    lo = build_bracket(_model(2024, games, drop_placement=False))["bracket"]["losers"]
    g = next(m for m in lo["placement_games"] if m["id"] == "L-PLACE-5")
    assert (g["week"], g["winner_team_id"], g["no_espn_game"]) == (13, 12, False)
    assert {p["place"]: p["team_id"] for p in lo["placements"]}[5] == 12


def test_winners_fifth_place_game_uses_the_first_week_of_the_pair():
    first = _flip(game(13, 5, 6, WCL))  # ESPN plays the pair for two weeks; 6 wins week 1, which counts
    second = game(14, 5, 6, WCL)        # 5 wins week 2, which is meaningless
    info = build_bracket(_model(2024, None, [first, second], drop_placement=True))
    w = info["bracket"]["winners"]
    (g,) = w["placement_games"]
    assert (g["id"], g["label"], g["overall_places"], g["week"]) == ("W-PLACE-5", "5th place game", [5, 6], 13)
    assert (g["top"]["seed"], g["bottom"]["seed"], g["winner_team_id"]) == (5, 6, 6)
    assert g["top"]["score"] is not None and not g["no_espn_game"]
    places = {p["place"]: p["team_id"] for p in w["placements"]}
    assert places[5] == 6 and places[6] == 5
    order = info["bracket"]["draft_order_next"]  # standard mapping before 2026: 6th picks 7th, 5th picks 8th
    assert [order[6]["manager"], order[7]["manager"]] == ["team-5", "team-6"]
    assert [s["bye"] for s in w["seeds"]] == [True, True, False, False, False, False]
    assert [p["overall_place"] for p in w["placements"]] == [1, 2, 3, 4, 5, 6]


def test_winners_fifth_place_game_without_espn_match_is_flagged():
    w = build_bracket(_model(2024, drop_placement=True))["bracket"]["winners"]
    (g,) = w["placement_games"]
    assert g["no_espn_game"] is True and g["top"]["score"] is None
    assert any("5th place game" in n for n in w["notes"])


def test_rules_do_not_apply_before_2024():
    lo = build_bracket(_model(2023))["bracket"]["losers"]
    assert "placement_games" not in lo and "notes" not in lo
    assert not any(m.get("bye") for m in lo["rounds"][0]["matchups"])
    assert all("overall_place" not in p for p in lo["placements"])


def test_rule_based_losers_feed_draft_order_and_ranks():
    games = [game(12, 9, 12, LOSERS), game(12, 10, 11, LOSERS), game(13, 7, 10, LOSERS),
             game(13, 8, 9, LOSERS), game(14, 7, 8, LOSERS), game(14, 9, 10, LOSERS),
             game(13, 11, 12, LOSERS)]
    m = _model(2024, games)
    info = build_bracket(m)
    managers = [c["manager"] for c in info["bracket"]["draft_order_next"]]
    assert managers[:6] == ["team-7", "team-8", "team-9", "team-10", "team-11", "team-12"]  # Losers 1st-6th
    assert managers[6:9] == ["team-6", "team-5", "team-4"]  # Winners 6th, 5th, 4th
    assign_ranks(m, info)
    assert [t["losers_bracket_rank"] for t in m["teams"] if t["team_id"] >= 7] == [1, 2, 3, 4, 5, 6]
    assert {t["team_id"]: t["final_rank"] for t in m["teams"]}[12] == 12  # last place is Losers 6th


WB = "WINNERS_BRACKET"


def _playoffs_so_far(year, playoff_games):
    """dual6 fixture whose ESPN schedule has only the playoff games listed (ESPN adds rounds as they come)."""
    raw = make_raw(12, 11, 6, "dual6")
    raw["schedule"] = [g for g in raw["schedule"] if g["matchupPeriodId"] <= 11] + list(playoff_games)
    model, _ = normalize_season(raw, year, OwnerMatcher(OWNERS_MAP), 2026)
    return model


def _round_one(decided):
    return [game(12, 3, 6, WB, decided), game(12, 4, 5, WB, decided),
            game(12, 1, None, WB), game(12, 2, None, WB),
            game(12, 9, 12, LOSERS, decided), game(12, 10, 11, LOSERS, decided)]


def test_in_progress_winners_before_round_one_shows_the_whole_bracket():
    # Regression: with only round 1 on ESPN, 3 v 6 was taken as the "Final" and 4 v 5 was dropped.
    model = _playoffs_so_far(2026, _round_one(False))
    assert model["status"] == "in_progress"
    info = build_bracket(model)
    w = info["bracket"]["winners"]
    assert [r["name"] for r in w["rounds"]] == ["Quarterfinal", "Semifinal", "Final"]
    assert [m.get("bye", False) for m in w["rounds"][0]["matchups"]] == [True, False, False, True]
    assert _round(w, 0) == [("W-R1-BYE1", 1, None, None), ("W-R1-M1", 3, 6, None),
                            ("W-R1-M2", 4, 5, None), ("W-R1-BYE2", 2, None, None)]
    assert [m["week"] for m in w["rounds"][0]["matchups"]] == [None, 12, 12, None]
    assert _round(w, 1) == [("W-R2-M1", 1, None, None), ("W-R2-M2", 2, None, None)]
    assert _round(w, 2) == [("W-R3-M1", None, None, None)]
    third, fifth = w["placement_games"]
    assert (third["label"], third["overall_places"], third["week"], third["top"]) == ("3rd place game", [3, 4], 14, None)
    assert (fifth["label"], fifth["overall_places"], fifth["week"], fifth["top"]) == ("5th place game", [5, 6], 13, None)
    for m in w["rounds"][0]["matchups"][1:3]:
        assert m["top"]["score"] is None and m["bottom"]["score"] is None and not m["no_espn_game"]
    assert [s["bye"] for s in w["seeds"]] == [True, True, False, False, False, False]
    assert w["placements"] == [] and w["notes"] == [] and info["notes"] == []
    assert info["bracket"]["draft_order_next"] is None
    assert [r["name"] for r in info["bracket"]["losers"]["rounds"]] == ["Round 1", "Semifinal", "Final"]


def test_in_progress_round_one_shows_live_scores():
    games = _round_one(False)
    games[0]["home"]["totalPointsLive"], games[0]["away"]["totalPointsLive"] = 61.5, 48.25
    w = build_bracket(_playoffs_so_far(2026, games))["bracket"]["winners"]
    g36 = w["rounds"][0]["matchups"][1]
    assert (g36["top"]["score"], g36["bottom"]["score"], g36["winner_team_id"]) == (61.5, 48.25, None)


def test_in_progress_winners_mid_playoffs_reseeds_and_fills_known_games():
    # Round 1 is final (3 beats 6, 5 beats 4); ESPN has the semifinals and the 5th place pair, undecided.
    games = _round_one(True)
    games[1] = _flip(games[1])
    games += [game(13, 1, 5, WB, False), game(13, 2, 3, WB, False), game(13, 4, 6, WCL, False),
              game(14, 4, 6, WCL, False)]
    info = build_bracket(_playoffs_so_far(2026, games))
    w = info["bracket"]["winners"]
    # 5 is the lowest remaining seed and meets seed 1, so the 4 v 5 game is drawn first.
    assert _round(w, 0) == [("W-R1-BYE1", 1, None, None), ("W-R1-M2", 4, 5, 5),
                            ("W-R1-M1", 3, 6, 3), ("W-R1-BYE2", 2, None, None)]
    assert _round(w, 1) == [("W-R2-M1", 1, 5, None), ("W-R2-M2", 2, 3, None)]
    assert _round(w, 2) == [("W-R3-M1", None, None, None)]
    third, fifth = w["placement_games"]
    assert third["top"] is None and third["bottom"] is None
    assert (fifth["week"], fifth["top"]["seed"], fifth["bottom"]["seed"], fifth["no_espn_game"]) == (13, 4, 6, False)
    assert fifth["top"]["score"] is None and fifth["winner_team_id"] is None
    assert w["rounds"][0]["matchups"][1]["top"]["score"] is not None
    assert w["placements"] == [] and info["notes"] == []
