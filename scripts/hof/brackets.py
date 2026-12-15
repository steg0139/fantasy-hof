"""Playoff bracket detection and reconstruction from ESPN schedule data.

The format is detected from the data, never by year:
  single8: 8 teams in the winners bracket, no byes.
  dual6:   6 teams in the winners bracket, seeds 1 and 2 on a first-round bye.
  none:    no playoff games, or a shape this module does not recognize.

From RULES_FIRST_YEAR on, dual6 seasons are shown by the league's own rules instead of ESPN's ladder:
  Winners (seeds 1-6): ESPN's winners bracket, plus the 5th place game between the two round 1 losers
  (ESPN plays that pair for two weeks; only the first week counts).
  Losers (seeds 7-12 by regular-season rank): a 6-team single-elimination bracket. Seeds 7 and 8 get a
  bye. Round 1 is 9 v 12 and 10 v 11. Round 2 is seed 7 v the lowest remaining seed and seed 8 v the
  other winner. Round 3 is the final (Losers 1st/2nd = 7th/8th overall) and the 3rd place game between the
  round 2 losers (9th/10th overall). The 5th place game between the round 1 losers (11th/12th overall) is
  played in round 2's week (the first meeting counts; ESPN's following week is meaningless).
Every game is looked up in the real ESPN matchups for that round's week. A pairing ESPN never played is
marked no_espn_game and reported; no score is invented.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

from .normalize import decided

DRAFT_ORDER_FIRST_YEAR = 2024  # next-year draft order is built only for dual6 seasons >= 2024
NON_MONEY_PICK_FIRST_YEAR = 2026  # from this season a playoff game not played for money gives its winner the better pick
# Winners Bracket places each payout category pays. A Winners game over places nobody is paid for is not for money.
PAID_WINNERS_PLACES = {"first": (1,), "second": (2,), "third": (3,)}
STAKES_FIRST_SEASON = 2026  # bracket games show what they are played for only from this season on
RULES_FIRST_YEAR = 2024  # the league-rules display: 5th place game and the rule-based Losers Bracket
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


class _Rules:
    """Lookups for the rule-based bracket: real ESPN games by week and pair, seeds, season progress."""

    def __init__(self, season: Dict[str, Any], seed_of: Dict[int, int]) -> None:
        self.games = [g for g in season["games"] if g["is_playoff"] and g["away"] is not None]
        self.seed_of = seed_of
        self.weeks_played = season.get("weeks_played", 0)
        self.rank = {t["team_id"]: t.get("espn_final_rank") or 99 for t in season["teams"]}
        self.notes: List[str] = []

    def side(self, team: Optional[int], score: Optional[float] = None) -> Optional[Dict[str, Any]]:
        if team is None:
            return None
        return {"seed": self.seed_of[team], "team_id": team, "score": score}

    def bye(self, mid: str, team: int) -> Dict[str, Any]:
        return {"id": mid, "top": self.side(team), "bottom": None, "winner_team_id": None,
                "bye": True, "week": None, "no_espn_game": False}

    def game(self, mid: str, a: Optional[int], b: Optional[int], week: int, label: str = "",
             places: Optional[List[int]] = None) -> Dict[str, Any]:
        """One rule game. Sides stay empty until both teams are known; the ESPN game must be in `week`."""
        m: Dict[str, Any] = {"id": mid, "top": None, "bottom": None, "winner_team_id": None,
                             "week": week, "no_espn_game": False}
        if label:
            m["label"] = label
            m["overall_places"] = places
        if a is None or b is None:  # waiting on an earlier round: show the known team against TBD
            m["top"] = self.side(a if a is not None else b)
            return m
        if self.seed_of[a] > self.seed_of[b]:
            a, b = b, a
        found = next((g for g in self.games if g["week"] == week and {g["home"], g["away"]} == {a, b}), None)
        m["top"], m["bottom"] = self.side(a), self.side(b)
        if found is None:
            m["no_espn_game"] = week <= self.weeks_played
            return m
        if decided(found):
            scores = {found["home"]: found["home_score"], found["away"]: found["away_score"]}
            m["top"]["score"], m["bottom"]["score"] = scores[a], scores[b]
            wl = _winner_loser(found)
            m["winner_team_id"] = wl[0] if wl else None
        elif found["home_score"] > 0 or found["away_score"] > 0:  # in progress: ESPN's running score
            scores = {found["home"]: found["home_score"], found["away"]: found["away_score"]}
            m["top"]["score"], m["bottom"]["score"] = scores[a], scores[b]
        return m

    @staticmethod
    def outcome(m: Dict[str, Any]) -> Optional[Tuple[int, int]]:
        if m["winner_team_id"] is None or not m["top"] or not m["bottom"]:
            return None
        win = m["winner_team_id"]
        lose = m["bottom"]["team_id"] if m["top"]["team_id"] == win else m["top"]["team_id"]
        return win, lose

    @staticmethod
    def describe(m: Dict[str, Any], what: str) -> str:
        return "%s (seed %d v seed %d, week %d)" % (what, m["top"]["seed"], m["bottom"]["seed"], m["week"])

    def places(self, m: Dict[str, Any], first: int, what: str) -> List[Tuple[int, int]]:
        """(team, place) pairs for a finished game. With no usable ESPN result the pair is ordered by
        ESPN's own final rank, then seed, and the game is reported."""
        if not m["top"] or not m["bottom"]:
            return []
        out = self.outcome(m)
        if out:
            return [(out[0], first), (out[1], first + 1)]
        if m["week"] > self.weeks_played:
            return []
        pair = sorted((m["top"]["team_id"], m["bottom"]["team_id"]),
                      key=lambda t: (self.rank.get(t, 99), self.seed_of[t]))
        return [(pair[0], first), (pair[1], first + 1)]

    def report_missing(self, games: List[Tuple[Dict[str, Any], str]]) -> None:
        for m, what in games:
            if m["no_espn_game"]:
                self.notes.append("no matching ESPN game: " + self.describe(m, what))


