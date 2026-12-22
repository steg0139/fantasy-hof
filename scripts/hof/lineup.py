"""Lineup efficiency: the best lineup a team could have started each regular-season week.
Slots come from the season's `lineup_slots` (ESPN lineupSlotCounts). Starting slots and who may fill them:
  0 QB, 2 RB, 4 WR, 6 TE, 16 D/ST, 17 K, 3 RB/WR, 5 WR/TE, 7 OP (QB/RB/WR/TE), 23 FLEX (RB/WR/TE).
Bench (20) and IR (21) are not starting slots, and IR players are not in the pool. The optimal lineup is an
exact maximum-weight assignment of players to slots (Hungarian algorithm), never greedy, so a flex or combo slot
is used where it adds the most points. A slot nobody eligible can fill stays empty (0 points).
A player's position comes from the season's players, then from the position ESPN sent with the lineup row, then
from the single-position slot he started in during the season, and negative ids are D/ST. A player still
unknown is left out of the pool unless he actually started: a starter is always allowed to keep the slot
he started in, so optimal is never below actual. Unknown players are counted per team-week, so optimal is a
lower bound when that count is above zero.
Starter points come from the weekly lineup rows; `score_mismatch_weeks` counts team-weeks where they differ
from the official game score by more than MISMATCH (ESPN stat corrections, seen in 2018 and one week of 2021).
Only regular-season weeks with a decided game count in the top-level numbers. Playoff team-weeks are a
separate `playoffs` section (playoffs.py: only games that count in the bracket, never mixed in). A season is "not available" when ESPN's cache has no
bench rows (2016 and 2017 hold starters only), because points left on the bench cannot be known then.
"""
from __future__ import annotations
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from .normalize import BENCH_SLOTS, UNMAPPED_PREFIX, decided
from .playoffs import counted_games, team_periods
IR_SLOT = 21
BENCH_SLOT = 20
ELIGIBLE: Dict[int, Tuple[str, ...]] = {
    0: ("QB",), 2: ("RB",), 4: ("WR",), 6: ("TE",), 16: ("D/ST",), 17: ("K",),
    3: ("RB", "WR"), 5: ("WR", "TE"), 7: ("QB", "RB", "WR", "TE"), 23: ("RB", "WR", "TE"),
}
SLOT_POSITION = {0: "QB", 2: "RB", 4: "WR", 6: "TE", 16: "D/ST", 17: "K"}
DECIMALS = 2
BIG = 1e9
EMPTY_PLAYOFFS: Dict[str, Any] = {
    "available": False, "reason": "No playoff game has been played yet.", "weeks": [], "teams": [],
    "weekly_blunders": [], "best_setters": [], "worst_setters": [], "rows": [], "score_mismatch_weeks": 0}
# A carried season from before playoff sections existed. The next rebuild of that season fills it in.
NOT_COMPUTED = "Not available yet: playoff lineups for this season are added by the next data refresh."
MISMATCH = 0.5  # starter points this far from the official game score count as a mismatch (stat corrections)
def slot_list(lineup_slots: Dict[Any, int]) -> List[int]:
    """Starting slot ids, one entry per seat, in a fixed order."""
    counts = {int(k): int(v) for k, v in lineup_slots.items()}
    out: List[int] = []
    for slot in sorted(counts):
        if slot in ELIGIBLE:
            out += [slot] * counts[slot]
    return out
def _hungarian_max(weights: List[List[Optional[float]]]) -> float:
    """Best total of a one-player-per-seat assignment. weights[seat][option] is points, None when not allowed.
    Rows (seats) must not outnumber columns; the caller adds one always-allowed 0-point column per seat."""
    n, m = len(weights), len(weights[0]) if weights else 0
    if n == 0:
        return 0.0
    cost = [[BIG if w is None else -w for w in row] for row in weights]
    u, v = [0.0] * (n + 1), [0.0] * (m + 1)
    p, way = [0] * (m + 1), [0] * (m + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [float("inf")] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], float("inf"), 0
            for j in range(1, m + 1):
                if used[j]:
                    continue
                cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                if cur < minv[j]:
                    minv[j], way[j] = cur, j0
                if minv[j] < delta:
                    delta, j1 = minv[j], j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
    return -sum(cost[p[j] - 1][j - 1] for j in range(1, m + 1) if p[j])
