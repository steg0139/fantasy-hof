import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import HomePage from "@/app/page";
import PowerRankingsPage from "@/app/power-rankings/page";
import lastRefresh from "@/data/last_refresh.json";
import { getPowerRankingsFile, getPredictionsFile } from "@/lib/data";
import { formatUpdated } from "@/lib/format";
import {
  formatOdds,
  seasonPowerHistory,
  seasonPredictionsHistory,
  visiblePowerRankings,
  visiblePredictions,
} from "@/lib/selectors";
import type { PowerRankingsFile, PredictionsFile } from "@/lib/types";
import { NAV_ITEMS } from "./Nav";
import { OddsChart } from "./OddsChart";
import { PowerRankingsSnippet, PredictionsSection, RankMovement, RankingsList } from "./PowerRankings";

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
    const file = { meta, seasons: { "2026": [{ week: 13, teams: [] }, { week: 12, teams: [] }] } };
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
    for (const text of [
      "Power rankings after week",
      "Rank movement",
      "How the score works",
      "all-play",
      "Playoff and title odds",
      "Projected final standings",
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
    expect(out).toContain("Power rankings");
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
