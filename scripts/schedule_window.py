#!/usr/bin/env python3
"""Decide whether the Refresh data workflow should run now.

GitHub cron is UTC and ignores daylight saving, so the workflow schedules both possible UTC
times for every local slot. This check runs first and lets a run continue only when the current
America/Chicago time is within WINDOW_MINUTES after one of SLOTS (GitHub can start runs late).
workflow_dispatch always runs.

Prints `run=true` or `run=false` (the format of a GitHub step output) and always exits 0.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

CENTRAL = ZoneInfo("America/Chicago")
WINDOW_MINUTES = 45
# (weekday with Monday=0, hour, minute) in US Central.
SLOTS = [
    (6, 15, 30),  # Sunday 3:30 PM
    (6, 19, 0),   # Sunday 7:00 PM
    (6, 23, 0),   # Sunday 11:00 PM
    (0, 23, 0),   # Monday 11:00 PM
    (3, 23, 0),   # Thursday 11:00 PM
    (1, 7, 0),    # Tuesday 7:00 AM (overnight stat corrections)
]


def matching_slot(now: datetime) -> Optional[tuple]:
    """The slot whose window contains `now`, or None."""
    local = now.astimezone(CENTRAL)
    for weekday, hour, minute in SLOTS:
        if local.weekday() != weekday:
            continue
        start = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if timedelta(0) <= local - start <= timedelta(minutes=WINDOW_MINUTES):
            return (weekday, hour, minute)
    return None


def should_run(event_name: str, now: datetime) -> bool:
    return event_name == "workflow_dispatch" or matching_slot(now) is not None


def main() -> int:
    event = os.environ.get("GITHUB_EVENT_NAME", "")
    now = datetime.now(timezone.utc)
    run = should_run(event, now)
    print("event=%s now_central=%s run=%s" % (event or "-", now.astimezone(CENTRAL).isoformat(timespec="minutes"), run),
          file=sys.stderr)
    print("run=%s" % str(run).lower())
    return 0


if __name__ == "__main__":
    sys.exit(main())
