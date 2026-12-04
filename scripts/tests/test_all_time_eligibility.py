import copy
from fixtures import OWNERS_MAP, make_raw
from hof import draft_board, eligibility, pipeline, writer
from hof.eligibility import MIN_SEASONS_ALL_TIME, qualifying_managers, season_counts
from hof.head_to_head import MIN_GAMES_RIVALRY, build_head_to_head
from hof.lineup import build_all_time as lineup_all_time
from hof.luck import build_luck
from hof.median import all_time_from
from hof.normalize import OwnerMatcher, normalize_season
from hof.waiver_activity import build_all_time as waiver_all_time


def game(week, home, away, hs, as_):
    winner = "HOME" if hs > as_ else "AWAY" if as_ > hs else "TIE"
    return {"week": week, "home": home, "away": away, "home_score": hs, "away_score": as_,
            "winner": winner, "is_playoff": False, "home_periods": {}, "away_periods": {}}


def season(managers, games=(), status="final", year=2024):
    return {"year": year, "status": status, "games": list(games),
            "teams": [{"team_id": i + 1, "manager": m, "team_name": "T"} for i, m in enumerate(managers)]}


def rep(n, home, away, hs, as_, start=1):
    return [game(start + i, home, away, hs, as_) for i in range(n)]


def test_constant_is_three():
    assert MIN_SEASONS_ALL_TIME == 3


def test_counts_seasons_with_a_team_and_threshold_is_inclusive():
    seasons = {2022: season(["a", "b"]), 2023: season(["a", "b"]), 2024: season(["a", "c"])}
    assert season_counts(seasons) == {"a": 3, "b": 2, "c": 1}
    assert qualifying_managers(seasons) == {"a"}


def test_in_progress_season_counts():
    seasons = {2024: season(["a", "b"]), 2025: season(["a", "b"]),
               2026: season(["a", "b"], status="in_progress")}
    assert qualifying_managers(seasons) == {"a", "b"}
    del seasons[2026]
    assert qualifying_managers(seasons) == set()


def test_merged_accounts_count_as_one_manager():
    # Seasons played under the merged account are already mapped to the same slug (Kathleen / Thomas George).
    seasons = {2017: season(["kathleen", "x"]), 2018: season(["kathleen", "x"]), 2024: season(["kathleen", "x"])}
    assert season_counts(seasons)["kathleen"] == 3


def test_a_manager_with_two_teams_in_one_season_counts_that_season_once():
    seasons = {2023: season(["a", "a"]), 2024: season(["a", "b"])}
    assert season_counts(seasons)["a"] == 2


def test_unmapped_owners_never_qualify():
    seasons = {y: season(["unmapped-1", "a"]) for y in (2022, 2023, 2024)}
    assert qualifying_managers(seasons) == {"a"}


def test_non_qualifying_opponent_is_never_nemesis_or_victim():
    # "a" beats "rookie" 6-0 (the best record), beats "c" 5-0 and loses 0-5 to "d".
    games = rep(6, 1, 2, 9, 1) + rep(5, 1, 3, 9, 1, start=7) + rep(5, 4, 1, 9, 1, start=12)
    seasons = {2024: season(["a", "rookie", "c", "d"], games)}
    out = build_head_to_head(seasons, {"a", "c", "d"})["managers"]
    assert out["a"]["favorite_victim"]["opponent"] == "c"
    assert out["a"]["nemesis"]["opponent"] == "d"
    assert "rookie" not in {r["opponent"] for r in out["a"]["opponents"]}
    assert out["rookie"]["nemesis"] is None and out["rookie"]["favorite_victim"] is None
    # Without the filter the rookie is a's favorite victim.
    assert build_head_to_head(seasons)["managers"]["a"]["favorite_victim"]["opponent"] == "rookie"


def test_games_between_qualifying_managers_still_count_when_a_non_qualifier_was_in_the_season():
    s1 = season(["a", "rookie", "b"], rep(3, 1, 3, 9, 1))
    s2 = season(["a", "b"], rep(2, 1, 2, 9, 1))
    out = build_head_to_head({2023: s1, 2024: s2}, {"a", "b"})["managers"]
    line = out["a"]["opponents"][0]
    assert line["opponent"] == "b" and line["games"] == 5 == MIN_GAMES_RIVALRY
    assert out["a"]["favorite_victim"]["opponent"] == "b"


