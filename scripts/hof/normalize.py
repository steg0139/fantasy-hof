"""Normalize a raw ESPN season response into the internal season model, and map owners.

Internal season model (plain dicts):
  year, status, weeks_played, regular_season_weeks, playoff_team_count,
  teams: [{team_id, owner_id, manager, team_name, wins, losses, ties, pf, pa,
           regular_season_rank, espn_final_rank, playoff_seed}]
  games: [{week, home, away, home_score, away_score, winner, tier, is_playoff, home_proj, away_proj}]
        away is None for a bye. winner is HOME, AWAY, TIE or UNDECIDED.
  draft: {type, picks: [{overall, round, round_pick, team_id, player_id, price}]}
  players: {player_id: {name, position, total}}
  weekly: {team_id: {week: [{player_id, slot, points, name?, position?}]}}   (only when ESPN provides it)
  lineup_slots: {lineup slot id: seats} from settings.rosterSettings.lineupSlotCounts (non-zero only)
  transactions: [{week, team_id, type, player_id}]   (executed ADD items only)
  tx_coverage: {periods: [scoring periods fetched], record_periods: [periods with any transaction record]}
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from .config import REDACTED
from .scoring import scoring_map

POSITIONS = {1: "QB", 2: "RB", 3: "WR", 4: "TE", 5: "K", 16: "D/ST"}
BENCH_SLOTS = (20, 21)  # bench and injured reserve; every other lineup slot is a starter
UNMAPPED_PREFIX = "unmapped-"


# ---------------------------------------------------------------- owner mapping
def normalize_id(raw: Any) -> str:
    """Strip braces and whitespace, upper-case: '{abc-1}' and 'ABC-1' compare equal."""
    return str(raw or "").strip().strip("{}").strip().upper()


def normalize_name(raw: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(raw or "").lower())


class OwnerMatcher:
    """Match ESPN owners to managers: by id first, then by alias. Never guesses."""

    def __init__(self, owners_map: Dict[str, Any]) -> None:
        self.managers: Dict[str, Dict[str, Any]] = owners_map.get("managers", {})
        self.id_index: Dict[str, str] = {}
        self.name_index: Dict[str, set] = {}
        for slug, info in self.managers.items():
            for oid in info.get("espn_owner_ids", []):
                self.id_index[normalize_id(oid)] = slug
            names = [info.get("display_name", "")] + list(info.get("aliases", []))
            for name in names:
                key = normalize_name(name)
                if key:
                    self.name_index.setdefault(key, set()).add(slug)
        self.new_ids: Dict[str, List[str]] = {}  # slug -> ids learned from alias matches

    def match(self, owner_id: str, member: Dict[str, Any]) -> Tuple[Optional[str], str]:
        """Return (slug or None, how) where how is 'id', 'alias' or 'none'."""
        slug = self.id_index.get(normalize_id(owner_id))
        if slug:
            return slug, "id"
        first = str(member.get("firstName", "") or "").strip()
        last = str(member.get("lastName", "") or "").strip()
        candidates = [member.get("displayName", ""), ("%s %s" % (first, last)).strip(), first]
        for cand in candidates:
            key = normalize_name(cand)
            if not key:
                continue
            slugs = self.name_index.get(key, set())
            if len(slugs) == 1:
                slug = next(iter(slugs))
                self._learn(slug, owner_id)
                return slug, "alias"
        return None, "none"

    def _learn(self, slug: str, owner_id: str) -> None:
        if REDACTED in str(owner_id):
            return  # the id was a secret (the SWID); keep matching by alias, never store it
        nid = normalize_id(owner_id)
        known = {normalize_id(i) for i in self.managers[slug].get("espn_owner_ids", [])}
        pending = {normalize_id(i) for i in self.new_ids.get(slug, [])}
        if nid and nid not in known and nid not in pending:
            self.new_ids.setdefault(slug, []).append(str(owner_id).strip())
            self.id_index[nid] = slug  # later seasons then match by id

    def updated_owners_map(self, owners_map: Dict[str, Any]) -> Dict[str, Any]:
        """Copy of owners_map with only espn_owner_ids appended for alias matches."""
        out = {"managers": {}}
        for slug, info in owners_map.get("managers", {}).items():
            copy = dict(info)
            copy["espn_owner_ids"] = list(info.get("espn_owner_ids", [])) + self.new_ids.get(slug, [])
            out["managers"][slug] = copy
        return out


# ---------------------------------------------------------------- season model
def _num(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _side_score(side: Dict[str, Any], final: bool = True) -> float:
    """Final matchups use totalPoints. While a matchup is undecided ESPN keeps totalPoints at 0 and
    sends the running score in totalPointsLive, so that comes first."""
    keys = ("totalPoints", "totalPointsLive") if final else ("totalPointsLive", "totalPoints")
    for key in keys + ("rosterForMatchupPeriodTotal",):
        if key in side and side[key] is not None:
            return round(_num(side[key]), 2)
    return 0.0


def regular_season_weeks(raw: Dict[str, Any]) -> int:
    sched = (raw.get("settings") or {}).get("scheduleSettings") or {}
    return int(sched.get("matchupPeriodCount") or 0)


def playoff_team_count(raw: Dict[str, Any]) -> int:
    sched = (raw.get("settings") or {}).get("scheduleSettings") or {}
    return int(sched.get("playoffTeamCount") or 0)


def _side_periods(side: Optional[Dict[str, Any]]) -> Dict[int, float]:
    """Points per scoring period; multi-week playoff matchups have one entry per NFL week."""
    pbp = (side or {}).get("pointsByScoringPeriod") or {}
    return {int(k): round(_num(v), 2) for k, v in pbp.items()}
def _projection(side: Optional[Dict[str, Any]]) -> Optional[float]:
    """ESPN's projected points for a side, only when it sent a positive number (current week only)."""
    value = _num((side or {}).get("totalProjectedPoints"))
    return round(value, 2) if value > 0 else None