def _place_rows(pairs: List[Tuple[int, int]], mgr_of: Dict[int, str], offset: int) -> List[Dict[str, Any]]:
    return [{"place": p, "team_id": t, "manager": mgr_of.get(t, ""), "overall_place": p + offset}
            for t, p in sorted(pairs, key=lambda tp: (tp[1], tp[0]))]


def add_winners_rules(tree: Dict[str, Any], season: Dict[str, Any], winner_games: List[Dict[str, Any]],
                      seeds: Dict[int, int]) -> List[str]:
    """Mark byes, add the 5th place game between the round 1 losers, number placements overall."""
    ctx = _Rules(season, seeds)
    first_week = min(g["week"] for g in winner_games)
    first_round = _participants([g for g in winner_games if g["week"] == first_week and g["away"] is not None])
    for s in tree["seeds"]:
        s["bye"] = s["team_id"] not in first_round
    losers: List[Optional[int]] = []
    for m in tree["rounds"][0]["matchups"]:
        out = ctx.outcome(m)
        losers.append(out[1] if out else None)
    a, b = (losers + [None, None])[:2]
    game = ctx.game("W-PLACE-5", a, b, first_week + 1, "5th place game", [5, 6])
    tree["placement_games"] = [game]
    tree["placements"] = [dict(p, overall_place=p["place"]) for p in tree["placements"]]
    ctx.report_missing([(game, "Winners Bracket 5th place game")])
    tree["notes"] = ctx.notes
    return ctx.notes


