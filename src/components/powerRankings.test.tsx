import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import HomePage from "@/app/page";
import PowerRankingsPage from "@/app/power-rankings/page";
import lastRefresh from "@/data/last_refresh.json";
import { getPowerRankingsFile, getPredictionsFile } from "@/lib/data";
import { formatUpdated } from "@/lib/format";
import {
  formatOdds,
  seasonPlayoffPowerHistory,
  seasonPowerHistory,
  seasonPredictionsHistory,
  visiblePlayoffRankings,
  visiblePowerRankings,
  visiblePredictions,
} from "@/lib/selectors";
import type { PlayoffPowerRankings, PowerRankingsFile, PredictionsFile } from "@/lib/types";
import { NAV_ITEMS } from "./Nav";
import { OddsChart } from "./OddsChart";
import {
  PlayoffFormulaCard,
  PlayoffRankingsList,
  PlayoffRankingsPending,
  PlayoffRankMovement,
  PowerRankingsSnippet,
  PredictionsSection,
  RankMovement,
  RankingsList,
} from "./PowerRankings";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/power-rankings",
  useRouter: () => ({ replace: () => {} }),
}));

const html = (el: React.ReactElement) => renderToStaticMarkup(el);
const UPDATED = "2026-12-08T14:43:07Z";
const meta = { generated_at: "2026-12-01T20:58:11Z", is_mock: false, current_year: 2026, source: "espn" };
const rankings = (): PowerRankingsFile => structuredClone(getPowerRankingsFile());
const predictions = (): PredictionsFile => structuredClone(getPredictionsFile());

describe("power rankings selectors", () => {
  it("hides rankings that are empty or not for the current season", () => {
    expect(visiblePowerRankings(rankings(), 2026)).not.toBeNull();
    expect(visiblePowerRankings(rankings(), 2027)).toBeNull();
    expect(visiblePowerRankings({ ...rankings(), week: null, rankings: [] }, 2026)).toBeNull();
  });
  it("shows predictions only for the current season with data", () => {
    expect(visiblePredictions(predictions(), 2026)).not.toBeNull();
    expect(visiblePredictions(predictions(), 2027)).toBeNull();
    expect(visiblePredictions({ ...predictions(), status: "none", teams: [], most_likely: null }, 2026)).toBeNull();
  });
  it("formats odds at the edges", () => {
    expect(formatOdds(0)).toBe("–");
    expect(formatOdds(0.004)).toBe("<1%");
    expect(formatOdds(0.5088)).toBe("51%");
    expect(formatOdds(0.9973)).toBe(">99%");
    expect(formatOdds(1)).toBe("100%");
  });
  it("returns a season's history sorted by week and nothing for other seasons", () => {
    const file = { meta, seasons: { "2026": [{ week: 13, teams: [] }, { week: 12, teams: [] }] }, playoff_seasons: {} };
    expect(seasonPowerHistory(file, 2026).map((h) => h.week)).toEqual([12, 13]);
    expect(seasonPowerHistory(file, 2027)).toEqual([]);
  });
});

