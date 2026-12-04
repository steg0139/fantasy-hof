"""Lineup efficiency: slot rules, exact optimal assignment, unknown players, availability, carry-over."""
import copy

import pytest

from fixtures import OWNERS_MAP, make_raw
from hof import eligibility, fetch, lineup, pipeline, writer
from hof.normalize import OwnerMatcher, normalize_season

QB, RB, WR, TE, K, DST, OP, FLEX, RBWR, WRTE, BENCH, IR = 0, 2, 4, 6, 17, 16, 7, 23, 3, 5, 20, 21
POS = {QB: "QB", RB: "RB", WR: "WR", TE: "TE", K: "K", DST: "D/ST"}


def players_for(spec):
    """spec: list of (player_id, position, points, slot) -> (players dict, rows)."""
    players = {pid: {"name": "P%d" % pid, "position": pos} for pid, pos, _p, _s in spec if pos}
    rows = [{"player_id": pid, "slot": slot, "points": pts} for pid, _pos, pts, slot in spec]
    return players, rows


def week(slots, spec, inferred=None):
    players, rows = players_for(spec)
    return lineup.team_week(lineup.slot_list(slots), rows, players, inferred or {})


def test_slot_list_expands_seats_and_skips_bench_and_ir():
    assert lineup.slot_list({0: 1, 2: 2, 4: 2, 6: 1, 23: 1, 16: 1, 17: 1, 20: 5, 21: 2}) == [0, 2, 2, 4, 4, 6, 16, 17, 23]
    assert lineup.slot_list({"0": 1, "23": 2}) == [0, 23, 23]


def test_flex_takes_the_best_leftover_rb_wr_or_te():
    slots = {RB: 1, WR: 1, FLEX: 1}
    spec = [(1, "RB", 10, RB), (2, "WR", 8, WR), (3, "RB", 5, FLEX), (4, "TE", 14, BENCH), (5, "WR", 9, BENCH)]
    out = week(slots, spec)
    assert out["actual"] == 23.0
    assert out["optimal"] == 33.0  # RB 10, WR 9, TE 14 in the flex
    assert out["bench_left"] == 10.0


def test_a_te_cannot_fill_a_wr_slot_and_a_qb_cannot_flex():
    out = week({WR: 1, FLEX: 1}, [(1, "WR", 5, WR), (2, "QB", 40, BENCH), (3, "TE", 20, BENCH)])
    assert out["optimal"] == 25.0  # TE in the flex, the QB is not eligible anywhere


def test_two_flex_slots_take_the_two_best_leftovers():
    slots = {RB: 1, FLEX: 2}
    spec = [(1, "RB", 10, RB), (2, "WR", 20, BENCH), (3, "WR", 15, BENCH), (4, "TE", 12, BENCH)]
    assert week(slots, spec)["optimal"] == 10 + 20 + 15  # the RB keeps the RB seat, the two WRs fill the flexes


def test_op_slot_allows_a_second_qb():
    slots = {QB: 1, OP: 1}
    spec = [(1, "QB", 20, QB), (2, "QB", 25, BENCH), (3, "RB", 30, BENCH)]
    assert week(slots, spec)["optimal"] == 55.0


def test_combo_slots_use_every_seat():
    # Seats RB, RB/WR, WR/TE. Best: RB 10 in RB, RB 9 in RB/WR, WR 10 in WR/TE = 29.
    slots = {RB: 1, RBWR: 1, WRTE: 1}
    spec = [(1, "RB", 10, BENCH), (2, "WR", 10, BENCH), (3, "TE", 1, BENCH), (4, "RB", 9, BENCH)]
    assert week(slots, spec)["optimal"] == 29.0


