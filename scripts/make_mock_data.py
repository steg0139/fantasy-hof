#!/usr/bin/env python3
"""Generate deterministic mock data for 2016-2026 into src/data/.

Usage: python3 scripts/make_mock_data.py

The output is seeded, so running it twice yields identical files. All files
carry meta.is_mock = true. Hand-edited inputs (owners_map.json,
legacy_overrides.json, lore.json) are read, never written. The script validates
its output against scripts/schemas when the `jsonschema` package is available
(install it with `pip install -r scripts/requirements.txt`).
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "src" / "data"
sys.path.insert(0, str(ROOT / "scripts"))
from hof import playoff_power, power_rankings, predictions  # noqa: E402
from hof.head_to_head import build_head_to_head  # noqa: E402
from hof.rules import build_rules  # noqa: E402
from hof.luck import build_luck  # noqa: E402
from hof.pipeline import model_from_output  # noqa: E402
from hof.weekly_awards import build_weekly_awards  # noqa: E402

GENERATED_AT = "2026-11-10T12:00:00Z"
FIRST_YEAR = 2016
CURRENT_YEAR = 2026
WEEKS_PLAYED_CURRENT = 10
CURRENT_SEASON_PRIZE = 40
MAX_ATTEMPTS = 20000

# year -> (teams, playoff teams, regular-season weeks), from the R4 probe table
FACTS: Dict[int, Tuple[int, int, int]] = {}
for _y in range(2016, 2020):
    FACTS[_y] = (12, 8, 13)
FACTS[2020] = (10, 8, 13)
FACTS[2021] = (10, 8, 11)
FACTS[2022] = (10, 8, 11)
FACTS[2023] = (10, 6, 11)
FACTS[2024] = (12, 6, 14)
FACTS[2025] = (12, 6, 14)
FACTS[2026] = (12, 6, 14)

ALL12 = [
    "josh-s", "nick-stegman", "jacob-stegman", "zach", "aidan", "kathleen",
    "nicole", "ryan-b", "john-i", "john-b", "gabby", "bob",
]
ROSTERS: Dict[int, List[str]] = {y: ALL12 for y in (2016, 2017, 2018, 2019, 2024, 2025, 2026)}
ROSTERS[2020] = ["john-b", "aidan", "ryan-b", "josh-s", "nick-stegman", "bob",
                 "elliut-fonseca", "zach", "jacob-stegman", "kathleen"]
ROSTERS[2021] = ["josh-s", "nick-stegman", "jacob-stegman", "zach", "aidan", "ryan-b",
                 "john-i", "john-b", "bob", "elliut-fonseca"]
ROSTERS[2022] = ["josh-s", "nick-stegman", "jacob-stegman", "zach", "aidan", "ryan-b",
                 "john-i", "john-b", "bob", "gabby"]
ROSTERS[2023] = ["josh-s", "nick-stegman", "jacob-stegman", "zach", "aidan", "ryan-b",
                 "john-i", "john-b", "bob", "nicole"]

# Outcomes that the confirmed R3 payouts require. Everything else is random.
PLAN: Dict[int, Dict[str, Any]] = {
    2020: {"champion": "john-b", "second": "aidan", "third": "ryan-b",
           "rsf": "josh-s", "losers_first": "nick-stegman"},
    2023: {"champion": "john-i", "second": "jacob-stegman", "third": "zach", "rsf": "zach"},
    2024: {"champion": "nick-stegman", "second": "zach", "third": "kathleen", "rsf": "zach",
           "hw": ("zach", 218.4)},
    2025: {"champion": "aidan", "second": "nick-stegman", "third": "nicole",
           "rsf": "nick-stegman", "hw": ("jacob-stegman", 212.6), "losers_first": "john-i"},
}

AUCTION_YEARS = {2019, 2022, 2025}

ADJECTIVES = ["Mighty", "Gridiron", "Crimson", "Rowdy", "Midnight", "Electric", "Iron",
              "Golden", "Blitzing", "Sunday", "Reckless", "Hail Mary"]
NOUNS = ["Wolves", "Pigeons", "Cobras", "Dynasty", "Mustangs", "Outlaws", "Kings",
         "Bandits", "Titans", "Falcons", "Rascals", "Tacklers"]
FIRST_NAMES = ["Marcus", "Dexter", "Terrell", "Cole", "Jalen", "Trevor", "Andre", "Calvin",
               "Darius", "Elijah", "Felix", "Gideon", "Hunter", "Isaiah", "Jamal", "Kendrick",
               "Landon", "Mason", "Nolan", "Orlando"]
LAST_NAMES = ["Webb", "Holloway", "Quinn", "Maddox", "Sterling", "Vance", "Ramsey", "Pruitt",
              "Okafor", "Delgado", "Whitfield", "Brandt", "Castillo", "Fairchild", "Gaines",
              "Hargrove", "Ingram", "Jericho", "Kessler", "Lombardi"]
POSITIONS = ["QB", "RB", "WR", "TE"]  # no K or D/ST: steals/busts only in extreme cases, waivers only if #1 at the position


def meta() -> Dict[str, Any]:
    return {"generated_at": GENERATED_AT, "is_mock": True, "current_year": CURRENT_YEAR,
            "source": "mock"}


def r1(x: float) -> float:
    return round(x + 0.0, 1)


def load(name: str) -> Any:
    return json.loads((DATA / (name + ".json")).read_text())


# ---------------------------------------------------------------- season sim

def score(rng: random.Random, mu: float) -> float:
    return r1(min(190.0, max(55.0, rng.gauss(mu, 20))))


def round_robin(ids: List[int], rng: random.Random) -> List[List[Tuple[int, int]]]:
    order = ids[:]
    rng.shuffle(order)
    n = len(order)
    rounds = []
    for _ in range(n - 1):
        rounds.append([(order[i], order[n - 1 - i]) for i in range(n // 2)])
        order = [order[0]] + [order[-1]] + order[1:-1]
    return rounds


def rank_key(t: Dict[str, Any]) -> Tuple[float, float, int]:
    return (-(t["wins"] + 0.5 * t["ties"]), -t["pf"], t["team_id"])


def play_game(rng, a: int, b: int, priority: Dict[int, int], strength: Dict[int, float]):
    """Return (winner, loser, winner_score, loser_score). Lower priority number wins."""
    sa, sb = score(rng, strength[a]), score(rng, strength[b])
    pa, pb = priority.get(a, 99), priority.get(b, 99)
    if pa != pb:
        a_wins = pa < pb
    else:
        a_wins = sa >= sb
    hi, lo = max(sa, sb), min(sa, sb)
    if hi == lo:
        hi = r1(hi + 0.1)
    return (a, b, hi, lo) if a_wins else (b, a, hi, lo)


def run_tree(prefix: str, kind: str, seeds: List[int], priority: Dict[int, int],
             strength: Dict[int, float], reg_weeks: int, rng, games: Dict[int, List[Dict[str, Any]]],
             mgr_of: Dict[int, str]) -> Dict[str, Any]:
    # The dual6 Losers Bracket is seeds 7-12 (league rules, see hof/brackets.py).
    seed_base = 6 if prefix == "L" and kind == "dual6" else 0
    seed_of = {t: i + 1 + seed_base for i, t in enumerate(seeds)}
    rounds: List[Dict[str, Any]] = []
    placement_games: List[Dict[str, Any]] = []

    def side(t: int, sc: Optional[float]) -> Dict[str, Any]:
        return {"seed": seed_of[t], "team_id": t, "score": sc}

    def play(mid: str, a: int, b: int, week: int):
        if seed_of[a] > seed_of[b]:
            a, b = b, a
        w, l, ws, ls = play_game(rng, a, b, priority, strength)
        sa, sb = (ws, ls) if w == a else (ls, ws)
        games.setdefault(week, []).append(
            {"home": a, "away": b, "home_score": sa, "away_score": sb, "is_playoff": True})
        return w, l, {"id": mid, "top": side(a, sa), "bottom": side(b, sb), "winner_team_id": w}

    def bye(t: int) -> Dict[str, Any]:
        return {"seed": seed_of[t], "team_id": t, "score": None}

    placements: List[int] = []
    if kind == "consolation":
        w, l, m = play(prefix + "-R1-M1", seeds[0], seeds[1], reg_weeks + 3)
        rounds.append({"round": 1, "name": "Consolation", "matchups": [m]})
        placements = [w, l]
    elif kind == "four":
        w1, l1, m1 = play(prefix + "-R1-M1", seeds[0], seeds[3], reg_weeks + 2)
        w2, l2, m2 = play(prefix + "-R1-M2", seeds[1], seeds[2], reg_weeks + 2)
        rounds.append({"round": 1, "name": "Semifinal", "matchups": [m1, m2]})
        fw, fl, fm = play(prefix + "-R2-M1", w1, w2, reg_weeks + 3)
        tw, tl, tm = play(prefix + "-R2-3RD", l1, l2, reg_weeks + 3)
        rounds.append({"round": 2, "name": "Final", "matchups": [fm, tm]})
        placements = [fw, fl, tw, tl]
    else:
        if kind == "single8":
            pairs = [(1, 8), (4, 5), (3, 6), (2, 7)]
        else:
            pairs = [(3, 6), (4, 5)]
        r1_ms, r1_w, r1_l = [], [], []
        for i, (x, y) in enumerate(pairs):
            w, l, m = play("%s-R1-M%d" % (prefix, i + 1), seeds[x - 1], seeds[y - 1], reg_weeks + 1)
            r1_ms.append(m)
            r1_w.append(w)
            r1_l.append(l)
        if seed_base:
            # Seeds 7 and 8 have byes; the game feeding seed 7 (the lowest remaining seed) comes first.
            low_idx = 0 if seed_of[r1_w[0]] > seed_of[r1_w[1]] else 1
            r1_ms = ([{"id": prefix + "-R1-BYE7", "top": side(seeds[0], None), "bottom": None,
                       "winner_team_id": None, "bye": True}, r1_ms[low_idx], r1_ms[1 - low_idx],
                      {"id": prefix + "-R1-BYE8", "top": side(seeds[1], None), "bottom": None,
                       "winner_team_id": None, "bye": True}])
        rounds.append({"round": 1, "name": "Round 1" if seed_base else "Quarterfinal", "matchups": r1_ms})
        if kind == "single8":
            r2_pairs = [(r1_w[0], r1_w[1]), (r1_w[2], r1_w[3])]
        else:
            low = max(r1_w, key=lambda t: seed_of[t])
            high = [t for t in r1_w if t != low][0]
            r2_pairs = [(seeds[0], low), (seeds[1], high)]
        r2_ms, r2_w, r2_l = [], [], []
        for i, (x, y) in enumerate(r2_pairs):
            w, l, m = play("%s-R2-M%d" % (prefix, i + 1), x, y, reg_weeks + 2)
            r2_ms.append(m)
            r2_w.append(w)
            r2_l.append(l)
        rounds.append({"round": 2, "name": "Semifinal", "matchups": r2_ms})
        fw, fl, fm = play(prefix + "-R3-M1", r2_w[0], r2_w[1], reg_weeks + 3)
        tw, tl, tm = play(prefix + "-R3-3RD", r2_l[0], r2_l[1], reg_weeks + 3)
        fifth: List[int] = []
        if kind == "dual6":
            fw5, fl5, m5 = play(prefix + "-PLACE-5", r1_l[0], r1_l[1], reg_weeks + 3)
            m5.update({"label": "5th place game", "overall_places": [5 + seed_base, 6 + seed_base]})
            placement_games.append(m5)
            fifth = [fw5, fl5]
        if seed_base:  # Losers Bracket: the 3rd place game sits outside the tree
            tm["id"] = prefix + "-PLACE-3"
            tm.update({"label": "3rd place game", "overall_places": [9, 10]})
            placement_games.insert(0, tm)
            rounds.append({"round": 3, "name": "Final", "matchups": [fm]})
        else:
            rounds.append({"round": 3, "name": "Final", "matchups": [fm, tm]})
        placements = [fw, fl, tw, tl] + (fifth if kind == "dual6" else sorted(r1_l, key=lambda t: seed_of[t]))
    out: Dict[str, Any] = {
        "seeds": [{"seed": i + 1 + seed_base, "team_id": t, **({"bye": i < 2} if kind == "dual6" else {})}
                  for i, t in enumerate(seeds)],
        "rounds": rounds,
        "placements": [{"place": i + 1, "team_id": t, "manager": mgr_of[t],
                        **({"overall_place": i + 1 + seed_base} if kind == "dual6" else {})}
                       for i, t in enumerate(placements)],
    }
    if kind == "dual6":
        out["placement_games"] = placement_games
        out["notes"] = []
    return out


# The Losers Bracket only decided next-year draft order from the 2024 season on; earlier drafts were random.
DRAFT_ORDER_FIRST_YEAR = 2024


def draft_order(year: int, winners: Dict[str, Any], losers: Dict[str, Any],
                override: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    wp = [p["manager"] for p in winners["placements"]]
    lp = [p["manager"] for p in losers["placements"]]
    ords = ["1st", "2nd", "3rd", "4th", "5th", "6th"]
    order = []
    for i in range(6):
        order.append({"choice": i + 1, "manager": lp[i], "source": "losers_" + ords[i],
                      "confirmed": False})
    if year >= 2026:  # the Winners 5th/6th game is not for money: its winner picks 7th
        order.append({"choice": 7, "manager": wp[4], "source": "winners_5th_6th_game_winner",
                      "confirmed": False})
        order.append({"choice": 8, "manager": wp[5], "source": "winners_5th_6th_game_loser",
                      "confirmed": False})
    else:
        order.append({"choice": 7, "manager": wp[5], "source": "winners_6th", "confirmed": False})
        order.append({"choice": 8, "manager": wp[4], "source": "winners_5th", "confirmed": False})
    order.append({"choice": 9, "manager": wp[3], "source": "winners_4th", "confirmed": False})
    order.append({"choice": 10, "manager": wp[2], "source": "winners_3rd", "confirmed": False})
    order.append({"choice": 11, "manager": wp[1], "source": "runner_up", "confirmed": False})
    order.append({"choice": 12, "manager": wp[0], "source": "champion", "confirmed": False})
    for o in override or []:
        entry = order[o["choice"] - 1]
        entry["manager"] = o["manager"]
        entry["source"] = "override"
        entry["confirmed"] = o["manager"] is not None
    return order


def try_season(year: int, rng, legacy: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    n, playoff_n, reg_weeks = FACTS[year]
    plan = PLAN.get(year, {})
    in_progress = year == CURRENT_YEAR
    reg_played = WEEKS_PLAYED_CURRENT if in_progress else reg_weeks
    roster = list(ROSTERS[year])
    assert len(roster) == n == legacy["teams"], year
    rng.shuffle(roster)
    ids = {m: i + 1 for i, m in enumerate(roster)}
    mgr_of = {i: m for m, i in ids.items()}
    boosts = {plan.get("champion"): 8, plan.get("second"): 6, plan.get("third"): 4,
              plan.get("rsf"): 12, plan.get("losers_first"): -10}
    strength = {ids[m]: rng.gauss(112, 6) + boosts.get(m, 0) for m in roster}
    names = {}
    for t in sorted(strength):
        names[t] = "%s %s" % (rng.choice(ADJECTIVES), rng.choice(NOUNS))

    rounds = round_robin(list(ids.values()), rng)
    scores: Dict[int, Dict[int, float]] = {}
    games: Dict[int, List[Dict[str, Any]]] = {}
    for w in range(1, reg_played + 1):
        for k, (a, b) in enumerate(rounds[(w - 1) % (n - 1)]):
            home, away = (a, b) if (w + k) % 2 == 0 else (b, a)
            games.setdefault(w, []).append(
                {"home": home, "away": away, "home_score": score(rng, strength[home]),
                 "away_score": score(rng, strength[away]), "is_playoff": False})

    hw = legacy.get("highest_week")
    hw_pair = (hw["manager"], float(hw["score"])) if hw else plan.get("hw")
    if hw_pair and not in_progress:
        wk = rng.randint(1, reg_played)
        tid = ids[hw_pair[0]]
        for g in games[wk]:
            if g["home"] == tid:
                g["home_score"] = hw_pair[1]
            elif g["away"] == tid:
                g["away_score"] = hw_pair[1]

    stand = {t: {"team_id": t, "wins": 0, "losses": 0, "ties": 0, "pf": 0.0, "pa": 0.0}
             for t in mgr_of}
    for w in games:
        for g in games[w]:
            h, a = stand[g["home"]], stand[g["away"]]
            h["pf"] += g["home_score"]; h["pa"] += g["away_score"]
            a["pf"] += g["away_score"]; a["pa"] += g["home_score"]
            if g["home_score"] > g["away_score"]:
                h["wins"] += 1; a["losses"] += 1
            elif g["home_score"] < g["away_score"]:
                a["wins"] += 1; h["losses"] += 1
            else:
                h["ties"] += 1; a["ties"] += 1
    order = sorted(stand.values(), key=rank_key)
    for i, t in enumerate(order):
        t["regular_season_rank"] = i + 1
        t["pf"], t["pa"] = r1(t["pf"]), r1(t["pa"])
    ranked = [t["team_id"] for t in order]
    if plan.get("rsf") and mgr_of[ranked[0]] != plan["rsf"]:
        return None

    winners = losers = None
    final_rank: Dict[int, Optional[int]] = {t: None for t in mgr_of}
    lb_rank: Dict[int, Optional[int]] = {t: None for t in mgr_of}
    made = {t: False for t in mgr_of}
    fmt = "none"
    if not in_progress:
        fmt = "single8" if playoff_n == 8 else "dual6"
        win_prio = {ids[plan[k]]: i for i, k in enumerate(("champion", "second", "third"))
                    if plan.get(k)}
        winners = run_tree("W", fmt, ranked[:playoff_n], win_prio, strength, reg_weeks, rng,
                           games, mgr_of)
        for p in winners["placements"]:
            final_rank[p["team_id"]] = p["place"]
        for t in ranked[:playoff_n]:
            made[t] = True
        rest = ranked[playoff_n:]
        lose_prio = {ids[plan["losers_first"]]: 0} if plan.get("losers_first") else {}
        if fmt == "dual6":
            losers = run_tree("L", "dual6" if len(rest) == 6 else "four", rest, lose_prio, strength, reg_weeks, rng, games, mgr_of)
            for p in losers["placements"]:
                final_rank[p["team_id"]] = playoff_n + p["place"]
                lb_rank[p["team_id"]] = p["place"]
        elif len(rest) == 2:
            losers = run_tree("L", "consolation", rest, lose_prio, strength, reg_weeks, rng, games,
                              mgr_of)
            for p in losers["placements"]:
                final_rank[p["team_id"]] = playoff_n + p["place"]
                lb_rank[p["team_id"]] = p["place"]
        else:
            for i, t in enumerate(rest):
                final_rank[t] = playoff_n + i + 1
        wp = [p["manager"] for p in winners["placements"]]
        for i, k in enumerate(("champion", "second", "third")):
            if plan.get(k) and wp[i] != plan[k]:
                return None
        if plan.get("losers_first") and (
                losers is None or losers["placements"][0]["manager"] != plan["losers_first"]):
            return None

    teams = []
    for t in sorted(mgr_of):
        s = stand[t]
        teams.append({
            "team_id": t, "manager": mgr_of[t], "team_name": names[t],
            "wins": s["wins"], "losses": s["losses"], "ties": s["ties"], "pf": s["pf"],
            "pa": s["pa"], "regular_season_rank": s["regular_season_rank"],
            "final_rank": final_rank[t], "losers_bracket_rank": lb_rank[t],
            "made_winners_bracket": made[t],
        })
    champion = last = None
    if not in_progress:
        champion = [x["manager"] for x in teams if x["final_rank"] == 1][0]
        last = [x["manager"] for x in teams if x["final_rank"] == n][0]
    weeks = [{"week": w, "games": games[w]} for w in sorted(games)]
    return {
        "year": year, "fmt": fmt, "teams": teams, "weeks": weeks, "winners": winners,
        "losers": losers, "champion": champion, "last_place": last, "reg_weeks": reg_weeks,
        "weeks_played": reg_played if in_progress else reg_weeks + 3, "mgr_of": mgr_of,
        "playoff_n": playoff_n, "in_progress": in_progress,
    }


def resolve_payouts(s: Dict[str, Any], legacy: Dict[str, Any]) -> List[Dict[str, Any]]:
    if s["in_progress"]:
        return []
    teams = s["teams"]

    def by(field: str, val: int) -> Optional[str]:
        for t in teams:
            if t[field] == val:
                return t["manager"]
        return None

    out = []
    if "payouts" in legacy:
        for p in legacy["payouts"]:
            out.append({"manager": p["manager"], "category": p["category"],
                        "amount": p["amount"], "computed": False, "needs_review": False})
    else:
        for cat, amount in legacy["rules"].items():
            review = False
            if cat == "first":
                mgr = by("final_rank", 1)
            elif cat == "second":
                mgr = by("final_rank", 2)
            elif cat == "third":
                mgr = by("final_rank", 3)
            elif cat == "regular_season_first":
                mgr = by("regular_season_rank", 1)
            elif cat in ("losers_bracket_winner", "first_losers_bracket"):
                mgr = by("losers_bracket_rank", 1)
            else:
                best = max(g_score for w in s["weeks"] for g in w["games"]
                           for g_score in (g["home_score"], g["away_score"]))
                holders = set()
                for w in s["weeks"]:
                    for g in w["games"]:
                        if g["home_score"] == best:
                            holders.add(g["home"])
                        if g["away_score"] == best:
                            holders.add(g["away"])
                mgr = s["mgr_of"][sorted(holders)[0]]
                review = len(holders) > 1
            if mgr is not None:
                out.append({"manager": mgr, "category": cat, "amount": amount,
                            "computed": True, "needs_review": review})
    total = sum(p["amount"] for p in out)
    assert total == legacy["pot"], "%d payouts %d != pot %d" % (s["year"], total, legacy["pot"])
    checks = {"first": ("final_rank", 1), "second": ("final_rank", 2), "third": ("final_rank", 3),
              "regular_season_first": ("regular_season_rank", 1),
              "losers_bracket_winner": ("losers_bracket_rank", 1),
              "first_losers_bracket": ("losers_bracket_rank", 1)}
    for p in out:
        if p["category"] in checks:
            f, v = checks[p["category"]]
            assert by(f, v) == p["manager"], (s["year"], p)
    return out


def mock_scoring(year: int) -> Dict[str, float]:
    """Scoring settings by ESPN statId; reception and passing TD change over the years."""
    return {"4": 4.0 if year == FIRST_YEAR else 5.0 if year < FIRST_YEAR + 3 else 6.0,
            "24": 0.1, "25": 6.0, "53": 0.0 if year == FIRST_YEAR else 1.0}


def build_all() -> Dict[str, Any]:
    owners = load("owners_map")["managers"]
    overrides = load("legacy_overrides")["seasons"]
    lore = load("lore")
    seasons_out, brackets_out = [], {}
    built = {}
    for year in range(FIRST_YEAR, CURRENT_YEAR + 1):
        legacy = overrides[str(year)]
        for attempt in range(MAX_ATTEMPTS):
            s = try_season(year, random.Random("%d-%d" % (year, attempt)), legacy)
            if s:
                break
        else:
            raise RuntimeError("no valid mock season for %d" % year)
        payouts = resolve_payouts(s, legacy)
        s["payouts"] = payouts
        s["legacy"] = legacy
        built[year] = s
        seasons_out.append({
            "year": year, "status": "in_progress" if s["in_progress"] else "final",
            "weeks_played": s["weeks_played"], "regular_season_weeks": s["reg_weeks"],
            "teams": s["teams"], "weeks": s["weeks"], "champion": s["champion"],
            "last_place": s["last_place"],
            "finances": {"buy_in": legacy["buy_in"], "pot": legacy["pot"], "payouts": payouts},
            "scoring": mock_scoring(year),
        })
        order = None
        if year >= DRAFT_ORDER_FIRST_YEAR and s["fmt"] == "dual6" and len(s["losers"]["seeds"]) == 6:
            order = draft_order(year, s["winners"], s["losers"], legacy.get("draft_order_next"))
        brackets_out[str(year)] = {"format": s["fmt"], "winners": s["winners"],
                                   "losers": s["losers"], "draft_order_next": order}

    # Sanity: highest single week is Bob's 300.8 in 2023.
    all_scores = [(g_s, y) for y, s in built.items() for w in s["weeks"] for g in w["games"]
                  for g_s in (g["home_score"], g["away_score"])]
    assert max(all_scores) == (300.8, 2023), max(all_scores)

    medians = build_median(built)
    managers = build_managers(built, owners, medians)
    models = {e["year"]: model_from_output(e) for e in seasons_out}
    return {
        "owners": owners, "built": built,
        "seasons": {"meta": meta(), "seasons": seasons_out},
        "brackets": {"meta": meta(), "brackets": brackets_out},
        "median_standings": medians["file"],
        "luck": {"meta": meta(), **build_luck(models)},
        "head_to_head": {"meta": meta(), **build_head_to_head(models, None, CURRENT_YEAR)},
        "rules": {"meta": meta(), **build_rules()},
        "weekly_awards": {"meta": meta(), "seasons": build_weekly_awards(models)},
        "lineup_efficiency": {"meta": meta(), "seasons": {}, "all_time": [], "biggest_blunder": None,
                              "all_time_playoffs": [], "biggest_playoff_blunder": None},
        "draft_board": {"meta": meta(), "seasons": {}, "tendencies": []},
        "managers": managers,
        "records": build_records(built),
        "draft_awards": build_draft(built, lore),
        "waiver_gems": build_waivers(built, lore),
        "waiver_activity": build_waiver_activity(built),
        "unmapped_owners": {"meta": meta(), "unmapped": []},
        "scoreboard": build_scoreboard(seasons_out[-1]),
        # Power rankings and predictions are real-data features; mock data leaves them empty (sections hidden).
        "power_rankings": {"meta": meta(), **power_rankings.empty(CURRENT_YEAR), "regular_season_final": False,
                           "playoffs": playoff_power.empty()},
        "power_rankings_history": {"meta": meta(), "seasons": {}, "playoff_seasons": {}},
        "predictions": {"meta": meta(), **predictions.empty(CURRENT_YEAR)},
        "predictions_history": {"meta": meta(), "seasons": {}},
    }


def build_scoreboard(season: Dict[str, Any]) -> Dict[str, Any]:
    """Mock current week: the last played week's pairings with deterministic part-way scores."""
    body: Dict[str, Any] = {"season": CURRENT_YEAR, "week": None, "matchups": []}
    if season["status"] == "in_progress" and season["weeks"]:
        last = season["weeks"][-1]
        by_id = {t["team_id"]: t for t in season["teams"]}

        def side(team_id: int, score: float) -> Dict[str, Any]:
            return {"team_id": team_id, "manager": by_id[team_id]["manager"],
                    "team_name": by_id[team_id]["team_name"], "score": r1(score * 0.6)}
        body["week"] = last["week"] + 1
        body["matchups"] = [{"home": side(g["home"], g["home_score"]), "away": side(g["away"], g["away_score"]),
                             "status": "in_progress", "is_playoff": False} for g in last["games"]]
    return {"meta": meta(), **body}
