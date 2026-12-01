"""The current week's matchups with live scores, for the Trophy Room card."""
from __future__ import annotations
from typing import Any, Dict, Optional


def empty(year: Optional[int] = None) -> Dict[str, Any]:
    return {"season": year, "week": None, "matchups": []}


def _side(model: Dict[str, Any], team_id: int, score: float) -> Dict[str, Any]:
    team = next((t for t in model["teams"] if t["team_id"] == team_id), None) or {}
    return {"team_id": team_id, "manager": team.get("manager", ""),
            "team_name": team.get("team_name", ""), "score": score}


def matchup_status(game: Dict[str, Any]) -> str:
    """final once ESPN names a winner; scheduled while both sides are still at 0; else in_progress."""
    if game["winner"] in ("HOME", "AWAY", "TIE"):
        return "final"
    if game["home_score"] == 0 and game["away_score"] == 0:
        return "scheduled"
    return "in_progress"


def build_scoreboard(model: Optional[Dict[str, Any]], current_year: int) -> Dict[str, Any]:
    """Empty (card hidden) when the season is over, ESPN has no current week, or it has no games."""
    if not model or model["year"] != current_year or model["status"] == "final":
        return empty(current_year)
    week = model.get("current_week")
    games = [g for g in model["games"] if g["week"] == week and g["away"] is not None] if week else []
    if not games:
        return empty(current_year)
    games.sort(key=lambda g: (g["home"], g["away"]))
    return {"season": current_year, "week": week, "matchups": [{
        "home": _side(model, g["home"], g["home_score"]),
        "away": _side(model, g["away"], g["away_score"]),
        "status": matchup_status(g),
        "is_playoff": g["is_playoff"],
    } for g in games]}
