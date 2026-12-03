"""Monte Carlo predictions for the rest of the current season.

Each team's weekly score is modeled as Normal(mean, std) from its regular-season scores, weighted toward
recent weeks: a score from `HALF_LIFE_WEEKS` weeks ago counts half as much as this week's. The standard
deviation is shrunk toward the league-wide average variance by STD_PRIOR_WEEKS pseudo-weeks so a team with a
few weeks of data does not get an extreme spread. ESPN's own projection for the next unplayed week is
blended into that week's mean when ESPN sends it (PROJECTION_WEIGHT).

Remaining regular-season games come from the ESPN schedule and known results are never simulated. The
playoffs follow the league's rules: 6-team Winners Bracket (seeds 1 and 2 on a bye, reseeded each round,
5th place game between the round 1 losers, 3rd place game), 6-team Losers Bracket for seeds 7-12 (seeds 7
and 8 on a bye, 9 v 12 and 10 v 11, seed 7 plays the lowest remaining seed, 3rd and 5th place games).
Regular-season seeding is best record, then points for, then team id (the same order as the standings).
The simulation uses a seeded RNG derived from the input data, so unchanged data gives identical output.
"""
from __future__ import annotations
import hashlib
import json
import math
import random
from typing import Any, Callable, Dict, List, Optional, Tuple
from .brackets import NON_MONEY_PICK_FIRST_YEAR, PAID_WINNERS_PLACES
from .normalize import decided

N_SIMS = 10000
HALF_LIFE_WEEKS = 4.0
STD_PRIOR_WEEKS = 3.0
PROJECTION_WEIGHT = 0.25
N_TEAMS = 12
N_PLAYOFF = 6

Decide = Callable[[int, int, int, str], int]


def empty(year: Optional[int] = None) -> Dict[str, Any]:
    return {"season": year, "status": "none", "week": None, "simulations": 0, "seed": None, "model": None,
            "regular_season_weeks": None, "remaining_games": 0, "teams": [], "most_likely": None, "final": []}


# ---------------------------------------------------------------- scoring model
def team_params(scores: Dict[int, Dict[int, float]], through: int) -> Optional[Dict[int, Tuple[float, float]]]:
    """{team_id: (mean, std)} from recency-weighted scores of weeks 1..through. None without data."""
    stats: Dict[int, Tuple[float, float, float]] = {}  # mean, variance, effective weeks
    for t, s in scores.items():
        if not s:
            return None
        w = {wk: 0.5 ** ((through - wk) / HALF_LIFE_WEEKS) for wk in s}
        sw = sum(w.values())
        mean = sum(w[wk] * x for wk, x in s.items()) / sw
        var_w = sum(w[wk] * (x - mean) ** 2 for wk, x in s.items()) / sw
        n_eff = sw * sw / sum(v * v for v in w.values())
        var = var_w * n_eff / (n_eff - 1) if n_eff > 1.0001 else 0.0
        stats[t] = (mean, var, n_eff)
    known = [v[1] for v in stats.values() if v[2] > 1.0001]
    pooled = sum(known) / len(known) if known else 400.0  # no team has two scores yet: a 20 point spread
    out = {}
    for t, (mean, var, n_eff) in stats.items():
        shrunk = (n_eff * var + STD_PRIOR_WEEKS * pooled) / (n_eff + STD_PRIOR_WEEKS)
        out[t] = (mean, math.sqrt(shrunk))
    return out