def game_periods(game: Dict[str, Any]) -> List[Tuple[int, float, float]]:
    """(scoring period, home points, away points) for a game; falls back to the matchup totals."""
    hp, ap = game.get("home_periods") or {}, game.get("away_periods") or {}
    periods = sorted(set(hp) | set(ap))
    if not periods:
        return [(game["week"], game["home_score"], game["away_score"])]
    return [(p, hp.get(p, 0.0), ap.get(p, 0.0)) for p in periods]
def normalize_games(raw: Dict[str, Any], reg_weeks: int) -> List[Dict[str, Any]]:
    games = []
    for item in raw.get("schedule") or []:
        home = item.get("home") or {}
        away = item.get("away")
        week = int(item.get("matchupPeriodId") or 0)
        if not home or not week:
            continue
        winner = str(item.get("winner") or "UNDECIDED").upper()
        final = winner in ("HOME", "AWAY", "TIE")
        games.append({
            "week": week,
            "home": int(home.get("teamId")),
            "away": int(away["teamId"]) if away else None,
            "home_score": _side_score(home, final),
            "away_score": _side_score(away, final) if away else 0.0,
            "winner": winner,
            "tier": str(item.get("playoffTierType") or "NONE").upper(),
            "home_periods": _side_periods(home),
            "away_periods": _side_periods(away),
            "home_proj": _projection(home),
            "away_proj": _projection(away),
            "is_playoff": week > reg_weeks,
        })
    games.sort(key=lambda g: (g["week"], g["home"], g["away"] if g["away"] is not None else -1))
    return games


def decided(game: Dict[str, Any]) -> bool:
    return game["away"] is not None and game["winner"] in ("HOME", "AWAY", "TIE")


