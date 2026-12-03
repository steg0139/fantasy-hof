"""Synthetic ESPN-shaped data. Probe files are used for shape reference only.

Scores are 200 - 10 * team_id (+ a small week term), so the lower team id always wins
and the standings equal the team ids.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

SENTINEL_S2 = "SENTINEL-S2-COOKIE-VALUE-123"
SENTINEL_SWID = "{SENTINEL-SWID-0000}"

NAMES = ["Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf", "Hotel", "India", "Juliet",
         "Kilo", "Lima"]

OWNERS_MAP = {"managers": {
    "alpha-a": {"display_name": "Alpha A", "aliases": ["Alpha"], "espn_owner_ids": ["{ID-1}"], "active_years": None},
    "bravo-b": {"display_name": "Bravo B", "aliases": ["Bravo"], "espn_owner_ids": ["{ID-2}"], "active_years": None},
    "john-i": {"display_name": "John I", "aliases": ["Johnny"], "espn_owner_ids": [], "active_years": None},
    "john-b": {"display_name": "John B", "aliases": ["Johnny"], "espn_owner_ids": [], "active_years": None},
    **{"team-%d" % i: {"display_name": "Team %d" % i, "aliases": [NAMES[i - 1]],
                       "espn_owner_ids": ["{ID-%d}" % i], "active_years": None} for i in range(3, 13)},
}}


def owner_id(team_id: int) -> str:
    return "{ID-%d}" % team_id


def score(team_id: int, week: int) -> float:
    return round(200.0 - 10 * team_id + week * 0.1, 2)


def circle_rounds(n: int) -> List[List[Tuple[int, int]]]:
    ids = list(range(1, n + 1))
    rounds = []
    for _ in range(n - 1):
        rounds.append([(ids[i], ids[n - 1 - i]) for i in range(n // 2)])
        ids = [ids[0]] + [ids[-1]] + ids[1:-1]
    return rounds


def game(week: int, a: int, b: Optional[int], tier: str = "NONE", decided: bool = True) -> Dict[str, Any]:
    home = {"teamId": a, "totalPoints": score(a, week) if decided else 0.0}
    out: Dict[str, Any] = {"matchupPeriodId": week, "home": home, "playoffTierType": tier,
                           "winner": "UNDECIDED"}
    if b is not None:
        out["away"] = {"teamId": b, "totalPoints": score(b, week) if decided else 0.0}
        if decided:
            out["winner"] = "HOME" if score(a, week) > score(b, week) else "AWAY"
    else:
        out["winner"] = "HOME"
    return out


def make_raw(n_teams: int, reg_weeks: int, playoff_teams: int, playoffs: str,
             members: bool = True) -> Dict[str, Any]:
    """playoffs: 'single8', 'dual6' or 'none'."""
    schedule: List[Dict[str, Any]] = []
    rounds = circle_rounds(n_teams)
    for w in range(1, reg_weeks + 1):
        for a, b in rounds[(w - 1) % len(rounds)]:
            schedule.append(game(w, a, b))
    p = reg_weeks
    if playoffs == "single8":
        for a, b in [(1, 8), (4, 5), (3, 6), (2, 7)]:
            schedule.append(game(p + 1, a, b, "WINNERS_BRACKET"))
        for a, b in [(1, 4), (2, 3)]:
            schedule.append(game(p + 2, a, b, "WINNERS_BRACKET"))
        schedule.append(game(p + 3, 1, 2, "WINNERS_BRACKET"))
        schedule.append(game(p + 3, 3, 4, "WINNERS_BRACKET"))
    elif playoffs == "dual6":
        for a, b in [(3, 6), (4, 5)]:
            schedule.append(game(p + 1, a, b, "WINNERS_BRACKET"))
        for bye in (1, 2):
            schedule.append(game(p + 1, bye, None, "WINNERS_BRACKET"))
        for a, b in [(1, 4), (2, 3)]:
            schedule.append(game(p + 2, a, b, "WINNERS_BRACKET"))
        schedule.append(game(p + 3, 1, 2, "WINNERS_BRACKET"))
        schedule.append(game(p + 3, 3, 4, "WINNERS_CONSOLATION_LADDER"))
        schedule.append(game(p + 2, 5, 6, "WINNERS_CONSOLATION_LADDER"))  # the round 1 losers, week 1 of 2
        for a, b in [(9, 12), (10, 11)]:
            schedule.append(game(p + 1, a, b, "LOSERS_CONSOLATION_LADDER"))
        for a, b in [(7, 10), (8, 9)]:
            schedule.append(game(p + 2, a, b, "LOSERS_CONSOLATION_LADDER"))
        schedule.append(game(p + 3, 7, 8, "LOSERS_CONSOLATION_LADDER"))
        schedule.append(game(p + 3, 9, 10, "LOSERS_CONSOLATION_LADDER"))  # round 2 losers
        schedule.append(game(p + 2, 11, 12, "LOSERS_CONSOLATION_LADDER"))  # round 1 losers, week 1 of 2
    teams = [{"id": i, "name": "%s FC" % NAMES[i - 1], "owners": [owner_id(i)], "rankCalculatedFinal": i}
             for i in range(1, n_teams + 1)]
    mem = [{"id": owner_id(i), "displayName": "espn%d" % i, "firstName": NAMES[i - 1], "lastName": "X"}
           for i in range(1, n_teams + 1)] if members else []
    return {
        "teams": teams, "members": mem, "schedule": schedule,
        "settings": {"scheduleSettings": {"matchupPeriodCount": reg_weeks, "playoffTeamCount": playoff_teams},
                     "draftSettings": {"type": "SNAKE"}},
        "status": {"currentMatchupPeriod": reg_weeks + 3},
        "draftDetail": {"picks": []},
    }