# ------------------------------------------------------------------ medians

def build_median(built: Dict[int, Dict[str, Any]]) -> Dict[str, Any]:
    seasons: Dict[str, Any] = {}
    totals: Dict[str, Dict[str, float]] = {}
    for year, s in built.items():
        n = len(s["teams"])
        extra = {t["team_id"]: [0.0, 0.0] for t in s["teams"]}
        for w in s["weeks"]:
            if w["week"] > s["reg_weeks"] or any(g["is_playoff"] for g in w["games"]):
                continue
            wk = {}
            for g in w["games"]:
                wk[g["home"]] = g["home_score"]
                wk[g["away"]] = g["away_score"]
            for tid, sc in wk.items():
                higher = sum(1 for v in wk.values() if v > sc)
                same = sum(1 for v in wk.values() if v == sc)
                k = max(0, min(higher + same, n // 2) - higher)
                extra[tid][0] += k / same
                extra[tid][1] += (same - k) / same
        rows = []
        for t in s["teams"]:
            rows.append({"team_id": t["team_id"], "manager": t["manager"],
                         "aw": t["wins"], "al": t["losses"], "at": t["ties"], "pf": t["pf"],
                         "mw": t["wins"] + extra[t["team_id"]][0],
                         "ml": t["losses"] + extra[t["team_id"]][1],
                         "arank": t["regular_season_rank"]})
        med_order = sorted(rows, key=lambda r: (-(r["mw"] + 0.5 * r["at"]), -r["pf"], r["team_id"]))
        for i, r in enumerate(med_order):
            r["mrank"] = i + 1
        k = s["playoff_n"]
        teams = []
        for r in sorted(rows, key=lambda r: r["team_id"]):
            in_a, in_m = r["arank"] <= k, r["mrank"] <= k
            shift = "gained" if in_m and not in_a else "lost" if in_a and not in_m else "none"
            teams.append({
                "team_id": r["team_id"], "manager": r["manager"],
                "actual": {"w": r["aw"], "l": r["al"], "t": r["at"], "rank": r["arank"]},
                "median": {"w": round(r["mw"], 1), "l": round(r["ml"], 1), "t": r["at"],
                           "rank": r["mrank"]},
                "rank_change": r["arank"] - r["mrank"], "playoff_shift": shift})
            tot = totals.setdefault(r["manager"], {"aw": 0, "al": 0, "at": 0, "mw": 0.0, "ml": 0.0})
            tot["aw"] += r["aw"]; tot["al"] += r["al"]; tot["at"] += r["at"]
            tot["mw"] += r["mw"]; tot["ml"] += r["ml"]
        seasons[str(year)] = {"teams": teams}
    all_time = []
    for m, t in sorted(totals.items()):
        a_games = t["aw"] + t["al"] + t["at"]
        m_games = t["mw"] + t["ml"] + t["at"]
        a_pct = (t["aw"] + 0.5 * t["at"]) / a_games
        m_pct = (t["mw"] + 0.5 * t["at"]) / m_games
        all_time.append({"manager": m, "median_wins": round(t["mw"], 1),
                         "median_losses": round(t["ml"], 1), "median_win_pct": round(m_pct, 4),
                         "actual_win_pct": round(a_pct, 4), "diff": round(m_pct - a_pct, 4)})
    all_time.sort(key=lambda r: (-r["median_win_pct"], r["manager"]))
    return {"file": {"meta": meta(), "seasons": seasons, "all_time": all_time}, "totals": totals}


# ----------------------------------------------------------------- managers

def build_managers(built, owners, medians) -> Dict[str, Any]:
    out = []
    for mid in sorted(owners):
        by_season, h2h = [], {}
        c = {"wins": 0, "losses": 0, "ties": 0, "pf": 0.0, "pa": 0.0, "rings": 0,
             "losers_bracket_titles": 0, "playoff_berths": 0, "gross_earnings": 0,
             "entry_fees_paid": 0}
        for year, s in built.items():
            mine = [t for t in s["teams"] if t["manager"] == mid]
            if not mine:
                continue
            t = mine[0]
            earned = sum(p["amount"] for p in s["payouts"] if p["manager"] == mid)
            fee = s["legacy"]["buy_in"]
            by_season.append({"year": year, "team_name": t["team_name"], "wins": t["wins"],
                              "losses": t["losses"], "pf": t["pf"], "pa": t["pa"],
                              "final_rank": t["final_rank"], "earnings": earned, "fee": fee})
            c["wins"] += t["wins"]; c["losses"] += t["losses"]; c["ties"] += t["ties"]
            c["pf"] += t["pf"]; c["pa"] += t["pa"]
            c["rings"] += 1 if t["final_rank"] == 1 else 0
            c["losers_bracket_titles"] += 1 if t["losers_bracket_rank"] == 1 else 0
            c["playoff_berths"] += 1 if t["made_winners_bracket"] else 0
            c["gross_earnings"] += earned
            c["entry_fees_paid"] += fee if year >= 2020 else 0
            for w in s["weeks"]:
                for g in w["games"]:
                    if t["team_id"] not in (g["home"], g["away"]):
                        continue
                    home = g["home"] == t["team_id"]
                    me, opp = (g["home_score"], g["away_score"]) if home else (
                        g["away_score"], g["home_score"])
                    oid = s["mgr_of"][g["away"] if home else g["home"]]
                    r = h2h.setdefault(oid, {"wins": 0, "losses": 0, "ties": 0, "pf": 0.0,
                                             "pa": 0.0, "games": []})
                    r["wins"] += me > opp; r["losses"] += me < opp; r["ties"] += me == opp
                    r["pf"] += me; r["pa"] += opp
                    r["games"].append({"year": year, "week": w["week"], "score": me,
                                       "opp_score": opp, "playoff": g["is_playoff"]})
        for r in h2h.values():
            r["pf"], r["pa"] = r1(r["pf"]), r1(r["pa"])
        games = c["wins"] + c["losses"] + c["ties"]
        tot = medians["totals"].get(mid, {"mw": 0.0, "ml": 0.0})
        career = dict(c)
        career["pf"], career["pa"] = r1(c["pf"]), r1(c["pa"])
        career["win_pct"] = round((c["wins"] + 0.5 * c["ties"]) / games, 4) if games else 0.0
        career["net_profit"] = c["gross_earnings"] - c["entry_fees_paid"]
        career["median_wins"] = round(tot["mw"], 1)
        career["median_losses"] = round(tot["ml"], 1)
        out.append({"id": mid, "display_name": owners[mid]["display_name"],
                    "seasons_played": [b["year"] for b in by_season], "career": career,
                    "by_season": by_season, "h2h": h2h})
    return {"meta": meta(), "managers": out}


# ------------------------------------------------------------------ records

def build_records(built) -> Dict[str, Any]:
    weeks, games, pfs = [], [], []
    for year, s in built.items():
        info = {t["team_id"]: t for t in s["teams"]}
        for t in s["teams"]:
            pfs.append({"pf": t["pf"], "manager": t["manager"], "year": year})
        for w in s["weeks"]:
            for g in w["games"]:
                for me, opp, ms, os_ in ((g["home"], g["away"], g["home_score"], g["away_score"]),
                                         (g["away"], g["home"], g["away_score"], g["home_score"])):
                    weeks.append({"score": ms, "manager": info[me]["manager"],
                                  "team_name": info[me]["team_name"], "year": year,
                                  "week": w["week"], "opponent": info[opp]["manager"],
                                  "is_playoff": g["is_playoff"]})
                hi, lo = (g["home"], g["away"]) if g["home_score"] > g["away_score"] else (
                    g["away"], g["home"])
                hs, ls = max(g["home_score"], g["away_score"]), min(g["home_score"], g["away_score"])
                if hs > ls:
                    games.append({"margin": r1(hs - ls), "winner": info[hi]["manager"],
                                  "loser": info[lo]["manager"], "winner_score": hs,
                                  "loser_score": ls, "year": year, "week": w["week"],
                                  "is_playoff": g["is_playoff"]})
    tie = lambda r: (r["year"], r["week"], r.get("manager", r.get("winner", "")))
    hi_w = sorted(weeks, key=lambda r: (-r["score"],) + tie(r))[:5]
    lo_w = sorted(weeks, key=lambda r: (r["score"],) + tie(r))[:5]
    blow = sorted(games, key=lambda r: (-r["margin"],) + tie(r))[:5]
    close = sorted(games, key=lambda r: (r["margin"],) + tie(r))[:5]
    pf5 = sorted(pfs, key=lambda r: (-r["pf"], r["year"], r["manager"]))[:5]
    cur = [w for w in weeks if w["year"] == CURRENT_YEAR]
    best = sorted(cur, key=lambda r: (-r["score"],) + tie(r))[0] if cur else None
    current = dict(best, prize=CURRENT_SEASON_PRIZE) if best else None
    avgs = {}
    for year, s in built.items():
        games_played = sum(t["wins"] + t["losses"] + t["ties"] for t in s["teams"])
        avgs[year] = sum(t["pf"] for t in s["teams"]) / games_played
    with_pct = lambda rows, key: [dict(r, pct=r1(r[key] / avgs[r["year"]] * 100),  # noqa: E731
                                       season_avg=round(avgs[r["year"]], 2)) for r in rows]
    pf_pct = [{"pf": t["pf"], "manager": t["manager"], "year": y,
               "pct": r1(t["pf"] / (t["wins"] + t["losses"] + t["ties"]) / avgs[y] * 100),
               "season_avg": round(avgs[y], 2)}
              for y, s in built.items() if not s["in_progress"] for t in s["teams"]]
    ptie = lambda r: (r["year"], r["week"], r.get("manager", r.get("winner", "")))  # noqa: E731
    percent = {
        "highest_week": sorted(with_pct(weeks, "score"), key=lambda r: (-r["pct"],) + ptie(r))[:5],
        "lowest_week": sorted(with_pct(weeks, "score"), key=lambda r: (r["pct"],) + ptie(r))[:5],
        "biggest_blowout": sorted(with_pct(games, "margin"), key=lambda r: (-r["pct"],) + ptie(r))[:5],
        "highest_season_pf": sorted(pf_pct, key=lambda r: (-r["pct"], r["year"], r["manager"]))[:5],
    }
    levels = [{"year": y, "avg_weekly_score": round(avgs[y], 2)} for y in sorted(avgs)]
    return {"meta": meta(), "records": {
        "highest_week": hi_w, "lowest_week": lo_w, "biggest_blowout": blow,
        "closest_game": close, "highest_season_pf": pf5, "current_season_high": current,
        "percent": percent, "season_levels": levels}}


# ------------------------------------------------------------ draft/waivers

def lore_names(lore: Dict[str, str], kind: str, year: int) -> List[str]:
    prefix = "%s:%d:" % (kind, year)
    return sorted(k[len(prefix):] for k in lore if k.startswith(prefix))


def player_names(rng, count: int, forced: List[str], avoid: Tuple[str, ...] = ()) -> List[str]:
    names = list(forced)
    while len(names) < count:
        nm = "%s %s" % (rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES))
        if nm not in names and nm not in avoid:
            names.append(nm)
    return names


def build_draft(built, lore) -> Dict[str, Any]:
    seasons = {}
    for year, s in built.items():
        rng = random.Random("%d-draft" % year)
        n = len(s["teams"])
        mgrs = [t["manager"] for t in s["teams"]]
        auction = year in AUCTION_YEARS
        steal_names = player_names(rng, 5, lore_names(lore, "steal", year))
        bust_names = player_names(rng, 5, lore_names(lore, "bust", year), tuple(steal_names))
        steals, busts = [], []
        for nm in steal_names:
            finish = rng.randint(1, 12)
            if auction:
                price, rnd, pick = rng.randint(1, 5), None, None
                expected = 45 - 3 * price
            else:
                price, rnd = None, rng.randint(8, 16)
                pick = (rnd - 1) * n + rng.randint(1, n)
                expected = min(70, 12 + rnd * 4)
            steals.append({"player": nm, "position": rng.choice(POSITIONS),
                           "manager": rng.choice(mgrs), "round": rnd, "pick": pick,
                           "price": price, "pos_finish": finish,
                           "points": r1(260 - finish * 8 + rng.random() * 6),
                           "score": float(expected - finish)})
        for nm in bust_names:
            finish = rng.randint(25, 70)
            if auction:
                price, rnd, pick = rng.randint(35, 60), None, None
            else:
                price, rnd = None, rng.randint(1, 3)
                pick = (rnd - 1) * n + rng.randint(1, n)
            expected = rng.randint(1, 8)
            busts.append({"player": nm, "position": rng.choice(POSITIONS),
                          "manager": rng.choice(mgrs), "round": rnd, "pick": pick,
                          "price": price, "pos_finish": finish,
                          "points": r1(150 - finish + rng.random() * 6),
                          "score": float(finish - expected)})
        steals.sort(key=lambda r: (-r["score"], r["player"]))
        busts.sort(key=lambda r: (-r["score"], r["player"]))
        seasons[str(year)] = {"draft_type": "auction" if auction else "snake",
                              "steals": steals, "busts": busts}
    return {"meta": meta(), "seasons": seasons}


def build_waivers(built, lore) -> Dict[str, Any]:
    seasons = {}
    for year, s in built.items():
        rng = random.Random("%d-waiver" % year)
        mgrs = [t["manager"] for t in s["teams"]]
        names = player_names(rng, 5, lore_names(lore, "waiver", year))
        gems = []
        for nm in names:
            gems.append({"player": nm, "position": rng.choice(POSITIONS),
                         "manager": rng.choice(mgrs), "acquired_week": rng.randint(1, 10),
                         "acquisition": rng.choice(["WAIVER", "FA"]),
                         "points_for_team": r1(90 + rng.random() * 120)})
        gems.sort(key=lambda r: (-r["points_for_team"], r["player"]))
        seasons[str(year)] = gems
    return {"meta": meta(), "seasons": seasons}


def build_waiver_activity(built) -> Dict[str, Any]:
    """Seeded move counts; 2016 and 2017 are "not available" like the real ESPN history."""
    from hof.waiver_activity import build_all_time
    seasons: Dict[str, Any] = {}
    for year, s in built.items():
        status = "in_progress" if s["in_progress"] else "final"
        entry: Dict[str, Any] = {
            "status": status, "available": year > 2017, "reason": None, "periods_checked": 0,
            "periods_with_records": 0, "teams": [], "leaders": [], "leader_total": None, "total_moves": None}
        if year <= 2017:
            entry["reason"] = "ESPN returned no transaction records for any of the 16 weeks."
            entry["periods_checked"] = 16
        else:
            rng = random.Random("%d-moves" % year)
            teams = []
            for t in s["teams"]:
                c, f = rng.randint(2, 12), rng.randint(3, 18)
                teams.append({"manager": t["manager"], "claims": c, "free_agent_adds": f, "total": c + f})
            teams.sort(key=lambda r: (-r["total"], r["manager"]))
            top = teams[0]["total"]
            entry.update(teams=teams, leaders=sorted(t["manager"] for t in teams if t["total"] == top),
                         leader_total=top, total_moves=sum(t["total"] for t in teams),
                         periods_checked=10, periods_with_records=10)
        seasons[str(year)] = entry
    return {"meta": meta(), "seasons": seasons, "all_time": build_all_time(seasons)}


# --------------------------------------------------------------------- main

def write_json(name: str, obj: Any) -> None:
    text = json.dumps(obj, indent=2, sort_keys=True) + "\n"
    (DATA / (name + ".json")).write_text(text)


def main() -> int:
    out = build_all()
    for name in ("seasons", "managers", "records", "draft_awards", "waiver_gems", "waiver_activity",
                 "median_standings", "brackets", "unmapped_owners", "scoreboard", "power_rankings",
                 "power_rankings_history", "predictions", "predictions_history", "luck", "weekly_awards", "lineup_efficiency", "draft_board", "head_to_head", "rules"):
        write_json(name, out[name])
    try:
        import jsonschema  # noqa: F401
        from hof.schema_check import validate_all
    except ImportError:
        print("jsonschema not installed; skipping schema validation", file=sys.stderr)
        return 0
    problems = validate_all()
    for p in problems:
        print("schema error: " + p, file=sys.stderr)
    if problems:
        return 1
    print("wrote mock data and validated against schemas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