def optimal_points(seats: List[int], pool: List[Dict[str, Any]]) -> float:
    """Maximum starter points. pool rows: {position, points, started_slot}; started_slot may be None."""
    if not seats:
        return 0.0
    rows: List[List[Optional[float]]] = []
    for seat in seats:
        allowed = ELIGIBLE[seat]
        row: List[Optional[float]] = []
        for pl in pool:
            ok = pl["position"] in allowed or pl["started_slot"] == seat
            row.append(pl["points"] if ok else None)
        row += [0.0] * len(seats)  # an empty seat
        rows.append(row)
    return _hungarian_max(rows)
def infer_positions(weekly: Dict[int, Dict[int, List[Dict[str, Any]]]]) -> Dict[int, str]:
    """Position of each player from the single-position slots he started in during the season."""
    votes: Dict[int, Dict[str, int]] = {}
    for weeks in weekly.values():
        for rows in weeks.values():
            for r in rows:
                pos = SLOT_POSITION.get(r["slot"])
                if pos:
                    v = votes.setdefault(r["player_id"], {})
                    v[pos] = v.get(pos, 0) + 1
    return {pid: sorted(v.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] for pid, v in votes.items()}
def resolve_position(pid: int, row: Dict[str, Any], players: Dict[int, Dict[str, Any]],
                     inferred: Dict[int, str]) -> Optional[str]:
    known = (players.get(pid) or {}).get("position")
    if known and known != "?":
        return known
    if row.get("position") and row["position"] != "?":
        return row["position"]
    if pid in inferred:
        return inferred[pid]
    if pid < 0:
        return "D/ST"
    return None
def _player_name(pid: int, row: Dict[str, Any], players: Dict[int, Dict[str, Any]]) -> Optional[str]:
    name = (players.get(pid) or {}).get("name")
    if name and not name.startswith("Player "):
        return name
    return row.get("name") or None
def team_week(seats: List[int], rows: List[Dict[str, Any]], players: Dict[int, Dict[str, Any]],
              inferred: Dict[int, str]) -> Dict[str, Any]:
    """Actual and optimal starter points for one team and week, plus the best player left on the bench."""
    pool: List[Dict[str, Any]] = []
    actual = 0.0
    unknown = 0
    top_bench: Optional[Dict[str, Any]] = None
    for r in sorted(rows, key=lambda r: (r["slot"], r["player_id"])):
        pid, slot, pts = r["player_id"], r["slot"], r["points"]
        started = slot not in BENCH_SLOTS
        if started:
            actual += pts
        if slot == IR_SLOT:
            continue
        pos = resolve_position(pid, r, players, inferred)
        if pos is None:
            unknown += 1
            if not started:
                continue
        pool.append({"position": pos, "points": pts, "started_slot": slot if started else None})
        if slot == BENCH_SLOT and (top_bench is None or pts > top_bench["points"]):
            top_bench = {"player_id": pid, "name": _player_name(pid, r, players), "position": pos,
                         "points": round(pts, DECIMALS)}
    best = max(optimal_points(seats, pool), actual)  # never below what was actually started
    actual, best = round(actual, DECIMALS), round(best, DECIMALS)
    return {
        "actual": actual, "optimal": best, "bench_left": round(best - actual, DECIMALS),
        "efficiency": round(100.0 * actual / best, DECIMALS) if best > 0 else 100.0,
        "unknown_players": unknown, "top_bench": top_bench,
    }
