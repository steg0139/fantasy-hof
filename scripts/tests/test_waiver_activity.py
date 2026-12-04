"""Waiver wire activity: what counts as a move, owner mapping, not-available detection, all-time totals."""
import copy

from fixtures import OWNERS_MAP, make_raw
from hof import eligibility, fetch, pipeline
from hof.normalize import OwnerMatcher, normalize_season
from hof.waiver_activity import availability, build_all_time, build_season

ADD, DROP = "ADD", "DROP"


def item(kind, team, player):
    return {"type": kind, "toTeamId": team if kind == ADD else 0, "fromTeamId": 0 if kind == ADD else team,
            "playerId": player}


def tx(tid, sp, ttype, items, status="EXECUTED", team=None):
    return {"id": tid, "scoringPeriodId": sp, "type": ttype, "status": status, "teamId": team,
            "items": items}


def model_for(txs, periods=(1, 2, 3), year=2025, current=2026, owners=None):
    """A normalized season whose weekly cache holds `txs` ({period: [tx]}); periods lacking txs are empty."""
    raw = make_raw(12, 11, 0, "none")
    weekly = {"weeks": {str(p): {"lineups": {}, "transactions": txs.get(p, [])} for p in periods}}
    merged = fetch.merge_weekly(copy.deepcopy(raw), weekly)
    model, _ = normalize_season(merged, year, OwnerMatcher(owners or OWNERS_MAP), current)
    return model


def by_manager(entry):
    return {t["manager"]: (t["claims"], t["free_agent_adds"], t["total"]) for t in entry["teams"]}


FILL = {p: [tx("n%d" % p, p, "ROSTER", [item(DROP, 12, 900 + p)], team=12)] for p in (1, 2, 3)}


def test_claims_and_free_agent_adds_are_counted_separately():
    txs = {1: [tx("a", 1, "WAIVER", [item(ADD, 1, 11), item(DROP, 1, 12)], team=1),
               tx("b", 1, "FREEAGENT", [item(ADD, 2, 13)], team=2)],
           2: [tx("c", 2, "FREEAGENT", [item(ADD, 1, 14)], team=1)]}
    entry = build_season(model_for({**FILL, **{k: FILL[k] + v for k, v in txs.items()}}))
    assert entry["available"] is True
    got = by_manager(entry)
    assert got["alpha-a"] == (1, 1, 2)
    assert got["bravo-b"] == (0, 1, 1)
    assert got["team-3"] == (0, 0, 0)  # every manager is listed, with zeros
    assert entry["leaders"] == ["alpha-a"] and entry["leader_total"] == 2 and entry["total_moves"] == 3


def test_failed_cancelled_and_pending_claims_do_not_count():
    claims = [tx("f%d" % i, 1, "WAIVER", [item(ADD, 1, 20 + i)], status=s, team=1) for i, s in enumerate(
        ["FAILED_INVALIDPLAYERSOURCE", "FAILED_PLAYERALREADYDROPPED", "FAILED_ROSTERLIMIT", "CANCELED", "PENDING"])]
    entry = build_season(model_for({**FILL, 1: FILL[1] + claims}))
    assert by_manager(entry)["alpha-a"] == (0, 0, 0)
    assert entry["leaders"] == [] and entry["leader_total"] is None


def test_drops_trades_and_lineup_changes_do_not_count():
    other = [tx("d1", 1, "ROSTER", [item(DROP, 1, 30)], team=1),
             tx("d2", 1, "WAIVER", [item(DROP, 1, 31)], team=1),  # a drop alone, even inside a waiver tx
             tx("t1", 1, "TRADE_ACCEPT", [{"type": "TRADE", "toTeamId": 2, "fromTeamId": 1, "playerId": 32},
                                          {"type": "TRADE", "toTeamId": 1, "fromTeamId": 2, "playerId": 33}]),
             tx("l1", 1, "FUTURE_ROSTER", [{"type": "LINEUP", "toTeamId": 0, "fromTeamId": 0, "playerId": 34}], team=1),
             tx("dr", 1, "DRAFT", [{"type": "DRAFT", "toTeamId": 1, "fromTeamId": 0, "playerId": 35}], team=1)]
    entry = build_season(model_for({**FILL, 1: FILL[1] + other}))
    assert entry["total_moves"] == 0


def test_a_drop_in_the_same_add_is_not_a_second_move_and_each_add_item_is_one_move():
    one = tx("a", 1, "WAIVER", [item(ADD, 1, 40), item(DROP, 1, 41)], team=1)
    readd = [tx("b", 2, "FREEAGENT", [item(ADD, 1, 42)], team=1), tx("c", 2, "FREEAGENT", [item(ADD, 1, 42)], team=1)]
    entry = build_season(model_for({**FILL, 1: FILL[1] + [one], 2: FILL[2] + readd}))
    assert by_manager(entry)["alpha-a"] == (1, 2, 3)


def test_team_id_comes_from_the_add_item_when_the_transaction_has_none():
    # ESPN 2018 waivers carry teamId -2147483648; the item's toTeamId is the acquiring team.
    claim = tx("a", 1, "WAIVER", [item(DROP, 2, 50), item(ADD, 2, 51)], team=-2147483648)
    entry = build_season(model_for({**FILL, 1: FILL[1] + [claim]}))
    assert by_manager(entry)["bravo-b"] == (1, 0, 1)


def test_leaders_show_ties_and_sort_order():
    adds = [tx("a%d" % i, 1, "FREEAGENT", [item(ADD, t, 60 + i)], team=t) for i, t in enumerate([3, 3, 4, 4, 5])]
    entry = build_season(model_for({**FILL, 1: FILL[1] + adds}))
    assert entry["leaders"] == ["team-3", "team-4"] and entry["leader_total"] == 2
    assert [t["manager"] for t in entry["teams"][:3]] == ["team-3", "team-4", "team-5"]