def build_winners_skeleton(season: Dict[str, Any], seeds: Dict[int, int], first_week: int) -> Optional[Dict[str, Any]]:
    """The whole Winners Bracket from the seeds, however much of it ESPN has scheduled, laid out like the
    Losers Bracket: round 1 (3 v 6 and 4 v 5, seeds 1 and 2 on a bye), semifinals (seed 1 v the lowest
    remaining seed, seed 2 v the other winner), final and 3rd place game, and the 5th place game between
    the round 1 losers in the semifinal week (the first week of ESPN's two-week pair). Teams not known
    yet stay empty (TBD). Returns None unless the seeds are exactly 1-6."""
    team = {sd: t for t, sd in seeds.items()}
    if sorted(team) != [1, 2, 3, 4, 5, 6]:
        return None
    ctx = _Rules(season, seeds)
    w1, w2, w3 = first_week, first_week + 1, first_week + 2
    g36 = ctx.game("W-R1-M1", team[3], team[6], w1)
    g45 = ctx.game("W-R1-M2", team[4], team[5], w1)
    o36, o45 = ctx.outcome(g36), ctx.outcome(g45)
    feeders = [g36, g45]
    opp1: Optional[int] = None
    opp2: Optional[int] = None
    if o36 and o45:
        opp1, opp2 = sorted((o36[0], o45[0]), key=lambda t: seeds[t], reverse=True)
        feeders = [g36, g45] if opp1 == o36[0] else [g45, g36]
    r2a = ctx.game("W-R2-M1", team[1], opp1, w2)
    r2b = ctx.game("W-R2-M2", team[2], opp2, w2)
    oa, ob = ctx.outcome(r2a), ctx.outcome(r2b)
    final = ctx.game("W-R3-M1", oa[0] if oa else None, ob[0] if ob else None, w3)
    third = ctx.game("W-PLACE-3", oa[1] if oa else None, ob[1] if ob else None, w3, "3rd place game", [3, 4])
    fifth = ctx.game("W-PLACE-5", o36[1] if o36 else None, o45[1] if o45 else None, w2,
                     "5th place game", [5, 6])
    ctx.report_missing([(g36, "Winners Bracket round 1"), (g45, "Winners Bracket round 1"),
                        (r2a, "Winners Bracket semifinal"), (r2b, "Winners Bracket semifinal"),
                        (final, "Winners Bracket final"), (third, "Winners Bracket 3rd place game"),
                        (fifth, "Winners Bracket 5th place game")])
    return {
        "seeds": [{"seed": sd, "team_id": team[sd], "bye": sd in (1, 2)} for sd in range(1, 7)],
        "rounds": [
            {"round": 1, "name": "Quarterfinal",
             "matchups": [ctx.bye("W-R1-BYE1", team[1]), feeders[0], feeders[1], ctx.bye("W-R1-BYE2", team[2])]},
            {"round": 2, "name": "Semifinal", "matchups": [r2a, r2b]},
            {"round": 3, "name": "Final", "matchups": [final]},
        ],
        "placement_games": [third, fifth],
        "placements": [],
        "notes": ctx.notes,
    }
def build_losers_rules(season: Dict[str, Any], teams: List[int], first_week: int,
                       mgr_of: Dict[int, str]) -> Dict[str, Any]:
    """The league's 6-team single-elimination Losers Bracket. `teams` are seeds 7-12 in order."""
    seed_of = {t: 7 + i for i, t in enumerate(teams)}
    ctx = _Rules(season, seed_of)
    t7, t8, t9, t10, t11, t12 = teams
    w1, w2, w3 = first_week, first_week + 1, first_week + 2
    g912 = ctx.game("L-R1-9v12", t9, t12, w1)
    g1011 = ctx.game("L-R1-10v11", t10, t11, w1)
    o912, o1011 = ctx.outcome(g912), ctx.outcome(g1011)
    feeders = [g912, g1011]
    opp7: Optional[int] = None
    opp8: Optional[int] = None
    if o912 and o1011:
        # The lowest remaining seed (highest seed number) meets seed 7, the other winner meets seed 8.
        opp7, opp8 = sorted((o912[0], o1011[0]), key=lambda t: seed_of[t], reverse=True)
        feeders = [g912, g1011] if opp7 == o912[0] else [g1011, g912]
    r2a = ctx.game("L-R2-M1", t7, opp7, w2)
    r2b = ctx.game("L-R2-M2", t8, opp8, w2)
    oa, ob = ctx.outcome(r2a), ctx.outcome(r2b)
    final = ctx.game("L-R3-M1", oa[0] if oa else None, ob[0] if ob else None, w3)
    third = ctx.game("L-PLACE-3", oa[1] if oa else None, ob[1] if ob else None, w3, "3rd place game", [9, 10])
    fifth = ctx.game("L-PLACE-5", o912[1] if o912 else None, o1011[1] if o1011 else None, w2,
                     "5th place game", [11, 12])
    pairs = (ctx.places(final, 1, "final") + ctx.places(third, 3, "3rd place game")
             + ctx.places(fifth, 5, "5th place game"))
    ctx.report_missing([(g912, "Losers Bracket round 1"), (g1011, "Losers Bracket round 1"),
                        (r2a, "Losers Bracket round 2"), (r2b, "Losers Bracket round 2"),
                        (final, "Losers Bracket final"), (third, "Losers Bracket 3rd place game"),
                        (fifth, "Losers Bracket 5th place game")])
    return {
        "seeds": [{"seed": seed_of[t], "team_id": t, "bye": t in (t7, t8)} for t in teams],
        "rounds": [
            {"round": 1, "name": "Round 1",
             "matchups": [ctx.bye("L-R1-BYE7", t7), feeders[0], feeders[1], ctx.bye("L-R1-BYE8", t8)]},
            {"round": 2, "name": "Semifinal", "matchups": [r2a, r2b]},
            {"round": 3, "name": "Final", "matchups": [final]},
        ],
        "placement_games": [third, fifth],
        "placements": _place_rows(pairs, mgr_of, 6),
        "notes": ctx.notes,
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
    fmt: str, year: int, winners: Optional[Dict[str, Any]], losers: Optional[Dict[str, Any]],
    paid_categories: Optional[Set[str]] = None,
) -> Optional[List[Dict[str, Any]]]:
    """Choices 1-6 Losers 1st-6th, 7 Winners 6th ... 12 Champion. Dual6 seasons >= 2024 only.

    From the 2026 season a game not played for money gives its winner the better pick. The Winners
    5th/6th game is for money only if the season's payout categories (`paid_categories`, taken from the
    payouts or rules in legacy_overrides.json) pay place 5 or 6. Otherwise its winner takes choice 7 and
    its loser choice 8. The Losers Bracket already gives the winner the better pick. Earlier seasons use
    the standard order.
    """
    if fmt != "dual6" or year < DRAFT_ORDER_FIRST_YEAR or not winners or not winners["placements"]:
        return None
    w = {p["place"]: p["manager"] for p in winners["placements"]}
    lo = {p["place"]: p["manager"] for p in (losers["placements"] if losers else [])}
    managers: List[Optional[str]] = [lo.get(i) for i in range(1, 7)]
    managers += [w.get(6), w.get(5), w.get(4), w.get(3), w.get(2), w.get(1)]
    sources = list(DRAFT_SOURCES)
    paid_places = {pl for c in (paid_categories or set()) for pl in PAID_WINNERS_PLACES.get(c, ())}
    if year >= NON_MONEY_PICK_FIRST_YEAR and not paid_places & {5, 6}:
        managers[6], managers[7] = w.get(5), w.get(6)
        sources[6], sources[7] = "winners_5th_6th_game_winner", "winners_5th_6th_game_loser"
    return [
        {"choice": i + 1, "manager": m or None, "source": sources[i], "confirmed": False}
        for i, m in enumerate(managers)
    ]


