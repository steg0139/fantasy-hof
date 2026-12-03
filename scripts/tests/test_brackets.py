from fixtures import OWNERS_MAP, make_raw
from hof.brackets import apply_draft_override, build_bracket, detect_format
from hof.normalize import OwnerMatcher, normalize_season
from hof.pipeline import assign_ranks


def _model(year, n, reg, k, kind):
    raw = make_raw(n, reg, k, kind)
    model, _ = normalize_season(raw, year, OwnerMatcher(OWNERS_MAP), 2026)
    return model


def _places(tree):
    return {p["place"]: p["team_id"] for p in tree["placements"]}


def test_detect_single8():
    m = _model(2018, 8, 7, 8, "single8")
    info = build_bracket(m)
    assert info["bracket"]["format"] == "single8"
    assert info["bracket"]["losers"] is None
    assert info["bracket"]["draft_order_next"] is None  # computed order is dual6 only


def test_single8_rounds_and_placements():
    m = _model(2018, 8, 7, 8, "single8")
    w = build_bracket(m)["bracket"]["winners"]
    assert [r["name"] for r in w["rounds"]] == ["Quarterfinal", "Semifinal", "Final"]
    assert [len(r["matchups"]) for r in w["rounds"]] == [4, 2, 1]
    first = w["rounds"][0]["matchups"][0]
    assert (first["top"]["seed"], first["bottom"]["seed"]) == (1, 8)  # fed into the first semifinal
    assert first["winner_team_id"] == 1
    assert _places(w) == {1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8}


def test_detect_dual6_with_byes_and_losers_bracket():
    m = _model(2024, 12, 11, 6, "dual6")
    info = build_bracket(m)
    b = info["bracket"]
    assert b["format"] == "dual6"
    w, lo = b["winners"], b["losers"]
    assert [len(r["matchups"]) for r in w["rounds"]] == [2, 2, 1]
    round2_teams = {t["team_id"] for mu in w["rounds"][1]["matchups"] for t in (mu["top"], mu["bottom"])}
    round1_teams = {t["team_id"] for mu in w["rounds"][0]["matchups"] for t in (mu["top"], mu["bottom"])}
    assert {1, 2} <= round2_teams and not {1, 2} & round1_teams  # byes appear from round 2
    assert _places(w) == {1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6}
    assert _places(lo) == {1: 7, 2: 8, 3: 9, 4: 10, 5: 11, 6: 12}
    assert info["winner_teams"] == {1, 2, 3, 4, 5, 6}


def test_dual6_draft_order_computed_from_brackets():
    m = _model(2024, 12, 11, 6, "dual6")
    order = build_bracket(m)["bracket"]["draft_order_next"]
    managers = [c["manager"] for c in order]
    # choices 1-6 Losers 1st-6th (teams 7..12), 7 Winners 6th ... 12 Champion (team 1)
    assert managers == ["team-7", "team-8", "team-9", "team-10", "team-11", "team-12",
                        "team-6", "team-5", "team-4", "team-3", "bravo-b", "alpha-a"]
    assert not any(c["confirmed"] for c in order)


def test_standard_draft_mapping_before_2026():
    for year in (2024, 2025):
        order = build_bracket(_model(year, 12, 11, 6, "dual6"))["bracket"]["draft_order_next"]
        assert [order[6]["manager"], order[7]["manager"]] == ["team-6", "team-5"]  # Winners 6th, then 5th
        assert order[6]["source"] == "winners_6th" and order[7]["source"] == "winners_5th"


def test_non_money_5th_6th_game_winner_picks_7th_from_2026():
    paid = {"first", "second", "third", "regular_season_first", "highest_week"}
    order = build_bracket(_model(2026, 12, 11, 6, "dual6"), None, paid)["bracket"]["draft_order_next"]
    assert [c["manager"] for c in order[:6]] == ["team-7", "team-8", "team-9", "team-10", "team-11", "team-12"]
    # the game winner (Winners 5th, team-5) picks 7th, the loser (team-6) 8th
    assert [order[6]["manager"], order[7]["manager"]] == ["team-5", "team-6"]
    assert order[6]["source"] == "winners_5th_6th_game_winner"
    assert order[8]["manager"] == "team-4"  # money games keep the standard order


def test_paid_5th_place_keeps_standard_order_in_2026(monkeypatch):
    # No payout category pays place 5 or 6 today; if one did, the game would be for money.
    import hof.brackets as hb
    monkeypatch.setitem(hb.PAID_WINNERS_PLACES, "fifth", (5,))
    order = build_bracket(_model(2026, 12, 11, 6, "dual6"), None, {"fifth"})["bracket"]["draft_order_next"]
    assert [order[6]["manager"], order[7]["manager"]] == ["team-6", "team-5"]


def test_draft_order_not_computed_before_2024():
    m = _model(2023, 12, 11, 6, "dual6")
    assert build_bracket(m)["bracket"]["draft_order_next"] is None


def test_override_wins_and_is_confirmed():
    m = _model(2024, 12, 11, 6, "dual6")
    override = [{"choice": 1, "manager": "alpha-a", "note": ""}, {"choice": 9, "manager": None, "note": "TBD"}]
    order = build_bracket(m, override)["bracket"]["draft_order_next"]
    assert order[0] == {"choice": 1, "manager": "alpha-a", "source": "override", "confirmed": True}
    assert order[8]["manager"] == "team-4" and order[8]["confirmed"] is False  # null override keeps computed


def test_partial_override_without_computed_order():
    out = apply_draft_override(None, [{"choice": 1, "manager": "john-i", "note": ""},
                                      {"choice": 12, "manager": "aidan", "note": ""}], 12)
    assert len(out) == 12
    assert out[0]["manager"] == "john-i" and out[11]["confirmed"] is True
    assert out[5] == {"choice": 6, "manager": None, "source": "unresolved", "confirmed": False}


def test_no_playoff_games_is_none():
    m = _model(2020, 10, 9, 8, "none")
    info = build_bracket(m)
    assert info["bracket"]["format"] == "none"
    assert info["bracket"]["winners"] is None and info["winner_teams"] == set()


def test_unrecognized_shape_is_none_with_note():
    m = _model(2018, 8, 7, 8, "single8")
    m["games"] = [g for g in m["games"] if not (g["tier"] == "WINNERS_BRACKET" and g["week"] == 8 and g["home"] == 4)]
    info = build_bracket(m)
    assert info["bracket"]["format"] == "none" and info["notes"]


def test_detect_format_function():
    m = _model(2018, 8, 7, 8, "single8")
    assert detect_format([g for g in m["games"] if g["tier"] == "WINNERS_BRACKET"]) == "single8"
    assert detect_format([]) == "none"


def test_assign_ranks_maps_losers_after_winners():
    m = _model(2024, 12, 11, 6, "dual6")
    assign_ranks(m, build_bracket(m))
    ranks = {t["team_id"]: t["final_rank"] for t in m["teams"]}
    assert ranks == {i: i for i in range(1, 13)}
    assert [t["losers_bracket_rank"] for t in m["teams"] if t["team_id"] >= 7] == [1, 2, 3, 4, 5, 6]
    assert [t["made_winners_bracket"] for t in m["teams"]] == [True] * 6 + [False] * 6
