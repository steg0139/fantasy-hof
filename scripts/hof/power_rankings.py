"""Power rankings for the current season, and the committed week-by-week ranking history.

Score (0-100) = 40% season points for + 30% all-play record + 20% recent form + 10% actual win %.
Each component is min-max normalized across the teams for that week (the best team scores 1, the worst 0,
the rest in proportion; all teams equal gives everyone 0.5) before it is weighted.

Only regular-season games count. The ranking is "as of" the latest completed week: every game of weeks
1..W is final.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple
from .normalize import decided

WEIGHTS = {"points_for": 0.4, "all_play": 0.3, "recent_form": 0.2, "win_pct": 0.1}
FORM_WEEKS = 3
NORMALIZATION = "min-max"
FORMULA = {
    "weights": WEIGHTS,
    "form_weeks": FORM_WEEKS,
    "normalization": NORMALIZATION,
}


def empty(year: Optional[int] = None) -> Dict[str, Any]:
    return {"season": year, "week": None, "formula": FORMULA, "rankings": []}


def ordinal(n: int) -> str:
    if 11 <= n % 100 <= 13:
        return "%dth" % n
    return "%d%s" % (n, {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


def completed_week(model: Dict[str, Any]) -> int:
    """Latest regular-season week W such that every game of weeks 1..W is final (0 if none)."""
    by_week: Dict[int, List[bool]] = {}
    for g in model["games"]:
        if g["is_playoff"] or g["away"] is None:
            continue
        by_week.setdefault(g["week"], []).append(decided(g))
    done = 0
    for w in sorted(by_week):
        if w != done + 1 or not all(by_week[w]):
            break
        done = w
    return done


def weekly_scores(model: Dict[str, Any], through: int) -> Dict[int, Dict[int, float]]:
    """{team_id: {week: score}} for decided regular-season games in weeks 1..through."""
    out: Dict[int, Dict[int, float]] = {t["team_id"]: {} for t in model["teams"]}
    for g in model["games"]:
        if g["is_playoff"] or not decided(g) or g["week"] > through:
            continue
        if g["home"] in out:
            out[g["home"]][g["week"]] = g["home_score"]
        if g["away"] in out:
            out[g["away"]][g["week"]] = g["away_score"]
    return out


def actual_record(model: Dict[str, Any], through: int) -> Dict[int, Tuple[int, int, int]]:
    rec = {t["team_id"]: [0, 0, 0] for t in model["teams"]}
    for g in model["games"]:
        if g["is_playoff"] or not decided(g) or g["week"] > through:
            continue
        h, a = rec.get(g["home"]), rec.get(g["away"])
        if h is None or a is None:
            continue
        if g["winner"] == "HOME":
            h[0] += 1; a[1] += 1
        elif g["winner"] == "AWAY":
            a[0] += 1; h[1] += 1
        else:
            h[2] += 1; a[2] += 1
    return {t: (r[0], r[1], r[2]) for t, r in rec.items()}


def all_play(scores: Dict[int, Dict[int, float]]) -> Dict[int, Tuple[int, int, int]]:
    """Each team's record if it had played every other team every week."""
    rec = {t: [0, 0, 0] for t in scores}
    weeks = sorted({w for s in scores.values() for w in s})
    for w in weeks:
        week = {t: s[w] for t, s in scores.items() if w in s}
        for t, x in week.items():
            for u, y in week.items():
                if u == t:
                    continue
                rec[t][0 if x > y else 1 if x < y else 2] += 1
    return {t: (r[0], r[1], r[2]) for t, r in rec.items()}


def pct(w: int, l: int, t: int) -> float:
    n = w + l + t
    return (w + 0.5 * t) / n if n else 0.0


def recent_form(scores: Dict[int, Dict[int, float]], through: int) -> Dict[int, Tuple[float, List[float]]]:
    """(average, scores) over the last FORM_WEEKS completed weeks, oldest first."""
    first = max(1, through - FORM_WEEKS + 1)
    out = {}
    for t, s in scores.items():
        vals = [s[w] for w in range(first, through + 1) if w in s]
        out[t] = (sum(vals) / len(vals) if vals else 0.0, vals)
    return out


def normalize(values: Dict[int, float]) -> Dict[int, float]:
    """Min-max to 0..1 across teams. All teams equal gives 0.5 for everyone."""
    lo, hi = min(values.values()), max(values.values())
    if hi - lo < 1e-12:
        return {t: 0.5 for t in values}
    return {t: (v - lo) / (hi - lo) for t, v in values.items()}


