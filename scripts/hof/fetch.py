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

BASE = "https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl"
VIEWS = ["mTeam", "mMatchup", "mSettings", "mDraftDetail", "mTransactions2", "mRoster"]
CACHE_DIR = ROOT / "scripts" / ".cache"
TIMEOUT_SECONDS = 30
MAX_ATTEMPTS = 4
BACKOFF_SECONDS = 2.0
HISTORY_CUTOFF = 2017  # seasons <= this use the leagueHistory endpoint


class FetchError(Exception):
    """A season could not be fetched. The message is already redacted."""


class NotFoundError(FetchError):
    """ESPN has no data for this season."""


def build_url(year: int, league_id: str, views: Optional[List[str]] = None) -> str:
    query = "&".join("view=%s" % v for v in (views or VIEWS))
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


def fetch_body(
    year: int,
    config: Config,
    session: Any = None,
    sleep: Callable[[float], None] = time.sleep,
) -> Any:
    """GET one season and return the parsed body (list or dict). Raises FetchError."""
    if session is None:
        import requests

        session = requests.Session()
    secrets = config.secrets()
    url = build_url(year, config.league_id)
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
                return body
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
            return unwrap(cached)
    body = fetch_body(year, config, session=session, sleep=sleep)
    if write:
        write_cache(year, body, cache_dir)
    return unwrap(body)
