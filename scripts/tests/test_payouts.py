from hof.payouts import compute_payouts, highest_week_winners, resolve_finances, split


def team(tid, manager, w, t, pf, final=None, losers=None):
    return {"team_id": tid, "manager": manager, "wins": w, "ties": t, "pf": pf,
            "final_rank": final, "losers_bracket_rank": losers}


def game(week, a, b, sa, sb, playoff=False):
    return {"week": week, "home": a, "away": b, "home_score": sa, "away_score": sb,
            "winner": "HOME" if sa > sb else "AWAY" if sb > sa else "TIE", "is_playoff": playoff}


TEAMS = [team(1, "a", 9, 0, 1200.0, 2), team(2, "b", 10, 0, 1100.0, 1), team(3, "c", 8, 0, 1000.0, 3),
         team(4, "d", 3, 0, 900.0, 4, 1)]
GAMES = [game(1, 1, 2, 120.0, 100.0), game(2, 3, 4, 90.0, 80.0), game(15, 2, 1, 150.5, 130.0, True)]
RULES = {"first": 100, "second": 60, "third": 30, "regular_season_first": 50, "losers_bracket_winner": 10,
         "highest_week": 10}


def test_compute_from_rules_across_all_weeks():
    out, unresolved = compute_payouts(RULES, TEAMS, GAMES)
    got = {p["category"]: p["manager"] for p in out}
    assert got == {"first": "b", "second": "a", "third": "c", "regular_season_first": "b",
                   "losers_bracket_winner": "d", "highest_week": "b"}  # highest week 150.5 is a playoff game
    assert unresolved == [] and all(p["computed"] and not p["needs_review"] for p in out)


def test_regular_season_first_by_record_then_pf():
    teams = [team(1, "a", 10, 0, 1000.0), team(2, "b", 10, 0, 1100.0), team(3, "c", 9, 1, 1900.0)]
    out, _ = compute_payouts({"regular_season_first": 40}, teams, [])
    assert [(p["manager"], p["needs_review"]) for p in out] == [("b", False)]


def test_regular_season_first_exact_tie_needs_review():
    teams = [team(1, "a", 10, 0, 1000.0), team(2, "b", 10, 0, 1000.0)]
    out, _ = compute_payouts({"regular_season_first": 41}, teams, [])
    assert [(p["manager"], p["amount"], p["needs_review"]) for p in out] == [("a", 21, True), ("b", 20, True)]


def test_highest_week_tie_is_flagged():
    games = [game(1, 1, 2, 130.0, 130.0), game(2, 1, 2, 90.0, 80.0)]
    top, winners = highest_week_winners(games)
    assert top == 130.0 and len(winners) == 2
    out, _ = compute_payouts({"highest_week": 30}, TEAMS[:2], games)
    assert sum(p["amount"] for p in out) == 30 and all(p["needs_review"] for p in out)


def test_split_remainder_goes_to_first():
    assert [p["amount"] for p in split(["x", "y", "z"], "first", 100, False)] == [34, 33, 33]


def test_explicit_payouts_win_over_rules():
    override = {"buy_in": 25, "pot": 100, "rules": {"first": 99},
                "payouts": [{"manager": "z", "category": "first", "amount": 60},
                            {"manager": "y", "category": "second", "amount": 40}]}
    fin, problems = resolve_finances(2020, "final", override, TEAMS, GAMES)
    assert [(p["manager"], p["computed"], p["needs_review"]) for p in fin["payouts"]] == [
        ("z", False, False), ("y", False, False)]
    assert problems == []


def test_sum_matches_pot_is_not_flagged():
    override = {"buy_in": 25, "pot": 250, "rules": {"first": 150, "second": 100}}
    fin, problems = resolve_finances(2021, "final", override, TEAMS, GAMES)
    assert sum(p["amount"] for p in fin["payouts"]) == 250
    assert problems == [] and not any(p["needs_review"] for p in fin["payouts"])


def test_sum_mismatch_is_flagged():
    override = {"buy_in": 25, "pot": 250, "rules": {"first": 100, "second": 60}}
    fin, problems = resolve_finances(2021, "final", override, TEAMS, GAMES)
    assert any("sum to 160" in p and "pot is 250" in p for p in problems)
    assert all(p["needs_review"] for p in fin["payouts"])


def test_unresolved_category_is_reported():
    override = {"buy_in": 10, "pot": 100, "rules": {"first": 100}}
    teams = [team(1, "a", 1, 0, 1.0), team(2, "b", 1, 0, 1.0)]  # nobody has final_rank 1
    fin, problems = resolve_finances(2021, "final", override, teams, [])
    assert fin["payouts"] == [] and any("first" in p for p in problems)


def test_in_progress_season_has_no_computed_payouts_and_no_flag():
    override = {"buy_in": 40, "pot": 480, "rules": {"first": 175, "highest_week": 40}}
    fin, problems = resolve_finances(2026, "in_progress", override, TEAMS, GAMES)
    assert fin == {"buy_in": 40, "pot": 480, "payouts": []} and problems == []


def test_zero_pot_seasons_need_nothing():
    fin, problems = resolve_finances(2017, "final", {"buy_in": 0, "pot": 0, "payouts": []}, TEAMS, GAMES)
    assert fin["payouts"] == [] and problems == []


def test_legacy_highest_week_score_mismatch_is_reported():
    override = {"buy_in": 25, "pot": 25, "payouts": [{"manager": "b", "category": "highest_week", "amount": 25}],
                "highest_week": {"manager": "b", "week": None, "score": 229}}
    _fin, problems = resolve_finances(2020, "final", override, TEAMS, GAMES)
    assert any("229.0" in p and "150.5" in p for p in problems)