def test_exact_assignment_beats_greedy_when_the_best_player_fits_two_seats():
    # Seats RB/WR and WR/TE with players WR 10 and RB 9. Greedy (best player into the first seat that fits)
    # puts the WR in RB/WR and strands the RB, scoring 10. The exact answer moves the WR to WR/TE for 19.
    out = week({RBWR: 1, WRTE: 1}, [(1, "WR", 10, BENCH), (2, "RB", 9, BENCH)])
    assert out["optimal"] == 19.0


def test_ir_players_are_excluded_from_the_pool():
    out = week({RB: 1}, [(1, "RB", 5, RB), (2, "RB", 50, IR)])
    assert out["optimal"] == 5.0 and out["actual"] == 5.0 and out["bench_left"] == 0.0


def test_an_empty_slot_scores_zero_and_optimal_is_never_below_actual():
    out = week({RB: 1, K: 1}, [(1, "RB", 7, RB)])
    assert out["actual"] == 7.0 and out["optimal"] == 7.0
    # a negative starter is still a valid lineup: optimal may leave the seat empty but never drops below actual
    out = week({RB: 1}, [(1, "RB", -2, RB)])
    assert out["optimal"] >= out["actual"]


def test_unknown_position_bench_player_is_excluded_and_counted_but_a_starter_keeps_his_slot():
    spec = [(1, "RB", 5, RB), (2, None, 40, BENCH), (3, None, 12, FLEX)]
    out = week({RB: 1, FLEX: 1}, spec)
    assert out["unknown_players"] == 2
    assert out["actual"] == 17.0 and out["optimal"] == 17.0  # unknown bench player cannot be placed
    assert out["optimal"] >= out["actual"]


def test_position_resolution_order():
    players = {1: {"name": "A", "position": "QB"}, 2: {"name": "Player 2", "position": "?"}}
    inferred = {2: "RB", 3: "WR"}
    assert lineup.resolve_position(1, {}, players, inferred) == "QB"
    assert lineup.resolve_position(2, {"position": "TE"}, players, inferred) == "TE"  # row position beats inference
    assert lineup.resolve_position(2, {}, players, inferred) == "RB"
    assert lineup.resolve_position(3, {}, {}, inferred) == "WR"
    assert lineup.resolve_position(-16001, {}, {}, {}) == "D/ST"
    assert lineup.resolve_position(99, {}, {}, {}) is None


def test_positions_are_inferred_from_single_position_slots_only():
    weekly = {1: {1: [{"player_id": 7, "slot": RB, "points": 1}, {"player_id": 8, "slot": FLEX, "points": 1},
                      {"player_id": 7, "slot": BENCH, "points": 1}]},
              2: {1: [{"player_id": 7, "slot": RB, "points": 1}]}}
    assert lineup.infer_positions(weekly) == {7: "RB"}


# ---------------------------------------------------------------- season model
def model_with(lineups, slots=None, status="final", year=2025):
    """12-team model; `lineups` is {team_id: {week: rows}} using ESPN-style rows."""
    raw = make_raw(12, 11, 0, "none")
    raw["settings"]["rosterSettings"] = {"lineupSlotCounts": {str(k): v for k, v in (slots or {RB: 1, 20: 2, 21: 1}).items()}}
    weekly = {"weeks": {}}
    for tid, by_week in lineups.items():
        for w, rows in by_week.items():
            weekly["weeks"].setdefault(str(w), {"lineups": {}, "transactions": []})["lineups"][str(tid)] = rows
    merged = fetch.merge_weekly(copy.deepcopy(raw), weekly) if weekly["weeks"] else raw
    model, _ = normalize_season(merged, year, OwnerMatcher(OWNERS_MAP), 2026)
    model["status"] = status
    return model


def row(pid, slot, pts, position=None):
    r = {"playerId": pid, "lineupSlotId": slot, "points": pts}
    if position:
        r["position"] = position
    return r


def test_lineup_slots_come_from_roster_settings():
    model = model_with({}, slots={0: 1, 2: 2, 23: 1, 24: 0, 20: 5, 21: 2})
    assert model["lineup_slots"] == {0: 1, 2: 2, 20: 5, 21: 2, 23: 1}


