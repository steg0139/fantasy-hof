"""Best waiver pickups.

Candidates are executed ADD items from WAIVER or FREE_AGENT transactions for players
who were not drafted. Points for the team are the weekly points scored while the
player sat in a starting lineup slot of the acquiring team (bench and IR excluded).
Without weekly lineup data ESPN gives no honest way to split a season total by team,
so the season yields no waiver entries.

K and D/ST are only eligible if the player finished #1 at its position by season points
(the same position finish draft_awards.position_finishes gives). While a season is in
progress there is no final #1, so K and D/ST are left out until the season status is
"final". All other positions are unaffected.
"""
from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple

from .draft_awards import SPECIAL_POSITIONS, position_finishes
from .normalize import BENCH_SLOTS

TOP_N = 5


def build_waiver_gems(season: Dict[str, Any]) -> List[Dict[str, Any]]:
    weekly = season["weekly"]
    if not weekly:
        return []
    drafted: Set[int] = {p["player_id"] for p in season["draft"]["picks"]}
    mgr = {t["team_id"]: t["manager"] for t in season["teams"]}
    finish = position_finishes(season["players"])
    final = season.get("status") == "final"
    seen: Set[Tuple[int, int]] = set()
    gems: List[Dict[str, Any]] = []
    for tx in season["transactions"]:
        if tx["type"] not in ("WAIVER", "FREE_AGENT"):
            continue
        pid, tid = tx["player_id"], tx["team_id"]
        if pid in drafted or (pid, tid) in seen:
            continue
        player = season["players"].get(pid)
        if not player or tid not in mgr:
            continue
        if player["position"] in SPECIAL_POSITIONS and not (final and finish.get(pid) == 1):
            continue
        seen.add((pid, tid))
        points = 0.0
        for week, rows in weekly.get(tid, {}).items():
            if week < tx["week"]:
                continue
            for row in rows:
                if row["player_id"] == pid and row["slot"] not in BENCH_SLOTS:
                    points += row["points"]
        if points <= 0:
            continue
        gems.append({
            "player": player["name"],
            "position": player["position"],
            "manager": mgr[tid],
            "acquired_week": tx["week"],
            "acquisition": "WAIVER" if tx["type"] == "WAIVER" else "FA",
            "points_for_team": round(points, 1),
        })
    gems.sort(key=lambda g: (-g["points_for_team"], g["player"], g["manager"]))
    return gems[:TOP_N]
