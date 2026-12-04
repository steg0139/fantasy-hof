from hof import brackets, head_to_head, power_rankings, predictions, records
from hof.rules import build_rules


def test_rules_mirror_the_constants():
    r = build_rules()
    d = r["draft_awards"]
    assert (d["top_n"], d["steal_round"], d["steal_price"], d["steal_finish"]) == (5, 8, 5, 12)
    assert (d["bust_round"], d["bust_price"]) == (3, 35)
    assert d["special_positions"] == ["K", "D/ST"]
    assert (d["special_early_rank"], d["special_bust_bottom"], d["special_late_rank"], d["special_steal_top"]) == (
        2, 10, 2, 5)
    p = r["predictions"]
    assert p["n_sims"] == predictions.N_SIMS and p["half_life_weeks"] == predictions.HALF_LIFE_WEEKS
    assert p["projection_weight"] == predictions.PROJECTION_WEIGHT
    assert (p["n_teams"], p["n_playoff"]) == (predictions.N_TEAMS, predictions.N_PLAYOFF)
    assert r["power_rankings"]["weights"] == power_rankings.WEIGHTS
    assert r["power_rankings"]["form_weeks"] == power_rankings.FORM_WEEKS
    assert r["head_to_head"] == {"min_games": head_to_head.MIN_GAMES_RIVALRY,
                                 "active_managers_use_current_members": True}
    assert head_to_head.MIN_GAMES_RIVALRY == 5
    assert r["records"] == {"top_n": records.TOP_N, "fee_start_year": 2020}
    assert r["draft_order"] == {"bracket_first_year": 2024, "non_money_pick_first_year": 2026}
    assert brackets.DRAFT_ORDER_FIRST_YEAR == r["draft_order"]["bracket_first_year"]


def test_power_ranking_weights_sum_to_one():
    assert abs(sum(build_rules()["power_rankings"]["weights"].values()) - 1.0) < 1e-9