def test_season_unavailable_without_weekly_lineups_or_bench_rows():
    assert lineup.build_season(model_with({}))["available"] is False
    starters_only = model_with({1: {1: [row(1, RB, 10, "RB")]}})
    out = lineup.build_season(starters_only)
    assert out["available"] is False and "starters only" in out["reason"]
    assert out["rows"] == [] and out["teams"] == []


def test_season_rows_totals_blunders_and_setters():
    lineups = {t: {w: [row(100 * t + w, RB, 10, "RB"), row(900 * t + w, BENCH, 4.0, "RB")] for w in (1, 2)}
               for t in (1, 2, 3, 4)}
    lineups[1][1] = [row(11, RB, 3, "RB"), row(12, BENCH, 20, "RB")]  # team 1 week 1: 17 left on the bench
    out = lineup.build_season(model_with(lineups))
    assert out["available"] is True and out["weeks"] == [1, 2]
    r11 = [r for r in out["rows"] if r["team_id"] == 1 and r["week"] == 1][0]
    assert (r11["actual"], r11["optimal"], r11["bench_left"], r11["efficiency"]) == (3.0, 20.0, 17.0, 15.0)
    assert all(r["optimal"] >= r["actual"] for r in out["rows"])
    assert "top_bench" not in out["rows"][0]
    blunder = out["weekly_blunders"][0]
    assert blunder["week"] == 1 and blunder["manager"] == "alpha-a" and blunder["bench_left"] == 17.0
    assert blunder["top_bench"]["points"] == 20.0
    assert out["worst_setters"] == ["alpha-a"]
    team = [t for t in out["teams"] if t["team_id"] == 1][0]
    assert team["weeks"] == 2 and team["perfect_weeks"] == 1 and team["bench_left"] == 17.0


def test_score_mismatch_weeks_counts_team_weeks_off_the_official_score():
    lineups = {t: {1: [row(t, RB, 10, "RB"), row(50 + t, BENCH, 1, "RB")]} for t in (1, 2)}
    model = model_with(lineups)
    for g in model["games"]:
        if g["week"] == 1:
            g["home_score"] = g["away_score"] = 10.0  # starters sum to 10
    assert lineup.build_season(model)["score_mismatch_weeks"] == 0
    for g in model["games"]:
        if g["week"] == 1 and g["home"] == 1:
            g["home_score"] = 25.0
    assert lineup.build_season(model)["score_mismatch_weeks"] == 1


def test_weekly_blunder_ties_list_every_team_and_perfect_weeks_have_none():
    lineups = {t: {1: [row(t, RB, 5, "RB"), row(50 + t, BENCH, 9, "RB")]} for t in (1, 2)}
    lineups[3] = {1: [row(3, RB, 9, "RB"), row(53, BENCH, 1, "RB")]}
    out = lineup.build_season(model_with(lineups))
    assert sorted(b["team_id"] for b in out["weekly_blunders"]) == [1, 2]
    assert lineup.build_season(model_with({3: lineups[3]}))["weekly_blunders"] == []


def test_all_time_sums_available_seasons_and_finds_the_biggest_blunder():
    def season(status, bench):
        rows = [row(1, RB, 10, "RB"), row(2, BENCH, 10 + bench, "RB")]
        return lineup.build_season(model_with({1: {1: rows}}, status=status))
    seasons = {"2024": season("final", 5), "2025": season("final", 15),
               "2023": {"available": False, "teams": [], "weekly_blunders": [], "status": "final"}}
    out = lineup.build_all_time(seasons)
    row_ = out["all_time"][0]
    assert row_["manager"] == "alpha-a" and row_["seasons"] == 2 and row_["weeks"] == 2
    assert row_["bench_left"] == 20.0 and row_["actual"] == 20.0 and row_["optimal"] == 40.0
    assert row_["best_year"] == 2024 and row_["worst_year"] == 2025
    assert out["biggest_blunder"]["year"] == 2025 and out["biggest_blunder"]["bench_left"] == 15.0