def availability(model: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    weekly = model.get("weekly") or {}
    if not weekly or not model.get("lineup_slots"):
        return False, "No weekly lineups were fetched for this season."
    if not any(r["slot"] == BENCH_SLOT for weeks in weekly.values() for rows in weeks.values() for r in rows):
        return False, "ESPN's data for this season lists starters only, with no bench players, so points left on the bench are unknown."
    return True, None
def _ids(model: Dict[str, Any]) -> Dict[int, Dict[str, Any]]:
    return {t["team_id"]: t for t in model["teams"]}
def _summarize(rows: List[Dict[str, Any]], official: Dict[Tuple[int, int], float]) -> Dict[str, Any]:
    """Weeks, per-team totals, weekly blunders and best/worst setters for a list of team-week rows."""
    out: Dict[str, Any] = {"weeks": [], "teams": [], "weekly_blunders": [], "best_setters": [],
                           "worst_setters": [], "rows": [], "score_mismatch_weeks": 0}
    out["rows"] = [{k: v for k, v in r.items() if k != "top_bench"} for r in rows]  # top_bench only on blunders
    out["weeks"] = sorted({r["week"] for r in rows})
    out["score_mismatch_weeks"] = sum(1 for r in rows if abs(r["actual"] - official[(r["team_id"], r["week"])]) > MISMATCH)
    # per-team season totals
    totals: Dict[int, Dict[str, Any]] = {}
    for r in rows:
        t = totals.setdefault(r["team_id"], {
            "team_id": r["team_id"], "manager": r["manager"], "team_name": r["team_name"], "weeks": 0,
            "actual": 0.0, "optimal": 0.0, "bench_left": 0.0, "perfect_weeks": 0, "unknown_players": 0})
        t["weeks"] += 1
        t["actual"] += r["actual"]
        t["optimal"] += r["optimal"]
        t["bench_left"] += r["bench_left"]
        t["perfect_weeks"] += 1 if r["bench_left"] == 0 else 0
        t["unknown_players"] += r["unknown_players"]
    team_rows = []
    for t in sorted(totals.values(), key=lambda t: t["team_id"]):
        t["actual"], t["optimal"], t["bench_left"] = (round(t[k], DECIMALS) for k in ("actual", "optimal", "bench_left"))
        t["efficiency"] = round(100.0 * t["actual"] / t["optimal"], DECIMALS) if t["optimal"] > 0 else 100.0
        team_rows.append(t)
    out["teams"] = team_rows
    if team_rows:
        top = max(t["efficiency"] for t in team_rows)
        low = min(t["efficiency"] for t in team_rows)
        out["best_setters"] = sorted(t["manager"] for t in team_rows if t["efficiency"] == top)
        out["worst_setters"] = sorted(t["manager"] for t in team_rows if t["efficiency"] == low)
    by_week: Dict[int, List[Dict[str, Any]]] = {}
    for r in rows:
        by_week.setdefault(r["week"], []).append(r)
    for week in sorted(by_week):
        worst = max(r["bench_left"] for r in by_week[week])
        for r in by_week[week]:
            if r["bench_left"] == worst and worst > 0:
                out["weekly_blunders"].append(_blunder(week, r))
    return out
def _rows(model: Dict[str, Any], wanted: Dict[int, Set[int]]) -> List[Dict[str, Any]]:
    """Team-week rows for the (team, scoring period) pairs in `wanted` that have lineup rows."""
    seats = slot_list(model["lineup_slots"])
    teams = _ids(model)
    players = model.get("players") or {}
    inferred = infer_positions(model["weekly"])
    rows: List[Dict[str, Any]] = []
    for tid in sorted(model["weekly"]):
        team = teams.get(tid)
        if team is None:
            continue
        for week in sorted(model["weekly"][tid]):
            if week not in wanted.get(tid, set()):
                continue
            m = team_week(seats, model["weekly"][tid][week], players, inferred)
            rows.append({"team_id": tid, "manager": team["manager"], "team_name": team["team_name"],
                         "week": week, **m})
    rows.sort(key=lambda r: (r["week"], r["team_id"]))
    return rows
def _playoff_section(model: Dict[str, Any], bracket: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Playoff team-weeks: only decided games that count in the bracket, so byes and the ignored second
    week of the 5th/6th place pair have none. Same lineup logic and caveats as the regular season."""
    official = team_periods(counted_games(model, bracket))
    rows = _rows(model, {tid: set(per) for tid, per in official.items()})
    if not rows:
        return dict(EMPTY_PLAYOFFS)
    keyed = {(tid, p): pts for tid, per in official.items() for p, pts in per.items()}
    return {"available": True, "reason": None, **_summarize(rows, keyed)}
def build_season(model: Dict[str, Any], bracket: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Regular-season entry (top level) plus a separate `playoffs` section built from `bracket`."""
    ok, reason = availability(model)
    entry: Dict[str, Any] = {
        "status": model["status"], "available": ok, "reason": reason,
        "weeks": [], "teams": [], "weekly_blunders": [], "best_setters": [], "worst_setters": [],
        "rows": [], "score_mismatch_weeks": 0,
        "playoffs": dict(EMPTY_PLAYOFFS, reason=reason),
    }
    if not ok:
        return entry
    played: Dict[int, set] = {}  # team -> scoring periods of decided regular-season games
    official: Dict[Tuple[int, int], float] = {}
    for g in model["games"]:
        if g["is_playoff"] or not decided(g):
            continue
        official[(g["home"], g["week"])], official[(g["away"], g["week"])] = g["home_score"], g["away_score"]
        played.setdefault(g["home"], set()).add(g["week"])
        played.setdefault(g["away"], set()).add(g["week"])
    entry.update(_summarize(_rows(model, played), official))
    entry["playoffs"] = _playoff_section(model, bracket)
    return entry
def _blunder(week: int, r: Dict[str, Any]) -> Dict[str, Any]:
    return {"week": week, "team_id": r["team_id"], "manager": r["manager"], "team_name": r["team_name"],
            "actual": r["actual"], "optimal": r["optimal"], "bench_left": r["bench_left"],
            "top_bench": r["top_bench"]}
def _all_time(seasons: Dict[str, Dict[str, Any]], qualifying: Optional[Set[str]],
              section: Callable[[Dict[str, Any]], Optional[Dict[str, Any]]]) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """Per manager totals and the biggest bench blunder over the seasons whose `section` is available."""
    totals: Dict[str, Dict[str, Any]] = {}
    biggest: Optional[Dict[str, Any]] = None
    for year_s in sorted(seasons):
        s = seasons[year_s]
        sec = section(s)
        if not s["available"] or not sec or not sec["available"]:
            continue
        for t in sec["teams"]:
            if t["manager"].startswith(UNMAPPED_PREFIX) or (qualifying is not None and t["manager"] not in qualifying):
                continue
            a = totals.setdefault(t["manager"], {
                "manager": t["manager"], "seasons": 0, "weeks": 0, "actual": 0.0, "optimal": 0.0,
                "bench_left": 0.0, "perfect_weeks": 0, "best_year": None, "best_efficiency": None,
                "worst_year": None, "worst_efficiency": None})
            a["seasons"] += 1
            a["weeks"] += t["weeks"]
            a["actual"] += t["actual"]
            a["optimal"] += t["optimal"]
            a["bench_left"] += t["bench_left"]
            a["perfect_weeks"] += t["perfect_weeks"]
            if s["status"] == "final":
                if a["best_efficiency"] is None or t["efficiency"] > a["best_efficiency"]:
                    a["best_year"], a["best_efficiency"] = int(year_s), t["efficiency"]
                if a["worst_efficiency"] is None or t["efficiency"] < a["worst_efficiency"]:
                    a["worst_year"], a["worst_efficiency"] = int(year_s), t["efficiency"]
        for b in sec["weekly_blunders"]:
            if biggest is None or b["bench_left"] > biggest["bench_left"]:
                biggest = dict(b, year=int(year_s))
    managers = []
    for a in totals.values():
        a["actual"], a["optimal"], a["bench_left"] = (round(a[k], DECIMALS) for k in ("actual", "optimal", "bench_left"))
        a["efficiency"] = round(100.0 * a["actual"] / a["optimal"], DECIMALS) if a["optimal"] > 0 else 100.0
        managers.append(a)
    managers.sort(key=lambda a: (-a["efficiency"], a["manager"]))
    return managers, biggest
def build_all_time(seasons: Dict[str, Dict[str, Any]], qualifying: Optional[Set[str]] = None) -> Dict[str, Any]:
    """Per manager over available seasons (a season in progress counts as a running total), plus the
    single biggest bench blunder ever (finished and current seasons alike; ties list the earliest first).
    The playoff table and the biggest playoff blunder are built the same way from each season's separate
    `playoffs` section and never include regular-season weeks."""
    managers, biggest = _all_time(seasons, qualifying, lambda s: s)
    playoff_managers, playoff_biggest = _all_time(seasons, qualifying, lambda s: s.get("playoffs"))
    return {"all_time": managers, "biggest_blunder": biggest,
            "all_time_playoffs": playoff_managers, "biggest_playoff_blunder": playoff_biggest}