describe("power rankings page", () => {
  it("is in the nav", () => {
    expect(NAV_ITEMS.some((n) => n.href === "/power-rankings" && n.label === "Power Rankings")).toBe(true);
  });
  it("renders rankings, movement, formula, odds, bracket, draft odds and model limits", () => {
    const out = html(<PowerRankingsPage />);
    expect(out).toMatch(/Power rankings after week|Final regular-season power rankings \(week/);
    const pr = getPowerRankingsFile();
    if (pr.regular_season_final) {
      expect(out).toContain("Frozen at the end of the regular season");
      expect(out).toContain(pr.playoffs.started ? "Playoff power rankings after week" : "Playoff power rankings appear after the first playoff week");
    }
    for (const text of [
      "ank movement",
      "How the score works",
      "all-play",
      "Playoff and title odds",
      predictions().remaining_games === 0 ? "Final regular-season seeds" : "Projected final standings",
      "Most likely bracket",
      "Next season draft pick odds",
      "injuries",
      "Championship",
      "Losers semifinal",
    ]) {
      expect(out).toContain(text);
    }
    // The page shows the committed last refresh, which every scheduled data refresh changes.
    const at = lastRefresh.fetched_at;
    expect(out).toContain(`updated <time dateTime="${at}">${formatUpdated(at)}</time>`);
    expect(out).toContain(`Updated <time dateTime="${at}">${formatUpdated(at)}</time>, after week`);
    expect(out).not.toContain("as of");
    expect(out).toContain('role="region"');
  });
  it("shows the change badge, or a dash when there is no earlier week", () => {
    const file = rankings();
    file.rankings[0].change = 2;
    file.rankings[1].change = null;
    const out = html(<RankingsList file={file} updatedAt={UPDATED} />);
    expect(out).toContain("moved up");
    expect(out).toContain("no earlier ranking");
    expect(out).toContain(file.rankings[0].reason);
  });
  it("shows week-by-week ranks from history", () => {
    const file = rankings();
    const week = file.week!;
    const history = [
      { week: week - 1, teams: file.rankings.map((r) => ({ team_id: r.team_id, manager: r.manager, rank: 13 - r.rank, score: 0 })) },
      { week, teams: file.rankings.map((r) => ({ team_id: r.team_id, manager: r.manager, rank: r.rank, score: r.score })) },
    ];
    const out = html(<RankMovement file={file} history={history} />);
    expect(out).toContain(`Wk ${week - 1}`);
    expect(out).toContain(`Wk ${week}`);
    expect(out).not.toContain("Movement shows up after");
  });
  it("shows final results instead of odds when the season is over", () => {
    const file: PredictionsFile = {
      ...predictions(),
      status: "final",
      teams: [],
      most_likely: null,
      final: [{ team_id: 1, manager: "josh-s", team_name: "X", wins: 9, losses: 5, ties: 0, points_for: 1, final_rank: 1, draft_choice: 12 }],
    };
    const out = html(<PredictionsSection file={file} updatedAt={UPDATED} />);
    expect(out).toContain("final results");
    expect(out).not.toContain("Playoff and title odds");
  });
});

describe("home snippet", () => {
  it("shows the top 3 and links to the page", () => {
    const out = html(<PowerRankingsSnippet file={rankings()} updatedAt={UPDATED} />);
    expect(out.match(/<li /g)?.length).toBe(3);
    expect(out).toContain('href="/power-rankings"');
  });
  it("is on the Trophy Room page", () => {
    const out = html(<HomePage />);
    expect(out).toMatch(/[Pp]ower rankings/);
    expect(out).toContain('href="/power-rankings"');
  });
});

describe("odds over time", () => {
  const entry = (week: number, a: number, b: number) => ({
    week,
    teams: [
      { team_id: 1, manager: "josh-s", playoff_odds: a, title_odds: a / 2 },
      { team_id: 2, manager: "aidan", playoff_odds: b, title_odds: b / 2 },
    ],
  });
  const names = { 1: "Josh", 2: "Aidan" };
  it("renders an accessible chart and a data table for two or more weeks", () => {
    const out = html(<OddsChart entries={[entry(3, 0.5, 0.2), entry(4, 0.75, 0.1)]} names={names} />);
    expect(out).toContain("Odds over time");
    expect(out).toMatch(/<svg[^>]*role="img"[^>]*aria-label="Line chart of playoff odds/);
    expect(out).toContain("<polyline");
    expect(out).toContain('aria-pressed="true"');
    expect(out).toContain('type="checkbox"');
    expect(out).toContain("<table");
    expect(out).toContain("Wk 3");
    expect(out).toContain("75%");
    expect(out).toContain("10%");
  });
  it("shows only the table and a note with one week", () => {
    const out = html(<OddsChart entries={[entry(3, 0.5, 0.2)]} names={names} />);
    expect(out).not.toContain("<svg");
    expect(out).toContain("<table");
    expect(out).toContain("History starts with week 3");
  });
  it("is on the Power Rankings page and selects the current season's entries", () => {
    expect(html(<PowerRankingsPage />)).toContain("Odds over time");
    const file = { meta, seasons: { "2026": [entry(5, 0, 0), entry(4, 0, 0)] } };
    expect(seasonPredictionsHistory(file, 2026).map((e) => e.week)).toEqual([4, 5]);
    expect(seasonPredictionsHistory(file, 2027)).toEqual([]);
  });
});

/** A week-16 playoff state built from the committed regular-season rows: 8 teams left, 4 eliminated. */
function playoffFixture(): PowerRankingsFile {
  const file = rankings();
  const rows = file.rankings;
  const field = rows.slice(0, 8).map((r, i) => ({
    ...r, rank: i + 1, previous_rank: i === 0 ? 2 : i === 1 ? 1 : i + 1, change: i === 0 ? 1 : i === 1 ? -1 : 0,
    points_per_game: 120 + i, games: 16, reason: `playoff reason ${i + 1}`,
  }));
  const eliminated = rows.slice(8).map((r, i) => ({
    team_id: r.team_id, manager: r.manager, team_name: r.team_name, finish: [5, 6, 11, 12][i], eliminated_week: 16,
    record: r.record, points_for: r.points_for, points_per_game: 100,
  }));
  const playoffs: PlayoffPowerRankings = {
    started: true, complete: false, week: 16, round: 2, next_week: 17, formula: file.formula,
    rankings: field, eliminated,
  };
  return { ...file, season: 2026, regular_season_final: true, playoffs };
}

describe("playoff power rankings", () => {
  it("ranks only the teams still playing and lists the eliminated with their finish", () => {
    const file = playoffFixture();
    const out = html(<PlayoffRankingsList file={file.playoffs} season={2026} updatedAt={UPDATED} />);
    expect(out).toContain("Playoff power rankings after week 16");
    expect(out).toContain("After playoff round 2. Only the 8 teams still playing are ranked; the next update follows week 17");
    expect(out.match(/aria-label="Playoff power rankings"[\s\S]*?<\/ol>/)![0].match(/<li /g)?.length).toBe(8);
    expect(out).toContain("Points per game");
    expect(out).toContain("<caption");
    expect(out).toContain("Eliminated");
    expect(out).toContain(">5th<");
    expect(out).toContain(">12th<");
    expect(out).toContain("moved up");
  });
  it("lists every team by finish once the playoffs are over", () => {
    const file = playoffFixture();
    const done = { ...file.playoffs, complete: true, next_week: null, rankings: [] };
    const out = html(<PlayoffRankingsList file={done} season={2026} updatedAt={UPDATED} />);
    expect(out).toContain("Playoffs over (week 16)");
    expect(out).toContain("Final places");
    expect(out).not.toContain('aria-label="Playoff power rankings"');
  });
  it("shows a pending note before the first playoff week is complete", () => {
    const file = playoffFixture();
    const pending = { ...file.playoffs, started: false, week: null, round: null, next_week: 15, rankings: [], eliminated: [] };
    const out = html(<PlayoffRankingsPending file={pending} />);
    expect(out).toContain("after the first playoff week (week 15) is complete");
  });
  it("draws the playoff rank history as its own table with an out column", () => {
    const file = playoffFixture();
    const history = [
      { week: 15, teams: file.rankings.map((r) => ({ team_id: r.team_id, manager: r.manager, rank: r.rank, score: 0 })) },
      { week: 16, teams: file.playoffs.rankings.map((r) => ({ team_id: r.team_id, manager: r.manager, rank: r.rank, score: 0 })) },
    ];
    const out = html(<PlayoffRankMovement file={file.playoffs} history={history} />);
    expect(out).toContain("Playoff rank movement");
    expect(out).toContain("Playoff power rank by week");
    expect(out).toContain("Wk 15");
    expect(out).toContain("Wk 16");
    expect(out).toContain("wk 16");
    expect(html(<PlayoffRankMovement file={file.playoffs} history={[]} />)).toBe("");
  });
  it("documents the method", () => {
    const out = html(<PlayoffFormulaCard file={playoffFixture().playoffs} />);
    for (const t of ["points per game", "bye", "every other team that played that week", "last 3 played weeks", "second week of a 5th/6th place pair"]) {
      expect(out).toContain(t);
    }
  });
  it("labels the regular-season ranking as final and frozen", () => {
    const out = html(<RankingsList file={playoffFixture()} updatedAt={UPDATED} />);
    expect(out).toContain("Final regular-season power rankings");
    expect(out).toContain("Frozen at the end of the regular season");
  });
  it("puts the playoff top 3 on the home snippet during the playoffs", () => {
    const file = playoffFixture();
    const out = html(<PowerRankingsSnippet file={file} updatedAt={UPDATED} />);
    expect(out).toContain("Playoff power rankings");
    expect(out).toContain("after week 16");
    expect(out).toContain("playoff reason 1");
    expect(out).toContain('aria-label="Top 3 playoff power rankings"');
    expect(out.match(/<li /g)?.length).toBe(3);
    const regular = html(<PowerRankingsSnippet file={{ ...file, playoffs: { ...file.playoffs, started: false, rankings: [] } }} updatedAt={UPDATED} />);
    expect(regular).toContain("Final regular-season power rankings");
  });
  it("selects the playoff section and its history", () => {
    const file = playoffFixture();
    expect(visiblePlayoffRankings(file, 2026)).toBe(file.playoffs);
    expect(visiblePlayoffRankings(file, 2027)).toBeNull();
    expect(visiblePlayoffRankings({ ...file, regular_season_final: false, playoffs: { ...file.playoffs, started: false } }, 2026)).toBeNull();
    const hist = { meta, seasons: {}, playoff_seasons: { "2026": [{ week: 16, teams: [] }, { week: 15, teams: [] }] } };
    expect(seasonPlayoffPowerHistory(hist, 2026).map((h) => h.week)).toEqual([15, 16]);
    expect(seasonPlayoffPowerHistory(hist, 2025)).toEqual([]);
  });
  it("labels the bracket simulation as playoff predictions once the regular season is over", () => {
    const file = predictions();
    if (file.status !== "in_progress" || !file.most_likely) return;
    const out = html(<PredictionsSection file={{ ...file, remaining_games: 0 }} updatedAt={UPDATED} />);
    expect(out).toContain("Playoff predictions");
    expect(out).toContain("separate from the playoff power rankings");
    expect(out).toContain("Final regular-season seeds");
  });
});
