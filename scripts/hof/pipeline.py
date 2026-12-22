"""Assemble every generated JSON file from normalized season models."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .brackets import bracket_prizes, build_bracket
from .draft_awards import build_draft_awards
from . import draft_board, eligibility, lineup
from .head_to_head import build_head_to_head
from .rules import build_rules
from .luck import build_luck
from .median import all_time_from, median_seasons_out
from .normalize import decided, game_periods
from .payouts import resolve_finances
from . import playoff_power, power_rankings, predictions
from .scoreboard import build_scoreboard, empty as empty_scoreboard
from .records import DEFAULT_CURRENT_PRIZE, build_managers, build_records
from .waiver_activity import build_all_time as build_waiver_totals, build_season as build_waiver_season
from .waivers import build_waiver_gems
from .weekly_awards import build_weekly_awards

SOURCE = "espn"


def meta(generated_at: str, current_year: int) -> Dict[str, Any]:
    return {"generated_at": generated_at, "is_mock": False, "current_year": current_year, "source": SOURCE}


def assign_ranks(model: Dict[str, Any], info: Dict[str, Any]) -> None:
    """Set final_rank, losers_bracket_rank and made_winners_bracket on each team."""
    teams = model["teams"]
    fmt = info["bracket"]["format"]
    winners_places, losers_places = info["winners_places"], info["losers_places"]
    for t in teams:
        t["losers_bracket_rank"] = losers_places.get(t["team_id"])
        t["made_winners_bracket"] = t["team_id"] in info["winner_teams"]
        t["final_rank"] = None
    if model["status"] != "final":
        return
    if fmt != "none" and winners_places:
        n_winners = len(winners_places)
        for t in teams:
            tid = t["team_id"]
            if tid in winners_places:
                t["final_rank"] = winners_places[tid]
            elif tid in losers_places:
                t["final_rank"] = n_winners + losers_places[tid]
        nxt = max(t["final_rank"] or 0 for t in teams) + 1
        for t in sorted([t for t in teams if t["final_rank"] is None],
                        key=lambda t: (t["regular_season_rank"], t["team_id"])):
            t["final_rank"] = nxt
            nxt += 1
        return
    ranks = [t.get("espn_final_rank") for t in teams]
    if all(ranks) and len(set(ranks)) == len(ranks):
        for t in teams:
            t["final_rank"] = t["espn_final_rank"]


def season_entry(model: Dict[str, Any]) -> Dict[str, Any]:
    teams = [{
        "team_id": t["team_id"], "manager": t["manager"], "team_name": t["team_name"],
        "wins": t["wins"], "losses": t["losses"], "ties": t["ties"], "pf": t["pf"], "pa": t["pa"],
        "regular_season_rank": t["regular_season_rank"], "final_rank": t["final_rank"],
        "losers_bracket_rank": t["losers_bracket_rank"], "made_winners_bracket": t["made_winners_bracket"],
    } for t in model["teams"]]
    weeks: Dict[int, List[Dict[str, Any]]] = {}
    for g in model["games"]:
        if not decided(g):
            continue
        weeks.setdefault(g["week"], []).append({
            "home": g["home"], "away": g["away"], "home_score": g["home_score"],
            "away_score": g["away_score"], "is_playoff": g["is_playoff"],
        })
    final = model["status"] == "final"
    champion = next((t["manager"] for t in teams if t["final_rank"] == 1), None) if final else None
    n = len(teams)
    last = next((t["manager"] for t in teams if t["final_rank"] == n), None) if final else None
    return {
        "year": model["year"], "status": model["status"], "weeks_played": model["weeks_played"],
        "regular_season_weeks": model["regular_season_weeks"], "teams": teams,
        "weeks": [{"week": w, "games": weeks[w]} for w in sorted(weeks)],
        "champion": champion, "last_place": last, "finances": model["finances"],
        "scoring": model["scoring"],
    }


def period_rows(model: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Games played over several scoring periods (multi-week playoff matchups) with per-period points.
    seasons.json only has matchup totals, and the single-week records need the per-period split."""
    rows = []
    for g in model["games"]:
        if decided(g) and g["away"] is not None and len(game_periods(g)) > 1:
            rows.append({
                "year": model["year"], "week": g["week"], "home": g["home"], "away": g["away"],
                "home_periods": {str(p): v for p, v in sorted(g["home_periods"].items())},
                "away_periods": {str(p): v for p, v in sorted(g["away_periods"].items())},
            })
    return rows


