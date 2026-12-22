"""Playoff power rankings for the current season.
The final regular-season ranking (power_rankings.py) is frozen. This module ranks the teams still playing
after each completed playoff week, with the same 40/30/20/10 weights as the regular season, but with the
playoffs in every component:
  40% points per game (regular season plus counting playoff games; per game rather than total, because
      seeds 1, 2, 7 and 8 skip round 1 and a total would punish them for the bye)
  30% all-play: each week a team's score is compared with every other team that played that week (all 12
      teams in the regular season, only the teams with a counting game in a playoff week), accumulated
  20% recent form: average of the team's last 3 played weeks (a bye week is not a played week)
  10% win % including counting playoff games
Each component is min-max normalized across the teams still playing (see power_rankings.normalize), so
the score says how a team compares with the others left in the field, not with eliminated teams.
A team is still playing after week W when a bracket game that counts is scheduled for it after week W.
Everyone else is listed as eliminated with the place their last game decided. Only the first meeting of
the 5th/6th place pairs and the other bracket games count (playoffs.py).
Only rule-based `dual6` brackets are supported; any other season has no playoff ranking.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Set, Tuple
from .normalize import decided, game_periods
from .playoffs import counted_games
from .power_rankings import (FORM_WEEKS, NORMALIZATION, WEIGHTS, all_play, normalize, ordinal, pct, rank_of,
                             weekly_scores)
PLAYOFF_FORMULA = {"weights": WEIGHTS, "form_weeks": FORM_WEEKS, "normalization": NORMALIZATION,
                   "points": "per game", "all_play": "among the teams that played each week",
                   "form": "last played weeks"}
# Overall places a game decides: (winner, loser)
PLACES: Dict[str, Tuple[int, int]] = {
    "W-R3-M1": (1, 2), "W-PLACE-3": (3, 4), "W-PLACE-5": (5, 6),
    "L-R3-M1": (7, 8), "L-PLACE-3": (9, 10), "L-PLACE-5": (11, 12),
}
def empty() -> Dict[str, Any]:
    return {"started": False, "complete": False, "week": None, "round": None, "next_week": None,
            "formula": PLAYOFF_FORMULA, "rankings": [], "eliminated": []}
def _winner_loser(g: Dict[str, Any]) -> Tuple[int, int]:
    if g["winner"] == "AWAY":
        return g["away"], g["home"]
    return g["home"], g["away"]  # HOME (a tie is ordered by the home team; it does not happen in practice)
def _fixtures(bracket: Dict[str, Any], counted: List[Dict[str, Any]]) -> Dict[int, Set[int]]:
    """{week: teams with a counting game that week}, from ESPN's games and the bracket's scheduled matchups."""
    out: Dict[int, Set[int]] = {}
    for c in counted:
        out.setdefault(c["week"], set()).update((c["game"]["home"], c["game"]["away"]))
    for name in ("winners", "losers"):
        tree = bracket.get(name)
        if not tree:
            continue
        for m in [m for r in tree["rounds"] for m in r["matchups"]] + list(tree.get("placement_games") or []):
            if m.get("bye") or m.get("week") is None or m.get("no_espn_game"):
                continue
            for side in ("top", "bottom"):
                if m.get(side):
                    out.setdefault(m["week"], set()).add(m[side]["team_id"])
    return out
def completed_playoff_week(counted: List[Dict[str, Any]]) -> Optional[int]:
    """Latest playoff week W with every counting game of weeks up to W decided (None if no week is done)."""
    by_week: Dict[int, List[bool]] = {}
    for c in counted:
        by_week.setdefault(c["week"], []).append(c["decided"])
    done = None
    for w in sorted(by_week):
        if not all(by_week[w]):
            break
        done = w
    return done
def _combined_scores(model: Dict[str, Any], counted: List[Dict[str, Any]], through: int) -> Dict[int, Dict[int, float]]:
    """Regular-season weekly scores plus the counting playoff games' scoring periods up to week `through`."""
    scores = weekly_scores(model, model.get("regular_season_weeks") or 0)
    for c in counted:
        if not c["decided"] or c["week"] > through:
            continue
        g = c["game"]
        for period, hp, ap in game_periods(g):
            scores.setdefault(g["home"], {})[period] = hp
            scores.setdefault(g["away"], {})[period] = ap
    return scores
def _records(model: Dict[str, Any], counted: List[Dict[str, Any]], through: int) -> Dict[int, List[int]]:
    rec: Dict[int, List[int]] = {t["team_id"]: [0, 0, 0] for t in model["teams"]}
    games = [g for g in model["games"] if not g["is_playoff"] and decided(g) and g["away"] is not None]
    games += [c["game"] for c in counted if c["decided"] and c["week"] <= through]
    for g in games:
        h, a = rec.get(g["home"]), rec.get(g["away"])
        if h is None or a is None:
            continue
        if g["winner"] == "HOME":
            h[0] += 1; a[1] += 1
        elif g["winner"] == "AWAY":
            a[0] += 1; h[1] += 1
        else:
            h[2] += 1; a[2] += 1
    return rec
def _recent(scores: Dict[int, Dict[int, float]]) -> Dict[int, Tuple[float, List[float]]]:
    out = {}
    for t, s in scores.items():
        vals = [s[w] for w in sorted(s)][-FORM_WEEKS:]
        out[t] = (sum(vals) / len(vals) if vals else 0.0, vals)
    return out
