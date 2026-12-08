import { describe, expect, it } from "vitest";
import {
  careerTable,
  currentSeasonHigh,
  hallOfShame,
  headToHead,
  netProfit,
  reigningChampion,
  trophyCase,
  visibleScoreboard,
  winPct,
} from "./selectors";
import { formatCentral, formatUpdated, formatMoney, formatPct, formatRecord, formatShift, ordinal } from "./format";
import type { BracketsFile, OwnersMap, ScoreboardFile, Season, TeamSeason } from "./types";

const owners: OwnersMap = {
  managers: {
    a: { display_name: "Alpha", aliases: [], espn_owner_ids: [], active_years: null },
    b: { display_name: "Bravo", aliases: [], espn_owner_ids: [], active_years: null },
  },
};

function team(id: number, manager: string, over: Partial<TeamSeason> = {}): TeamSeason {
  return {
    team_id: id,
    manager,
    team_name: `Team ${manager}`,
    wins: 0,
    losses: 0,
    ties: 0,
    pf: 0,
    pa: 0,
    regular_season_rank: id,
    final_rank: id,
    losers_bracket_rank: null,
    made_winners_bracket: id === 1,
    ...over,
  };
}

const s2019: Season = {
  year: 2019,
  status: "final",
  weeks_played: 2,
  regular_season_weeks: 2,
  teams: [team(1, "a", { wins: 2, pf: 200.5, pa: 150 }), team(2, "b", { losses: 2, pf: 150, pa: 200.5 })],
  weeks: [
    { week: 1, games: [{ home: 1, away: 2, home_score: 100.25, away_score: 80, is_playoff: false }] },
    { week: 2, games: [{ home: 2, away: 1, home_score: 70, away_score: 100.25, is_playoff: true }] },
  ],
  champion: "a",
  last_place: "b",
  finances: { buy_in: 0, pot: 0, payouts: [] },
  scoring: {},
};

const s2020: Season = {
  year: 2020,
  status: "final",
  weeks_played: 2,
  regular_season_weeks: 2,
  teams: [
    team(1, "b", { wins: 1, ties: 1, pf: 210, pa: 190 }),
    team(2, "a", { losses: 1, ties: 1, pf: 190, pa: 210 }),
  ],
  weeks: [
    { week: 1, games: [{ home: 1, away: 2, home_score: 110, away_score: 90, is_playoff: false }] },
    { week: 2, games: [{ home: 1, away: 2, home_score: 100, away_score: 100, is_playoff: false }] },
  ],
  champion: "b",
  last_place: "a",
  finances: {
    buy_in: 25,
    pot: 50,
    payouts: [{ manager: "b", category: "first", amount: 50, computed: false, needs_review: false }],
  },
  scoring: {},
};

const s2026: Season = {
  ...s2020,
  year: 2026,
  status: "in_progress",
  champion: null,
  last_place: null,
  finances: { buy_in: 40, pot: 80, payouts: [] },
  weeks: [
    { week: 1, games: [{ home: 1, away: 2, home_score: 130.4, away_score: 99, is_playoff: false }] },
    { week: 2, games: [{ home: 2, away: 1, home_score: 141.2, away_score: 90, is_playoff: false }] },
  ],
};

const brackets: BracketsFile = {
  meta: { generated_at: "", is_mock: true, current_year: 2026, source: "test" },
  brackets: {
    "2020": {
      format: "single8",
      winners: null,
      losers: { seeds: [], rounds: [], placements: [{ place: 1, team_id: 2, manager: "a" }] },
      draft_order_next: null,
    },
  },
};

describe("winPct", () => {
  it("counts ties as half a win", () => {
    expect(winPct(5, 4, 1)).toBeCloseTo(0.55);
    expect(winPct(0, 0, 0)).toBe(0);
  });
});

describe("netProfit", () => {
  it("subtracts buy-ins only from 2020 on", () => {
    expect(
      netProfit([
        { year: 2019, earnings: 0, buy_in: 30 },
        { year: 2020, earnings: 100, buy_in: 25 },
        { year: 2021, earnings: 0, buy_in: 25 },
      ]),
    ).toBe(50);
  });
});

