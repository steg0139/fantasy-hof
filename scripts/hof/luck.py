"""Luck index: actual wins minus expected wins from all-play.

Each regular-season week a team's expected wins are its all-play record that week (wins plus half of
ties against every other team that played) divided by the number of opponents. Luck is actual wins
(a tie counts half) minus the season sum of expected wins. Weeks and games come from the same decided
regular-season games, so luck sums to zero within a season. Byes are not opponents.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Set
from .normalize import UNMAPPED_PREFIX, decided

DECIMALS = 3


def _week_scores(season: Dict[str, Any]) -> Dict[int, Dict[int, float]]:
    """week -> {team_id: score} over decided regular-season games."""
    weeks: Dict[int, Dict[int, float]] = {}
    for g in season["games"]:
        if g["is_playoff"] or not decided(g):
            continue
        scores = weeks.setdefault(g["week"], {})
        scores[g["home"]] = g["home_score"]
        scores[g["away"]] = g["away_score"]
    return weeks


def season_luck(season: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Per-team rows for one season ordered by team_id."""
    expected: Dict[int, float] = {}
    actual: Dict[int, float] = {}
    games: Dict[int, int] = {}
    for _week, scores in sorted(_week_scores(season).items()):
        n = len(scores)
        if n < 2:
            continue
        for tid, sc in scores.items():
            wins = sum(1.0 for o, v in scores.items() if o != tid and v < sc)
            ties = sum(0.5 for o, v in scores.items() if o != tid and v == sc)
            expected[tid] = expected.get(tid, 0.0) + (wins + ties) / (n - 1)
    for g in season["games"]:
        if g["is_playoff"] or not decided(g):
            continue
        home = 1.0 if g["winner"] == "HOME" else 0.5 if g["winner"] == "TIE" else 0.0
        actual[g["home"]] = actual.get(g["home"], 0.0) + home
        actual[g["away"]] = actual.get(g["away"], 0.0) + 1.0 - home
        games[g["home"]] = games.get(g["home"], 0) + 1
        games[g["away"]] = games.get(g["away"], 0) + 1
    rows = []
    for t in sorted(season["teams"], key=lambda t: t["team_id"]):
        tid = t["team_id"]
        if tid not in games:
            continue
        rows.append({
            "team_id": tid, "manager": t["manager"], "team_name": t["team_name"], "games": games[tid],
            "actual_wins": actual[tid], "expected_wins": round(expected.get(tid, 0.0), DECIMALS),
            "luck": round(actual[tid] - expected.get(tid, 0.0), DECIMALS),
        })
    return rows


def _pick(rows: List[Dict[str, Any]], sign: int) -> Optional[Dict[str, Any]]:
    if not rows:
        return None
    best = sorted(rows, key=lambda r: (-sign * r["luck"], r["year"], r["manager"]))[0]
    return {k: best[k] for k in ("year", "manager", "team_name", "actual_wins", "expected_wins", "luck")}


def build_luck(seasons: Dict[int, Dict[str, Any]], qualifying: Optional[Set[str]] = None) -> Dict[str, Any]:
    """{seasons, all_time, luckiest, unluckiest}. Luckiest and unluckiest are single-season picks over finished
    seasons and include every manager. The all-time table only has `qualifying` managers (None means all)."""
    out_seasons: Dict[str, Any] = {}
    totals: Dict[str, Dict[str, Any]] = {}
    final_rows: List[Dict[str, Any]] = []
    for year, season in sorted(seasons.items()):
        rows = season_luck(season)
        out_seasons[str(year)] = {"teams": rows}
        for r in rows:
            if r["manager"].startswith(UNMAPPED_PREFIX):
                continue
            t = totals.setdefault(r["manager"], {"seasons": 0, "games": 0, "actual": 0.0, "expected": 0.0})
            t["seasons"] += 1
            t["games"] += r["games"]
            t["actual"] += r["actual_wins"]
            t["expected"] += r["expected_wins"]
            if season["status"] == "final":
                final_rows.append(dict(r, year=year))
    all_time = [{
        "manager": m, "seasons": t["seasons"], "games": t["games"], "actual_wins": t["actual"],
        "expected_wins": round(t["expected"], DECIMALS), "luck": round(t["actual"] - t["expected"], DECIMALS),
    } for m, t in totals.items() if qualifying is None or m in qualifying]
    all_time.sort(key=lambda r: (-r["luck"], r["manager"]))
    return {"seasons": out_seasons, "all_time": all_time,
            "luckiest": _pick(final_rows, 1), "unluckiest": _pick(final_rows, -1)}
