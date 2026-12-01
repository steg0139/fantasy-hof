"""Payout resolution and validation.

Explicit `payouts` in legacy_overrides.json always win. Seasons with only `rules`
are computed from the final standings, brackets and weekly scores. A tie that
splits a prize is split evenly, marked needs_review, and left to the commissioner.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .normalize import decided, game_periods

RANK_CATEGORIES = {"first": "final_rank", "second": "final_rank", "third": "final_rank"}
RANK_VALUES = {"first": 1, "second": 2, "third": 3}
LOSERS_CATEGORIES = ("losers_bracket_winner", "first_losers_bracket")
SCORE_EPSILON = 0.001


def _entry(manager: str, category: str, amount: int, computed: bool, review: bool) -> Dict[str, Any]:
    return {"manager": manager, "category": category, "amount": int(amount),
            "computed": computed, "needs_review": review}


def split(manager_list: List[str], category: str, amount: int, review: bool) -> List[Dict[str, Any]]:
    """Split a prize across tied managers. The first manager gets the remainder dollars."""
    n = len(manager_list)
    if n == 0:
        return []
    base, rem = divmod(amount, n)
    return [_entry(m, category, base + (rem if i == 0 else 0), True, review or n > 1)
            for i, m in enumerate(manager_list)]


def regular_season_leaders(teams: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Best record, tiebreak PF. Returns all teams tied on both (more than one means a tie)."""
    if not teams:
        return []
    key = lambda t: (t["wins"] + 0.5 * t["ties"], t["pf"])  # noqa: E731
    best = max(key(t) for t in teams)
    return [t for t in teams if abs(key(t)[0] - best[0]) < SCORE_EPSILON and abs(key(t)[1] - best[1]) < SCORE_EPSILON]


def week_scores(games: List[Dict[str, Any]]) -> List[Tuple[float, int, int]]:
    """(score, team_id, week) for every decided game, regular season and playoffs."""
    rows = []
    for g in games:
        if not decided(g):
            continue
        for period, hs, as_ in game_periods(g):
            rows.append((hs, g["home"], period))
            rows.append((as_, g["away"], period))
    return rows


def highest_week_winners(games: List[Dict[str, Any]]) -> Tuple[Optional[float], List[Tuple[int, int]]]:
    rows = week_scores(games)
    if not rows:
        return None, []
    top = max(r[0] for r in rows)
    return top, [(r[1], r[2]) for r in rows if abs(r[0] - top) < SCORE_EPSILON]


def compute_payouts(
    rules: Dict[str, int], teams: List[Dict[str, Any]], games: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Compute payouts from rules. Returns (entries, unresolved category notes)."""
    out: List[Dict[str, Any]] = []
    unresolved: List[str] = []
    mgr = {t["team_id"]: t["manager"] for t in teams}
    for category, amount in sorted(rules.items()):
        if category in RANK_VALUES:
            hit = [t for t in teams if t.get("final_rank") == RANK_VALUES[category]]
            if len(hit) == 1:
                out.append(_entry(hit[0]["manager"], category, amount, True, False))
            else:
                unresolved.append(category)
        elif category == "regular_season_first":
            leaders = regular_season_leaders(teams)
            if leaders:
                out += split([t["manager"] for t in leaders], category, amount, False)
            else:
                unresolved.append(category)
        elif category in LOSERS_CATEGORIES:
            hit = [t for t in teams if t.get("losers_bracket_rank") == 1]
            if len(hit) == 1:
                out.append(_entry(hit[0]["manager"], category, amount, True, False))
            else:
                unresolved.append(category)
        elif category == "highest_week":
            top, winners = highest_week_winners(games)
            if top is None:
                unresolved.append(category)
            else:
                managers = sorted({mgr[t] for t, _w in winners})
                out += split(managers, category, amount, False)
    return out, unresolved


def resolve_finances(
    year: int,
    status: str,
    override: Optional[Dict[str, Any]],
    teams: List[Dict[str, Any]],
    games: List[Dict[str, Any]],
) -> Tuple[Dict[str, Any], List[str]]:
    """Return (finances, problems). Problems are human-readable strings for the discrepancy report."""
    problems: List[str] = []
    override = override or {}
    buy_in = int(override.get("buy_in", 0))
    pot = int(override.get("pot", buy_in * len(teams)))
    payouts: List[Dict[str, Any]] = []
    explicit = override.get("payouts")
    rules = override.get("rules")
    if explicit is not None:
        payouts = [_entry(p["manager"], p["category"], p["amount"], False, False) for p in explicit]
        stated = override.get("highest_week")
        top, _w = highest_week_winners(games)
        if stated and top is not None and abs(stated["score"] - top) > SCORE_EPSILON:
            problems.append("%d: legacy highest_week score %.1f differs from ESPN max weekly score %.1f"
                            % (year, stated["score"], top))
    elif rules and status == "final":
        payouts, unresolved = compute_payouts(rules, teams, games)
        for cat in unresolved:
            problems.append("%d: could not resolve payout category %s from ESPN data" % (year, cat))
        for p in payouts:
            if p["needs_review"]:
                problems.append("%d: tie for %s; prize split evenly, commissioner review needed (%s)"
                                % (year, p["category"], p["manager"]))
    check = bool(payouts) or (status == "final" and pot > 0)
    total = sum(p["amount"] for p in payouts)
    if check and total != pot:
        problems.append("%d: payouts sum to %d but the pot is %d" % (year, total, pot))
        for p in payouts:
            p["needs_review"] = True
    if explicit is None:
        payouts.sort(key=lambda p: (p["category"], p["manager"]))  # explicit payouts keep their order
    return {"buy_in": buy_in, "pot": pot, "payouts": payouts}, problems
