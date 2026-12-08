import json
import sys

import pytest
from fixtures import OWNERS_MAP, SENTINEL_S2, SENTINEL_SWID, make_raw

import fetch_espn_history
from hof import fetch, pipeline, writer
from hof.config import Config, parse_env, redact
from hof.normalize import OwnerMatcher, normalize_season

ENV = {"LEAGUE_ID": "123", "ESPN_S2": SENTINEL_S2, "SWID": SENTINEL_SWID, "START_YEAR": "2015",
       "END_YEAR": "2017", "CURRENT_YEAR": "2026"}


class Resp:
    def __init__(self, status, body):
        self.status_code = status
        self._body = body

    def json(self):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, headers=None, timeout=None):
        self.calls.append((url, dict(headers or {}), timeout))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


NOT_FOUND = {"messages": ["Not Found"], "details": [{"type": "GENERAL_NOT_FOUND"}]}


def config():
    return Config(dict(ENV))


def test_parse_env_handles_quotes_comments_and_export():
    env = parse_env("# c\nLEAGUE_ID=5\nexport A='x y'\nB=\"q\"\n\nBAD LINE\n")
    assert env == {"LEAGUE_ID": "5", "A": "x y", "B": "q"}


def test_url_shapes_by_year():
    assert fetch.build_url(2024, "9").startswith(
        "https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/2024/segments/0/leagues/9?view=mTeam&view=mMatchup")
    old = fetch.build_url(2017, "9")
    assert "/leagueHistory/9?seasonId=2017&view=mTeam" in old


def test_not_found_body_raises_not_found():
    for body in (NOT_FOUND, {"messages": ["Not Found"]}):
        with pytest.raises(fetch.NotFoundError):
            fetch.fetch_body(2015, config(), session=FakeSession([Resp(200, body)]))


def test_http_404_raises_not_found():
    with pytest.raises(fetch.NotFoundError):
        fetch.fetch_body(2015, config(), session=FakeSession([Resp(404, {})]))


def test_history_array_takes_element_zero(tmp_path):
    raw = {"seasonId": 2016}
    got = fetch.get_season(2016, config(), cache_dir=tmp_path, session=FakeSession([Resp(200, [raw, {"x": 1}])]))
    assert got == raw
    assert json.loads((tmp_path / "2016.json").read_text()) == [raw, {"x": 1}]


def test_cache_used_for_past_years_unless_refresh(tmp_path):
    fetch.write_cache(2016, {"seasonId": 1}, tmp_path)
    assert fetch.get_season(2016, config(), cache_dir=tmp_path, session=FakeSession([])) == {"seasonId": 1}
    s = FakeSession([Resp(200, {"seasonId": 2})])
    assert fetch.get_season(2016, config(), refresh=True, cache_dir=tmp_path, session=s)["seasonId"] == 2


def test_retries_with_backoff_then_succeeds():
    sleeps = []
    s = FakeSession([Resp(503, {}), ConnectionError("boom"), Resp(200, {"ok": 1})])
    assert fetch.fetch_body(2024, config(), session=s, sleep=sleeps.append) == {"ok": 1}
    assert sleeps == [2.0, 4.0] and len(s.calls) == 3
    assert s.calls[0][2] == 30  # request timeout


def test_gives_up_after_retries_and_unauthorized_does_not_retry():
    sleeps = []
    with pytest.raises(fetch.FetchError):
        fetch.fetch_body(2024, config(), session=FakeSession([Resp(500, {})] * 4), sleep=sleeps.append)
    assert len(sleeps) == 3
    s = FakeSession([Resp(401, {})])
    with pytest.raises(fetch.FetchError, match="401"):
        fetch.fetch_body(2024, config(), session=s)
    assert len(s.calls) == 1