def test_owner_mapping_merges_accounts_and_sums_a_manager_with_two_teams():
    owners = copy.deepcopy(OWNERS_MAP)
    owners["managers"]["alpha-a"]["espn_owner_ids"] = ["{ID-1}", "{ID-2}"]  # second account, same manager
    owners["managers"]["bravo-b"]["espn_owner_ids"] = []
    txs = {1: FILL[1] + [tx("a", 1, "WAIVER", [item(ADD, 1, 70)], team=1),
                         tx("b", 1, "FREEAGENT", [item(ADD, 2, 71)], team=2)],
           2: FILL[2], 3: FILL[3]}
    entry = build_season(model_for(txs, owners=owners))
    assert by_manager(entry)["alpha-a"] == (1, 1, 2)
    assert "bravo-b" not in by_manager(entry)
    assert len([t for t in entry["teams"] if t["manager"] == "alpha-a"]) == 1


def test_not_available_when_espn_has_no_transaction_records():
    entry = build_season(model_for({}))
    assert entry["available"] is False
    assert entry["teams"] == [] and entry["leaders"] == [] and entry["total_moves"] is None
    assert "no transaction records for any of the 3 weeks" in entry["reason"]


def test_not_available_when_no_weekly_data_was_fetched():
    raw = make_raw(12, 11, 0, "none")
    model, _ = normalize_season(raw, 2025, OwnerMatcher(OWNERS_MAP), 2026)
    ok, reason, checked, _ = availability(model)
    assert (ok, checked) == (False, 0) and "No weekly transaction data" in reason


def test_not_available_when_some_weeks_have_no_records():
    txs = {1: FILL[1], 3: FILL[3]}  # week 2 empty
    entry = build_season(model_for(txs))
    assert entry["available"] is False and "week 2 of 3" in entry["reason"]
    assert (entry["periods_checked"], entry["periods_with_records"]) == (3, 2)


def test_in_progress_season_may_have_an_empty_newest_week():
    model = model_for({1: FILL[1], 2: FILL[2]}, year=2026, current=2026)
    model["status"] = "in_progress"
    assert availability(model)[0] is True
    model = model_for({1: FILL[1], 3: FILL[3]}, year=2026, current=2026)
    model["status"] = "in_progress"
    assert availability(model)[0] is False  # an earlier empty week is still a gap


def season(status="final", rows=(), available=True):
    teams = [{"manager": m, "claims": c, "free_agent_adds": f, "total": c + f} for m, c, f in rows]
    top = max((t["total"] for t in teams), default=0)
    return {"status": status, "available": available, "reason": None, "periods_checked": 1,
            "periods_with_records": 1, "teams": teams,
            "leaders": sorted(t["manager"] for t in teams if top and t["total"] == top),
            "leader_total": top or None, "total_moves": sum(t["total"] for t in teams)}


def test_all_time_totals_leader_counts_records_and_skipped_seasons():
    seasons = {
        "2016": season(available=False),
        "2018": season(rows=[("a", 5, 5), ("b", 1, 2)]),
        "2019": season(rows=[("a", 2, 2), ("b", 3, 1)]),  # tie at 4
        "2020": season(rows=[("a", 0, 1), ("b", 4, 4)]),
        "2026": season("in_progress", rows=[("a", 9, 9), ("b", 0, 0)]),
    }
    rows = {r["manager"]: r for r in build_all_time(seasons)}
    a, b = rows["a"], rows["b"]
    assert (a["claims"], a["free_agent_adds"], a["total"]) == (16, 17, 33)  # 2026 running total included
    assert a["seasons_counted"] == 4  # 2016 is not available, so it is not counted
    assert (a["seasons_led"], b["seasons_led"]) == (2, 2)  # 2019 tie credits both; 2026 gives no credit
    assert (a["best_total"], a["best_year"]) == (10, 2018)  # the in-progress 18 is not a record
    assert (b["best_total"], b["best_year"]) == (8, 2020)
    assert [r["manager"] for r in build_all_time(seasons)] == ["a", "b"]


def test_pipeline_output_is_deterministic_and_carries_past_seasons(monkeypatch):
    monkeypatch.setattr(eligibility, "MIN_SEASONS_ALL_TIME", 2)  # these tests span two seasons
    m25 = model_for({**FILL, 1: FILL[1] + [tx("a", 1, "WAIVER", [item(ADD, 1, 80)], team=1)]})
    m26 = model_for({**FILL, 1: FILL[1] + [tx("b", 1, "FREEAGENT", [item(ADD, 1, 81)], team=1)]}, year=2026)
    overrides = {"seasons": {}}
    first, _ = pipeline.build_outputs({2025: m25}, OWNERS_MAP, overrides, 2026, "T", [])
    carried = {"seasons": {}, "waiver_activity": first["waiver_activity"]["seasons"]}
    again, _ = pipeline.build_outputs({2025: m25}, OWNERS_MAP, overrides, 2026, "T", [])
    assert first["waiver_activity"] == again["waiver_activity"]
    # current-only: 2026 is rebuilt, 2025 comes from the carried file, the all-time tally covers both
    both, _ = pipeline.build_outputs({2026: m26}, OWNERS_MAP, overrides, 2026, "T", [],
                                     carried={**carried, "seasons": {"2025": first["seasons"]["seasons"][0]}})
    out = both["waiver_activity"]
    assert sorted(out["seasons"]) == ["2025", "2026"]
    top = out["all_time"][0]
    assert (top["manager"], top["claims"], top["free_agent_adds"], top["seasons_counted"]) == ("alpha-a", 1, 1, 2)
