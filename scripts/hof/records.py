"""Single-game records and manager career aggregates.

Single-game records include playoff weeks and carry an is_playoff flag. Each list
holds the top 5. Season PF records use regular-season points of finished seasons.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set

from .normalize import UNMAPPED_PREFIX, decided, game_periods

TOP_N = 5
FEE_START_YEAR = 2020  # entry fees count toward net profit from this year on
DEFAULT_CURRENT_PRIZE = 40


def _week_rows(season: Dict[str, Any]) -> List[Dict[str, Any]]:
    team = {t["team_id"]: t for t in season["teams"]}
    rows = []
    for g in season["games"]:
        if not decided(g):
            continue
        for period, hs, as_ in game_periods(g):
            for me, opp, score in ((g["home"], g["away"], hs), (g["away"], g["home"], as_)):
                rows.append({
                    "score": score, "manager": team[me]["manager"], "team_name": team[me]["team_name"],
                    "year": season["year"], "week": period, "opponent": team[opp]["manager"],
                    "is_playoff": g["is_playoff"],
                })
    return rows


def _game_rows(season: Dict[str, Any]) -> List[Dict[str, Any]]:
    team = {t["team_id"]: t for t in season["teams"]}
    rows = []
    for g in season["games"]:
        if not decided(g) or g["winner"] == "TIE":
            continue
        home_wins = g["winner"] == "HOME"
        w, l = (g["home"], g["away"]) if home_wins else (g["away"], g["home"])
        ws, ls = (g["home_score"], g["away_score"]) if home_wins else (g["away_score"], g["home_score"])
        rows.append({
            "margin": round(abs(ws - ls), 2), "winner": team[w]["manager"], "loser": team[l]["manager"],
            "winner_score": ws, "loser_score": ls, "year": season["year"], "week": g["week"],
            "is_playoff": g["is_playoff"],
        })
    return rows


def season_avg(season: Dict[str, Any]) -> float:
    """League mean weekly team score: total team pf over total team games (0.0 with no games)."""
    games = sum(t["wins"] + t["losses"] + t["ties"] for t in season["teams"])
    return sum(t["pf"] for t in season["teams"]) / games if games else 0.0


def _pct(value: float, avg: float) -> float:
    return round(value / avg * 100, 1)


def build_records(
    seasons: Dict[int, Dict[str, Any]], current_year: int, current_prize: int = DEFAULT_CURRENT_PRIZE
) -> Dict[str, Any]:
    weeks: List[Dict[str, Any]] = []
    games: List[Dict[str, Any]] = []
    for _y, s in sorted(seasons.items()):
        weeks += _week_rows(s)
        games += _game_rows(s)
    pf_rows = []
    for y, s in sorted(seasons.items()):
        if s["status"] != "final":
            continue
        for t in s["teams"]:
            pf_rows.append({"pf": t["pf"], "manager": t["manager"], "year": y})
    current_high: Optional[Dict[str, Any]] = None
    cur = seasons.get(current_year)
    if cur and cur["status"] == "in_progress":
        rows = [r for r in _week_rows(cur)]
        if rows:
            best = sorted(rows, key=lambda r: (-r["score"], r["week"], r["manager"]))[0]
            current_high = dict(best)
            current_high["prize"] = current_prize
    avgs = {y: season_avg(s) for y, s in seasons.items()}
    levels = [y for y in sorted(avgs) if avgs[y] > 0]
    pct_weeks = [dict(r, pct=_pct(r["score"], avgs[r["year"]]), season_avg=round(avgs[r["year"]], 2))
                 for r in weeks if avgs.get(r["year"])]
    pct_games = [dict(r, pct=_pct(r["margin"], avgs[r["year"]]), season_avg=round(avgs[r["year"]], 2))
                 for r in games if avgs.get(r["year"])]
    pct_pf = []
    for y, s in sorted(seasons.items()):
        if s["status"] != "final" or not avgs[y]:
            continue
        for t in s["teams"]:
            played = t["wins"] + t["losses"] + t["ties"]
            if played:
                pct_pf.append({"pf": t["pf"], "manager": t["manager"], "year": y,
                               "pct": _pct(t["pf"] / played, avgs[y]), "season_avg": round(avgs[y], 2)})
    percent = {
        "highest_week": sorted(pct_weeks, key=lambda r: (-r["pct"], r["year"], r["week"], r["manager"]))[:TOP_N],
        "lowest_week": sorted(pct_weeks, key=lambda r: (r["pct"], r["year"], r["week"], r["manager"]))[:TOP_N],
        "biggest_blowout": sorted(pct_games, key=lambda r: (-r["pct"], r["year"], r["week"], r["winner"]))[:TOP_N],
        "highest_season_pf": sorted(pct_pf, key=lambda r: (-r["pct"], r["year"], r["manager"]))[:TOP_N],
    }
    return {
        "highest_week": sorted(weeks, key=lambda r: (-r["score"], r["year"], r["week"], r["manager"]))[:TOP_N],
        "lowest_week": sorted(weeks, key=lambda r: (r["score"], r["year"], r["week"], r["manager"]))[:TOP_N],
        "biggest_blowout": sorted(games, key=lambda r: (-r["margin"], r["year"], r["week"], r["winner"]))[:TOP_N],
        "closest_game": sorted(games, key=lambda r: (r["margin"], r["year"], r["week"], r["winner"]))[:TOP_N],
        "highest_season_pf": sorted(pf_rows, key=lambda r: (-r["pf"], r["year"], r["manager"]))[:TOP_N],
        "current_season_high": current_high,
        "percent": percent,
        "season_levels": [{"year": y, "avg_weekly_score": round(avgs[y], 2)} for y in levels],
    }


def build_managers(
    seasons: Dict[int, Dict[str, Any]], owners_map: Dict[str, Any], median_totals: Dict[str, Dict[str, float]],
    qualifying: Optional[Set[str]] = None,
) -> List[Dict[str, Any]]:
    """Every manager with a career line. `all_time_eligible` is False for managers outside `qualifying`
    (None means everyone qualifies); they keep their own career totals but are not listed as rivals."""
    out = []
    for mid in sorted(owners_map.get("managers", {})):
        info = owners_map["managers"][mid]
        by_season: List[Dict[str, Any]] = []
        h2h: Dict[str, Dict[str, Any]] = {}
        c = {"wins": 0, "losses": 0, "ties": 0, "pf": 0.0, "pa": 0.0, "rings": 0,
             "losers_bracket_titles": 0, "playoff_berths": 0, "gross_earnings": 0, "entry_fees_paid": 0}
        for year, s in sorted(seasons.items()):
            mine = [t for t in s["teams"] if t["manager"] == mid]
            if not mine:
                continue
            t = mine[0]
            earned = sum(p["amount"] for p in s["finances"]["payouts"] if p["manager"] == mid)
            fee = s["finances"]["buy_in"]
            by_season.append({
                "year": year, "team_name": t["team_name"], "wins": t["wins"], "losses": t["losses"],
                "pf": t["pf"], "pa": t["pa"], "final_rank": t["final_rank"], "earnings": earned, "fee": fee,
            })
            c["wins"] += t["wins"]; c["losses"] += t["losses"]; c["ties"] += t["ties"]
            c["pf"] += t["pf"]; c["pa"] += t["pa"]
            c["rings"] += 1 if t["final_rank"] == 1 and s["status"] == "final" else 0
            c["losers_bracket_titles"] += 1 if t["losers_bracket_rank"] == 1 and s["status"] == "final" else 0
            c["playoff_berths"] += 1 if t["made_winners_bracket"] else 0
            c["gross_earnings"] += earned
            c["entry_fees_paid"] += fee if year >= FEE_START_YEAR else 0
            names = {x["team_id"]: x["manager"] for x in s["teams"]}
            for g in s["games"]:
                if not decided(g) or t["team_id"] not in (g["home"], g["away"]):
                    continue
                home = g["home"] == t["team_id"]
                me, opp = (g["home_score"], g["away_score"]) if home else (g["away_score"], g["home_score"])
                oid = names[g["away"] if home else g["home"]]
                if oid.startswith(UNMAPPED_PREFIX) or oid == mid or (qualifying is not None and oid not in qualifying):
                    continue
                r = h2h.setdefault(oid, {"wins": 0, "losses": 0, "ties": 0, "pf": 0.0, "pa": 0.0, "games": []})
                r["wins"] += me > opp; r["losses"] += me < opp; r["ties"] += me == opp
                r["pf"] += me; r["pa"] += opp
                r["games"].append({"year": year, "week": g["week"], "score": me, "opp_score": opp,
                                   "playoff": g["is_playoff"]})
        if not by_season:
            continue
        for r in h2h.values():
            r["pf"], r["pa"] = round(r["pf"], 1), round(r["pa"], 1)
        games_played = c["wins"] + c["losses"] + c["ties"]
        tot = median_totals.get(mid, {"mw": 0.0, "ml": 0.0})
        career = dict(c)
        career["pf"], career["pa"] = round(c["pf"], 1), round(c["pa"], 1)
        career["win_pct"] = round((c["wins"] + 0.5 * c["ties"]) / games_played, 4) if games_played else 0.0
        career["net_profit"] = c["gross_earnings"] - c["entry_fees_paid"]
        career["median_wins"] = round(tot["mw"], 1)
        career["median_losses"] = round(tot["ml"], 1)
        out.append({
            "id": mid, "display_name": info["display_name"],
            "seasons_played": [b["year"] for b in by_season],
            "all_time_eligible": qualifying is None or mid in qualifying,
            "career": career, "by_season": by_season, "h2h": h2h,
        })
    return out
