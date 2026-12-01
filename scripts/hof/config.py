"""Configuration loading from .env and secret redaction.

Values from .env are never printed or logged. Anything that may reach a log or
an exception message goes through `redact`.
"""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_ENV_PATH = ROOT / ".env"
REDACTED = "[REDACTED]"


class ConfigError(Exception):
    """Raised for missing or invalid configuration. Messages never hold secret values."""


def parse_env(text: str) -> Dict[str, str]:
    """Parse KEY=VALUE lines. Supports comments, `export `, and single or double quotes."""
    values: Dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def load_env(path: Optional[Path] = None) -> Dict[str, str]:
    """Read a .env file; returns an empty dict when the file does not exist."""
    env_path = Path(path) if path else DEFAULT_ENV_PATH
    if not env_path.exists():
        return {}
    return parse_env(env_path.read_text())


def nfl_season(today: Optional[date] = None) -> int:
    """The NFL season in progress or most recently played: this year from August, otherwise last year."""
    today = today or date.today()
    return today.year if today.month >= 8 else today.year - 1
class Config:
    """Typed view of the .env values. `secrets()` lists the values to redact."""

    def __init__(self, env: Dict[str, str]) -> None:
        self.league_id = env.get("LEAGUE_ID", "").strip()
        self.espn_s2 = env.get("ESPN_S2", "").strip()
        self.swid = env.get("SWID", "").strip()
        self.start_year = _int(env, "START_YEAR", 2015)
        self.end_year = _int(env, "END_YEAR", nfl_season())
        self.current_year = _int(env, "CURRENT_YEAR", nfl_season())

    def secrets(self) -> List[str]:
        return [v for v in (self.espn_s2, self.swid) if v]

    def cookie_header(self) -> Optional[str]:
        if not (self.espn_s2 and self.swid):
            return None
        return "espn_s2=%s; SWID=%s" % (self.espn_s2, self.swid)

    def require_league(self) -> None:
        if not self.league_id:
            raise ConfigError("LEAGUE_ID is missing from .env")

    def years(self) -> List[int]:
        return list(range(self.start_year, self.end_year + 1))


def _int(env: Dict[str, str], key: str, default: int) -> int:
    raw = env.get(key, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ConfigError("%s must be an integer" % key)


def redact(text: str, secrets: Iterable[str]) -> str:
    """Replace every secret (and its URL-quoted form) in `text`."""
    from urllib.parse import quote

    out = str(text)
    for secret in secrets:
        if not secret:
            continue
        for variant in {secret, quote(secret, safe=""), quote(secret)}:
            if variant:
                out = out.replace(variant, REDACTED)
    return out


ENV_KEYS = ("LEAGUE_ID", "ESPN_S2", "SWID", "START_YEAR", "END_YEAR", "CURRENT_YEAR")


def load_config(path: Optional[Path] = None) -> Config:
    """Values from .env win; process environment variables (CI) fill the keys .env lacks."""
    env = {k: os.environ[k] for k in ENV_KEYS if os.environ.get(k)}
    env.update(load_env(path))
    return Config(env)
