"""Bracket stakes: what each game is played for, shown only from STAKES_FIRST_SEASON (2026) on."""
from test_rules_brackets import _model, _playoffs_so_far, _round_one
from hof.brackets import STAKES_FIRST_SEASON, bracket_prizes, build_bracket
PRIZES = {"first": 175, "second": 125, "third": 60}
PAID = {"first", "second", "third", "regular_season_first", "highest_week"}
def _stakes(tree):
    games = [m for r in tree["rounds"] for m in r["matchups"]] + tree["placement_games"]
    return {m["id"]: m.get("stakes") for m in games}
def test_first_season_constant():
    assert STAKES_FIRST_SEASON == 2026
def test_prizes_use_only_result_prizes():
    rules = {"rules": {"first": 175, "second": 125, "third": 60, "regular_season_first": 80, "highest_week": 40}}
    assert bracket_prizes(rules) == PRIZES
    assert bracket_prizes(None) == {}
def test_2026_games_show_their_stakes():
    info = build_bracket(_model(2026), None, PAID, PRIZES)["bracket"]
    w, lo = _stakes(info["winners"]), _stakes(info["losers"])
    assert w["W-R3-M1"] == {"winner": "$175", "loser": "$125"}
    assert w["W-PLACE-5"] == {"winner": "pick #7", "loser": "pick #8"}
    assert w["W-R2-M1"] == {"winner": "Championship ($175 / $125)", "loser": "3rd place game ($60 / $0)"}
    assert w["W-R1-M1"] == {"winner": "Semifinal", "loser": "5th place game (pick #7 / #8)"}
    assert lo["L-R1-BYE7"] is None
    assert lo["L-R3-M1"] == {"winner": "pick #1", "loser": "pick #2"}
    assert lo["L-PLACE-3"] == {"winner": "pick #3", "loser": "pick #4"}
    assert lo["L-PLACE-5"] == {"winner": "pick #5", "loser": "pick #6"}
    assert lo["L-R1-9v12"] == {"winner": "Semifinal (picks #1-#4)", "loser": "5th place game (pick #5 / #6)"}
    assert lo["L-R2-M1"] == {"winner": "Final (pick #1 / #2)", "loser": "3rd place game (pick #3 / #4)"}
def test_2026_in_progress_bracket_shows_the_third_place_money():
    # The in-progress bracket (today's real 2026 shape) has a card for every game, including the 3rd place game.
    w = _stakes(build_bracket(_playoffs_so_far(2026, _round_one(False)), None, PAID, PRIZES)["bracket"]["winners"])
    assert w["W-R3-M1"] == {"winner": "$175", "loser": "$125"}
    assert w["W-PLACE-3"] == {"winner": "$60", "loser": "$0"}
    assert w["W-PLACE-5"] == {"winner": "pick #7", "loser": "pick #8"}
    assert w["W-R2-M2"] == {"winner": "Championship ($175 / $125)", "loser": "3rd place game ($60 / $0)"}
def test_seasons_before_2026_have_no_stakes():
    for year in (2025, 2024):
        info = build_bracket(_model(year), None, PAID, PRIZES)["bracket"]
        for tree in (info["winners"], info["losers"]):
            assert all(v is None for v in _stakes(tree).values())
def test_stakes_do_not_change_placements_or_draft_order():
    plain = build_bracket(_model(2026), None, PAID)["bracket"]
    staked = build_bracket(_model(2026), None, PAID, PRIZES)["bracket"]
    for tree in (staked["winners"], staked["losers"], plain["winners"], plain["losers"]):
        for m in [m for r in tree["rounds"] for m in r["matchups"]] + tree["placement_games"]:
            m.pop("stakes", None)
    assert staked == plain
