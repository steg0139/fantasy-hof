#!/usr/bin/env python3
"""Decide whether the Refresh data workflow should run now (catch-up rule).
GitHub cron is UTC, ignores daylight saving, and starts runs late or not at all. So the workflow
fires at both possible UTC hours for every local slot (plus a few retries) and this check, run
first, decides from the clock and a state file:
  * the intended slot is the most recent entry of SLOTS at or before now (America/Chicago);
  * a scheduled run proceeds only if STATE_FILE says that slot has not been refreshed yet and the
    slot is in a season month (September to January);
  * after a real refresh the workflow writes the slot's UTC time into STATE_FILE (even when ESPN
    data did not change), so later firings for the same slot, such as the other DST entry or a
    retry, skip.
workflow_dispatch always runs.
Prints `run=true|false` and `slot=<UTC time>` (the format of GitHub step outputs); always exits 0.
"""
from __future__ import annotations
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo
CENTRAL = ZoneInfo("America/Chicago")
SEASON_MONTHS = (9, 10, 11, 12, 1)
# (weekday with Monday=0, hour, minute) in US Central.
SLOTS = [
    (6, 15, 30),  # Sunday 3:30 PM
    (6, 19, 0),   # Sunday 7:00 PM
    (6, 23, 0),   # Sunday 11:00 PM
    (0, 23, 0),   # Monday 11:00 PM
    (3, 23, 0),   # Thursday 11:00 PM
    (1, 7, 0),    # Tuesday 7:00 AM (overnight stat corrections)
]
STATE_FILE = Path(__file__).resolve().parent.parent / ".github" / "last-refresh"
def latest_slot(now: datetime) -> datetime:
    """The most recent slot at or before `now`, as an aware UTC datetime."""
    local = now.astimezone(CENTRAL)
    best = None
    for days_back in range(0, 8):
        day = local.date() - timedelta(days=days_back)
        for weekday, hour, minute in SLOTS:
            if day.weekday() != weekday:
                continue
            start = datetime(day.year, day.month, day.day, hour, minute, tzinfo=CENTRAL)
            if start <= now and (best is None or start > best):
                best = start
    assert best is not None
    return best.astimezone(timezone.utc)
def read_state(path: Path) -> Optional[datetime]:
    """The last covered slot, or None if the file is missing or unreadable."""
    try:
        text = path.read_text().strip()
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (OSError, ValueError):
        return None
def format_slot(slot: datetime) -> str:
    return slot.strftime("%Y-%m-%dT%H:%M:%SZ")
def should_run(event_name: str, now: datetime, last_covered: Optional[datetime]) -> bool:
    if event_name == "workflow_dispatch":
        return True
    slot = latest_slot(now)
    if slot.astimezone(CENTRAL).month not in SEASON_MONTHS:
        return False
    return last_covered is None or last_covered < slot
def main() -> int:
    event = os.environ.get("GITHUB_EVENT_NAME", "")
    now = datetime.now(timezone.utc)
    state = Path(os.environ.get("REFRESH_STATE_FILE", str(STATE_FILE)))
    last = read_state(state)
    slot = latest_slot(now)
    run = should_run(event, now, last)
    print("event=%s now_central=%s slot=%s last_covered=%s run=%s" % (
        event or "-", now.astimezone(CENTRAL).isoformat(timespec="minutes"), format_slot(slot),
        format_slot(last) if last else "none", run), file=sys.stderr)
    print("run=%s" % str(run).lower())
    print("slot=%s" % format_slot(slot))
    return 0
if __name__ == "__main__":
    sys.exit(main())
