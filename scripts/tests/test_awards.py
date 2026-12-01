from hof.draft_awards import build_draft_awards, position_finishes
from hof.waivers import build_waiver_gems


def player(name, pos, total):
    return {"name": name, "position": pos, "total": total}


def pick(overall, rnd, team, pid, price=None):
    return {"overall": overall, "round": rnd, "round_pick": 1, "team_id": team, "player_id": pid, "price": price}


def season(picks, players, dtype="snake", **extra):
    base = {"teams": [{"team_id": 1, "manager": "a"}, {"team_id": 2, "manager": "b"}],
            "draft": {"type": dtype, "picks": picks}, "players": players,
            "weekly": {}, "transactions": []}
    base.update(extra)
    return base


def test_position_finish_ranks_within_position():
    pl = {1: player("A", "RB", 100.0), 2: player("B", "RB", 200.0), 3: player("C", "WR", 50.0),
          4: player("D", "WR", None)}
    assert position_finishes(pl) == {2: 1, 1: 2, 3: 1}


def test_steals_need_late_round_and_top12_finish():
    pl = {i: player("P%d" % i, "WR", 300.0 - i) for i in range(1, 30)}  # finish == id
    picks = [pick(100, 9, 1, 3), pick(101, 12, 2, 11), pick(102, 8, 1, 13), pick(50, 4, 1, 2),
             pick(103, 14, 2, 20)]
    out = build_draft_awards(season(picks, pl))
    # round 4 pick is not a candidate; finish 13 and 20 are outside the top 12
    assert [(s["player"], s["round"], s["pos_finish"]) for s in out["steals"]] == [("P11", 12, 11), ("P3", 9, 3)]
    assert out["steals"][0]["manager"] == "b" and out["steals"][0]["price"] is None


def test_steals_keep_top_five():
    pl = {i: player("P%d" % i, "WR", 500.0 - i) for i in range(1, 11)}
    picks = [pick(100 + i, 8 + i % 5, 1, i) for i in range(1, 11)]
    assert len(build_draft_awards(season(picks, pl))["steals"]) == 5


def test_busts_rank_by_finish_minus_expected():
    # Three RBs drafted in rounds 1-3 at picks 1, 2, 3 (expected finish 1, 2, 3).
    pl = {1: player("Safe", "RB", 300.0), 2: player("Bust", "RB", 50.0), 3: player("Meh", "RB", 100.0),
          4: player("Filler", "RB", 200.0)}
    picks = [pick(1, 1, 1, 1), pick(2, 1, 2, 2), pick(3, 2, 1, 3), pick(40, 4, 2, 4)]
    out = build_draft_awards(season(picks, pl))
    # finish: Safe 1, Filler 2, Meh 3, Bust 4. Bust: 4 - 2 = 2. Meh: 3 - 3 = 0 (excluded). Safe: 0.
    assert [(b["player"], b["score"]) for b in out["busts"]] == [("Bust", 2.0)]


def test_auction_uses_price():
    pl = {1: player("Cheap", "QB", 400.0), 2: player("Pricey", "QB", 100.0), 3: player("Other", "QB", 300.0)}
    picks = [pick(1, 1, 1, 1, price=3), pick(2, 1, 2, 2, price=50), pick(3, 1, 1, 3, price=10)]
    out = build_draft_awards(season(picks, pl, dtype="auction"))
    assert out["draft_type"] == "auction"
    assert [(s["player"], s["price"], s["round"]) for s in out["steals"]] == [("Cheap", 3, None)]
    assert [(b["player"], b["price"]) for b in out["busts"]] == [("Pricey", 50)]  # expected 1st, finished 3rd


def test_players_without_a_total_are_skipped():
    out = build_draft_awards(season([pick(1, 9, 1, 7)], {7: player("Gone", "RB", None)}))
    assert out["steals"] == [] and out["busts"] == []


def test_no_picks_means_no_entry():
    assert build_draft_awards(season([], {})) is None


def test_waivers_count_only_starter_points_for_acquiring_team():
    weekly = {1: {3: [{"player_id": 9, "slot": 2, "points": 20.0}, {"player_id": 8, "slot": 20, "points": 99.0}],
                  4: [{"player_id": 9, "slot": 20, "points": 50.0}],
                  5: [{"player_id": 9, "slot": 4, "points": 11.5}]},
              2: {5: [{"player_id": 9, "slot": 2, "points": 300.0}]}}
    s = season([pick(1, 1, 1, 1)], {9: player("Gem", "RB", 1.0), 8: player("Bench", "WR", 1.0)},
               weekly=weekly,
               transactions=[{"week": 3, "team_id": 1, "type": "WAIVER", "player_id": 9},
                             {"week": 3, "team_id": 1, "type": "FREE_AGENT", "player_id": 8},
                             {"week": 3, "team_id": 1, "type": "TRADE_ACCEPT", "player_id": 9}])
    gems = build_waiver_gems(s)
    assert gems == [{"player": "Gem", "position": "RB", "manager": "a", "acquired_week": 3,
                     "acquisition": "WAIVER", "points_for_team": 31.5}]  # bench-only player excluded


def test_waivers_skip_drafted_players_and_missing_lineups():
    s = season([pick(1, 1, 1, 9)], {9: player("Drafted", "RB", 1.0)},
               weekly={1: {3: [{"player_id": 9, "slot": 2, "points": 20.0}]}},
               transactions=[{"week": 3, "team_id": 1, "type": "WAIVER", "player_id": 9}])
    assert build_waiver_gems(s) == []
    s["weekly"] = {}
    assert build_waiver_gems(s) == []


def _kdst_waiver_season(status):
    players = {1: player("Top K", "K", 150.0), 2: player("Second K", "K", 140.0),
               3: player("Top DEF", "D/ST", 160.0), 4: player("Second DEF", "D/ST", 150.0),
               5: player("Plain RB", "RB", 10.0), 6: player("Unranked K", "K", None)}
    weekly = {1: {3: [{"player_id": pid, "slot": 2, "points": 10.0 + pid} for pid in (1, 2, 3, 4, 5, 6)]}}
    txs = [{"week": 3, "team_id": 1, "type": "WAIVER", "player_id": pid} for pid in (1, 2, 3, 4, 5, 6)]
    return season([], players, weekly=weekly, transactions=txs, status=status)


def test_waiver_kdst_only_if_number_one_at_position():
    gems = build_waiver_gems(_kdst_waiver_season("final"))
    # Second K, Second DEF and the K with no season total are excluded; the RB is unaffected.
    assert sorted(g["player"] for g in gems) == ["Plain RB", "Top DEF", "Top K"]


def test_waiver_kdst_excluded_while_season_in_progress():
    gems = build_waiver_gems(_kdst_waiver_season("in_progress"))
    assert [g["player"] for g in gems] == ["Plain RB"]


def test_waiver_non_kdst_positions_ignore_finish():
    players = {1: player("Top RB", "RB", 100.0), 2: player("Low RB", "RB", 1.0)}
    weekly = {1: {3: [{"player_id": 1, "slot": 2, "points": 10.0}, {"player_id": 2, "slot": 2, "points": 9.0}]}}
    txs = [{"week": 3, "team_id": 1, "type": "FREE_AGENT", "player_id": pid} for pid in (1, 2)]
    gems = build_waiver_gems(season([], players, weekly=weekly, transactions=txs, status="in_progress"))
    assert [g["player"] for g in gems] == ["Top RB", "Low RB"]