def rank_of(values: Dict[int, float]) -> Dict[int, int]:
    """Competition rank (1 = highest); equal values share a rank."""
    return {t: 1 + sum(1 for u in values.values() if u > v + 1e-9) for t, v in values.items()}


def reason(row: Dict[str, Any], pf_rank: int, form_rank: int, n: int) -> str:
    ap = row["all_play"]
    if form_rank == 1:
        form = "hottest last %d" % FORM_WEEKS
    elif form_rank == n:
        form = "coldest last %d" % FORM_WEEKS
    else:
        form = "%s in last %d weeks" % (ordinal(form_rank), FORM_WEEKS)
    return "%s in points, %d-%d all-play, %s" % (ordinal(pf_rank), ap["wins"], ap["losses"] + ap["ties"], form)


def compute_rankings(model: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Rankings as of the latest completed week, or None when no week is complete."""
    week = completed_week(model)
    if week == 0 or len(model["teams"]) < 2:
        return None
    scores = weekly_scores(model, week)
    pf = {t: round(sum(s.values()), 2) for t, s in scores.items()}
    ap = all_play(scores)
    ap_pct = {t: pct(*r) for t, r in ap.items()}
    form = recent_form(scores, week)
    rec = actual_record(model, week)
    win_pct = {t: pct(*r) for t, r in rec.items()}
    n_pf, n_ap = normalize(pf), normalize(ap_pct)
    n_form, n_win = normalize({t: f[0] for t, f in form.items()}), normalize(win_pct)
    total = {t: 100 * (WEIGHTS["points_for"] * n_pf[t] + WEIGHTS["all_play"] * n_ap[t]
                       + WEIGHTS["recent_form"] * n_form[t] + WEIGHTS["win_pct"] * n_win[t]) for t in pf}
    pf_rank, form_rank = rank_of(pf), rank_of({t: f[0] for t, f in form.items()})
    teams = {t["team_id"]: t for t in model["teams"]}
    order = sorted(total, key=lambda t: (-round(total[t], 2), -pf[t], t))
    rows = []
    for i, t in enumerate(order):
        row = {
            "team_id": t, "manager": teams[t]["manager"], "team_name": teams[t]["team_name"],
            "rank": i + 1, "previous_rank": None, "change": None,
            "score": round(total[t], 2),
            "record": {"wins": rec[t][0], "losses": rec[t][1], "ties": rec[t][2]},
            "points_for": pf[t],
            "all_play": {"wins": ap[t][0], "losses": ap[t][1], "ties": ap[t][2], "pct": round(ap_pct[t], 4)},
            "recent_form": {"average": round(form[t][0], 2), "scores": [round(x, 2) for x in form[t][1]]},
            "win_pct": round(win_pct[t], 4),
            "normalized": {"points_for": round(n_pf[t], 4), "all_play": round(n_ap[t], 4),
                           "recent_form": round(n_form[t], 4), "win_pct": round(n_win[t], 4)},
        }
        row["reason"] = reason(row, pf_rank[t], form_rank[t], len(order))
        rows.append(row)
    return {"season": model["year"], "week": week, "formula": FORMULA, "rankings": rows}


def history_entry(ranking: Dict[str, Any]) -> Dict[str, Any]:
    return {"week": ranking["week"], "teams": [
        {"team_id": r["team_id"], "manager": r["manager"], "rank": r["rank"], "score": r["score"]}
        for r in ranking["rankings"]]}


def merge_history(history: Dict[str, List[Dict[str, Any]]], year: int,
                  ranking: Optional[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Add the ranking's week to the season's history unless that season+week is already stored.
    Stored entries (any season) are never changed or dropped."""
    out = {k: list(v) for k, v in history.items()}
    if ranking is None:
        return dict(sorted(out.items()))
    entries = out.setdefault(str(year), [])
    if not any(e["week"] == ranking["week"] for e in entries):
        entries.append(history_entry(ranking))
        entries.sort(key=lambda e: e["week"])
    return dict(sorted(out.items()))


def apply_previous(ranking: Dict[str, Any], entries: List[Dict[str, Any]]) -> None:
    """Fill previous_rank and change from the latest stored week before this ranking's week.
    Positive change = moved up. Teams or weeks without history keep None."""
    earlier = [e for e in entries if e["week"] < ranking["week"]]
    if not earlier:
        return
    prev = {t["team_id"]: t["rank"] for t in max(earlier, key=lambda e: e["week"])["teams"]}
    for row in ranking["rankings"]:
        p = prev.get(row["team_id"])
        if p is not None:
            row["previous_rank"] = p
            row["change"] = p - row["rank"]