def bracket_prizes(override: Optional[Dict[str, Any]]) -> Dict[str, int]:
    """Amounts of the prizes decided by the playoff result (first/second/third) from a season's
    legacy_overrides entry. Explicit payouts win over rules, like payouts.py."""
    override = override or {}
    out: Dict[str, int] = {}
    payouts = override.get("payouts") or []
    for key in PAID_WINNERS_PLACES:
        if payouts:
            amounts = [p["amount"] for p in payouts if p["category"] == key]
        else:
            amounts = [override.get("rules", {}).get(key)]
        if amounts and amounts[0] is not None:
            out[key] = amounts[0]
    return out


def compute_stakes(year: int, matchup_id: str, prizes: Dict[str, int],
                   paid_categories: Optional[Set[str]] = None) -> Optional[Dict[str, str]]:
    """What a rule-based bracket game is played for: {"winner": text, "loser": text}, or None.
    Only seasons >= STAKES_FIRST_SEASON have stakes. The Championship and Winners 3rd place game show
    money (only the first/second/third prizes, which depend on the result). Every other placement game
    shows draft choices (same rules as compute_draft_order). Elimination games show the next game."""
    if year < STAKES_FIRST_SEASON:
        return None
    paid_places = {pl for c in (paid_categories or set()) for pl in PAID_WINNERS_PLACES.get(c, ())}
    w56 = (7, 8) if year >= NON_MONEY_PICK_FIRST_YEAR and not paid_places & {5, 6} else (8, 7)
    first, second, third = prizes.get("first"), prizes.get("second"), prizes.get("third")
    if matchup_id == "W-R3-M1":
        return {"winner": "$%d" % first, "loser": "$%d" % second} if first is not None and second is not None else None
    if matchup_id == "W-PLACE-3":
        return {"winner": "$%d" % third, "loser": "$0"} if third is not None else None
    champ = "Championship"
    if first is not None and second is not None:
        champ += " ($%d / $%d)" % (first, second)
    third_game = "3rd place game"
    if third is not None:
        third_game += " ($%d / $0)" % third
    w5 = "5th place game (pick #%d / #%d)" % w56
    table: Dict[str, Tuple[str, str]] = {
        "W-PLACE-5": ("pick #%d" % w56[0], "pick #%d" % w56[1]),
        "W-R1-M1": ("Semifinal", w5),
        "W-R1-M2": ("Semifinal", w5),
        "W-R2-M1": (champ, third_game),
        "W-R2-M2": (champ, third_game),
        "L-R3-M1": ("pick #1", "pick #2"),
        "L-PLACE-3": ("pick #3", "pick #4"),
        "L-PLACE-5": ("pick #5", "pick #6"),
        "L-R1-9v12": ("Semifinal (picks #1-#4)", "5th place game (pick #5 / #6)"),
        "L-R1-10v11": ("Semifinal (picks #1-#4)", "5th place game (pick #5 / #6)"),
        "L-R2-M1": ("Final (pick #1 / #2)", "3rd place game (pick #3 / #4)"),
        "L-R2-M2": ("Final (pick #1 / #2)", "3rd place game (pick #3 / #4)"),
    }
    if matchup_id not in table:
        return None
    return {"winner": table[matchup_id][0], "loser": table[matchup_id][1]}


