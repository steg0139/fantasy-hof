"""Waiver wire activity: successful player pickups per season and manager, plus all-time totals.

A move is an executed ADD item of a WAIVER transaction (a waiver claim) or of a FREEAGENT
transaction (a free-agent add). `normalize.normalize_transactions` already drops every
transaction whose status is not EXECUTED, so failed (FAILED_*), cancelled and still pending
claims never reach this module. The DROP that comes with an add is a separate item and is
not counted, and standalone drops (ROSTER), lineup changes and trades have no ADD item of
those two types. Each ADD item is one move, so an add, a drop and a re-add of the same
player in one week is two moves.

Managers come from the season model, so the owners_map mapping applies (merged owner ids and
accounts are one manager).

A season is "not available" instead of zeros when ESPN's transaction data looks incomplete.
Detection (see `availability`): the weekly transaction request is made once per scoring
period; ESPN returns at least some transaction record of any kind (draft, roster move, lineup
change, waiver) for every period of a season it really keeps, even a quiet one. A season is
not available when no weekly data was fetched, or when any period has no record at all. For a
season in progress the newest period is exempt because it may have just started.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

CLAIM_TYPE = "WAIVER"
FREE_AGENT_TYPE = "FREE_AGENT"


def availability(model: Dict[str, Any]) -> Tuple[bool, Optional[str], int, int]:
    """(available, reason, periods checked, periods with at least one transaction record)."""
    cov = model.get("tx_coverage") or {}
    periods: List[int] = sorted(cov.get("periods") or [])
    with_records = set(cov.get("record_periods") or [])
    if not periods:
        return False, "No weekly transaction data was fetched for this season.", 0, 0
    checked = periods[:-1] if model.get("status") == "in_progress" and len(periods) > 1 else periods
    empty = [p for p in checked if p not in with_records]
    have = len(checked) - len(empty)
    if empty and not have:
        return False, "ESPN returned no transaction records for any of the %d weeks." % len(checked), len(checked), 0
    if empty:
        return (False, "ESPN returned no transaction records for week%s %s of %d."
                % ("s" if len(empty) > 1 else "", ", ".join(str(p) for p in empty), len(checked)),
                len(checked), have)
    return True, None, len(checked), have


def build_season(model: Dict[str, Any]) -> Dict[str, Any]:
    ok, reason, checked, with_records = availability(model)
    entry: Dict[str, Any] = {
        "status": model["status"], "available": ok, "reason": reason,
        "periods_checked": checked, "periods_with_records": with_records,
        "teams": [], "leaders": [], "leader_total": None, "total_moves": None,
    }
    if not ok:
        return entry
    counts: Dict[str, Dict[str, int]] = {
        t["manager"]: {"claims": 0, "free_agent_adds": 0} for t in model["teams"]}
    by_team = {t["team_id"]: t["manager"] for t in model["teams"]}
    for tx in model["transactions"]:
        manager = by_team.get(tx["team_id"])
        if manager is None:
            continue
        if tx["type"] == CLAIM_TYPE:
            counts[manager]["claims"] += 1
        elif tx["type"] == FREE_AGENT_TYPE:
            counts[manager]["free_agent_adds"] += 1
    teams = [{"manager": m, "claims": c["claims"], "free_agent_adds": c["free_agent_adds"],
              "total": c["claims"] + c["free_agent_adds"]} for m, c in counts.items()]
    teams.sort(key=lambda r: (-r["total"], r["manager"]))
    top = teams[0]["total"] if teams else 0
    entry["teams"] = teams
    entry["total_moves"] = sum(t["total"] for t in teams)
    if top > 0:
        entry["leaders"] = sorted(t["manager"] for t in teams if t["total"] == top)
        entry["leader_total"] = top
    return entry


def build_all_time(seasons: Dict[str, Dict[str, Any]], qualifying: Optional[Set[str]] = None) -> List[Dict[str, Any]]:
    """Per-manager totals over available seasons (the in-progress one included, as a running total).

    Season leader counts and the single-season record use finished seasons only, so a
    season in progress cannot hold a provisional record or leader credit."""
    rows: Dict[str, Dict[str, Any]] = {}
    for year_s in sorted(seasons):
        s = seasons[year_s]
        if not s["available"]:
            continue
        final = s["status"] == "final"
        for t in s["teams"]:
            if qualifying is not None and t["manager"] not in qualifying:
                continue
            r = rows.setdefault(t["manager"], {
                "manager": t["manager"], "claims": 0, "free_agent_adds": 0, "total": 0,
                "seasons_counted": 0, "seasons_led": 0, "best_total": 0, "best_year": None})
            r["claims"] += t["claims"]
            r["free_agent_adds"] += t["free_agent_adds"]
            r["total"] += t["total"]
            r["seasons_counted"] += 1
            if final and t["manager"] in s["leaders"]:
                r["seasons_led"] += 1
            if final and (r["best_year"] is None or t["total"] > r["best_total"]):
                r["best_total"], r["best_year"] = t["total"], int(year_s)
    return sorted(rows.values(), key=lambda r: (-r["total"], r["manager"]))