describe("careerTable", () => {
  const rows = careerTable([s2019, s2020, s2026], owners);
  const a = rows.find((r) => r.manager === "a")!;
  const b = rows.find((r) => r.manager === "b")!;
  it("aggregates by manager across team ids", () => {
    expect(a).toMatchObject({ display_name: "Alpha", seasons: 3, wins: 2, losses: 2, ties: 2, rings: 1 });
    expect(a.win_pct).toBeCloseTo(0.5);
  });
  it("computes gross and net with fees from 2020", () => {
    expect(b).toMatchObject({ gross_earnings: 50, entry_fees_paid: 65, net_profit: -15, rings: 1 });
    expect(a).toMatchObject({ gross_earnings: 0, entry_fees_paid: 65, net_profit: -65 });
  });
  it("does not count an in-progress season as a ring", () => {
    expect(b.rings).toBe(1);
  });
});

describe("headToHead", () => {
  it("includes regular season and playoff games, flagged", () => {
    const h = headToHead([s2019, s2020], "a", "b");
    expect(h).toMatchObject({ a_wins: 2, b_wins: 1, ties: 1, a_pf: 390.5, b_pf: 360 });
    expect(h.games.filter((g) => g.playoff)).toHaveLength(1);
  });
});

describe("trophy case and shame", () => {
  it("lists champions newest first with losers champions", () => {
    expect(trophyCase([s2019, s2020, s2026], brackets)).toEqual([
      { year: 2020, champion: "b", team_name: "Team b", losers_champion: "a" },
      { year: 2019, champion: "a", team_name: "Team a", losers_champion: null },
    ]);
  });
  it("reigning champion is the latest final season", () => {
    expect(reigningChampion([s2019, s2020, s2026])?.champion).toBe("b");
  });
  it("hall of shame uses last_place of final seasons", () => {
    expect(hallOfShame([s2019, s2020, s2026]).map((e) => [e.year, e.manager])).toEqual([
      [2020, "a"],
      [2019, "b"],
    ]);
  });
});

describe("currentSeasonHigh", () => {
  it("finds the top single-week score of the current year", () => {
    expect(currentSeasonHigh([s2019, s2026], 2026, 40)).toMatchObject({
      week: 2,
      manager: "a",
      opponent: "b",
      score: 141.2,
      prize: 40,
      tied_with: [],
    });
  });
  it("returns null when the year has no season", () => {
    expect(currentSeasonHigh([s2019], 2026, 40)).toBeNull();
  });
});

describe("format", () => {
  it("formats values", () => {
    expect(formatMoney(-15)).toBe("-$15");
    expect(formatMoney(1200)).toBe("$1,200");
    expect(formatPct(0.625)).toBe(".625");
    expect(formatRecord(10, 4)).toBe("10-4");
    expect(formatRecord(8.5, 5.5, 0)).toBe("8.5-5.5");
    expect(formatShift(2)).toBe("+2");
    expect(formatShift(-3)).toBe("-3");
    expect([1, 2, 3, 4, 11, 12, 13, 21, 22].map(ordinal)).toEqual([
      "1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd",
    ]);
  });
});

describe("scoreboard", () => {
  const side = { team_id: 1, manager: "a", team_name: "A", score: 1 };
  const board = (over: Partial<ScoreboardFile> = {}): ScoreboardFile => ({
    meta: { generated_at: "2026-12-01T20:58:11Z", is_mock: false, current_year: 2026, source: "espn" },
    season: 2026,
    week: 13,
    matchups: [{ home: side, away: { ...side, team_id: 2 }, status: "in_progress", is_playoff: false }],
    ...over,
  });
  const season = (status: "final" | "in_progress") => ({ year: 2026, status }) as Season;
  it("shows only an in-progress current season with matchups", () => {
    expect(visibleScoreboard(board(), [season("in_progress")], 2026)).not.toBeNull();
    expect(visibleScoreboard(board(), [season("final")], 2026)).toBeNull();
    expect(visibleScoreboard(board({ week: null, matchups: [] }), [season("in_progress")], 2026)).toBeNull();
    expect(visibleScoreboard(board({ season: 2025 }), [season("in_progress")], 2026)).toBeNull();
    expect(visibleScoreboard(board(), [], 2026)).toBeNull();
  });
  it("formats timestamps in US Central for both CST and CDT", () => {
    expect(formatCentral("2026-12-01T20:58:11Z")).toContain("2:58 PM CST");
    expect(formatCentral("2026-09-14T01:00:00Z")).toContain("8:00 PM CDT");
  });
  it("formats the refresh time as month, day and Central time", () => {
    expect(formatUpdated("2026-12-08T14:43:07Z")).toBe("Dec 8, 8:43 AM CST");
    expect(formatUpdated("2026-09-14T01:00:00Z")).toBe("Sep 13, 8:00 PM CDT");
  });
});
