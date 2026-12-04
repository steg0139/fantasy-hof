"""Draft board: unknown names and positions, auction pricing, tendency math, unavailable seasons, carry-over."""
import copy

import pytest
from fixtures import OWNERS_MAP, make_raw
from hof import draft_board, eligibility, fetch, pipeline, writer
from hof.normalize import OwnerMatcher, normalize_season


def pick(overall, team, pid, price=None, per_round=2):
    return {"overall": overall, "round": (overall - 1) // per_round + 1, "round_pick": (overall - 1) % per_round + 1,
            "team_id": team, "player_id": pid, "price": price}


def model(picks, players=None, weekly=None, dtype="snake", status="final"):
    return {"status": status, "draft": {"type": dtype, "picks": picks}, "players": players or {},
            "weekly": weekly or {},
            "teams": [{"team_id": 1, "manager": "alpha-a", "team_name": "A FC"},
                      {"team_id": 2, "manager": "bravo-b", "team_name": "B FC"}]}


def pl(name, pos):
    return {"name": name, "position": pos, "total": 1.0}


def test_unknown_names_and_positions_are_labeled_and_counted():
    weekly = {1: {1: [{"player_id": 3, "slot": 2, "points": 5.0}]}}  # player 3 started at RB
    m = model([pick(1, 1, 1), pick(2, 2, 2), pick(3, 2, 3), pick(4, 1, 4)],
              players={1: pl("Real QB", "QB"), 2: {"name": "Player 2", "position": "?", "total": None}}, weekly=weekly)
    out = draft_board.build_season(m)
    by = {r["player_id"]: r for r in out["picks"]}
    assert by[1]["player"] == "Real QB" and by[1]["name_known"] and by[1]["position"] == "QB"
    assert by[2]["player"] == "Unknown player (ESPN id 2)" and by[2]["position"] is None
    assert by[3]["player"] == "Unknown player (ESPN id 3)" and by[3]["position"] == "RB"  # inferred from the slot
    assert by[4]["position"] is None
    assert (out["pick_count"], out["missing_names"], out["unknown_positions"]) == (4, 3, 2)
    assert [r["manager"] for r in out["picks"]] == ["alpha-a", "bravo-b", "bravo-b", "alpha-a"]


def test_name_falls_back_to_the_lineup_row_and_negative_ids_are_defenses():
    weekly = {1: {1: [{"player_id": 9, "slot": 20, "points": 1.0, "name": "Row Name", "position": "WR"}]}}
    out = draft_board.build_season(model([pick(1, 1, 9), pick(2, 2, -16005)], weekly=weekly))
    assert out["picks"][0]["player"] == "Row Name" and out["picks"][0]["position"] == "WR"
    assert out["picks"][1]["position"] == "D/ST" and out["picks"][1]["player"].startswith("Unknown player")


def test_auction_price_is_kept_and_snake_has_none():
    out = draft_board.build_season(model([pick(1, 1, 1, price=45)], players={1: pl("A", "RB")}, dtype="auction"))
    assert out["draft_type"] == "auction" and out["picks"][0]["price"] == 45
    assert draft_board.build_season(model([pick(1, 1, 1)], players={1: pl("A", "RB")}))["picks"][0]["price"] is None


def test_season_without_a_draft_is_not_available_with_a_reason():
    out = draft_board.build_season(model([]))
    assert out["available"] is False and out["reason"] and out["picks"] == [] and out["draft_type"] is None


def _season(year_picks, players):
    return draft_board.build_season(model(year_picks, players=players))


def test_tendencies_count_rounds_one_and_two_and_average_the_first_pick_per_position():
    players = {i: pl("P%d" % i, pos) for i, pos in
               {1: "QB", 2: "RB", 3: "WR", 4: "TE", 5: "QB", 6: "K", 7: "TE", 8: "RB"}.items()}
    # 2 teams, 2 picks per round: round 1 = picks 1-2, round 2 = 3-4, round 3 = 5-6, round 4 = 7-8.
    # Team 1 gets picks 1, 4, 5, 8; team 2 gets 2, 3, 6, 7 (a plain order is enough for the math).
    s1 = _season([pick(1, 1, 1), pick(2, 2, 2), pick(3, 2, 3), pick(4, 1, 4),
                  pick(5, 1, 5), pick(6, 2, 6), pick(7, 2, 7), pick(8, 1, 8)], players)
    s2 = _season([pick(1, 1, 8), pick(2, 2, 7), pick(3, 2, 5), pick(4, 1, 1),
                  pick(5, 1, 3), pick(6, 2, 6), pick(7, 2, 2), pick(8, 1, 4)], players)
    out = {t["manager"]: t for t in draft_board.build_tendencies({"2024": s1, "2025": s2})}
    a, b = out["alpha-a"], out["bravo-b"]
    assert a["rounds_1_2"]["by_year"]["2024"]["QB"] == 1 and a["rounds_1_2"]["by_year"]["2024"]["TE"] == 1
    assert a["rounds_1_2"]["by_year"]["2025"]["RB"] == 1 and a["rounds_1_2"]["by_year"]["2025"]["QB"] == 1
    assert a["rounds_1_2"]["overall"] == {"QB": 2, "RB": 1, "WR": 0, "TE": 1, "K": 0, "D/ST": 0}
    # alpha first QB: pick 1 in 2024 (player 1), pick 4 in 2025 (player 1) -> average 2.5; first TE: 4 and 8.
    assert a["first_pick"]["QB"] == {"seasons": 2, "average": 2.5}
    assert a["first_pick"]["TE"] == {"seasons": 2, "average": 6.0}
    assert a["first_pick"]["K"] == {"seasons": 0, "average": None}
    assert b["first_pick"]["K"] == {"seasons": 2, "average": 6.0}
    assert a["seasons"] == 2 and a["unknown_positions"] == 0