def test_luck_all_time_excludes_non_qualifying_but_seasons_keep_them():
    out = build_luck({2023: season(["a", "rookie"], [game(1, 1, 2, 100, 50)], year=2023)}, {"a"})
    assert [r["manager"] for r in out["all_time"]] == ["a"]
    assert {r["manager"] for r in out["seasons"]["2023"]["teams"]} == {"a", "rookie"}
    assert out["luckiest"] is not None


def test_waiver_all_time_excludes_non_qualifying():
    s = {"status": "final", "available": True, "leaders": [],
         "teams": [{"manager": m, "claims": 1, "free_agent_adds": 1, "total": 2} for m in ("a", "rookie")]}
    assert [r["manager"] for r in waiver_all_time({"2024": s}, {"a"})] == ["a"]
    assert len(waiver_all_time({"2024": s})) == 2


def test_median_all_time_excludes_non_qualifying_but_totals_keep_everyone():
    def t(m):
        return {"team_id": 1, "manager": m, "actual": {"w": 5, "l": 4, "t": 0, "rank": 1},
                "median": {"w": 6, "l": 3, "t": 0, "rank": 1}}
    board, totals = all_time_from({"2024": {"teams": [t("a"), t("rookie")]}}, {"a"})
    assert [r["manager"] for r in board] == ["a"] and set(totals) == {"a", "rookie"}


def test_lineup_all_time_excludes_non_qualifying():
    def team(m):
        return {"manager": m, "weeks": 1, "actual": 10.0, "optimal": 20.0, "bench_left": 10.0,
                "perfect_weeks": 0, "efficiency": 50.0}
    s = {"status": "final", "available": True, "teams": [team("a"), team("rookie")], "weekly_blunders": []}
    assert [r["manager"] for r in lineup_all_time({"2024": s}, {"a"})["all_time"]] == ["a"]


def test_draft_tendencies_exclude_non_qualifying():
    def pick(m):
        return {"manager": m, "position": "RB", "round": 1, "overall": 1}
    s = {"available": True, "picks": [pick("a"), pick("rookie")]}
    assert [t["manager"] for t in draft_board.build_tendencies({"2024": s}, {"a"})] == ["a"]


def season_model(year, status="final", rename=None):
    m, _ = normalize_season(copy.deepcopy(make_raw(12, 11, 0, "none")), year, OwnerMatcher(OWNERS_MAP), 2026)
    m["status"] = status
    for t in m["teams"]:
        if rename and t["manager"] == rename[0]:
            t["manager"] = rename[1]
    return m


def test_pipeline_outputs_filter_all_time_tables_and_flag_managers():
    # team-12 is another slug in 2024, so it has only 2025 and 2026: two seasons.
    models = {2024: season_model(2024, rename=("team-12", "one-year")), 2025: season_model(2025),
              2026: season_model(2026, "in_progress")}
    out, _ = pipeline.build_outputs(models, OWNERS_MAP, {"seasons": {}}, 2026, "T", [])
    assert writer.validate_outputs(out) == []
    assert out["rules"]["all_time"] == {"min_seasons": eligibility.MIN_SEASONS_ALL_TIME}
    flags = {m["id"]: m["all_time_eligible"] for m in out["managers"]["managers"]}
    assert flags["alpha-a"] is True and flags["team-12"] is False  # alpha-a qualifies thanks to 2026
    assert all(r["manager"] != "team-12" for r in out["luck"]["all_time"])
    assert all(r["manager"] != "team-12" for r in out["median_standings"]["all_time"])
    assert any(t["manager"] == "team-12" for t in out["luck"]["seasons"]["2025"]["teams"])
    h2h = out["head_to_head"]["managers"]
    assert h2h["team-12"]["nemesis"] is None and h2h["team-12"]["favorite_victim"] is None
    for entry in h2h.values():
        assert "team-12" not in {o["opponent"] for o in entry["opponents"]}
        assert "team-12" not in {(entry[k] or {}).get("opponent") for k in ("nemesis", "favorite_victim")}