def _reason(row: Dict[str, Any], ppg_rank: int, form_rank: int, n: int) -> str:
    ap = row["all_play"]
    if form_rank == 1:
        form = "hottest last %d" % FORM_WEEKS
    elif form_rank == n:
        form = "coldest last %d" % FORM_WEEKS
    else:
        form = "%s in last %d played weeks" % (ordinal(form_rank), FORM_WEEKS)
    return "%s in points per game, %d-%d all-play, %s" % (ordinal(ppg_rank), ap["wins"], ap["losses"] + ap["ties"], form)
def compute_playoff_rankings(model: Dict[str, Any], bracket: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Playoff power rankings as of the latest completed playoff week (empty until one is complete)."""
    if not bracket or bracket.get("format") != "dual6":
        return empty()
    counted = counted_games(model, bracket)
    week = completed_playoff_week(counted)
    fixtures = _fixtures(bracket, counted)
    weeks = sorted(fixtures)
    if week is None:
        out = empty()
        out["next_week"] = weeks[0] if weeks else None
        return out
    alive = {t for w, teams in fixtures.items() if w > week for t in teams}
    teams = {t["team_id"]: t for t in model["teams"]}
    scores = _combined_scores(model, counted, week)
    games = {t: len(s) for t, s in scores.items()}
    pf = {t: round(sum(s.values()), 2) for t, s in scores.items()}
    ppg = {t: pf[t] / games[t] if games.get(t) else 0.0 for t in scores}
    ap = all_play(scores)
    ap_pct = {t: pct(*r) for t, r in ap.items()}
    form = _recent(scores)
    rec = _records(model, counted, week)
    win_pct = {t: pct(*rec[t]) for t in rec}
    field = sorted(t for t in alive if t in teams)
    out: Dict[str, Any] = {
        "started": True, "complete": not field, "week": week, "round": weeks.index(week) + 1,
        "next_week": next((w for w in weeks if w > week), None), "formula": PLAYOFF_FORMULA,
        "rankings": [], "eliminated": []}
    if field:
        n_ppg = normalize({t: ppg[t] for t in field})
        n_ap = normalize({t: ap_pct[t] for t in field})
        n_form = normalize({t: form[t][0] for t in field})
        n_win = normalize({t: win_pct[t] for t in field})
        total = {t: 100 * (WEIGHTS["points_for"] * n_ppg[t] + WEIGHTS["all_play"] * n_ap[t]
                           + WEIGHTS["recent_form"] * n_form[t] + WEIGHTS["win_pct"] * n_win[t]) for t in field}
        ppg_rank = rank_of({t: ppg[t] for t in field})
        form_rank = rank_of({t: form[t][0] for t in field})
        for i, t in enumerate(sorted(field, key=lambda t: (-round(total[t], 2), -ppg[t], t))):
            row = {
                "team_id": t, "manager": teams[t]["manager"], "team_name": teams[t]["team_name"],
                "rank": i + 1, "previous_rank": None, "change": None, "score": round(total[t], 2),
                "record": {"wins": rec[t][0], "losses": rec[t][1], "ties": rec[t][2]},
                "points_for": pf[t], "points_per_game": round(ppg[t], 2), "games": games[t],
                "all_play": {"wins": ap[t][0], "losses": ap[t][1], "ties": ap[t][2], "pct": round(ap_pct[t], 4)},
                "recent_form": {"average": round(form[t][0], 2), "scores": [round(x, 2) for x in form[t][1]]},
                "win_pct": round(win_pct[t], 4),
                "normalized": {"points_for": round(n_ppg[t], 4), "all_play": round(n_ap[t], 4),
                               "recent_form": round(n_form[t], 4), "win_pct": round(n_win[t], 4)},
            }
            row["reason"] = _reason(row, ppg_rank[t], form_rank[t], len(field))
            out["rankings"].append(row)
    # eliminated: the place the team's last game decided
    finish: Dict[int, Tuple[int, int]] = {}  # team -> (place, week of that game)
    for c in counted:
        if c["decided"] and c["id"] in PLACES and c["week"] <= week:
            win, lose = _winner_loser(c["game"])
            finish[win], finish[lose] = (PLACES[c["id"]][0], c["week"]), (PLACES[c["id"]][1], c["week"])
    for t, (place, w) in sorted(finish.items(), key=lambda kv: (kv[1][0], kv[0])):
        if t in alive or t not in teams:
            continue
        out["eliminated"].append({
            "team_id": t, "manager": teams[t]["manager"], "team_name": teams[t]["team_name"],
            "finish": place, "eliminated_week": w,
            "record": {"wins": rec[t][0], "losses": rec[t][1], "ties": rec[t][2]},
            "points_for": pf[t], "points_per_game": round(ppg[t], 2),
        })
    return out
def apply_previous(ranking: Dict[str, Any], entries: List[Dict[str, Any]],
                   regular_entries: List[Dict[str, Any]]) -> None:
    """Fill previous_rank and change for the playoff ranking. The comparison is the latest stored playoff
    week before this one, or the stored final regular-season ranking for the first playoff week. The older
    ranking is re-ranked among the teams still playing now, so teams leaving the field do not look like
    a drop for everyone below them. Positive change = moved up."""
    week = ranking["week"]
    earlier = [e for e in entries if e["week"] < week]
    base = max(earlier, key=lambda e: e["week"]) if earlier else (
        max(regular_entries, key=lambda e: e["week"]) if regular_entries else None)
    if base is None:
        return
    prev = {t["team_id"]: t["rank"] for t in base["teams"]}
    present = sorted((r["team_id"] for r in ranking["rankings"] if r["team_id"] in prev),
                     key=lambda t: (prev[t], t))
    re_ranked = {t: i + 1 for i, t in enumerate(present)}
    for row in ranking["rankings"]:
        p = re_ranked.get(row["team_id"])
        if p is not None:
            row["previous_rank"] = p
            row["change"] = p - row["rank"]