def test_tendencies_exclude_unknown_positions_and_count_them():
    s = _season([pick(1, 1, 1), pick(2, 2, 2), pick(3, 2, 3), pick(4, 1, 4)], {1: pl("Q", "QB")})
    a = {t["manager"]: t for t in draft_board.build_tendencies({"2025": s})}["alpha-a"]
    assert a["unknown_positions"] == 1 and sum(a["rounds_1_2"]["overall"].values()) == 1
    assert a["first_pick"]["QB"] == {"seasons": 1, "average": 1.0}


def test_tendencies_skip_unavailable_seasons_and_unmapped_managers():
    empty = draft_board.build_season(model([]))
    s = _season([pick(1, 1, 1)], {1: pl("Q", "QB")})
    s["picks"][0]["manager"] = "unmapped-9"
    assert draft_board.build_tendencies({"2024": empty, "2025": s}) == []


# ---------------------------------------------------------------- pipeline
def season_model(year, n_picks, status="final"):
    raw = make_raw(12, 11, 0, "none")
    raw["draftDetail"] = {"picks": [{"overallPickNumber": i, "roundId": (i - 1) // 12 + 1, "roundPickNumber": (i - 1) % 12 + 1,
                                     "teamId": (i - 1) % 12 + 1, "playerId": 1000 + i} for i in range(1, n_picks + 1)]}
    m, _ = normalize_season(copy.deepcopy(raw), year, OwnerMatcher(OWNERS_MAP), 2026)
    m["status"] = status
    return m


def test_carried_past_year_survives_a_current_only_run_and_tendencies_are_recomputed(monkeypatch):
    monkeypatch.setattr(eligibility, "MIN_SEASONS_ALL_TIME", 2)  # these tests span two seasons
    past = season_model(2025, 24)
    first, _ = pipeline.build_outputs({2025: past}, OWNERS_MAP, {"seasons": {}}, 2026, "T", [])
    carried = {"seasons": {str(e["year"]): e for e in first["seasons"]["seasons"]},
               "draft_board": first["draft_board"]["seasons"], "period_scores": []}
    cur = season_model(2026, 12, status="in_progress")
    out, _ = pipeline.build_outputs({2026: cur}, OWNERS_MAP, {"seasons": {}}, 2026, "T", [], carried=carried)
    board = out["draft_board"]
    assert board["seasons"]["2025"] == first["draft_board"]["seasons"]["2025"]
    assert board["seasons"]["2025"]["pick_count"] == 24 and board["seasons"]["2026"]["pick_count"] == 12
    assert max(t["seasons"] for t in board["tendencies"]) == 2


def test_season_without_picks_is_listed_as_not_available_in_the_output():
    out, _ = pipeline.build_outputs({2025: season_model(2025, 0)}, OWNERS_MAP, {"seasons": {}}, 2026, "T", [])
    s = out["draft_board"]["seasons"]["2025"]
    assert s["available"] is False and s["reason"]


def test_load_carried_reads_the_committed_draft_board_per_year(tmp_path):
    outputs, _ = pipeline.build_outputs({2025: season_model(2025, 12)}, OWNERS_MAP, {"seasons": {}}, 2026, "T", [])
    for name, obj in outputs.items():
        (tmp_path / (name + ".json")).write_text(writer.dumps(obj))
    assert writer.load_carried(tmp_path)["draft_board"] == outputs["draft_board"]["seasons"]
    assert "draft_board" in writer.GENERATED


# ---------------------------------------------------------------- real cache (skipped when the cache is absent)
EXPECTED = {2016: 192, 2017: 192, 2018: 192, 2019: 192, 2020: 170, 2021: 170, 2022: 170, 2023: 170,
            2024: 168, 2025: 168, 2026: 168}


@pytest.mark.parametrize("year", sorted(EXPECTED))
def test_real_cache_pick_count_matches(year):
    raw = fetch.read_cache(year)
    if raw is None:
        pytest.skip("no scripts/.cache for %d" % year)
    weekly = fetch.read_weekly_cache(year)
    merged = fetch.merge_weekly(fetch.unwrap(raw), weekly) if weekly else fetch.unwrap(raw)
    m, _ = normalize_season(merged, year, OwnerMatcher({"managers": {}}), 2026)
    out = draft_board.build_season(m)
    assert out["pick_count"] == len(out["picks"]) == EXPECTED[year]
    assert [r["overall"] for r in out["picks"]] == list(range(1, EXPECTED[year] + 1))
