"""Numeric rules the Constitution page quotes, read from the constants that compute the site.
The page shows these values instead of retyping them, so a change to a constant changes the page.
"""
from __future__ import annotations
from typing import Any, Dict
from . import brackets, draft_awards, eligibility, head_to_head, playoff_power, power_rankings, predictions, records
def build_rules() -> Dict[str, Any]:
    return {
        "draft_awards": {
            "top_n": draft_awards.TOP_N,
            "steal_round": draft_awards.STEAL_ROUND,
            "steal_price": draft_awards.STEAL_PRICE,
            "steal_finish": draft_awards.STEAL_FINISH,
            "bust_round": draft_awards.BUST_ROUND,
            "bust_price": draft_awards.BUST_PRICE,
            "special_positions": list(draft_awards.SPECIAL_POSITIONS),
            "special_early_rank": draft_awards.SPECIAL_EARLY_RANK,
            "special_bust_bottom": draft_awards.SPECIAL_BUST_BOTTOM,
            "special_late_rank": draft_awards.SPECIAL_LATE_RANK,
            "special_steal_top": draft_awards.SPECIAL_STEAL_TOP,
        },
        "predictions": {
            "n_sims": predictions.N_SIMS,
            "half_life_weeks": predictions.HALF_LIFE_WEEKS,
            "std_prior_weeks": predictions.STD_PRIOR_WEEKS,
            "projection_weight": predictions.PROJECTION_WEIGHT,
            "n_teams": predictions.N_TEAMS,
            "n_playoff": predictions.N_PLAYOFF,
        },
        "power_rankings": {
            "weights": dict(power_rankings.WEIGHTS),
            "form_weeks": power_rankings.FORM_WEEKS,
            "normalization": power_rankings.NORMALIZATION,
        },
        "playoff_power_rankings": {
            "weights": dict(playoff_power.PLAYOFF_FORMULA["weights"]),
            "form_weeks": playoff_power.PLAYOFF_FORMULA["form_weeks"],
            "normalization": playoff_power.PLAYOFF_FORMULA["normalization"],
            "points": playoff_power.PLAYOFF_FORMULA["points"],
        },
        "all_time": {"min_seasons": eligibility.MIN_SEASONS_ALL_TIME},
        "head_to_head": {"min_games": head_to_head.MIN_GAMES_RIVALRY, "active_managers_use_current_members": True},
        "records": {"top_n": records.TOP_N, "fee_start_year": records.FEE_START_YEAR},
        "draft_order": {
            "bracket_first_year": brackets.DRAFT_ORDER_FIRST_YEAR,
            "non_money_pick_first_year": brackets.NON_MONEY_PICK_FIRST_YEAR,
        },
    }
