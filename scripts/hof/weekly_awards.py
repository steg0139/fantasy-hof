"""Weekly awards for every week of every season, regular season and playoffs.

High and low score use per-period points, so a multi-week playoff matchup counts each week on its own
(the same rows as the single-week records). Blowout, closest game, most points in a loss and fewest
points in a win use the decided matchup totals and skip ties, as the game records do. Ties for an award
return every tied entry. Byes are not games and never win an award.
"""
from __future__ import annotations
from typing import Any, Callable, Dict, List
from .normalize import decided, game_periods

AWARDS = ("high_score", "low_score", "biggest_blowout", "closest_game", "most_points_in_loss",
          "fewest_points_in_win")


def _entry(team: Dict[str, Any], opp: Dict[str, Any], score: float, opp_score: float) -> Dict[str, Any]:
    return {"manager": team["manager"], "team_name": team["team_name"], "opponent": opp["manager"],
            "opponent_team_name": opp["team_name"], "score": round(score, 2), "opponent_score": round(opp_score, 2)}


def _extremes(rows: List[Dict[str, Any]], key: Callable[[Dict[str, Any]], float], high: bool) -> List[Dict[str, Any]]:
    """Every row tied for the highest (or lowest) key, in a stable order."""
    if not rows:
        return []
    best = max(key(r) for r in rows) if high else min(key(r) for r in rows)
    return [r for r in rows if key(r) == best]


def _entries(rows: List[Dict[str, Any]], which: str) -> List[Dict[str, Any]]:
    return sorted((r[which] for r in rows), key=lambda e: (e["manager"], e["opponent"]))


def build_weekly_awards(seasons: Dict[int, Dict[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for year, season in sorted(seasons.items()):
        team = {t["team_id"]: t for t in season["teams"]}
        scores: Dict[int, List[Dict[str, Any]]] = {}
        games: Dict[int, List[Dict[str, Any]]] = {}
        playoff: Dict[int, bool] = {}
        for g in season["games"]:
            if not decided(g):
                continue
            for period, hs, as_ in game_periods(g):
                for me, opp, mine, theirs in ((g["home"], g["away"], hs, as_), (g["away"], g["home"], as_, hs)):
                    scores.setdefault(period, []).append(
                        {"score": mine, "entry": _entry(team[me], team[opp], mine, theirs)})
                playoff[period] = playoff.get(period, False) or g["is_playoff"]
            if g["winner"] == "TIE":
                continue
            home_wins = g["winner"] == "HOME"
            w, l = (g["home"], g["away"]) if home_wins else (g["away"], g["home"])
            ws, ls = (g["home_score"], g["away_score"]) if home_wins else (g["away_score"], g["home_score"])
            games.setdefault(g["week"], []).append({
                "win": _entry(team[w], team[l], ws, ls), "loss": _entry(team[l], team[w], ls, ws),
                "ws": ws, "ls": ls, "margin": round(abs(ws - ls), 2)})
            playoff[g["week"]] = playoff.get(g["week"], False) or g["is_playoff"]
        weeks = []
        for week in sorted(set(scores) | set(games)):
            rows, gs = scores.get(week, []), games.get(week, [])
            awards = {
                "high_score": _entries(_extremes(rows, lambda r: r["score"], True), "entry"),
                "low_score": _entries(_extremes(rows, lambda r: r["score"], False), "entry"),
                "biggest_blowout": _entries(_extremes(gs, lambda g: g["margin"], True), "win"),
                "closest_game": _entries(_extremes(gs, lambda g: g["margin"], False), "win"),
                "most_points_in_loss": _entries(_extremes(gs, lambda g: g["ls"], True), "loss"),
                "fewest_points_in_win": _entries(_extremes(gs, lambda g: g["ws"], False), "win"),
            }
            weeks.append({"week": week, "is_playoff": playoff[week], "awards": awards})
        out[str(year)] = {"weeks": weeks}
    return out