def test_carried_past_year_survives_a_current_only_run_and_all_time_is_recomputed(monkeypatch):
    monkeypatch.setattr(eligibility, "MIN_SEASONS_ALL_TIME", 2)  # these tests span two seasons
    past = model_with({1: {1: [row(1, RB, 10, "RB"), row(2, BENCH, 30, "RB")]}}, year=2025)
    first, _ = pipeline.build_outputs({2025: past}, OWNERS_MAP, {"seasons": {}}, 2026, "T", [])
    carried = {"seasons": {str(e["year"]): e for e in first["seasons"]["seasons"]},
               "lineup_efficiency": first["lineup_efficiency"]["seasons"], "period_scores": []}
    cur = model_with({1: {1: [row(1, RB, 10, "RB"), row(2, BENCH, 12, "RB")]}}, year=2026, status="in_progress")
    out, _ = pipeline.build_outputs({2026: cur}, OWNERS_MAP, {"seasons": {}}, 2026, "T", [], carried=carried)
    lin = out["lineup_efficiency"]
    assert lin["seasons"]["2025"] == first["lineup_efficiency"]["seasons"]["2025"]
    assert lin["seasons"]["2026"]["rows"][0]["bench_left"] == 2.0
    alpha = [a for a in lin["all_time"] if a["manager"] == "alpha-a"][0]
    assert alpha["seasons"] == 2 and alpha["bench_left"] == 22.0
    assert lin["biggest_blunder"]["year"] == 2025


def test_load_carried_reads_the_committed_lineup_file_per_year(tmp_path):
    past = model_with({1: {1: [row(1, RB, 10, "RB"), row(2, BENCH, 30, "RB")]}}, year=2025)
    outputs, _ = pipeline.build_outputs({2025: past}, OWNERS_MAP, {"seasons": {}}, 2026, "T", [])
    for name, obj in outputs.items():
        (tmp_path / (name + ".json")).write_text(writer.dumps(obj))
    carried = writer.load_carried(tmp_path)
    assert carried["lineup_efficiency"] == outputs["lineup_efficiency"]["seasons"]
    assert "lineup_efficiency" in writer.GENERATED


def test_past_years_unavailable_stay_listed_with_a_reason():
    out, _ = pipeline.build_outputs({2016: model_with({1: {1: [row(1, RB, 1, "RB")]}}, year=2016)},
                                    OWNERS_MAP, {"seasons": {}}, 2026, "T", [])
    s = out["lineup_efficiency"]["seasons"]["2016"]
    assert s["available"] is False and s["reason"]


# ---------------------------------------------------------------- real cache (skipped when the cache is absent)
@pytest.mark.parametrize("year", [2019, 2025])
def test_real_cache_starter_sum_equals_the_game_score_and_optimal_is_not_lower(year):
    raw = fetch.read_cache(year)
    weekly = fetch.read_weekly_cache(year)
    if raw is None or weekly is None:
        pytest.skip("no scripts/.cache for %d" % year)
    model, _ = normalize_season(fetch.merge_weekly(fetch.unwrap(raw), weekly), year, OwnerMatcher({"managers": {}}), 2026)
    out = lineup.build_season(model)
    assert out["available"] is True and out["rows"]
    scores = {}
    for g in model["games"]:
        if not g["is_playoff"] and g["away"] is not None and g["winner"] != "UNDECIDED":
            scores[(g["week"], g["home"])] = g["home_score"]
            scores[(g["week"], g["away"])] = g["away_score"]
    assert len(scores) == len(out["rows"]) and out["score_mismatch_weeks"] == 0
    for r in out["rows"]:
        assert abs(r["actual"] - scores[(r["week"], r["team_id"])]) <= 0.05
        assert r["optimal"] >= r["actual"]
        assert 0 < r["efficiency"] <= 100
