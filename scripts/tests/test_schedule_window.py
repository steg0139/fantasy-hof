"""Cron lines plus the catch-up guard: each local slot refreshes once, in both CDT and CST."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
import pytest
import yaml
import schedule_window
from schedule_window import CENTRAL, SLOTS, latest_slot, read_state, should_run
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
def cron_fires(t):
    """True if any workflow cron entry fires at this UTC minute (cron weekday: Sunday=0)."""
    cron_dow = (t.weekday() + 1) % 7
    for line in crons():
        minute, hour, dom, month, dow = line.split()
        assert dom == "*"
        if (t.minute in field(minute, 0, 59) and t.hour in field(hour, 0, 23)
                and t.month in field(month, 1, 12) and cron_dow in field(dow, 0, 6)):
            return True
    return False
def local_to_utc(day, hour, minute):
    local = datetime(day.year, day.month, day.day, hour, minute, tzinfo=CENTRAL)
    return local.astimezone(timezone.utc)
def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)
def simulate(start, end, dropped=()):
    """Run the guard at every cron firing in [start, end); return {slot: [refresh times]}."""
    last = None
    done = {}
    t = start
    while t < end:
        if cron_fires(t) and t not in dropped and should_run("schedule", t, last):
            slot = latest_slot(t)
            done.setdefault(slot, []).append(t)
            last = slot
        t += timedelta(minutes=1)
    return done
def test_workflow_yaml_parses_and_keeps_dispatch():
    triggers = yaml.safe_load(REFRESH.read_text())[True]
    assert "workflow_dispatch" in triggers
    assert len(crons()) == 8
    assert all(c.split()[0] in ("7", "37") for c in crons())  # never the top of the hour
    yaml.safe_load(KEEPALIVE.read_text())
@pytest.mark.parametrize("sunday", SUNDAYS)
def test_each_slot_refreshes_exactly_once_and_promptly(sunday):
    """Across a week of firings (CDT and CST): one refresh per slot, 7 minutes after it."""
    start = sunday.replace(tzinfo=timezone.utc) - timedelta(hours=12)
    done = simulate(start, start + timedelta(days=7))
    for weekday, hour, minute in SLOTS:
        slot = local_to_utc(sunday + timedelta(days=(weekday + 1) % 7), hour, minute)
        assert done[slot] == [slot + timedelta(minutes=7)]
@pytest.mark.parametrize("sunday", SUNDAYS)
def test_dropped_first_firing_is_retried(sunday):
    slot = local_to_utc(sunday + timedelta(days=4), 23, 0)  # Thursday 11 PM
    first = slot + timedelta(minutes=7)
    done = simulate(slot - timedelta(hours=1), slot + timedelta(hours=4), dropped={first})
    assert done[slot] == [slot + timedelta(minutes=37)]
def test_late_start_still_refreshes():
    """2026-12-04: a run started 13:50Z, 8h50m after Thursday's 05:00Z slot, with the slot unrecorded."""
    now = utc(2026, 12, 4, 13, 50, 58)
    assert latest_slot(now) == utc(2026, 12, 4, 5, 0)
    assert should_run("schedule", now, utc(2026, 12, 1, 5, 0))
    assert should_run("schedule", now, None)
def test_twin_and_retries_do_not_refresh_twice():
    slot = utc(2026, 12, 4, 5, 0)
    assert not should_run("schedule", utc(2026, 12, 4, 5, 37), slot)
    assert not should_run("schedule", utc(2026, 12, 4, 13, 50), slot)
    # The CDT-hour firing is an hour early in winter: it sees the previous slot, already covered.
    early = utc(2026, 12, 4, 4, 7)
    assert latest_slot(early) == utc(2026, 12, 1, 13, 0)  # Tuesday 7 AM CST
    assert not should_run("schedule", early, utc(2026, 12, 1, 13, 0))
def test_long_after_a_slot_with_no_newer_slot_yet():
    thursday = utc(2026, 12, 4, 5, 0)
    # Saturday: still no slot after Thursday's, so a covered Thursday means nothing to do.
    assert latest_slot(utc(2026, 12, 5, 18, 0)) == thursday
    assert not should_run("schedule", utc(2026, 12, 5, 18, 0), thursday)
    # If Thursday was missed, a Saturday run still catches up.
    assert should_run("schedule", utc(2026, 12, 5, 18, 0), utc(2026, 12, 2, 5, 0))
    # A new slot (Sunday 3:30 PM CST = 21:30Z) makes the next firing run again.
    assert should_run("schedule", utc(2026, 12, 6, 21, 37), thursday)
def test_tuesday_7am_slot():
    cdt = local_to_utc(datetime(2026, 9, 15), 7, 0)
    cst = local_to_utc(datetime(2026, 12, 8), 7, 0)
    assert (cdt.hour, cst.hour) == (12, 13)
    for slot in (cdt, cst):
        assert latest_slot(slot + timedelta(minutes=7)) == slot
        assert should_run("schedule", slot + timedelta(minutes=7), slot - timedelta(hours=8))
        assert not should_run("schedule", slot + timedelta(minutes=37), slot)
def test_outside_season_skips():
    assert not should_run("schedule", utc(2027, 3, 9, 13, 7), None)    # March, Tuesday 7 AM
    assert not should_run("schedule", utc(2026, 8, 30, 20, 37), None)  # August, Sunday 3:30 PM
    assert should_run("schedule", utc(2026, 9, 13, 20, 37), None)
    assert should_run("schedule", utc(2027, 1, 31, 21, 37), None)
def test_workflow_dispatch_always_runs():
    wednesday = utc(2026, 9, 16, 17, 0)
    assert should_run("workflow_dispatch", wednesday, latest_slot(wednesday))
    assert not should_run("schedule", wednesday, latest_slot(wednesday))
def test_read_state(tmp_path):
    f = tmp_path / "last-refresh"
    assert read_state(f) is None
    f.write_text("garbage\n")
    assert read_state(f) is None
    f.write_text("2026-12-04T05:00:00Z\n")
    assert read_state(f) == utc(2026, 12, 4, 5, 0)
def test_committed_state_file_is_valid():
    assert read_state(schedule_window.STATE_FILE) is not None
def test_main_prints_step_output(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("REFRESH_STATE_FILE", str(tmp_path / "none"))
    assert schedule_window.main() == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0] == "run=true"
    assert lines[1].startswith("slot=")
