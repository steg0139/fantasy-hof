"""The season defaults come from the date; explicit values win. A new season without overrides still builds."""
from datetime import date

from fixtures import OWNERS_MAP, make_raw
from hof import pipeline
from hof.config import Config, load_config, nfl_season
from hof.normalize import OwnerMatcher, normalize_season


def test_nfl_season_boundary():
    assert nfl_season(date(2026, 7, 31)) == 2025
    assert nfl_season(date(2026, 8, 1)) == 2026
    assert nfl_season(date(2026, 12, 31)) == 2026


def test_nfl_season_january_belongs_to_previous_year():
    assert nfl_season(date(2027, 1, 15)) == 2026


def test_config_defaults_from_the_date(monkeypatch):
    monkeypatch.setattr("hof.config.date", type("D", (date,), {"today": staticmethod(lambda: date(2027, 9, 6))}))
    cfg = Config({"LEAGUE_ID": "1"})
    assert (cfg.current_year, cfg.end_year, cfg.start_year) == (2027, 2027, 2015)


def test_explicit_values_win(monkeypatch):
    monkeypatch.setattr("hof.config.date", type("D", (date,), {"today": staticmethod(lambda: date(2027, 9, 6))}))
    cfg = Config({"END_YEAR": "2030", "CURRENT_YEAR": "2029"})
    assert (cfg.current_year, cfg.end_year) == (2029, 2030)


def test_ci_environment_value_wins(monkeypatch, tmp_path):
    monkeypatch.setenv("CURRENT_YEAR", "2031")
    monkeypatch.delenv("END_YEAR", raising=False)
    cfg = load_config(tmp_path / "missing.env")
    assert cfg.current_year == 2031


def test_new_season_without_legacy_override_falls_back_to_zero_buy_in():
    raw = make_raw(12, 11, 0, "none")
    model, _ = normalize_season(raw, 2027, OwnerMatcher(OWNERS_MAP), 2027)
    outputs, _problems = pipeline.build_outputs({2027: model}, OWNERS_MAP, {"seasons": {}}, 2027, "T", [])
    season = [s for s in outputs["seasons"]["seasons"] if s["year"] == 2027][0]
    assert season["finances"]["buy_in"] == 0
    assert season["finances"]["payouts"] == []
