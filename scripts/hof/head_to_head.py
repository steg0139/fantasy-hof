"""All-time head-to-head records between managers, with nemesis and favorite victim.

Every decided game (regular season and playoffs; byes and undecided games are not games) counts once for each
side. Games are attributed to the mapped manager slug, so merged owners (Kathleen with Thomas George, Gabby's
two accounts) count as one manager, and unmapped owners and a manager playing themselves are skipped.
Nemesis is the opponent with the worst win percentage and favorite victim the one with the best, among
opponents met at least MIN_GAMES_RIVALRY times. Ties on percentage go to the opponent with more games, then to the
lower slug. A tie in a game counts as half a win.
An active manager (one with a team in the current season) only gets nemesis and favorite victim from opponents who
are also active this season, so the pick changes as members come and go. A former manager chooses among all
qualifying opponents. The opponent table always lists every qualifying opponent. Active is computed from the
CURRENT_YEAR season model on every run (also in --current-only and --from-cache), so it follows season rollover.
Managers who played fewer than MIN_SEASONS_ALL_TIME seasons are not rivals: they never appear as an
opponent row, nemesis or favorite victim, and their own entries have no nemesis or victim. Games between two
qualifying managers still count in every season, including seasons a non-qualifying manager played in.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set

from .normalize import UNMAPPED_PREFIX, decided

MIN_GAMES_RIVALRY = 5


def _pct(wins: int, losses: int, ties: int) -> float:
    games = wins + losses + ties
    return round((wins + 0.5 * ties) / games, 4) if games else 0.0


def active_managers(seasons: Dict[int, Dict[str, Any]], current_year: Optional[int]) -> Set[str]:
    """Mapped manager slugs with a team in `current_year`."""
    teams = (seasons.get(current_year) or {}).get("teams", []) if current_year is not None else []
    return {t["manager"] for t in teams if t.get("manager") and not t["manager"].startswith(UNMAPPED_PREFIX)}


def _pick(rows: List[Dict[str, Any]], worst: bool, pool: Optional[Set[str]] = None) -> Optional[Dict[str, Any]]:
    eligible = [r for r in rows if r["games"] >= MIN_GAMES_RIVALRY and (pool is None or r["opponent"] in pool)]
    if not eligible:
        return None
    sign = 1 if worst else -1
    return sorted(eligible, key=lambda r: (sign * r["win_pct"], -r["games"], r["opponent"]))[0]


def build_head_to_head(seasons: Dict[int, Dict[str, Any]], qualifying: Optional[Set[str]] = None,
                       current_year: Optional[int] = None) -> Dict[str, Any]:
    """{min_games, managers: {slug: {opponents, nemesis, favorite_victim, rival_pool}}}. `qualifying` None means
    everyone. rival_pool is "current_members" for an active manager and "all" for a former one."""
    active = active_managers(seasons, current_year)
    tally: Dict[str, Dict[str, Dict[str, float]]] = {}

    def add(me: str, opp: str, mine: float, theirs: float) -> None:
        r = tally.setdefault(me, {}).setdefault(opp, {"wins": 0, "losses": 0, "ties": 0, "pf": 0.0, "pa": 0.0})
        r["wins"] += mine > theirs
        r["losses"] += mine < theirs
        r["ties"] += mine == theirs
        r["pf"] += mine
        r["pa"] += theirs

    for _year, s in sorted(seasons.items()):
        who = {t["team_id"]: t["manager"] for t in s["teams"]}
        for g in s["games"]:
            if not decided(g):
                continue
            a, b = who.get(g["home"]), who.get(g["away"])
            if not a or not b or a == b or a.startswith(UNMAPPED_PREFIX) or b.startswith(UNMAPPED_PREFIX):
                continue
            add(a, b, g["home_score"], g["away_score"])
            add(b, a, g["away_score"], g["home_score"])
    managers: Dict[str, Any] = {}
    for me in sorted(tally):
        rows = []
        for opp in sorted(tally[me]):
            if qualifying is not None and opp not in qualifying:
                continue
            r = tally[me][opp]
            w, l, t = int(r["wins"]), int(r["losses"]), int(r["ties"])
            rows.append({"opponent": opp, "games": w + l + t, "wins": w, "losses": l, "ties": t,
                         "win_pct": _pct(w, l, t), "pf": round(r["pf"], 2), "pa": round(r["pa"], 2)})
        rival = qualifying is None or me in qualifying
        pool = active if me in active else None
        managers[me] = {"opponents": rows, "nemesis": _pick(rows, True, pool) if rival else None,
                        "favorite_victim": _pick(rows, False, pool) if rival else None,
                        "rival_pool": "current_members" if pool is not None else "all"}
    return {"min_games": MIN_GAMES_RIVALRY, "managers": managers}
