"""Median scoring simulator.

Each regular-season week the top half of scores gets an extra win and the bottom
half an extra loss. Teams tied across the cutoff share it as half a win and half a
loss. The extra record is added to the actual record. Median rank orders by wins
(ties count half) then PF, the same ordering used for the actual rank.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

from .normalize import decided


def week_credits(scores: Dict[int, float]) -> Dict[int, float]:
    """Extra wins per team for one week; extra losses are `1 - credit`."""
    n = len(scores)
    half = n // 2
    credits: Dict[int, float] = {}
    for tid, sc in scores.items():
        higher = sum(1 for v in scores.values() if v > sc)
        same = sum(1 for v in scores.values() if v == sc)
        top_slots = max(0, min(higher + same, half) - higher)
        credits[tid] = top_slots / same
    return credits


def complete_weeks(season: Dict[str, Any]) -> Dict[int, Dict[int, float]]:
    """week -> {team_id: score} for regular-season weeks where every game is decided."""
    weeks: Dict[int, List[Dict[str, Any]]] = {}
    for g in season["games"]:
        if g["is_playoff"] or g["away"] is None:
            continue
        weeks.setdefault(g["week"], []).append(g)
    out: Dict[int, Dict[int, float]] = {}
    for week, games in weeks.items():
        if not all(decided(g) for g in games):
            continue
        scores: Dict[int, float] = {}
        for g in games:
            scores[g["home"]] = g["home_score"]
            scores[g["away"]] = g["away_score"]
        out[week] = scores
    return out


def median_season(season: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Per-team rows for one season, ordered by team_id."""
    extra = {t["team_id"]: [0.0, 0.0] for t in season["teams"]}
    for _week, scores in sorted(complete_weeks(season).items()):
        for tid, credit in week_credits(scores).items():
            if tid in extra:
                extra[tid][0] += credit
                extra[tid][1] += 1.0 - credit
    rows = []
    for t in season["teams"]:
        rows.append({
            "team_id": t["team_id"], "manager": t["manager"], "pf": t["pf"],
            "aw": t["wins"], "al": t["losses"], "at": t["ties"],
            "arank": t["regular_season_rank"],
            "mw": t["wins"] + extra[t["team_id"]][0],
            "ml": t["losses"] + extra[t["team_id"]][1],
        })
    ordered = sorted(rows, key=lambda r: (-(r["mw"] + 0.5 * r["at"]), -r["pf"], r["team_id"]))
    for i, r in enumerate(ordered):
        r["mrank"] = i + 1
    return sorted(rows, key=lambda r: r["team_id"])

def median_seasons_out(seasons: Dict[int, Dict[str, Any]]) -> Dict[str, Any]:
    """Per-season output {"2024": {"teams": [...]}} from season models."""
    out: Dict[str, Any] = {}
    for year, season in sorted(seasons.items()):
        k = season["playoff_team_count"]
        teams = []
        for r in median_season(season):
            in_actual, in_median = r["arank"] <= k, r["mrank"] <= k
            shift = "gained" if in_median and not in_actual else "lost" if in_actual and not in_median else "none"
            teams.append({
                "team_id": r["team_id"], "manager": r["manager"],
                "actual": {"w": r["aw"], "l": r["al"], "t": r["at"], "rank": r["arank"]},
                "median": {"w": round(r["mw"], 1), "l": round(r["ml"], 1), "t": r["at"], "rank": r["mrank"]},
                "rank_change": r["arank"] - r["mrank"],
                "playoff_shift": shift,
            })
        out[str(year)] = {"teams": teams}
    return out


def all_time_from(
    seasons_out: Dict[str, Any], qualifying: Optional[Set[str]] = None
) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, float]]]:
    """All-time median leaderboard (`qualifying` managers only, None means all) and the totals of every
    manager, which profiles use for their own career line."""
    totals: Dict[str, Dict[str, float]] = {}
    for _year, season in sorted(seasons_out.items()):
        for t in season["teams"]:
            tot = totals.setdefault(t["manager"], {"aw": 0, "al": 0, "at": 0, "mw": 0.0, "ml": 0.0})
            tot["aw"] += t["actual"]["w"]; tot["al"] += t["actual"]["l"]; tot["at"] += t["actual"]["t"]
            tot["mw"] += t["median"]["w"]; tot["ml"] += t["median"]["l"]
    all_time = []
    for manager, t in sorted(totals.items()):
        if qualifying is not None and manager not in qualifying:
            continue
        a_games = t["aw"] + t["al"] + t["at"]
        m_games = t["mw"] + t["ml"] + t["at"]
        a_pct = (t["aw"] + 0.5 * t["at"]) / a_games if a_games else 0.0
        m_pct = (t["mw"] + 0.5 * t["at"]) / m_games if m_games else 0.0
        all_time.append({
            "manager": manager, "median_wins": round(t["mw"], 1), "median_losses": round(t["ml"], 1),
            "median_win_pct": round(m_pct, 4), "actual_win_pct": round(a_pct, 4),
            "diff": round(m_pct - a_pct, 4),
        })
    all_time.sort(key=lambda r: (-r["median_win_pct"], r["manager"]))
    return all_time, totals