def test_cookie_header_is_sent_and_no_secret_in_exception():
    s = FakeSession([ConnectionError("failed with Cookie: espn_s2=%s; SWID=%s" % (SENTINEL_S2, SENTINEL_SWID))] * 4)
    with pytest.raises(fetch.FetchError) as err:
        fetch.fetch_body(2024, config(), session=s, sleep=lambda _s: None)
    assert SENTINEL_S2 not in str(err.value) and SENTINEL_SWID not in str(err.value)
    assert s.calls[0][1]["Cookie"] == "espn_s2=%s; SWID=%s" % (SENTINEL_S2, SENTINEL_SWID)


def test_redact_removes_all_secrets():
    text = "a %s b %s c" % (SENTINEL_S2, SENTINEL_SWID)
    out = redact(text, [SENTINEL_S2, SENTINEL_SWID])
    assert SENTINEL_S2 not in out and SENTINEL_SWID not in out


def test_cache_and_outputs_never_contain_the_cookie(tmp_path):
    fetch.get_season(2016, config(), cache_dir=tmp_path, session=FakeSession([Resp(200, [make_raw(8, 7, 8, "single8")])]))
    raw = fetch.unwrap(fetch.read_cache(2016, tmp_path))
    model, unmapped = normalize_season(raw, 2016, OwnerMatcher(OWNERS_MAP), 2026)
    outputs, _problems = pipeline.build_outputs({2016: model}, OWNERS_MAP, {"seasons": {}}, 2026,
                                                "2026-01-01T00:00:00Z", unmapped)
    blob = (tmp_path / "2016.json").read_text() + "".join(writer.dumps(o) for o in outputs.values())
    assert SENTINEL_S2 not in blob and SENTINEL_SWID not in blob and "Cookie" not in blob


def test_outputs_validate_against_schemas_and_are_not_mock(tmp_path):
    raw = make_raw(12, 11, 6, "dual6")
    model, unmapped = normalize_season(raw, 2024, OwnerMatcher(OWNERS_MAP), 2026)
    overrides = {"seasons": {"2024": {"teams": 12, "buy_in": 30, "pot": 60, "rules": {"first": 40, "second": 20},
                                      "draft_order_next": None}}}
    outputs, problems = pipeline.build_outputs({2024: model}, OWNERS_MAP, overrides, 2026,
                                               "2026-01-01T00:00:00Z", unmapped)
    assert writer.validate_outputs(outputs) == []
    assert all(o["meta"]["is_mock"] is False and o["meta"]["source"] == "espn" for o in outputs.values())
    season = outputs["seasons"]["seasons"][0]
    assert season["champion"] == "alpha-a" and season["last_place"] == "team-12"
    assert {(p["category"], p["manager"]) for p in season["finances"]["payouts"]} == {
        ("first", "alpha-a"), ("second", "bravo-b")}
    assert problems == []
    first = writer.dumps(outputs["seasons"])
    assert first == writer.dumps(outputs["seasons"]) and first.endswith("}\n")


def test_writer_keeps_timestamp_when_content_unchanged(tmp_path):
    outputs = {"unmapped_owners": {"meta": {"generated_at": "T1", "is_mock": False, "current_year": 2026,
                                            "source": "espn"}, "unmapped": []}}
    path = tmp_path / "unmapped_owners.json"
    path.write_text(writer.dumps(outputs["unmapped_owners"]))
    outputs["unmapped_owners"]["meta"]["generated_at"] = "T2"
    writer.stabilize_timestamps(outputs, tmp_path)
    assert outputs["unmapped_owners"]["meta"]["generated_at"] == "T1"


def test_mock_data_is_never_carried_over(tmp_path):
    (tmp_path / "seasons.json").write_text(json.dumps({"meta": {"is_mock": True}, "seasons": [{"year": 2016}]}))
    assert writer.load_carried(tmp_path)["seasons"] == {}