def win_prob(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    """P(team a outscores team b) for independent normal scores."""
    sd = math.sqrt(a[1] ** 2 + b[1] ** 2)
    return 0.5 * (1 + math.erf((a[0] - b[0]) / (sd * math.sqrt(2)))) if sd else 0.5


# ---------------------------------------------------------------- playoff rules
def run_bracket(order: List[int], first_week: int, decide: Decide,
                log: Optional[List[Dict[str, Any]]] = None) -> Tuple[List[int], List[int]]:
    """Play both playoff brackets for teams ordered seed 1..12.

    `decide(a, b, week, game_id)` returns the winner; a is the better seed. Returns
    (winners_places, losers_places): team ids in place order 1st..6th of each bracket.
    """
    seed = {t: i + 1 for i, t in enumerate(order)}
    w1, w2, w3 = first_week, first_week + 1, first_week + 2

    def play(game_id: str, week: int, a: int, b: int) -> Tuple[int, int]:
        if seed[a] > seed[b]:
            a, b = b, a
        win = decide(a, b, week, game_id)
        if log is not None:
            log.append({"id": game_id, "week": week, "top": a, "bottom": b, "winner": win})
        return (win, b if win == a else a)

    s = order
    # Winners Bracket: seeds 1 and 2 have a bye in round 1.
    a36, l36 = play("W-R1-3v6", w1, s[2], s[5])
    a45, l45 = play("W-R1-4v5", w1, s[3], s[4])
    low, high = sorted((a36, a45), key=lambda t: seed[t], reverse=True)
    wa, la = play("W-R2-1", w2, s[0], low)
    wb, lb = play("W-R2-2", w2, s[1], high)
    w5, w6 = play("W-PLACE-5", w2, l36, l45)
    champ, runner = play("W-FINAL", w3, wa, wb)
    third, fourth = play("W-PLACE-3", w3, la, lb)
    winners = [champ, runner, third, fourth, w5, w6]
    # Losers Bracket: seeds 7 and 8 have a bye; the lowest remaining seed meets seed 7.
    l912, lo912 = play("L-R1-9v12", w1, s[8], s[11])
    l1011, lo1011 = play("L-R1-10v11", w1, s[9], s[10])
    low, high = sorted((l912, l1011), key=lambda t: seed[t], reverse=True)
    ca, da = play("L-R2-7", w2, s[6], low)
    cb, db = play("L-R2-8", w2, s[7], high)
    f5, f6 = play("L-PLACE-5", w2, lo912, lo1011)
    lchamp, lrunner = play("L-FINAL", w3, ca, cb)
    l3, l4 = play("L-PLACE-3", w3, da, db)
    return winners, [lchamp, lrunner, l3, l4, f5, f6]


def draft_choices(winners: List[int], losers: List[int], year: int, paid_categories: Optional[set] = None) -> List[int]:
    """Team ids by draft choice 1..12: Losers 1st-6th are choices 1-6, Winners 6th-1st are 7-12.
    From NON_MONEY_PICK_FIRST_YEAR a Winners 5th/6th game that pays nothing gives its winner choice 7 and
    its loser choice 8 (same rule as brackets.compute_draft_order)."""
    order = list(losers[:6]) + [winners[5], winners[4], winners[3], winners[2], winners[1], winners[0]]
    paid_places = {pl for c in (paid_categories or set()) for pl in PAID_WINNERS_PLACES.get(c, ())}
    if year >= NON_MONEY_PICK_FIRST_YEAR and not paid_places & {5, 6}:
        order[6], order[7] = winners[4], winners[5]
    return order


# ---------------------------------------------------------------- simulation
def _real_playoff_results(model: Dict[str, Any]) -> Dict[Tuple[int, frozenset], int]:
    out: Dict[Tuple[int, frozenset], int] = {}
    for g in model["games"]:
        if g["is_playoff"] and decided(g) and g["winner"] in ("HOME", "AWAY"):
            out[(g["week"], frozenset((g["home"], g["away"])))] = g["home"] if g["winner"] == "HOME" else g["away"]
    return out


def _remaining_games(model: Dict[str, Any], params: Dict[int, Tuple[float, float]]) -> List[Tuple[int, int, float, float, float, float]]:
    """(home, away, home mean, home std, away mean, away std) for undecided regular-season games.
    ESPN's projection for both sides of a game, when sent, is blended into that game's means."""
    out = []
    for g in model["games"]:
        if g["is_playoff"] or g["away"] is None or decided(g):
            continue
        (mh, sh), (ma, sa) = params[g["home"]], params[g["away"]]
        hp, ap = g.get("home_proj"), g.get("away_proj")
        if hp and ap:
            mh = (1 - PROJECTION_WEIGHT) * mh + PROJECTION_WEIGHT * hp
            ma = (1 - PROJECTION_WEIGHT) * ma + PROJECTION_WEIGHT * ap
        out.append((g["home"], g["away"], mh, sh, ma, sa))
    return out


def projection_info(model: Dict[str, Any]) -> Dict[str, Any]:
    weeks = sorted({g["week"] for g in model["games"] if not g["is_playoff"] and not decided(g)
                    and g.get("home_proj") and g.get("away_proj")})
    return {"used": bool(weeks), "weeks": weeks, "weight": PROJECTION_WEIGHT}


def _seed_value(model: Dict[str, Any], params: Dict[int, Tuple[float, float]], remaining: List[Any],
                real: Dict[Tuple[int, frozenset], int], paid: Optional[set], n_sims: int) -> int:
    payload = {
        "year": model["year"], "n": n_sims, "paid": sorted(paid or []),
        "params": {str(t): [round(m, 6), round(s, 6)] for t, (m, s) in sorted(params.items())},
        "remaining": [[g[0], g[1], round(g[2], 6), round(g[3], 6), round(g[4], 6), round(g[5], 6)] for g in remaining],
        "base": [[t["team_id"], t["wins"], t["ties"], t["pf"]] for t in model["teams"]],
        "real": sorted([w, sorted(p), win] for (w, p), win in real.items()),
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return int(digest[:16], 16)


def _prob(count: int, n: int) -> float:
    return round(count / n, 4)


def simulate(model: Dict[str, Any], scores: Dict[int, Dict[int, float]], through: int,
             paid: Optional[set] = None, n_sims: int = N_SIMS) -> Optional[Dict[str, Any]]:
    """Run the simulation. None when the league shape is not the 12-team, 6-playoff-team format or there is
    no score data yet."""
    teams = sorted(model["teams"], key=lambda t: t["team_id"])
    if len(teams) != N_TEAMS or model.get("playoff_team_count") != N_PLAYOFF or through < 1:
        return None
    params = team_params(scores, through)
    if params is None:
        return None
    ids = [t["team_id"] for t in teams]
    remaining = _remaining_games(model, params)
    real = _real_playoff_results(model)
    first_week = model["regular_season_weeks"] + 1
    seed = _seed_value(model, params, remaining, real, paid, n_sims)
    rng = random.Random(seed)
    base_w = {t["team_id"]: t["wins"] + 0.5 * t["ties"] for t in teams}
    base_pf = {t["team_id"]: t["pf"] for t in teams}
    n_games = {t["team_id"]: t["wins"] + t["losses"] + t["ties"] for t in teams}
    for h, a, *_ in remaining:
        n_games[h] += 1
        n_games[a] += 1

    def decide_real_or_sim(a: int, b: int, week: int, _gid: str) -> int:
        known = real.get((week, frozenset((a, b))))
        if known is not None:
            return known
        return a if rng.gauss(*params[a]) >= rng.gauss(*params[b]) else b

    seed_counts = {t: [0] * N_TEAMS for t in ids}
    draft_counts = {t: [0] * N_TEAMS for t in ids}
    champ = {t: 0 for t in ids}
    lchamp = {t: 0 for t in ids}
    wins_sum = {t: 0.0 for t in ids}
    gauss = rng.gauss
    for _ in range(n_sims):
        w, pf = dict(base_w), dict(base_pf)
        for h, a, mh, sh, ma, sa in remaining:
            x, y = gauss(mh, sh), gauss(ma, sa)
            pf[h] += x
            pf[a] += y
            if x > y:
                w[h] += 1
            elif y > x:
                w[a] += 1
            else:
                w[h] += 0.5
                w[a] += 0.5
        order = sorted(ids, key=lambda t: (-w[t], -pf[t], t))
        winners, losers = run_bracket(order, first_week, decide_real_or_sim)
        for i, t in enumerate(order):
            seed_counts[t][i] += 1
            wins_sum[t] += w[t]
        champ[winners[0]] += 1
        lchamp[losers[0]] += 1
        for i, t in enumerate(draft_choices(winners, losers, model["year"], paid)):
            draft_counts[t][i] += 1

    avg_seed = {t: sum((i + 1) * c for i, c in enumerate(seed_counts[t])) for t in ids}
    likely_order = sorted(ids, key=lambda t: (avg_seed[t], t))
    log: List[Dict[str, Any]] = []

    def favorite(a: int, b: int, week: int, _gid: str) -> int:
        known = real.get((week, frozenset((a, b))))
        if known is not None:
            return known
        return a if win_prob(params[a], params[b]) >= 0.5 else b

    lw, ll = run_bracket(likely_order, first_week, favorite, log)
    for g in log:
        known = real.get((g["week"], frozenset((g["top"], g["bottom"]))))
        g["known"] = known is not None
        g["top_win_prob"] = 1.0 if known == g["top"] else 0.0 if known is not None else round(
            win_prob(params[g["top"]], params[g["bottom"]]), 4)
    team_rows = []
    for t in teams:
        tid = t["team_id"]
        mean_w = wins_sum[tid] / n_sims
        proj_w = int(round(mean_w))
        team_rows.append({
            "team_id": tid, "manager": t["manager"], "team_name": t["team_name"],
            "wins": t["wins"], "losses": t["losses"], "ties": t["ties"], "points_for": t["pf"],
            "mean_score": round(params[tid][0], 2), "std_score": round(params[tid][1], 2),
            "projected_wins": round(mean_w, 2),
            "projected_record": {"wins": proj_w, "losses": max(0, n_games[tid] - proj_w)},
            "seed_odds": [_prob(c, n_sims) for c in seed_counts[tid]],
            "winners_bracket_odds": _prob(sum(seed_counts[tid][:N_PLAYOFF]), n_sims),
            "bye_odds": _prob(sum(seed_counts[tid][:2]), n_sims),
            "champion_odds": _prob(champ[tid], n_sims),
            "losers_champion_odds": _prob(lchamp[tid], n_sims),
            "draft_odds": [_prob(c, n_sims) for c in draft_counts[tid]],
        })
    return {
        "simulations": n_sims,
        "seed": "%016x" % seed,
        "remaining_games": len(remaining),
        "teams": team_rows,
        "most_likely": {
            "seeds": likely_order, "games": log, "winners_places": lw, "losers_places": ll,
            "draft_order": draft_choices(lw, ll, model["year"], paid),
        },
    }


def final_results(model: Dict[str, Any], draft_order: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Real final standings once the season is over (no odds)."""
    choice_of = {c["manager"]: c["choice"] for c in draft_order or [] if c.get("manager")}
    rows = [{
        "team_id": t["team_id"], "manager": t["manager"], "team_name": t["team_name"],
        "wins": t["wins"], "losses": t["losses"], "ties": t["ties"], "points_for": t["pf"],
        "final_rank": t["final_rank"], "draft_choice": choice_of.get(t["manager"]),
    } for t in model["teams"] if t.get("final_rank")]
    return sorted(rows, key=lambda r: (r["final_rank"], r["team_id"]))


def build_predictions(model: Dict[str, Any], scores: Dict[int, Dict[int, float]], through: int,
                      paid: Optional[set] = None, draft_order: Optional[List[Dict[str, Any]]] = None
                      ) -> Dict[str, Any]:
    """The predictions.json body for the current season."""
    year = model["year"]
    body = empty(year)
    if model["status"] == "final":
        body.update({"status": "final", "week": through, "regular_season_weeks": model["regular_season_weeks"],
                     "final": final_results(model, draft_order)})
        return body
    sim = simulate(model, scores, through, paid)
    if sim is None:
        return body
    body.update(sim)
    body.update({
        "status": "in_progress", "week": through, "regular_season_weeks": model["regular_season_weeks"],
        "model": {"half_life_weeks": HALF_LIFE_WEEKS, "std_prior_weeks": STD_PRIOR_WEEKS,
                  "espn_projection": projection_info(model)},
    })
    return body


def history_entry(preds: Dict[str, Any]) -> Dict[str, Any]:
    """One week of odds: per team the chance of making the Winners Bracket (playoffs) and of the title."""
    return {"week": preds["week"], "teams": [
        {"team_id": t["team_id"], "manager": t["manager"],
         "playoff_odds": t["winners_bracket_odds"], "title_odds": t["champion_odds"]}
        for t in sorted(preds["teams"], key=lambda t: t["team_id"])]}


def merge_history(history: Dict[str, List[Dict[str, Any]]], year: int,
                  preds: Optional[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Append the predictions' week to the season's history unless that season+week is already stored.
    Stored entries are never changed or dropped, a new season starts a new list, and nothing is back-filled.
    Only in-progress predictions are recorded (a final season has no odds)."""
    out = {k: list(v) for k, v in history.items()}
    if preds is None or preds.get("status") != "in_progress" or preds.get("week") is None:
        return dict(sorted(out.items()))
    entries = out.setdefault(str(year), [])
    if not any(e["week"] == preds["week"] for e in entries):
        entries.append(history_entry(preds))
        entries.sort(key=lambda e: e["week"])
    return dict(sorted(out.items()))