def model_from_output(entry: Dict[str, Any], periods: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Rebuild the fields records and managers need from an existing seasons.json entry."""
    by_game = {(r["week"], r["home"], r["away"]): r for r in periods or [] if r["year"] == entry["year"]}
    games = []
    for w in entry["weeks"]:
        for g in w["games"]:
            hs, as_ = g["home_score"], g["away_score"]
            row = by_game.get((w["week"], g["home"], g["away"]))
            games.append({
                "week": w["week"], "home": g["home"], "away": g["away"], "home_score": hs,
                "away_score": as_, "winner": "HOME" if hs > as_ else "AWAY" if as_ > hs else "TIE",
                "tier": "NONE", "is_playoff": g["is_playoff"],
                "home_periods": {int(k): v for k, v in row["home_periods"].items()} if row else {},
                "away_periods": {int(k): v for k, v in row["away_periods"].items()} if row else {},
            })
    return {"year": entry["year"], "status": entry["status"], "teams": [dict(t) for t in entry["teams"]],
            "games": games, "finances": entry["finances"],
            "scoring": entry.get("scoring", {})}


def build_power_files(
    model: Optional[Dict[str, Any]], current_year: int, carried: Dict[str, Any], sim_inputs: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    """(power rankings, regular-season history, playoff history, predictions, predictions history) for the
    current season. Both histories come from the committed file, are only ever appended to, and keep every
    season. When the current season was not rebuilt this run, the last rankings (with their playoff section)
    and predictions are kept."""
    history = {k: list(v) for k, v in (carried.get("power_history") or {}).items()}
    playoff_history = {k: list(v) for k, v in (carried.get("playoff_history") or {}).items()}
    pred_history = {k: list(v) for k, v in (carried.get("predictions_history") or {}).items()}
    if model is None or model["year"] != current_year:
        kept = dict(carried.get("power_rankings") or power_rankings.empty(current_year))
        reg_weeks = (carried.get("seasons", {}).get(str(current_year)) or {}).get("regular_season_weeks") or 0
        kept.setdefault("regular_season_final", reg_weeks > 0 and (kept.get("week") or 0) >= reg_weeks)
        kept.setdefault("playoffs", playoff_power.empty())
        return (kept, dict(sorted(history.items())), dict(sorted(playoff_history.items())),
                carried.get("predictions") or predictions.empty(current_year), dict(sorted(pred_history.items())))
    ranking = power_rankings.compute_rankings(model)
    history = power_rankings.merge_history(history, current_year, ranking)
    playoffs = playoff_power.compute_playoff_rankings(model, sim_inputs.get("bracket"))
    if playoffs["rankings"]:
        playoff_history = power_rankings.merge_history(playoff_history, current_year, playoffs)
        playoff_power.apply_previous(playoffs, playoff_history.get(str(current_year), []),
                                     history.get(str(current_year), []))
    if ranking is None:
        empty_rank = dict(power_rankings.empty(current_year), regular_season_final=False, playoffs=playoffs)
        return (empty_rank, history, dict(sorted(playoff_history.items())), predictions.empty(current_year),
                dict(sorted(pred_history.items())))
    power_rankings.apply_previous(ranking, history.get(str(current_year), []))
    ranking["regular_season_final"] = ranking["week"] >= (model.get("regular_season_weeks") or 0) > 0
    ranking["playoffs"] = playoffs
    scores = power_rankings.weekly_scores(model, ranking["week"])
    preds = predictions.build_predictions(model, scores, ranking["week"], sim_inputs.get("paid"),
                                          sim_inputs.get("draft_order"))
    pred_history = predictions.merge_history(pred_history, current_year, preds)
    return ranking, history, dict(sorted(playoff_history.items())), preds, pred_history
def build_outputs(
    models: Dict[int, Dict[str, Any]],
    owners_map: Dict[str, Any],
    overrides: Dict[str, Any],
    current_year: int,
    generated_at: str,
    unmapped: List[Dict[str, Any]],
    carried: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], List[str]]:
    """Return ({file name: object}, problems). `carried` holds existing entries for years that failed."""
    carried = carried or {}
    problems: List[str] = []
    entries: Dict[int, Dict[str, Any]] = {}
    brackets: Dict[str, Any] = {}
    draft: Dict[str, Any] = {}
    waivers: Dict[str, Any] = {}
    activity: Dict[str, Any] = {}
    lineups: Dict[str, Any] = {}
    boards: Dict[str, Any] = {}
    period_games: List[Dict[str, Any]] = []
    sim_inputs: Dict[str, Any] = {}
    for year, model in sorted(models.items()):
        override = overrides.get("seasons", {}).get(str(year))
        paid = {p["category"] for p in (override or {}).get("payouts", [])} | set(
            (override or {}).get("rules", {}))
        info = build_bracket(model, (override or {}).get("draft_order_next"), paid, bracket_prizes(override))
        if year == current_year:
            sim_inputs = {"paid": paid, "draft_order": info["bracket"]["draft_order_next"],
                          "bracket": info["bracket"]}
        problems += info["notes"]
        assign_ranks(model, info)
        finances, issues = resolve_finances(year, model["status"], override, model["teams"], model["games"])
        model["finances"] = finances
        problems += issues
        entries[year] = season_entry(model)
        period_games += period_rows(model)
        brackets[str(year)] = info["bracket"]
        awards = build_draft_awards(model)
        if awards is not None:
            draft[str(year)] = awards
        gems = build_waiver_gems(model)
        if gems or model["weekly"]:
            waivers[str(year)] = gems
        activity[str(year)] = build_waiver_season(model)
        lineups[str(year)] = lineup.build_season(model, info["bracket"])
        boards[str(year)] = draft_board.build_season(model)
    all_models: Dict[int, Dict[str, Any]] = dict(models)
    median_seasons = median_seasons_out(models)
    for year_s, entry in carried.get("seasons", {}).items():
        year = int(year_s)
        if year in models:
            continue
        entries[year] = entry
        all_models[year] = model_from_output(entry, carried.get("period_scores"))
        period_games += [r for r in carried.get("period_scores", []) if r["year"] == year]
        for key, target in (("brackets", brackets), ("draft_awards", draft), ("waiver_gems", waivers),
                            ("waiver_activity", activity), ("lineup_efficiency", lineups),
                            ("draft_board", boards),
                            ("median", median_seasons)):
            if year_s in carried.get(key, {}):
                target[year_s] = carried[key][year_s]
                if key == "lineup_efficiency" and "playoffs" not in target[year_s]:  # file from before playoff sections
                    target[year_s] = dict(target[year_s], playoffs=dict(
                        lineup.EMPTY_PLAYOFFS, reason=lineup.NOT_COMPUTED))
    qualifying = eligibility.qualifying_managers(all_models)
    all_time, totals = all_time_from(median_seasons, qualifying)
    prize = overrides.get("seasons", {}).get(str(current_year), {}).get("rules", {}).get(
        "highest_week", DEFAULT_CURRENT_PRIZE)
    # Rows for rebuilt years come from this run only, so fixed mappings drop out.
    unmapped_rows = list(unmapped) + [u for u in carried.get("unmapped", []) if u["year"] not in models]
    unmapped_rows = sorted({(u["year"], u["owner_id"], u["display_name"], u["team_name"])
                            for u in unmapped_rows})
    if current_year in models:
        board = build_scoreboard(models[current_year], current_year)
    else:  # the current season was not fetched this run: keep the last scoreboard
        board = carried.get("scoreboard") or empty_scoreboard(current_year)
    rankings, history, playoff_history, preds, pred_history = build_power_files(
        models.get(current_year), current_year, carried, sim_inputs)
    m = meta(generated_at, current_year)
    outputs = {
        "seasons": {"meta": m, "seasons": [entries[y] for y in sorted(entries)]},
        "managers": {"meta": m, "managers": build_managers(all_models, owners_map, totals, qualifying)},
        "records": {"meta": m, "records": build_records(all_models, current_year, prize)},
        "draft_awards": {"meta": m, "seasons": draft},
        "waiver_gems": {"meta": m, "seasons": waivers},
        "waiver_activity": {"meta": m, "seasons": dict(sorted(activity.items())),
                            "all_time": build_waiver_totals(activity, qualifying)},
        "median_standings": {"meta": m, "seasons": median_seasons, "all_time": all_time},
        "lineup_efficiency": {"meta": m, "seasons": dict(sorted(lineups.items())), **lineup.build_all_time(lineups, qualifying)},
        "draft_board": {"meta": m, "seasons": dict(sorted(boards.items())),
                        "tendencies": draft_board.build_tendencies(boards, qualifying)},
        "luck": {"meta": m, **build_luck(all_models, qualifying)},
        "head_to_head": {"meta": m, **build_head_to_head(all_models, qualifying, current_year)},
        "rules": {"meta": m, **build_rules()},
        "weekly_awards": {"meta": m, "seasons": build_weekly_awards(all_models)},
        "brackets": {"meta": m, "brackets": brackets},
        "period_scores": {"meta": m, "games": sorted(
            period_games, key=lambda r: (r["year"], r["week"], r["home"], r["away"]))},
        "scoreboard": {"meta": m, **board},
        "power_rankings": {"meta": m, **rankings},
        "power_rankings_history": {"meta": m, "seasons": history, "playoff_seasons": playoff_history},
        "predictions": {"meta": m, **preds},
        "predictions_history": {"meta": m, "seasons": pred_history},
        "unmapped_owners": {"meta": m, "unmapped": [
            {"year": y, "owner_id": o, "display_name": d, "team_name": t} for (y, o, d, t) in unmapped_rows]},
    }
    return outputs, problems
