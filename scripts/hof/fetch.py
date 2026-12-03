"""Fetch layer for ESPN fantasy football league history.

Cookies are sent in a `Cookie` header only. Only response bodies are cached.
Every message that can reach a log or an exception passes through `redact`.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .config import Config, ROOT, redact
from .normalize import POSITIONS

BASE = "https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl"
# mMatchupScore adds schedule[].playoffTierType (brackets); mBoxscore adds weekly lineups (waivers).
VIEWS = ["mTeam", "mMatchup", "mMatchupScore", "mBoxscore", "mSettings", "mDraftDetail", "mTransactions2",
         "mRoster"]
CACHE_DIR = ROOT / "scripts" / ".cache"
TIMEOUT_SECONDS = 30
MAX_ATTEMPTS = 4
BACKOFF_SECONDS = 2.0
HISTORY_CUTOFF = 2017  # seasons <= this use the leagueHistory endpoint


class FetchError(Exception):
    """A season could not be fetched. The message is already redacted."""


class NotFoundError(FetchError):
    """ESPN has no data for this season."""


def build_url(year: int, league_id: str, views: Optional[List[str]] = None,
              scoring_period: Optional[int] = None) -> str:
    query = "&".join("view=%s" % v for v in (views or VIEWS))
    if scoring_period is not None:
        query += "&scoringPeriodId=%d" % scoring_period
    if year <= HISTORY_CUTOFF:
        return "%s/leagueHistory/%s?seasonId=%d&%s" % (BASE, league_id, year, query)
    return "%s/seasons/%d/segments/0/leagues/%s?%s" % (BASE, year, league_id, query)


def is_not_found_body(body: Any) -> bool:
    if isinstance(body, dict):
        messages = body.get("messages")
        if isinstance(messages, list) and any(str(m).strip().lower() == "not found" for m in messages):
            return True
        for detail in body.get("details") or []:
            if isinstance(detail, dict) and detail.get("type") == "GENERAL_NOT_FOUND":
                return True
    return False


def unwrap(body: Any) -> Any:
    """leagueHistory returns an array; element 0 is the season."""
    if isinstance(body, list):
        if not body:
            raise NotFoundError("empty leagueHistory response")
        return body[0]
    return body


def cache_path(year: int, cache_dir: Optional[Path] = None) -> Path:
    return (cache_dir or CACHE_DIR) / ("%d.json" % year)


def read_cache(year: int, cache_dir: Optional[Path] = None) -> Optional[Any]:
    path = cache_path(year, cache_dir)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except ValueError:
        return None


def write_cache(year: int, body: Any, cache_dir: Optional[Path] = None) -> None:
    path = cache_path(year, cache_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, sort_keys=True) + "\n")


def redact_body(body: Any, secrets: List[str]) -> Any:
    """Replace secret values inside a response body. ESPN returns the SWID as a member id."""
    text = json.dumps(body, sort_keys=True)
    clean = redact(text, secrets)
    return body if clean == text else json.loads(clean)


def fetch_body(
    year: int,
    config: Config,
    session: Any = None,
    sleep: Callable[[float], None] = time.sleep,
    views: Optional[List[str]] = None,
    scoring_period: Optional[int] = None,
) -> Any:
    """GET one season and return the parsed body (list or dict). Raises FetchError."""
    if session is None:
        import requests

        session = requests.Session()
    secrets = config.secrets()
    url = build_url(year, config.league_id, views, scoring_period)
    headers = {"Accept": "application/json"}
    cookie = config.cookie_header()
    if cookie:
        headers["Cookie"] = cookie
    last = "unknown error"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = session.get(url, headers=headers, timeout=TIMEOUT_SECONDS)
        except Exception as exc:  # network errors; message is redacted before reuse
            last = "%s: %s" % (type(exc).__name__, redact(str(exc), secrets))
        else:
            status = resp.status_code
            if status == 404:
                raise NotFoundError("%d: Not Found" % year)
            if status in (401, 403):
                raise FetchError("%d: HTTP %d (cookies missing, invalid or expired)" % (year, status))
            if status == 200:
                try:
                    body = resp.json()
                except ValueError:
                    raise FetchError("%d: response was not JSON" % year)
                if is_not_found_body(body):
                    raise NotFoundError("%d: Not Found" % year)
                return redact_body(body, secrets)
            last = "HTTP %d" % status
            if status < 500 and status != 429:
                raise FetchError("%d: %s" % (year, last))
        if attempt < MAX_ATTEMPTS:
            sleep(BACKOFF_SECONDS * (2 ** (attempt - 1)))
    raise FetchError("%d: giving up after %d attempts (%s)" % (year, MAX_ATTEMPTS, redact(last, secrets)))


def get_season(
    year: int,
    config: Config,
    refresh: bool = False,
    cache_dir: Optional[Path] = None,
    session: Any = None,
    sleep: Callable[[float], None] = time.sleep,
    write: bool = True,
) -> Dict[str, Any]:
    """Return the season dict (element 0 for history responses), using the cache unless refreshing.

    The current season is always refetched because it changes weekly.
    Raises NotFoundError or FetchError.
    """
    use_cache = not refresh and year < config.current_year
    if use_cache:
        cached = read_cache(year, cache_dir)
        if cached is not None:
            clean = redact_body(cached, config.secrets())
            if clean is not cached and write:
                write_cache(year, clean, cache_dir)  # scrub caches written before redaction existed
            return unwrap(clean)
    body = fetch_body(year, config, session=session, sleep=sleep)
    if write:
        write_cache(year, body, cache_dir)
    return unwrap(body)


# ---------------------------------------------------------------- per-week lineups and transactions
# The season request returns lineups for the last period only and no transactions; both need one
# request per scoring period (NFL week). Only the trimmed fields below are cached.
WEEKLY_VIEWS = ["mBoxscore", "mTransactions2"]


def weekly_cache_path(year: int, cache_dir: Optional[Path] = None) -> Path:
    return (cache_dir or CACHE_DIR) / ("%d_weekly.json" % year)


def scoring_periods(raw: Dict[str, Any]) -> Dict[int, int]:
    """{scoring period: matchup period} for the periods played so far."""
    sched = (raw.get("settings") or {}).get("scheduleSettings") or {}
    out: Dict[int, int] = {}
    for mp, sps in (sched.get("matchupPeriods") or {}).items():
        for sp in sps:
            out[int(sp)] = int(mp)
    if not out:
        out = {w: w for w in range(1, int(sched.get("matchupPeriodCount") or 0) + 1)}
    status = raw.get("status") or {}
    latest = int(status.get("latestScoringPeriod") or raw.get("scoringPeriodId") or max(out or [0]))
    return {sp: mp for sp, mp in out.items() if sp <= latest}


def _trim_entries(entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows = []
    for e in entries:
        pool = e.get("playerPoolEntry") or {}
        pid = e.get("playerId", (pool.get("player") or {}).get("id"))
        if pid is None:
            continue
        row = {"playerId": int(pid), "lineupSlotId": int(e.get("lineupSlotId", 20)),
               "points": round(float(pool.get("appliedStatTotal") or 0.0), 2)}
        player = pool.get("player") or {}
        if player.get("fullName"):  # optional: names dropped players for lineup efficiency and the draft board
            row["name"] = str(player["fullName"])
        if POSITIONS.get(player.get("defaultPositionId")):
            row["position"] = POSITIONS[player["defaultPositionId"]]
        rows.append(row)
    return rows


def extract_week(body: Dict[str, Any], sp: int, mp: int, single_period: bool) -> Dict[str, Any]:
    """Lineups {teamId: rows} and transactions of one scoring-period response."""
    lineups: Dict[str, List[Dict[str, Any]]] = {}
    for item in body.get("schedule") or []:
        if int(item.get("matchupPeriodId") or 0) != mp:
            continue
        for key in ("home", "away"):
            side = item.get(key) or {}
            entries = (side.get("rosterForCurrentScoringPeriod") or {}).get("entries")
            if not entries and single_period:
                entries = (side.get("rosterForMatchupPeriod") or {}).get("entries")
            if entries and side.get("teamId") is not None:
                lineups[str(int(side["teamId"]))] = _trim_entries(entries)
    txs = [tx for tx in body.get("transactions") or [] if int(tx.get("scoringPeriodId") or 0) == sp]
    return {"lineups": lineups, "transactions": txs}


def get_weekly(
    year: int,
    config: Config,
    raw: Dict[str, Any],
    refresh: bool = False,
    cache_dir: Optional[Path] = None,
    session: Any = None,
    sleep: Callable[[float], None] = time.sleep,
    write: bool = True,
) -> Dict[str, Any]:
    """{"weeks": {sp: {"lineups", "transactions"}}}, cached per season. Raises FetchError."""
    path = weekly_cache_path(year, cache_dir)
    if not refresh and year < config.current_year and path.exists():
        try:
            return json.loads(path.read_text())
        except ValueError:
            pass
    periods = scoring_periods(raw)
    counts: Dict[int, int] = {}
    for mp in periods.values():
        counts[mp] = counts.get(mp, 0) + 1
    weeks: Dict[str, Any] = {}
    for sp, mp in sorted(periods.items()):
        body = unwrap(fetch_body(year, config, session=session, sleep=sleep, views=WEEKLY_VIEWS,
                                 scoring_period=sp))
        weeks[str(sp)] = extract_week(body, sp, mp, counts[mp] == 1)
    out = {"weeks": weeks}
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, sort_keys=True) + "\n")
    return out


def read_weekly_cache(year: int, cache_dir: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    path = weekly_cache_path(year, cache_dir)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except ValueError:
        return None


def merge_weekly(raw: Dict[str, Any], weekly: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Attach per-week lineups (key hofWeekly) and the transactions to the season dict."""
    if not weekly:
        return raw
    out = dict(raw)
    out["hofWeekly"] = {sp: w["lineups"] for sp, w in weekly.get("weeks", {}).items()}
    seen = set()
    txs = []
    weeks = sorted(weekly.get("weeks", {}).items(), key=lambda kv: int(kv[0]))
    for tx in list(raw.get("transactions") or []) + [t for _sp, w in weeks for t in w["transactions"]]:
        key = tx.get("id") or json.dumps(tx, sort_keys=True)
        if key not in seen:
            seen.add(key)
            txs.append(tx)
    out["transactions"] = txs
    return out