def _members_by_id(raw: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    return {normalize_id(m.get("id")): m for m in raw.get("members") or []}


def _compute_records(teams: List[Dict[str, Any]], games: List[Dict[str, Any]], reg_weeks: int) -> None:
    by_id = {t["team_id"]: t for t in teams}
    for t in teams:
        t.update({"wins": 0, "losses": 0, "ties": 0, "pf": 0.0, "pa": 0.0})
    for g in games:
        if g["is_playoff"] or not decided(g):
            continue
        h, a = by_id.get(g["home"]), by_id.get(g["away"])
        if h is None or a is None:
            continue
        h["pf"] += g["home_score"]; h["pa"] += g["away_score"]
        a["pf"] += g["away_score"]; a["pa"] += g["home_score"]
        if g["winner"] == "HOME":
            h["wins"] += 1; a["losses"] += 1
        elif g["winner"] == "AWAY":
            a["wins"] += 1; h["losses"] += 1
        else:
            h["ties"] += 1; a["ties"] += 1
    for t in teams:
        t["pf"] = round(t["pf"], 1)
        t["pa"] = round(t["pa"], 1)
    order = sorted(teams, key=lambda t: (-(t["wins"] + 0.5 * t["ties"]), -t["pf"], t["team_id"]))
    for i, t in enumerate(order):
        t["regular_season_rank"] = i + 1


def season_total(player: Dict[str, Any], year: Any) -> Optional[float]:
    """Actual season points: the stats row with statSourceId 0 (actual), statSplitTypeId 0 (season).

    playerPoolEntry.appliedStatTotal is NOT the season total; it holds the latest scoring period only.
    """
    for s in player.get("stats") or []:
        if (s.get("statSourceId") == 0 and s.get("statSplitTypeId") == 0
                and (year is None or s.get("seasonId") == year)):
            return _num(s.get("appliedTotal"))
    return None
def normalize_players(raw: Dict[str, Any]) -> Dict[int, Dict[str, Any]]:
    players: Dict[int, Dict[str, Any]] = {}
    for team in raw.get("teams") or []:
        for entry in (team.get("roster") or {}).get("entries") or []:
            pool = entry.get("playerPoolEntry") or {}
            player = pool.get("player") or {}
            pid = entry.get("playerId", player.get("id"))
            if pid is None:
                continue
            total = season_total(player, raw.get("seasonId"))
            if total is None and not player.get("stats") and pool.get("appliedStatTotal") is not None:
                total = _num(pool.get("appliedStatTotal"))  # only when ESPN sends no stats at all
            players[int(pid)] = {
                "name": player.get("fullName") or "Player %s" % pid,
                "position": POSITIONS.get(player.get("defaultPositionId"), "?"),
                "total": round(total, 1) if total is not None else None,
            }
    return players


def normalize_weekly(raw: Dict[str, Any]) -> Dict[int, Dict[int, List[Dict[str, Any]]]]:
    """Weekly lineups, present only when ESPN includes rosterForMatchupPeriod entries."""
    weekly: Dict[int, Dict[int, List[Dict[str, Any]]]] = {}
    if raw.get("hofWeekly"):  # per-scoring-period lineups from fetch.get_weekly, keyed by NFL week
        for sp, teams in raw["hofWeekly"].items():
            for tid, rows in teams.items():
                weekly.setdefault(int(tid), {})[int(sp)] = [
                    {"player_id": r["playerId"], "slot": r["lineupSlotId"], "points": r["points"],
                     **{k: r[k] for k in ("name", "position") if r.get(k)}} for r in rows]
        return weekly
    for item in raw.get("schedule") or []:
        week = int(item.get("matchupPeriodId") or 0)
        for key in ("home", "away"):
            side = item.get(key)
            if not side:
                continue
            roster = side.get("rosterForMatchupPeriod") or {}
            entries = roster.get("entries") or []
            if not entries:
                continue
            rows = []
            for e in entries:
                pool = e.get("playerPoolEntry") or {}
                rows.append({
                    "player_id": int(e.get("playerId", (pool.get("player") or {}).get("id", -1))),
                    "slot": int(e.get("lineupSlotId", 20)),
                    "points": _num(pool.get("appliedStatTotal")),
                })
            weekly.setdefault(int(side["teamId"]), {})[week] = rows
    return weekly


def lineup_slots(raw: Dict[str, Any]) -> Dict[int, int]:
    counts = ((raw.get("settings") or {}).get("rosterSettings") or {}).get("lineupSlotCounts") or {}
    return {int(k): int(v) for k, v in sorted(counts.items(), key=lambda kv: int(kv[0])) if int(v) > 0}
def normalize_draft(raw: Dict[str, Any]) -> Dict[str, Any]:
    settings = ((raw.get("settings") or {}).get("draftSettings") or {})
    dtype = "auction" if str(settings.get("type", "")).upper() == "AUCTION" else "snake"
    picks = []
    for p in (raw.get("draftDetail") or {}).get("picks") or []:
        if p.get("playerId") is None:
            continue
        picks.append({
            "overall": int(p.get("overallPickNumber") or 0),
            "round": int(p.get("roundId") or 0),
            "round_pick": int(p.get("roundPickNumber") or 0),
            "team_id": int(p.get("teamId")),
            "player_id": int(p["playerId"]),
            "price": int(p["bidAmount"]) if p.get("bidAmount") else None,
        })
    picks.sort(key=lambda p: p["overall"])
    return {"type": dtype, "picks": picks}


def normalize_transactions(raw: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for tx in raw.get("transactions") or []:
        if str(tx.get("status", "EXECUTED")).upper() not in ("EXECUTED", ""):
            continue
        ttype = str(tx.get("type", "")).upper()
        ttype = "FREE_AGENT" if ttype == "FREEAGENT" else ttype  # ESPN spells it FREEAGENT
        for item in tx.get("items") or []:
            if str(item.get("type", "")).upper() != "ADD":
                continue
            team = item.get("toTeamId", tx.get("teamId"))
            if team is None or item.get("playerId") is None:
                continue
            out.append({
                "week": int(tx.get("scoringPeriodId") or 0),
                "team_id": int(team),
                "type": ttype,
                "player_id": int(item["playerId"]),
            })
    out.sort(key=lambda t: (t["week"], t["team_id"], t["player_id"]))
    return out


def tx_coverage(raw: Dict[str, Any]) -> Dict[str, List[int]]:
    """Which scoring periods were fetched and which of them returned any transaction record."""
    periods = sorted(int(sp) for sp in (raw.get("hofWeekly") or {}))
    seen = {int(tx.get("scoringPeriodId") or 0) for tx in raw.get("transactions") or []}
    return {"periods": periods, "record_periods": [p for p in periods if p in seen]}


def normalize_season(
    raw: Dict[str, Any], year: int, matcher: OwnerMatcher, current_year: int
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Return (season model, unmapped owner rows)."""
    reg_weeks = regular_season_weeks(raw)
    games = normalize_games(raw, reg_weeks)
    members = _members_by_id(raw)
    unmapped: List[Dict[str, Any]] = []
    teams: List[Dict[str, Any]] = []
    for t in raw.get("teams") or []:
        owners = [o.get("id") if isinstance(o, dict) else o for o in (t.get("owners") or [])]
        first_owner = owners[0] if owners else t.get("primaryOwner")
        if isinstance(first_owner, dict):
            first_owner = first_owner.get("id")
        # Co-owned team: use the first owner whose id is mapped, so any mapped co-owner resolves it.
        owner_id = next((str(o) for o in owners if matcher.id_index.get(normalize_id(o))), str(first_owner or ""))
        member = members.get(normalize_id(owner_id), {})
        slug, _how = matcher.match(owner_id, member)
        team_name = t.get("name") or ("%s %s" % (t.get("location", ""), t.get("nickname", ""))).strip()
        if slug is None:
            slug = UNMAPPED_PREFIX + (normalize_id(owner_id).lower()[:8] or "unknown")
            unmapped.append({
                "year": year,
                "owner_id": str(owner_id),
                "display_name": str(member.get("displayName") or ""),
                "team_name": str(team_name),
            })
        teams.append({
            "team_id": int(t["id"]),
            "owner_id": owner_id,
            "manager": slug,
            "team_name": str(team_name),
            "espn_final_rank": int(t.get("rankCalculatedFinal") or 0) or None,
            "playoff_seed": int(t.get("playoffSeed") or 0) or None,
        })
    teams.sort(key=lambda t: t["team_id"])
    _compute_records(teams, games, reg_weeks)
    played = [g["week"] for g in games if decided(g)]
    weeks_played = max(played) if played else 0
    undecided = any(g["away"] is not None and g["winner"] == "UNDECIDED" for g in games)
    in_progress = year >= current_year and (undecided or weeks_played == 0)
    model = {
        "year": year,
        "status": "in_progress" if in_progress else "final",
        "weeks_played": weeks_played,
        "regular_season_weeks": reg_weeks,
        "playoff_team_count": playoff_team_count(raw),
        "teams": teams,
        "games": games,
        "draft": normalize_draft(raw),
        "players": normalize_players(raw),
        "weekly": normalize_weekly(raw),
        "lineup_slots": lineup_slots(raw),
        "transactions": normalize_transactions(raw),
        "tx_coverage": tx_coverage(raw),
        "scoring": scoring_map(raw),
        "current_week": int((raw.get("status") or {}).get("currentMatchupPeriod") or 0) or None,
    }
    return model, unmapped
