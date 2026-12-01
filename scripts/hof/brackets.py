"""Playoff bracket detection and reconstruction from ESPN schedule data.

The format is detected from the data, never by year:
  single8: 8 teams in the winners bracket, no byes.
  dual6:   6 teams in the winners bracket, seeds 1 and 2 on a first-round bye.
  none:    no playoff games, or a shape this module does not recognize.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

from .normalize import decided

DRAFT_ORDER_FIRST_YEAR = 2024  # next-year draft order is built only for dual6 seasons >= 2024
WINNERS_TIER = "WINNERS_BRACKET"
LOSERS_TIER = "LOSERS_CONSOLATION_LADDER"
PLACEMENT_TIER = "WINNERS_CONSOLATION_LADDER"
DRAFT_SOURCES = ["losers_1st", "losers_2nd", "losers_3rd", "losers_4th", "losers_5th", "losers_6th",
                 "winners_6th", "winners_5th", "winners_4th", "winners_3rd", "winners_runner_up",
                 "winners_champion"]


def _winner_loser(g: Dict[str, Any]) -> Optional[Tuple[int, int]]:
    if g["winner"] == "HOME":
        return g["home"], g["away"]
    if g["winner"] == "AWAY":
        return g["away"], g["home"]
    return None


def round_name(index: int, total: int) -> str:
    from_end = total - index
    if from_end == 1:
        return "Final"
    if from_end == 2:
        return "Semifinal"
    if from_end == 3:
        return "Quarterfinal"
    return "Round %d" % (index + 1)


def _participants(games: List[Dict[str, Any]]) -> Set[int]:
    out: Set[int] = set()
    for g in games:
        out.add(g["home"])
        if g["away"] is not None:
            out.add(g["away"])
    return out


def _build_tree(
    games: List[Dict[str, Any]], prefix: str, seeds: Dict[int, int], mgr_of: Dict[int, str],
    extra_placement: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    """Build one bracket tree. `seeds` maps team_id to seed. Returns None without playoff games."""
    if not games:
        return None
    real = [g for g in games if g["away"] is not None]
    participants = _participants(games)
    if not real:
        return None
    weeks = sorted({g["week"] for g in real})
    by_week: Dict[int, List[Dict[str, Any]]] = {w: [g for g in real if g["week"] == w] for w in weeks}

    def seed(t: int) -> int:
        return seeds.get(t, 99)

    def min_seed(g: Dict[str, Any]) -> int:
        return min(seed(g["home"]), seed(g["away"]))

    placement_games: List[Dict[str, Any]] = []
    last = weeks[-1]
    if len(by_week[last]) > 1:
        prev_winners: Set[int] = set()
        if len(weeks) > 1:
            for g in by_week[weeks[-2]]:
                wl = _winner_loser(g)
                if wl:
                    prev_winners.add(wl[0])
            # Bye teams reach the next round without a game.
            first_round = _participants(by_week[weeks[0]])
            if len(weeks) == 2:
                prev_winners |= participants - first_round
        cands = [g for g in by_week[last] if g["home"] in prev_winners and g["away"] in prev_winners]
        pool = cands or by_week[last]
        champ = sorted(pool, key=lambda g: (sum(seed(t) for t in (g["home"], g["away"])), g["home"]))[0]
        placement_games = [g for g in by_week[last] if g is not champ]
        by_week[last] = [champ]
    final_game = by_week[last][0]
    placement_games += [g for g in (extra_placement or [])
                        if g["away"] is not None and g["home"] in participants and g["away"] in participants]

    rounds_games: List[List[Dict[str, Any]]] = [by_week[w] for w in weeks]
    ordered: List[List[Dict[str, Any]]] = [[] for _ in rounds_games]
    ordered[-1] = sorted(rounds_games[-1], key=lambda g: (min_seed(g), g["home"]))
    for i in range(len(rounds_games) - 2, -1, -1):
        nxt = ordered[i + 1]

        def key(g: Dict[str, Any], nxt: List[Dict[str, Any]] = nxt) -> Tuple[int, int, int]:
            wl = _winner_loser(g)
            teams = {wl[0]} if wl else {g["home"], g["away"]}
            for idx, ng in enumerate(nxt):
                if teams & {ng["home"], ng["away"]}:
                    return (idx, min_seed(g), g["home"])
            return (len(nxt), min_seed(g), g["home"])

        ordered[i] = sorted(rounds_games[i], key=key)

    rounds = []
    elim: Dict[int, int] = {}
    for ri, games_in_round in enumerate(ordered):
        matchups = []
        for mi, g in enumerate(games_in_round):
            sides = sorted(
                [(g["home"], g["home_score"]), (g["away"], g["away_score"])],
                key=lambda s: (seed(s[0]), s[0]),
            )
            scored = decided(g)
            wl = _winner_loser(g)
            matchups.append({
                "id": "%s-R%d-M%d" % (prefix, ri + 1, mi + 1),
                "top": {"seed": seed(sides[0][0]), "team_id": sides[0][0],
                        "score": sides[0][1] if scored else None},
                "bottom": {"seed": seed(sides[1][0]), "team_id": sides[1][0],
                           "score": sides[1][1] if scored else None},
                "winner_team_id": wl[0] if wl else None,
            })
            for t in (g["home"], g["away"]):
                elim[t] = ri
        rounds.append({"round": ri + 1, "name": round_name(ri, len(ordered)), "matchups": matchups})
    for t in participants:
        elim.setdefault(t, 0)

    placements: List[Dict[str, Any]] = []
    final_result = _winner_loser(final_game)
    if final_result:
        place: Dict[int, int] = {final_result[0]: 1, final_result[1]: 2}
        nxt_place = 3
        for pg in sorted(placement_games,
                         key=lambda g: (-max(elim.get(g["home"], -1), elim.get(g["away"], -1)),
                                        min_seed(g), g["home"])):
            wl = _winner_loser(pg)
            if wl and wl[0] not in place and wl[1] not in place:
                place[wl[0]] = nxt_place
                place[wl[1]] = nxt_place + 1
                nxt_place += 2
        rest = [t for t in participants if t not in place]
        for t in sorted(rest, key=lambda t: (-elim.get(t, 0), seed(t), t)):
            place[t] = nxt_place
            nxt_place += 1
        placements = [
            {"place": p, "team_id": t, "manager": mgr_of.get(t, "")}
            for t, p in sorted(place.items(), key=lambda kv: (kv[1], kv[0]))
        ]
    return {
        "seeds": [{"seed": seed(t), "team_id": t} for t in sorted(participants, key=lambda t: (seed(t), t))],
        "rounds": rounds,
        "placements": placements,
    }


def detect_format(winner_games: List[Dict[str, Any]]) -> str:
    real = [g for g in winner_games if g["away"] is not None]
    if not real:
        return "none"
    participants = _participants(winner_games)
    first_week = min(g["week"] for g in real)
    first_round = _participants([g for g in real if g["week"] == first_week])
    byes = len(participants) - len(first_round)
    if len(participants) == 8 and byes == 0:
        return "single8"
    if len(participants) == 6 and byes == 2:
        return "dual6"
    return "none"


def compute_draft_order(
    fmt: str, year: int, winners: Optional[Dict[str, Any]], losers: Optional[Dict[str, Any]]
) -> Optional[List[Dict[str, Any]]]:
    """Choices 1-6 Losers 1st-6th, 7 Winners 6th ... 12 Champion. Dual6 seasons >= 2024 only."""
    if fmt != "dual6" or year < DRAFT_ORDER_FIRST_YEAR or not winners or not winners["placements"]:
        return None
    w = {p["place"]: p["manager"] for p in winners["placements"]}
    lo = {p["place"]: p["manager"] for p in (losers["placements"] if losers else [])}
    managers: List[Optional[str]] = [lo.get(i) for i in range(1, 7)]
    managers += [w.get(6), w.get(5), w.get(4), w.get(3), w.get(2), w.get(1)]
    return [
        {"choice": i + 1, "manager": m or None, "source": DRAFT_SOURCES[i], "confirmed": False}
        for i, m in enumerate(managers)
    ]


def apply_draft_override(
    computed: Optional[List[Dict[str, Any]]], override: Optional[List[Dict[str, Any]]], size: int
) -> Optional[List[Dict[str, Any]]]:
    """Confirmed overrides win over computed choices. A null-manager override keeps the computed value."""
    if not override:
        return computed
    base = {c["choice"]: dict(c) for c in (computed or [])}
    for choice in range(1, max(size, max(o["choice"] for o in override)) + 1):
        base.setdefault(choice, {"choice": choice, "manager": None, "source": "unresolved",
                                 "confirmed": False})
    for o in override:
        if o.get("manager"):
            base[o["choice"]] = {"choice": o["choice"], "manager": o["manager"],
                                 "source": "override", "confirmed": True}
    return [base[k] for k in sorted(base)]


def build_bracket(
    season: Dict[str, Any], override_order: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """Return {bracket, winners_places, losers_places, winner_teams, notes}."""
    teams = {t["team_id"]: t for t in season["teams"]}
    mgr_of = {tid: t["manager"] for tid, t in teams.items()}
    reg_rank = {tid: t["regular_season_rank"] for tid, t in teams.items()}
    playoff = [g for g in season["games"] if g["is_playoff"]]
    winner_games = [g for g in playoff if g["tier"] == WINNERS_TIER]
    loser_games = [g for g in playoff if g["tier"] == LOSERS_TIER]
    fmt = detect_format(winner_games)
    notes: List[str] = []
    if winner_games and fmt == "none":
        notes.append("%d: winners bracket has %d teams with an unrecognized shape; no bracket emitted"
                     % (season["year"], len(_participants(winner_games))))
    winners = losers = None
    if fmt != "none":
        w_seeds = {tid: (teams[tid]["playoff_seed"] or reg_rank[tid]) for tid in _participants(winner_games)}
        winners = _build_tree(winner_games, "W", w_seeds, mgr_of,
                              [g for g in playoff if g["tier"] == PLACEMENT_TIER])
        l_parts = sorted(_participants(loser_games), key=lambda t: (reg_rank[t], t))
        l_seeds = {t: i + 1 for i, t in enumerate(l_parts)}
        losers = _build_tree(loser_games, "L", l_seeds, mgr_of)
    complete = bool(winners and winners["placements"])
    draft = None
    if fmt != "none" and complete:
        draft = compute_draft_order(fmt, season["year"], winners, losers)
    draft = apply_draft_override(draft, override_order, len(season["teams"]))
    bracket = {
        "format": fmt,
        "winners": winners,
        "losers": losers,
        "draft_order_next": draft,
    }
    return {
        "bracket": bracket,
        "winners_places": {p["team_id"]: p["place"] for p in (winners["placements"] if winners else [])},
        "losers_places": {p["team_id"]: p["place"] for p in (losers["placements"] if losers else [])},
        "winner_teams": _participants(winner_games) if fmt != "none" else set(),
        "notes": notes,
    }
