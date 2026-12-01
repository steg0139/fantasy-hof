"""K and D/ST are excluded from steals and busts unless extreme (SPECIAL_* in hof/draft_awards.py)."""
from hof.draft_awards import build_draft_awards, position_finishes


def player(name, pos, total):
    return {"name": name, "position": pos, "total": total}


def pick(overall, rnd, team, pid):
    return {"overall": overall, "round": rnd, "round_pick": 1, "team_id": team, "player_id": pid, "price": None}


def season(picks, players):
    return {"teams": [{"team_id": 1, "manager": "a"}, {"team_id": 2, "manager": "b"}],
            "draft": {"type": "snake", "picks": picks}, "players": players, "weekly": {}, "transactions": []}


def pool(position, n=32):
    """n players at `position` with finish == id (1 is best); bottom 10 means finish >= n - 9."""
    return {i: player("%s%d" % (position, i), position, 300.0 - i) for i in range(1, n + 1)}


def test_normal_k_pick_is_excluded():
    # Round 9 kicker finishing 8th would be a normal steal (round >= 8, top 12) but is not extreme.
    # Draft order K2, K3, K1, K8, K7: the last two (K8, K7) are outside the top 5 and the first
    # two (K2, K3) are not in the bottom 10, so nothing qualifies.
    picks = [pick(90, 8, 1, 2), pick(100, 9, 2, 3), pick(105, 9, 1, 1), pick(110, 10, 2, 8), pick(130, 11, 1, 7)]
    out = build_draft_awards(season(picks, pool("K")))
    assert out["steals"] == [] and out["busts"] == []


def test_extreme_early_bottom10_dst_is_a_bust():
    picks = [pick(30, 3, 1, 32), pick(100, 9, 2, 1), pick(110, 10, 1, 2), pick(120, 11, 2, 3)]
    out = build_draft_awards(season(picks, pool("D/ST")))
    assert [(b["player"], b["pos_finish"]) for b in out["busts"]] == [("D/ST32", 32)]


def test_late_top5_kicker_is_a_steal():
    picks = [pick(90, 8, 1, 10), pick(100, 9, 2, 11), pick(110, 10, 1, 9), pick(150, 13, 2, 4)]
    out = build_draft_awards(season(picks, pool("K")))
    assert [(s["player"], s["pos_finish"]) for s in out["steals"]] == [("K4", 4)]


def test_mid_range_k_dst_top5_or_bottom10_is_still_excluded():
    # 3rd drafted finished 1st (top 5, not among the last 2); 4th drafted finished 32nd
    # (bottom 10, not among the first 2). The rest finish mid-pack.
    picks = [pick(80, 7, 1, 6), pick(90, 8, 2, 7), pick(100, 9, 1, 1), pick(110, 10, 2, 32),
             pick(120, 11, 1, 8), pick(130, 12, 2, 9)]
    out = build_draft_awards(season(picks, pool("D/ST")))
    assert out["steals"] == [] and out["busts"] == []


def test_other_positions_unchanged():
    pl = {1: player("RB1", "RB", 300.0), 2: player("RB2", "RB", 100.0), 3: player("K1", "K", 150.0)}
    picks = [pick(1, 1, 1, 2), pick(2, 1, 2, 1), pick(100, 9, 1, 3)]
    out = build_draft_awards(season(picks, pl))
    assert [b["player"] for b in out["busts"]] == ["RB2"]
    assert position_finishes(pl) == {1: 1, 2: 2, 3: 1}
