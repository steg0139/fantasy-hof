"""Cron lines plus the Central-time guard: each local slot runs once, in both CDT and CST."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import pytest
import yaml

import schedule_window
from schedule_window import CENTRAL, SLOTS, matching_slot, should_run

ROOT = Path(__file__).resolve().parent.parent.parent
REFRESH = ROOT / ".github" / "workflows" / "refresh-data.yml"
KEEPALIVE = ROOT / ".github" / "workflows" / "keepalive.yml"
# 2026-09-13 is a Sunday in CDT (UTC-5); 2026-12-06 is a Sunday in CST (UTC-6).
SUNDAYS = [datetime(2026, 9, 13), datetime(2026, 12, 6)]


@lru_cache(maxsize=None)
def crons():
    return tuple(c["cron"] for c in yaml.safe_load(REFRESH.read_text())[True]["schedule"])


def field(text, lo, hi):
    out = set()
    for part in text.split(","):
        if "-" in part:
            a, b = part.split("-")
            out.update(range(int(a), int(b) + 1))
        elif part == "*":
            out.update(range(lo, hi + 1))
        else:
            out.add(int(part))
    return out


def cron_fires(utc):
    """True if any workflow cron entry fires at this UTC minute (cron weekday: Sunday=0)."""
    cron_dow = (utc.weekday() + 1) % 7
    for line in crons():
        minute, hour, dom, month, dow = line.split()
        assert dom == "*"
        if (utc.minute in field(minute, 0, 59) and utc.hour in field(hour, 0, 23)
                and utc.month in field(month, 1, 12) and cron_dow in field(dow, 0, 6)):
            return True
    return False


def local_to_utc(day, hour, minute):
    local = datetime(day.year, day.month, day.day, hour, minute, tzinfo=CENTRAL)
    return local.astimezone(timezone.utc)


def test_workflow_yaml_parses_and_keeps_dispatch():
    triggers = yaml.safe_load(REFRESH.read_text())[True]
    assert "workflow_dispatch" in triggers
    assert len(crons()) == 4
    yaml.safe_load(KEEPALIVE.read_text())


@pytest.mark.parametrize("sunday", SUNDAYS)
@pytest.mark.parametrize("slot", SLOTS)
def test_every_slot_fires_exactly_once_in_cdt_and_cst(sunday, slot):
    weekday, hour, minute = slot
    # Sunday-first week: Monday and Tuesday and Thursday follow the Sunday.
    day = sunday + timedelta(days=(weekday + 1) % 7)
    start = local_to_utc(day, hour, minute)
    # Every cron firing in the six hours around the slot, then filter by the guard.
    candidates = [start + timedelta(minutes=m) for m in range(-180, 181) if cron_fires(start + timedelta(minutes=m))]
    # A GitHub start delay of up to 45 minutes moves a run later than its cron time.
    running = []
    for fire in candidates:
        for delay in (0, 45):
            if matching_slot(fire + timedelta(minutes=delay)) == slot:
                running.append(fire)
                break
    assert running == [start]


@pytest.mark.parametrize("sunday", SUNDAYS)
def test_no_cron_firing_is_outside_every_window_unless_skipped(sunday):
    """Every firing in the week either matches exactly one slot or is skipped."""
    hits = 0
    for minutes in range(0, 7 * 24 * 60):
        utc = (sunday.replace(tzinfo=timezone.utc) - timedelta(hours=12)) + timedelta(minutes=minutes)
        if cron_fires(utc) and matching_slot(utc) is not None:
            hits += 1
    assert hits == len(SLOTS)


def test_window_edges_and_dst():
    start = local_to_utc(SUNDAYS[0], 15, 30)  # Sunday 3:30 PM CDT
    assert matching_slot(start - timedelta(minutes=1)) is None
    assert matching_slot(start) == (6, 15, 30)
    assert matching_slot(start + timedelta(minutes=45)) == (6, 15, 30)
    assert matching_slot(start + timedelta(minutes=46)) is None
    assert start.hour == 20  # CDT: 20:30 UTC
    assert local_to_utc(SUNDAYS[1], 15, 30).hour == 21  # CST: 21:30 UTC
    # The "wrong" UTC hour for each season lands an hour off the slot and is skipped.
    assert matching_slot(datetime(2026, 9, 13, 21, 30, tzinfo=timezone.utc)) is None
    assert matching_slot(datetime(2026, 12, 6, 20, 30, tzinfo=timezone.utc)) is None


def test_workflow_dispatch_always_runs():
    noon_wednesday = datetime(2026, 9, 16, 17, 0, tzinfo=timezone.utc)
    assert should_run("workflow_dispatch", noon_wednesday)
    assert not should_run("schedule", noon_wednesday)


def test_main_prints_step_output(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    assert schedule_window.main() == 0
    assert capsys.readouterr().out.strip() == "run=true"
