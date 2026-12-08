"""--current-only: refresh CURRENT_YEAR, take every other season from the committed data."""
import copy
import json
from datetime import datetime

import pytest
import requests

import fetch_espn_history
from fixtures import OWNERS_MAP, SENTINEL_S2, SENTINEL_SWID, make_raw
from hof import fetch, pipeline, writer
from hof.config import Config
from hof.normalize import OwnerMatcher, normalize_season

CURRENT = 2026
ENV = {"LEAGUE_ID": "123", "START_YEAR": "2015", "END_YEAR": "2026", "CURRENT_YEAR": "2026"}
OVERRIDES = {"seasons": {}}
NAMES = ["seasons", "managers", "records", "draft_awards", "waiver_gems", "waiver_activity", "median_standings",
         "brackets", "unmapped_owners", "luck", "weekly_awards", "head_to_head", "rules"]


def in_progress_raw(played_weeks, owner_ids=None):
    """A 2026-style season where only the first `played_weeks` weeks are decided."""
    raw = make_raw(12, 11, 0, "none")
    for g in raw["schedule"]:
        if g["matchupPeriodId"] > played_weeks and "away" in g:
            g["winner"] = "UNDECIDED"
            g["home"]["totalPoints"] = 0.0
            g["away"]["totalPoints"] = 0.0
    if owner_ids:
        for t, oid in zip(raw["teams"], owner_ids):
            t["owners"] = [oid]
        for m, oid in zip(raw["members"], owner_ids):
            m["id"] = oid
    return raw


def build(models, carried=None):
    outputs, _problems = pipeline.build_outputs(models, OWNERS_MAP, OVERRIDES, CURRENT, "T", [], carried=carried)
    return outputs


def past_2024():
    """2024 with a two-week championship game: single-week records need the per-period split."""
    raw = make_raw(12, 11, 6, "dual6")
    final = [g for g in raw["schedule"] if g["matchupPeriodId"] == 14 and g["playoffTierType"] == "WINNERS_BRACKET"][0]
    final["home"]["pointsByScoringPeriod"] = {"14": 999.0, "15": 1.0}
    final["away"]["pointsByScoringPeriod"] = {"14": 10.0, "15": 20.0}
    return raw


def model_for(raw, year):
    model, _ = normalize_season(copy.deepcopy(raw), year, OwnerMatcher(OWNERS_MAP), CURRENT)
    return model