def attach_stakes(year: int, trees: List[Optional[Dict[str, Any]]], prizes: Dict[str, int],
                  paid_categories: Optional[Set[str]] = None) -> None:
    """Add `stakes` to the games of the rule-based trees (no-op before STAKES_FIRST_SEASON)."""
    if year < STAKES_FIRST_SEASON:
        return
    for tree in trees:
        if not tree:
            continue
        games = [m for r in tree["rounds"] for m in r["matchups"]] + tree.get("placement_games", [])
        for m in games:
            stakes = None if m.get("bye") else compute_stakes(year, m["id"], prizes, paid_categories)
            if stakes:
                m["stakes"] = stakes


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


def _rules_placement_games(placement_games: List[Dict[str, Any]],
                           winner_games: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """ESPN schedules the 5th/6th place pair (the two round 1 losers) for two weeks and only the FIRST
    week counts. Any other placement game (the 3rd place game) keeps the last playoff week."""
    last_week = max(g["week"] for g in winner_games)
    first_week = min(g["week"] for g in winner_games)
    first_round = [g for g in winner_games if g["week"] == first_week and g["away"] is not None]
    r1_losers = {wl[1] for wl in (_winner_loser(g) for g in first_round) if wl}
    out = [g for g in placement_games
           if g["week"] == last_week and not {g["home"], g["away"]} <= r1_losers]
    pair_games = [g for g in placement_games if {g["home"], g["away"]} <= r1_losers]
    if pair_games:
        out.append(min(pair_games, key=lambda g: g["week"]))
    return out


def build_bracket(
    season: Dict[str, Any], override_order: Optional[List[Dict[str, Any]]] = None,
    paid_categories: Optional[Set[str]] = None, prizes: Optional[Dict[str, int]] = None,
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
        placement_games = [g for g in playoff if g["tier"] == PLACEMENT_TIER]
        rules = fmt == "dual6" and season["year"] >= RULES_FIRST_YEAR
        if rules:
            placement_games = _rules_placement_games(placement_games, winner_games)
        winners = _build_tree(winner_games, "W", w_seeds, mgr_of, placement_games)
        l_parts = sorted(_participants(loser_games), key=lambda t: (reg_rank[t], t))
        l_seeds = {t: i + 1 for i, t in enumerate(l_parts)}
        losers = _build_tree(loser_games, "L", l_seeds, mgr_of)
        if rules and winners:
            skeleton = build_winners_skeleton(season, w_seeds, min(g["week"] for g in winner_games))
            if skeleton and skeleton["rounds"][2]["matchups"][0]["winner_team_id"] is None:
                # The final is not decided yet. ESPN only schedules the rounds reached so far, so build the
                # whole bracket from the seeds instead of from the ESPN games.
                winners = skeleton
                notes += ["%d: %s" % (season["year"], n) for n in skeleton["notes"]]
            else:
                notes += ["%d: %s" % (season["year"], n)
                          for n in add_winners_rules(winners, season, winner_games, w_seeds)]
            rest = sorted((t for t in teams if t not in w_seeds), key=lambda t: (reg_rank[t], t))
            if len(rest) == 6:
                losers = build_losers_rules(season, rest, min(g["week"] for g in winner_games), mgr_of)
                notes += ["%d: %s" % (season["year"], n) for n in losers["notes"]]
    complete = bool(winners and winners["placements"])
    draft = None
    if fmt != "none" and complete:
        draft = compute_draft_order(fmt, season["year"], winners, losers, paid_categories)
    draft = apply_draft_override(draft, override_order, len(season["teams"]))
    if fmt == "dual6" and season["year"] >= RULES_FIRST_YEAR:
        attach_stakes(season["year"], [winners, losers], prizes or {}, paid_categories)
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
