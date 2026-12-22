import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import LineupPage from "@/app/lineup-efficiency/page";
import LineupAllTimePage from "@/app/lineup-efficiency/all-time/page";
import { LineupAllTimeView, LineupSeasonPanel, type LineupSeasonView } from "./LineupView";
import { NAV_SECTIONS } from "./Nav";

let query = "";
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(query),
  usePathname: () => "/lineup-efficiency",
  useRouter: () => ({ replace: () => {} }),
}));

const html = (el: React.ReactElement) => renderToStaticMarkup(el);

const season = (year: number, available: boolean): LineupSeasonView => ({
  year,
  status: "final",
  available,
  reason: available ? null : "ESPN's data for this season lists starters only.",
  mismatch: 0,
  unknown_players: 3,
  teams: available
    ? [{ id: year + "-1", name: "Ann", team_name: "A FC", weeks: 2, actual: 200, optimal: 220, bench_left: 20, efficiency: 90.91, perfect_weeks: 1 }]
    : [],
  blunders: available
    ? [{ id: year + "-b", week: 1, name: "Ann", team_name: "A FC", bench_left: 20, actual: 100, optimal: 120, top_bench: "Pat Q (QB), 30.0 pts" }]
    : [],
  best: available ? ["Ann"] : [],
  worst: available ? ["Ann"] : [],
  playoffs: {
    available: false,
    reason: "No playoff game has been played yet.",
    mismatch: 0,
    unknown_players: 0,
    teams: [],
    blunders: [],
    best: [],
    worst: [],
  },
});
const withPlayoffs = (s: LineupSeasonView): LineupSeasonView => ({
  ...s,
  playoffs: {
    available: true,
    reason: null,
    mismatch: 0,
    unknown_players: 0,
    teams: [{ id: s.year + "-2", name: "Bo", team_name: "B FC", weeks: 3, actual: 300, optimal: 360, bench_left: 60, efficiency: 83.33, perfect_weeks: 0 }],
    blunders: [{ id: s.year + "-pb", week: 16, name: "Bo", team_name: "B FC", bench_left: 41.5, actual: 90, optimal: 131.5, top_bench: "Kim R (WR), 44.0 pts" }],
    best: ["Bo"],
    worst: ["Bo"],
  },
});

describe("LineupSeasonPanel", () => {
  it("shows the latest season with setters, a captioned table and the weekly blunders", () => {
    query = "";
    const out = html(<LineupSeasonPanel seasons={[season(2024, true), season(2025, true)]} />);
    expect(out).toMatch(/<h3[^>]*>2025 lineup efficiency by team<\/h3>/);
    expect(out).toContain("Best lineup setter");
    expect(out).toContain("Worst lineup setter");
    expect(out).toMatch(/<h3[^>]*>Biggest bench blunder each week<\/h3>/);
    expect(out).toContain("Pat Q (QB), 30.0 pts");
    expect(out).toContain("<caption");
    expect(out).toContain("minimum");
  });
  it("shows the playoffs as a separate section, or not available with the reason", () => {
    query = "";
    const none = html(<LineupSeasonPanel seasons={[season(2025, true)]} />);
    expect(none).toMatch(/<h2[^>]*>Regular season<\/h2>/);
    expect(none).toMatch(/<h2[^>]*>Playoffs<\/h2>/);
    expect(none).toContain("Not available. No playoff game has been played yet.");
    const out = html(<LineupSeasonPanel seasons={[withPlayoffs(season(2025, true))]} />);
    expect(out).toMatch(/<h3[^>]*>2025 playoff lineup efficiency by team<\/h3>/);
    expect(out).toMatch(/<h3[^>]*>Biggest playoff bench blunder each week<\/h3>/);
    expect(out).toContain("Best playoff lineup setter");
    expect(out).toContain("Worst playoff lineup setter");
    expect(out).toContain("Kim R (WR), 44.0 pts");
    expect(out).toContain("second week of a 5th/6th place pair");
    // the regular-season table still holds only the regular-season team
    const regular = out.slice(0, out.indexOf("lineup-playoff-heading"));
    expect(regular).toContain("A FC");
    expect(regular).not.toContain("B FC");
  });
  it("lists a not-available season with its reason instead of tables", () => {
    query = "season=2016";
    const out = html(<LineupSeasonPanel seasons={[season(2016, false), season(2025, true)]} />);
    expect(out).toContain("Seasons without lineup data");
    expect(out).toContain("2016");
    expect(out).toContain("starters only");
    expect(out).not.toContain("lineup efficiency by team");
  });
});

describe("LineupAllTimeView", () => {
  it("renders the all-time table, biggest blunder and unavailable seasons", () => {
    const rows = [
      { id: "ann", name: "Ann", seasons: 2, weeks: 28, bench_left: 120.5, efficiency: 91.2, perfect_weeks: 3, best: "2024 (93.0%)", worst: "2025 (89.0%)" },
    ];
    const biggest = { year: 2024, id: "x", week: 5, name: "Ann", team_name: "A FC", bench_left: 82.5, actual: 100, optimal: 182.5, top_bench: null };
    const out = html(<LineupAllTimeView rows={rows} biggest={biggest} notAvailable={[{ year: 2016, reason: "No bench rows." }]} minSeasons={3} />);
    expect(out).toContain("Biggest bench blunder ever");
    expect(out).toContain("82.5 pts");
    expect(out).toContain("All-time lineup efficiency by manager");
    expect(out).toContain("No bench rows.");
    expect(out).toContain("Managers with fewer than 3 seasons are not included.");
    expect(out).toContain("Worst playoff bench blunder ever");
    expect(out).toContain("Not available: no playoff lineup data yet.");
    const po = html(
      <LineupAllTimeView rows={rows} biggest={biggest} playoffRows={[{ ...rows[0], efficiency: 80.1 }]}
        playoffBiggest={{ ...biggest, bench_left: 79.65, week: 16 }} notAvailable={[]} minSeasons={3} />,
    );
    expect(po).toContain("All-time playoff lineup efficiency by manager");
    expect(po).toContain("79.7 pts");
    expect(po).toContain("80.1");
  });
});

describe("pages and nav", () => {
  it("renders both pages from real data with one h1 and the not-available seasons", () => {
    query = "season=2016";
    const now = html(<LineupPage />);
    expect(now.match(/<h1/g)?.length).toBe(1);
    expect(now).toContain("starters only");
    const all = html(<LineupAllTimePage />);
    expect(all.match(/<h1/g)?.length).toBe(1);
    expect(all).toContain("All-time playoff lineup efficiency by manager");
    expect(all).toContain("Worst playoff bench blunder ever");
    query = "season=2024";
    const s2024 = html(<LineupPage />);
    expect(s2024).toContain("2024 playoff lineup efficiency by team");
    expect(all).toContain("Seasons without lineup data");
    expect(all).toContain("2016");
    expect(all).toContain("2017");
  });
  it("puts lineup efficiency under This Season and its all-time view under History", () => {
    const hrefs = (id: string) => NAV_SECTIONS.find((s) => s.id === id)!.tabs.map((t) => t.href);
    expect(hrefs("season")).toContain("/lineup-efficiency");
    expect(hrefs("history")).toContain("/lineup-efficiency/all-time");
    expect(hrefs("draft")).not.toContain("/lineup-efficiency");
  });
});