def write_all(outputs, data_dir):
    for name, obj in outputs.items():
        (data_dir / (name + ".json")).write_text(writer.dumps(obj))


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """A tmp src/data holding two final past seasons and the week-4 state of 2026."""
    d = tmp_path / "data"
    d.mkdir()
    past = {2024: model_for(past_2024(), 2024), 2025: model_for(make_raw(8, 7, 8, "single8"), 2025),
            CURRENT: model_for(in_progress_raw(4), CURRENT)}
    write_all(build(past), d)
    (d / "owners_map.json").write_text(writer.dumps_owners_map(OWNERS_MAP))
    (d / "legacy_overrides.json").write_text(writer.dumps(OVERRIDES))
    real_carried, real_write = writer.load_carried, writer.write_outputs
    monkeypatch.setattr(writer, "DATA_DIR", d)
    monkeypatch.setattr(writer, "load_carried", lambda: real_carried(d))
    monkeypatch.setattr(writer, "write_outputs", lambda outputs: real_write(outputs, d))
    monkeypatch.setattr(fetch, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(fetch, "BACKOFF_SECONDS", 0)
    monkeypatch.setattr(fetch_espn_history, "load_config", lambda: Config(dict(ENV)))
    monkeypatch.setattr(fetch, "read_cache", lambda *a, **k: pytest.fail("current-only must not read the cache"))
    return d


def snapshot(d):
    """Every data file except last_refresh.json, which a live run always rewrites with the clock."""
    return {p.name: p.read_bytes() for p in sorted(d.glob("*.json")) if p.name != "last_refresh.json"}


def mock_espn(monkeypatch, season_raw, weekly_status=200):
    """Serve `season_raw` for season requests and an empty body for per-week requests."""
    class Resp:
        def __init__(self, status, body):
            self.status_code, self._body = status, body

        def json(self):
            return self._body

    class Session:
        urls = []

        def get(self, url, headers=None, timeout=None):
            Session.urls.append((url, dict(headers or {})))
            if "scoringPeriodId" in url:
                return Resp(weekly_status, {"schedule": [], "transactions": []})
            return Resp(200, season_raw)

    monkeypatch.setattr(requests, "Session", Session)
    return Session


def run(capsys):
    code = fetch_espn_history.main(["--current-only"])
    out = capsys.readouterr()
    return code, out.out + out.err


def test_past_seasons_stay_byte_identical_and_all_time_files_include_refresh(data_dir, monkeypatch, capsys):
    before = snapshot(data_dir)
    raw = in_progress_raw(7)
    mock_espn(monkeypatch, raw)
    code, _log = run(capsys)
    assert code == 0
    after = snapshot(data_dir)
    old = {n: json.loads(before[n + ".json"]) for n in NAMES}
    new = {n: json.loads(after[n + ".json"]) for n in NAMES}
    by_year = lambda o: {s["year"]: s for s in o["seasons"]["seasons"]}  # noqa: E731
    for y in (2024, 2025):
        assert writer.dumps(by_year(new)[y]) == writer.dumps(by_year(old)[y])
        for name, field in (("brackets", "brackets"), ("draft_awards", "seasons"), ("waiver_gems", "seasons"),
                            ("waiver_activity", "seasons"), ("median_standings", "seasons")):
            assert new[name][field].get(str(y)) == old[name][field].get(str(y))
    assert by_year(new)[CURRENT]["weeks_played"] == 7 and by_year(old)[CURRENT]["weeks_played"] == 4
    # The all-time files equal a full rebuild from all three seasons' models.
    full = build({2024: model_for(past_2024(), 2024),
                  2025: model_for(make_raw(8, 7, 8, "single8"), 2025), CURRENT: model_for(raw, CURRENT)})
    for name in [n for n in NAMES if n != "waiver_activity"]:  # that file has its own test below
        expected = json.loads(writer.dumps(full[name]))
        expected["meta"] = new[name]["meta"]
        assert new[name] == expected, name
    assert new["managers"] != old["managers"] and new["records"] != old["records"]
    assert new["median_standings"]["all_time"] != old["median_standings"]["all_time"]


def test_rerun_with_unchanged_espn_data_writes_nothing(data_dir, monkeypatch, capsys):
    mock_espn(monkeypatch, in_progress_raw(7))
    assert run(capsys)[0] == 0
    first = snapshot(data_dir)
    code, log = run(capsys)
    assert code == 0 and "no changes" in log
    assert snapshot(data_dir) == first


def test_no_cookies_sends_no_cookie_header_and_cookies_are_used_when_set(data_dir, monkeypatch, capsys):
    session = mock_espn(monkeypatch, in_progress_raw(7))
    assert run(capsys)[0] == 0
    assert all("Cookie" not in h for _u, h in session.urls)
    session.urls.clear()
    monkeypatch.setattr(fetch_espn_history, "load_config",
                        lambda: Config(dict(ENV, ESPN_S2=SENTINEL_S2, SWID=SENTINEL_SWID)))
    assert run(capsys)[0] == 0
    assert all("espn_s2=" in h["Cookie"] for _u, h in session.urls)


def test_no_cookie_value_reaches_outputs_logs_or_cache(data_dir, monkeypatch, capsys, tmp_path):
    # ESPN returns the SWID as the owner's member id; it must never be learned or written.
    ids = ["{ID-%d}" % i for i in range(1, 13)]
    ids[0] = SENTINEL_SWID
    mock_espn(monkeypatch, in_progress_raw(7, ids))
    monkeypatch.setattr(fetch_espn_history, "load_config",
                        lambda: Config(dict(ENV, ESPN_S2=SENTINEL_S2, SWID=SENTINEL_SWID)))
    owners_before = (data_dir / "owners_map.json").read_bytes()
    code, log = run(capsys)
    assert code == 0
    blob = log + "".join(p.read_text() for p in data_dir.glob("*.json")) + \
        "".join(p.read_text() for p in (tmp_path / "cache").glob("*.json"))
    assert SENTINEL_S2 not in blob and SENTINEL_SWID not in blob and SENTINEL_SWID.strip("{}") not in blob
    assert (data_dir / "owners_map.json").read_bytes() == owners_before


def test_final_current_season_is_skipped_without_calling_espn(data_dir, monkeypatch, capsys):
    final = model_for(make_raw(12, 11, 6, "dual6"), CURRENT)
    final["status"] = "final"
    write_all(build({2024: model_for(past_2024(), 2024), CURRENT: final}), data_dir)
    session = mock_espn(monkeypatch, in_progress_raw(7))
    before = snapshot(data_dir)
    code, log = run(capsys)
    assert code == 0 and "skip" in log and session.urls == []
    assert snapshot(data_dir) == before


def test_season_not_on_espn_yet_is_a_clean_skip(data_dir, monkeypatch, capsys):
    mock_espn(monkeypatch, {"messages": ["Not Found"], "details": [{"type": "GENERAL_NOT_FOUND"}]})
    before = snapshot(data_dir)
    code, log = run(capsys)
    assert code == 0 and "skip" in log
    assert snapshot(data_dir) == before


def test_espn_errors_exit_nonzero_after_retries_and_write_nothing(data_dir, monkeypatch, capsys):
    before = snapshot(data_dir)
    session = mock_espn(monkeypatch, in_progress_raw(7), weekly_status=503)
    code, log = run(capsys)  # season loads, every weekly request returns 503
    assert code == 1 and "weekly" in log
    assert sum(1 for u, _h in session.urls if "scoringPeriodId" in u) == fetch.MAX_ATTEMPTS
    assert snapshot(data_dir) == before


def test_unauthorized_reports_failure(data_dir, monkeypatch, capsys):
    class Resp:
        status_code = 401

        def json(self):
            return {}

    class Session:
        def get(self, *a, **k):
            return Resp()

    monkeypatch.setattr(requests, "Session", Session)
    before = snapshot(data_dir)
    code, log = run(capsys)
    assert code == 1 and "401" in log
    assert snapshot(data_dir) == before


def test_refuses_to_run_without_committed_seasons(data_dir, monkeypatch, capsys):
    for p in data_dir.glob("*.json"):
        p.unlink()
    session = mock_espn(monkeypatch, in_progress_raw(7))
    code, log = run(capsys)
    assert code == 1 and "committed" in log and session.urls == []


def test_cannot_combine_with_year_or_refresh(data_dir, capsys):
    assert fetch_espn_history.main(["--current-only", "--year", "2025"]) == 2
    assert fetch_espn_history.main(["--current-only", "--refresh"]) == 2


def test_current_only_recounts_the_current_season_and_recomputes_the_all_time_tally(data_dir, monkeypatch, capsys):
    past = {"status": "final", "available": True, "reason": None, "periods_checked": 17,
            "periods_with_records": 17, "leaders": ["alpha-a"], "leader_total": 9, "total_moves": 12,
            "teams": [{"manager": "alpha-a", "claims": 4, "free_agent_adds": 5, "total": 9},
                      {"manager": "bravo-b", "claims": 1, "free_agent_adds": 2, "total": 3}]}
    committed = json.loads((data_dir / "waiver_activity.json").read_text())
    committed["seasons"]["2025"] = past
    committed["all_time"] = []
    (data_dir / "waiver_activity.json").write_text(writer.dumps(committed))
    adds = [{"id": "a", "scoringPeriodId": 2, "type": "WAIVER", "status": "EXECUTED", "teamId": 2,
             "items": [{"type": "ADD", "toTeamId": 2, "fromTeamId": 0, "playerId": 5}]},
            {"id": "b", "scoringPeriodId": 3, "type": "FREEAGENT", "status": "EXECUTED", "teamId": 2,
             "items": [{"type": "ADD", "toTeamId": 2, "fromTeamId": 0, "playerId": 6}]},
            {"id": "c", "scoringPeriodId": 3, "type": "WAIVER", "status": "FAILED_ROSTERLIMIT", "teamId": 2,
             "items": [{"type": "ADD", "toTeamId": 2, "fromTeamId": 0, "playerId": 7}]}]

    class Resp:
        status_code = 200

        def __init__(self, body):
            self._body = body

        def json(self):
            return self._body

    class Session:
        def get(self, url, headers=None, timeout=None):
            if "scoringPeriodId=" not in url:
                return Resp(in_progress_raw(7))
            sp = int(url.split("scoringPeriodId=")[1].split("&")[0])
            txs = [{"id": "r%d" % sp, "scoringPeriodId": sp, "type": "ROSTER", "status": "EXECUTED", "items": []}]
            return Resp({"schedule": [], "transactions": txs + [t for t in adds if t["scoringPeriodId"] == sp]})

    monkeypatch.setattr(requests, "Session", Session)
    code, _log = run(capsys)
    assert code == 0
    out = json.loads((data_dir / "waiver_activity.json").read_text())
    assert out["seasons"]["2025"] == past
    cur = out["seasons"][str(CURRENT)]
    assert cur["available"] is True and cur["status"] == "in_progress"
    got = {t["manager"]: (t["claims"], t["free_agent_adds"]) for t in cur["teams"]}
    assert got["bravo-b"] == (1, 1) and got["alpha-a"] == (0, 0)
    assert cur["leaders"] == ["bravo-b"]
    rows = {r["manager"]: r for r in out["all_time"]}
    assert (rows["bravo-b"]["claims"], rows["bravo-b"]["free_agent_adds"], rows["bravo-b"]["total"]) == (2, 3, 5)
    assert rows["alpha-a"]["total"] == 9 and rows["alpha-a"]["seasons_led"] == 1
    assert rows["bravo-b"]["seasons_led"] == 0  # the running season gives no leader credit


def test_live_refresh_writes_last_refresh_even_when_data_is_unchanged(data_dir, monkeypatch, capsys):
    """The 'Updated' label shows the last real fetch, so a run that finds the same ESPN data still moves it."""
    def stamp():
        return json.loads((data_dir / "last_refresh.json").read_text())["fetched_at"]
    (data_dir / "last_refresh.json").write_text(writer.dumps({"fetched_at": "2026-12-08T14:43:07Z"}))
    mock_espn(monkeypatch, in_progress_raw(4))  # same week the data already holds
    assert run(capsys)[0] == 0
    assert stamp() > "2026-12-08T14:43:07Z"
    before = snapshot(data_dir)

    class FakeDatetime:
        @staticmethod
        def now(tz=None):
            return datetime(2030, 1, 2, 3, 4, 5, tzinfo=tz)
    monkeypatch.setattr(fetch_espn_history, "datetime", FakeDatetime)
    assert run(capsys)[0] == 0
    assert stamp() == "2030-01-02T03:04:05Z"
    after = snapshot(data_dir)
    assert after == before  # every other file is deterministic across live runs with unchanged data


def test_dry_run_does_not_write_last_refresh(data_dir, monkeypatch, capsys):
    mock_espn(monkeypatch, in_progress_raw(4))
    assert fetch_espn_history.main(["--current-only", "--dry-run"]) == 0
    assert not (data_dir / "last_refresh.json").exists()
