"""Regressions found on the first real ESPN run (sanitized shapes, no real ids or names)."""
from fixtures import OWNERS_MAP, SENTINEL_S2, SENTINEL_SWID, make_raw

from hof import fetch, pipeline
from hof.config import REDACTED, Config
from hof.draft_awards import position_finishes
from hof.normalize import OwnerMatcher, normalize_games, normalize_players, normalize_season
from hof.payouts import highest_week_winners
from hof.records import build_records

ENV = {"LEAGUE_ID": "123", "ESPN_S2": SENTINEL_S2, "SWID": SENTINEL_SWID, "CURRENT_YEAR": "2026"}


class Resp:
    status_code = 200

    def __init__(self, body):
        self._body = body

    def json(self):
        return self._body


class Session:
    def __init__(self, body):
        self.body = body

    def get(self, url, headers=None, timeout=None):
        return Resp(self.body)


def _swid_member_raw():
    """ESPN lists the cookie owner's SWID as their member and team owner id."""
    raw = make_raw(8, 7, 8, "single8")
    raw["members"][0]["id"] = SENTINEL_SWID
    raw["teams"][0]["owners"] = [SENTINEL_SWID]
    return raw


def test_swid_member_id_is_redacted_in_cache_and_never_learned(tmp_path):
    raw = fetch.get_season(2018, Config(dict(ENV)), cache_dir=tmp_path, session=Session(_swid_member_raw()))
    assert SENTINEL_SWID not in (tmp_path / "2018.json").read_text()
    assert raw["members"][0]["id"] == REDACTED
    matcher = OwnerMatcher(OWNERS_MAP)
    model, unmapped = normalize_season(raw, 2018, matcher, 2026)
    team1 = [t for t in model["teams"] if t["team_id"] == 1][0]
    assert team1["manager"] == "alpha-a" and unmapped == []
    learned = matcher.updated_owners_map(OWNERS_MAP)["managers"]["alpha-a"]["espn_owner_ids"]
    assert all(REDACTED not in i and SENTINEL_SWID not in i for i in learned)


def test_old_cache_with_secret_is_scrubbed_on_read(tmp_path):
    fetch.write_cache(2018, _swid_member_raw(), tmp_path)
    fetch.get_season(2018, Config(dict(ENV)), cache_dir=tmp_path)
    assert SENTINEL_SWID not in (tmp_path / "2018.json").read_text()


def _two_week_final():
    """2021-2023 playoff matchups span two NFL weeks; totalPoints is the sum, pointsByScoringPeriod splits it."""
    return {"settings": {"scheduleSettings": {"matchupPeriodCount": 1}}, "schedule": [
        {"matchupPeriodId": 2, "winner": "HOME", "playoffTierType": "WINNERS_BRACKET",
         "home": {"teamId": 1, "totalPoints": 300.0, "pointsByScoringPeriod": {"2": 180.0, "3": 120.0}},
         "away": {"teamId": 2, "totalPoints": 250.0, "pointsByScoringPeriod": {"2": 100.0, "3": 150.0}}},
    ]}


def test_multi_week_matchups_count_each_nfl_week_for_highest_week():
    games = normalize_games(_two_week_final(), 1)
    top, winners = highest_week_winners(games)
    assert top == 180.0 and winners == [(1, 2)]
    season = {"year": 2022, "status": "final", "games": games,
              "teams": [{"team_id": 1, "manager": "a", "team_name": "A", "pf": 0,
               "wins": 1, "losses": 0, "ties": 0},
                        {"team_id": 2, "manager": "b", "team_name": "B", "pf": 0,
                         "wins": 0, "losses": 1, "ties": 0}]}
    rec = build_records({2022: season}, 2026)
    assert [(r["score"], r["week"]) for r in rec["highest_week"][:2]] == [(180.0, 2), (150.0, 3)]


def _entry(pid, slot, pts):
    return {"playerId": pid, "lineupSlotId": slot, "playerPoolEntry": {"appliedStatTotal": pts}}


