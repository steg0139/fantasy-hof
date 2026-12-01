"""Draft steals and busts.

Position finish is the rank of a player's season total among all players with a
known total at that position (players on a roster at the end of the season).
Players ESPN no longer lists on any roster have no total and are skipped.

Steal: snake round >= 8 or auction price <= 5, finishing top 12 at the position.
  Sorted by round descending (auction: price ascending), then finish ascending.
  score = round (auction: 6 - price) minus finish / 100.
Bust: snake round 1-3 or auction price >= 35. Expected finish is the pick's rank
  among drafted players at the same position (by pick number, auction by price).
  score = pos_finish - expected finish; positive scores only, largest first.
K and D/ST replace those candidate rules with extreme-only ones (SPECIAL_* constants):
  steal only if drafted in the last round of the draft and finished top SPECIAL_STEAL_TOP;
  bust if among the first SPECIAL_EARLY_RANK drafted and finished in the bottom SPECIAL_BUST_BOTTOM.
  Position finishes themselves are unchanged.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

TOP_N = 5
STEAL_ROUND = 8
STEAL_PRICE = 5
STEAL_FINISH = 12
BUST_ROUND = 3
BUST_PRICE = 35
# Kickers and defenses (user rule): excluded from steals and busts unless the case is extreme.
# "Draft rank" is the pick's rank among players drafted at the same position (auction: by price).
SPECIAL_POSITIONS = ("K", "D/ST")
SPECIAL_EARLY_RANK = 2   # bust: among the first 2 drafted at the position ("unusually early") ...
SPECIAL_BUST_BOTTOM = 10  # ... and finished in the bottom 10 at the position
SPECIAL_STEAL_TOP = 2    # steal: drafted in the LAST round of the draft and finished top 2 at the position
#                          (auction: bought at the lowest price paid in that draft)


def position_finishes(players: Dict[int, Dict[str, Any]]) -> Dict[int, int]:
    by_pos: Dict[str, List[int]] = {}
    for pid, p in players.items():
        if p.get("total") is not None:
            by_pos.setdefault(p["position"], []).append(pid)
    finish: Dict[int, int] = {}
    for pids in by_pos.values():
        ordered = sorted(pids, key=lambda i: (-players[i]["total"], i))
        for rank, pid in enumerate(ordered, start=1):
            finish[pid] = rank
    return finish


def _award(pick: Dict[str, Any], player: Dict[str, Any], manager: str, finish: int, score: float,
           auction: bool) -> Dict[str, Any]:
    return {
        "player": player["name"],
        "position": player["position"],
        "manager": manager,
        "round": None if auction else pick["round"],
        "pick": pick["overall"],
        "price": pick["price"] if auction else None,
        "pos_finish": finish,
        "points": float(player["total"]),
        "score": round(score, 2),
    }


def build_draft_awards(season: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    draft = season["draft"]
    picks = draft["picks"]
    if not picks:
        return None
    auction = draft["type"] == "auction"
    players = season["players"]
    mgr = {t["team_id"]: t["manager"] for t in season["teams"]}
    finish = position_finishes(players)

    # expected finish: rank of the pick among drafted players at the same position
    order_key = (lambda p: (-(p["price"] or 0), p["overall"])) if auction else (lambda p: p["overall"])
    expected: Dict[int, int] = {}
    by_pos: Dict[str, List[Dict[str, Any]]] = {}
    for pick in picks:
        pl = players.get(pick["player_id"])
        if pl:
            by_pos.setdefault(pl["position"], []).append(pick)
    for plist in by_pos.values():
        for rank, pick in enumerate(sorted(plist, key=order_key), start=1):
            expected[pick["player_id"]] = rank

    pos_counts: Dict[str, int] = {}  # players with a finish at each position
    for p in players.values():
        if p.get("total") is not None:
            pos_counts[p["position"]] = pos_counts.get(p["position"], 0) + 1
    last_round = max((p["round"] or 0) for p in picks)
    min_price = min((p["price"] or 0) for p in picks)
    steals: List[Dict[str, Any]] = []
    busts: List[Dict[str, Any]] = []
    for pick in picks:
        pl = players.get(pick["player_id"])
        fin = finish.get(pick["player_id"])
        if not pl or fin is None or pl.get("total") is None:
            continue
        manager = mgr.get(pick["team_id"], "")
        if auction:
            price = pick["price"] if pick["price"] is not None else 0
            is_steal_candidate = price <= STEAL_PRICE
            is_bust_candidate = price >= BUST_PRICE
            steal_score = float(6 - price) - fin / 100.0
            steal_key = (price, fin, pick["overall"])
        else:
            is_steal_candidate = pick["round"] >= STEAL_ROUND
            is_bust_candidate = pick["round"] <= BUST_ROUND
            steal_score = float(pick["round"]) - fin / 100.0
            steal_key = (-pick["round"], fin, pick["overall"])
        steal_finish = STEAL_FINISH
        if pl["position"] in SPECIAL_POSITIONS:
            rank = expected.get(pick["player_id"], 0)
            if auction:
                is_steal_candidate = (pick["price"] or 0) <= min_price
            else:
                is_steal_candidate = pick["round"] == last_round
            steal_finish = SPECIAL_STEAL_TOP
            is_bust_candidate = (rank <= SPECIAL_EARLY_RANK
                                 and fin > pos_counts.get(pl["position"], 0) - SPECIAL_BUST_BOTTOM)
        if is_steal_candidate and fin <= steal_finish:
            steals.append((steal_key, _award(pick, pl, manager, fin, steal_score, auction)))
        if is_bust_candidate:
            score = fin - expected.get(pick["player_id"], fin)
            if score > 0:
                busts.append(((-score, pick["overall"]), _award(pick, pl, manager, fin, float(score), auction)))
    steals.sort(key=lambda r: r[0])
    busts.sort(key=lambda r: r[0])
    return {
        "draft_type": draft["type"],
        "steals": [a for _k, a in steals[:TOP_N]],
        "busts": [a for _k, a in busts[:TOP_N]],
    }
