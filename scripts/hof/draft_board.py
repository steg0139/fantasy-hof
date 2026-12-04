"""Draft boards and per-manager draft tendencies.
Every pick of a season's draft: round, pick, manager, player, position and price (auction only).
ESPN's cache has no name for players dropped before the end of the season (about a quarter of picks), so
those show "Unknown player (ESPN id N)". A pick's position comes from the season's players, then the position
ESPN sent with a lineup row, then the single-position slot the player started in (hof.lineup rules), and
negative ids are D/ST. A pick whose position is still unknown has position None; it is counted per season
and left out of every tendency.
Tendencies (all seasons with a draft, per manager, merged owners already applied):
  rounds_1_2: pick counts by position in rounds 1 and 2, overall and by year.
  first_pick: for QB, TE, K and D/ST, the average overall pick number of the manager's first pick at that
  position, taken per season, plus how many seasons that average covers.
A season without a draft is listed as not available with a reason.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Set
from .lineup import infer_positions, resolve_position
from .normalize import UNMAPPED_PREFIX

EARLY_ROUNDS = (1, 2)
TENDENCY_POSITIONS = ("QB", "RB", "WR", "TE", "K", "D/ST")
FIRST_PICK_POSITIONS = ("QB", "TE", "K", "D/ST")
DECIMALS = 2


def unknown_name(pid: int) -> str:
    return "Unknown player (ESPN id %d)" % pid


def _weekly_info(weekly: Dict[int, Dict[int, List[Dict[str, Any]]]]) -> Dict[int, Dict[str, str]]:
    """First name and position ESPN sent with a player's lineup rows (present in newer cache files)."""
    info: Dict[int, Dict[str, str]] = {}
    for team in sorted(weekly):
        for week in sorted(weekly[team]):
            for r in weekly[team][week]:
                got = info.setdefault(r["player_id"], {})
                for k in ("name", "position"):
                    if r.get(k):
                        got.setdefault(k, r[k])
    return info


def build_season(model: Dict[str, Any]) -> Dict[str, Any]:
    draft = model.get("draft") or {"type": "snake", "picks": []}
    picks = draft["picks"]
    entry: Dict[str, Any] = {
        "status": model["status"], "available": bool(picks),
        "reason": None if picks else "No draft picks are in ESPN's data for this season.",
        "draft_type": draft["type"] if picks else None,
        "pick_count": len(picks), "missing_names": 0, "unknown_positions": 0, "picks": [],
    }
    if not picks:
        return entry
    teams = {t["team_id"]: t for t in model["teams"]}
    players = model.get("players") or {}
    weekly = model.get("weekly") or {}
    inferred = infer_positions(weekly)
    info = _weekly_info(weekly)
    rows: List[Dict[str, Any]] = []
    for p in sorted(picks, key=lambda p: p["overall"]):
        pid = p["player_id"]
        name = (players.get(pid) or {}).get("name")
        if not name or name.startswith("Player "):
            name = info.get(pid, {}).get("name")
        pos = resolve_position(pid, info.get(pid, {}), players, inferred)
        team = teams.get(p["team_id"]) or {}
        rows.append({
            "overall": p["overall"], "round": p["round"], "round_pick": p["round_pick"],
            "team_id": p["team_id"], "manager": team.get("manager", ""), "team_name": team.get("team_name", ""),
            "player_id": pid, "player": name or unknown_name(pid), "name_known": bool(name),
            "position": pos, "price": p["price"],
        })
    entry["picks"] = rows
    entry["missing_names"] = sum(1 for r in rows if not r["name_known"])
    entry["unknown_positions"] = sum(1 for r in rows if r["position"] is None)
    return entry


def build_tendencies(seasons: Dict[str, Dict[str, Any]], qualifying: Optional[Set[str]] = None) -> List[Dict[str, Any]]:
    mgrs: Dict[str, Dict[str, Any]] = {}
    for year_s in sorted(seasons):
        s = seasons[year_s]
        if not s["available"]:
            continue
        first: Dict[str, Dict[str, int]] = {}  # manager -> position -> lowest overall this season
        for r in s["picks"]:
            m = r["manager"]
            if not m or m.startswith(UNMAPPED_PREFIX) or (qualifying is not None and m not in qualifying):
                continue
            t = mgrs.setdefault(m, {
                "manager": m, "seasons": 0, "unknown_positions": 0,
                "rounds_1_2": {"overall": {p: 0 for p in TENDENCY_POSITIONS}, "by_year": {}},
                "_first": {p: [] for p in FIRST_PICK_POSITIONS}, "_years": set()})
            if year_s not in t["_years"]:
                t["_years"].add(year_s)
                t["seasons"] += 1
            if r["position"] is None:
                t["unknown_positions"] += 1
                continue
            if r["round"] in EARLY_ROUNDS and r["position"] in TENDENCY_POSITIONS:
                t["rounds_1_2"]["overall"][r["position"]] += 1
                by = t["rounds_1_2"]["by_year"].setdefault(year_s, {p: 0 for p in TENDENCY_POSITIONS})
                by[r["position"]] += 1
            if r["position"] in FIRST_PICK_POSITIONS:
                seen = first.setdefault(m, {})
                if r["position"] not in seen or r["overall"] < seen[r["position"]]:
                    seen[r["position"]] = r["overall"]
        for m, seen in first.items():
            for pos, overall in seen.items():
                mgrs[m]["_first"][pos].append(overall)
    out = []
    for m in sorted(mgrs):
        t = mgrs[m]
        t["first_pick"] = {
            pos: {"seasons": len(v), "average": round(sum(v) / len(v), DECIMALS) if v else None}
            for pos, v in t.pop("_first").items()}
        t.pop("_years")
        t["rounds_1_2"]["by_year"] = dict(sorted(t["rounds_1_2"]["by_year"].items()))
        out.append(t)
    return out