def test_weekly_lineups_and_freeagent_transactions_feed_waiver_gems():
    week_body = {
        "schedule": [
            {"matchupPeriodId": 5, "home": {"teamId": 1, "rosterForCurrentScoringPeriod": {"entries": [
                _entry(900, 2, 20.0), _entry(901, 20, 30.0)]}}},
            {"matchupPeriodId": 6, "home": {"teamId": 1, "rosterForCurrentScoringPeriod": {"entries": [
                _entry(900, 2, 99.0)]}}},  # other matchup periods are ignored
        ],
        "transactions": [{"id": "t1", "scoringPeriodId": 5, "status": "EXECUTED", "type": "FREEAGENT", "teamId": 1,
                          "items": [{"type": "ADD", "playerId": 900, "toTeamId": 1}]}],
    }
    week = fetch.extract_week(week_body, 5, 5, True)
    assert week["lineups"] == {"1": [{"playerId": 900, "lineupSlotId": 2, "points": 20.0},
                                     {"playerId": 901, "lineupSlotId": 20, "points": 30.0}]}
    raw = make_raw(8, 7, 8, "single8")
    raw["teams"][0]["roster"] = {"entries": [{"playerId": 900, "playerPoolEntry": {
        "appliedStatTotal": 20.0, "player": {"id": 900, "fullName": "Waiver Guy", "defaultPositionId": 2}}}]}
    merged = fetch.merge_weekly(raw, {"weeks": {"5": week, "6": week}})  # duplicate transaction is dropped
    assert len(merged["transactions"]) == 1
    model, _ = normalize_season(merged, 2024, OwnerMatcher(OWNERS_MAP), 2026)
    assert model["transactions"][0]["type"] == "FREE_AGENT"
    from hof.waivers import build_waiver_gems
    gems = build_waiver_gems(model)
    assert [(g["player"], g["acquisition"], g["manager"]) for g in gems] == [("Waiver Guy", "FA", "alpha-a")]
    assert gems[0]["points_for_team"] == 40.0  # starter points in weeks 5 and 6, bench excluded


def test_player_total_is_the_season_stat_not_applied_stat_total():
    """Reported bug: a 2026 RB showed rank ~53 with 0.0 points (ESPN: ~17th).

    mRoster's playerPoolEntry.appliedStatTotal is the latest scoring period only. The season total is
    the player.stats row with seasonId == year, statSourceId 0 (actual), statSplitTypeId 0 (season).
    """
    def entry(pid, applied, season_pts):
        stats = [
            {"seasonId": 2026, "scoringPeriodId": 13, "statSourceId": 1, "statSplitTypeId": 1, "appliedTotal": 22.4},
            {"seasonId": 2025, "scoringPeriodId": 0, "statSourceId": 0, "statSplitTypeId": 0, "appliedTotal": 999.0},
            {"seasonId": 2026, "scoringPeriodId": 0, "statSourceId": 1, "statSplitTypeId": 0, "appliedTotal": 131.3},
            {"seasonId": 2026, "scoringPeriodId": 0, "statSourceId": 0, "statSplitTypeId": 0,
             "appliedTotal": season_pts},
        ]
        return {"playerId": pid, "playerPoolEntry": {"appliedStatTotal": applied, "player": {
            "id": pid, "fullName": "RB %d" % pid, "defaultPositionId": 2, "stats": stats}}}
    raw = {"seasonId": 2026, "teams": [{"roster": {"entries": [
        entry(1, 0.0, 197.4), entry(2, 30.0, 150.0), entry(3, 0.0, 250.0)]}}]}
    players = normalize_players(raw)
    assert [players[i]["total"] for i in (1, 2, 3)] == [197.4, 150.0, 250.0]
    assert position_finishes(players) == {3: 1, 1: 2, 2: 3}


def test_carried_unmapped_rows_drop_for_rebuilt_years():
    model, unmapped = normalize_season(make_raw(8, 7, 8, "single8"), 2018, OwnerMatcher(OWNERS_MAP), 2026)
    stale = {"year": 2018, "owner_id": "{ID-1}", "display_name": "old", "team_name": "Old"}
    kept = {"year": 2017, "owner_id": "{ID-9}", "display_name": "x", "team_name": "X"}
    outputs, _ = pipeline.build_outputs({2018: model}, OWNERS_MAP, {"seasons": {}}, 2026, "T", unmapped,
                                        carried={"unmapped": [stale, kept]})
    assert outputs["unmapped_owners"]["unmapped"] == [kept]