def test_failed_season_keeps_existing_real_entry(tmp_path):
    raw = make_raw(8, 7, 8, "single8")
    model, unmapped = normalize_season(raw, 2018, OwnerMatcher(OWNERS_MAP), 2026)
    first, _ = pipeline.build_outputs({2018: model}, OWNERS_MAP, {"seasons": {}}, 2026, "T", unmapped)
    for name, obj in first.items():
        (tmp_path / (name + ".json")).write_text(writer.dumps(obj))
    carried = writer.load_carried(tmp_path)
    model2, unmapped2 = normalize_season(make_raw(8, 7, 8, "single8"), 2019, OwnerMatcher(OWNERS_MAP), 2026)
    outputs, _ = pipeline.build_outputs({2019: model2}, OWNERS_MAP, {"seasons": {}}, 2026, "T", unmapped2,
                                        carried=carried)
    assert [s["year"] for s in outputs["seasons"]["seasons"]] == [2018, 2019]
    assert sorted(outputs["brackets"]["brackets"]) == ["2018", "2019"]
    assert sorted(outputs["median_standings"]["seasons"]) == ["2018", "2019"]
    assert writer.validate_outputs(outputs) == []


def test_main_dry_run_skips_not_found_and_writes_nothing(monkeypatch, capsys):
    seen = []

    def fake_get_season(year, cfg, refresh=False, write=True, **kw):
        seen.append((year, write))
        if year == 2015:
            raise fetch.NotFoundError("2015: Not Found")
        return make_raw(8, 7, 8, "single8")

    monkeypatch.setattr(fetch_espn_history, "load_config", lambda: config())
    monkeypatch.setattr(fetch, "get_season", fake_get_season)
    monkeypatch.setattr(fetch, "get_weekly", lambda year, cfg, raw, **kw: None)
    monkeypatch.setattr(fetch, "read_cache", lambda y, d=None: None)
    before = {p.name: p.read_text() for p in writer.DATA_DIR.glob("*.json")}
    monkeypatch.setattr(sys, "argv", ["fetch_espn_history.py"])
    code = fetch_espn_history.main(["--dry-run"])
    captured = capsys.readouterr()
    assert code == 0
    assert "2015" in captured.err and "skipped" in captured.err
    assert all(w is False for _y, w in seen)
    assert before == {p.name: p.read_text() for p in writer.DATA_DIR.glob("*.json")}
    assert SENTINEL_S2 not in captured.err + captured.out and SENTINEL_SWID not in captured.err + captured.out


def test_main_logs_redact_secrets_from_errors(monkeypatch, capsys):
    def boom(year, cfg, **kw):
        raise RuntimeError("bad cookie %s" % SENTINEL_S2)

    monkeypatch.setattr(fetch_espn_history, "load_config", lambda: config())
    monkeypatch.setattr(fetch, "get_season", boom)
    monkeypatch.setattr(fetch, "read_cache", lambda y, d=None: None)
    code = fetch_espn_history.main(["--dry-run"])
    captured = capsys.readouterr()
    assert code == 1  # nothing loaded, nothing written
    assert SENTINEL_S2 not in captured.err and "[REDACTED]" in captured.err


def test_unchanged_file_timestamp_does_not_rewind_changed_files(tmp_path):
    """All outputs share one meta dict; stabilizing an unchanged file must not touch changed ones."""
    shared = {"generated_at": "T2", "is_mock": False, "current_year": 2026, "source": "espn"}
    old = dict(shared, generated_at="T1")
    outputs = {"unmapped_owners": {"meta": shared, "unmapped": []},
               "scoreboard": {"meta": shared, "season": 2026, "week": 13, "matchups": []}}
    (tmp_path / "unmapped_owners.json").write_text(writer.dumps({"meta": old, "unmapped": []}))
    (tmp_path / "scoreboard.json").write_text(
        writer.dumps({"meta": old, "season": 2026, "week": 12, "matchups": []}))
    writer.stabilize_timestamps(outputs, tmp_path)
    assert outputs["unmapped_owners"]["meta"]["generated_at"] == "T1"
    assert outputs["scoreboard"]["meta"]["generated_at"] == "T2"

