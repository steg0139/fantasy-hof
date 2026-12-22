"""Which playoff games count, taken from the bracket the site shows.
A game counts when it is a matchup of the Winners or Losers bracket (byes are not games) or the 3rd place
game between the losers of the semifinals. ESPN plays the 5th/6th place pair for two weeks and only the
first meeting is a bracket game, so the second one never matches and is ignored. Any other ESPN playoff game
is not part of the league's bracket and does not count.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple
from .normalize import decided, game_periods
def _pair(g: Dict[str, Any]) -> frozenset:
    return frozenset((g["home"], g["away"]))
def counted_games(model: Dict[str, Any], bracket: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Counting playoff games found in ESPN's schedule, oldest first:
    {tree, id, week, game, decided, periods}. `week` is ESPN's matchup week and `periods` the scoring
    periods the game covers (two for the two-week rounds of 2021-2023)."""
    if not bracket:
        return []
    games = [g for g in model["games"] if g["is_playoff"] and g["away"] is not None]
    used: set = set()
    out: List[Dict[str, Any]] = []
    def claim(tree: str, mid: str, a: int, b: int, week: Optional[int]) -> None:
        cands = [g for g in games if id(g) not in used and _pair(g) == frozenset((a, b))
                 and (week is None or g["week"] == week)]
        if not cands:
            return
        g = min(cands, key=lambda g: g["week"])
        used.add(id(g))
        out.append({"tree": tree, "id": mid, "week": g["week"], "game": g, "decided": decided(g),
                    "periods": [p for p, _h, _a in game_periods(g)]})
    for name in ("winners", "losers"):
        tree = bracket.get(name)
        if not tree:
            continue
        pending: List[Tuple[str, str, int, int, Optional[int]]] = []
        matchups = [m for r in tree["rounds"] for m in r["matchups"]] + list(tree.get("placement_games") or [])
        for m in matchups:
            if m.get("bye") or not m.get("top") or not m.get("bottom"):
                continue
            item = (name, m["id"], m["top"]["team_id"], m["bottom"]["team_id"], m.get("week"))
            if m.get("week") is not None:
                claim(*item)  # a game with a known week claims its ESPN game first
            else:
                pending.append(item)
        for item in pending:
            claim(*item)
        rounds = tree["rounds"]
        has_third = any(m.get("label") == "3rd place game" for m in tree.get("placement_games") or [])
        if not has_third and len(rounds) >= 2 and len(rounds[-2]["matchups"]) == 2:
            losers = []
            for m in rounds[-2]["matchups"]:
                win = m.get("winner_team_id")
                if win is None or not m.get("top") or not m.get("bottom"):
                    break
                losers.append(m["bottom"]["team_id"] if m["top"]["team_id"] == win else m["top"]["team_id"])
            if len(losers) == 2:
                claim(name, name[0].upper() + "-PLACE-3", losers[0], losers[1], None)
    return sorted(out, key=lambda c: (c["week"], c["tree"], c["id"]))
def team_periods(counted: List[Dict[str, Any]]) -> Dict[int, Dict[int, float]]:
    """{team_id: {scoring period: official points}} for the decided counting games."""
    out: Dict[int, Dict[int, float]] = {}
    for c in counted:
        if not c["decided"]:
            continue
        g = c["game"]
        for period, hp, ap in game_periods(g):
            out.setdefault(g["home"], {})[period] = hp
            out.setdefault(g["away"], {})[period] = ap
    return out
