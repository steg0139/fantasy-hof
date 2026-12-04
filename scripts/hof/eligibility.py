"""Who counts in all-time and rivalry stats.
A manager qualifies when they had a team in at least MIN_SEASONS_ALL_TIME seasons, the season in progress
included. Seasons are counted per mapped manager slug, so merged accounts count as one manager (Kathleen
includes the seasons played under the merged Thomas George account). Unmapped owners never qualify.
Managers who do not qualify stay in every single-season table and keep their own profile page.
"""
from __future__ import annotations
from typing import Any, Dict, Set
from .normalize import UNMAPPED_PREFIX

MIN_SEASONS_ALL_TIME = 3


def season_counts(seasons: Dict[int, Dict[str, Any]]) -> Dict[str, int]:
    """manager slug -> number of seasons in which they had a team."""
    years: Dict[str, Set[int]] = {}
    for year, s in seasons.items():
        for t in s["teams"]:
            m = t["manager"]
            if m and not m.startswith(UNMAPPED_PREFIX):
                years.setdefault(m, set()).add(year)
    return {m: len(y) for m, y in sorted(years.items())}


def qualifying_managers(seasons: Dict[int, Dict[str, Any]]) -> Set[str]:
    return {m for m, n in season_counts(seasons).items() if n >= MIN_SEASONS_ALL_TIME}
