import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import AllTimePage from "@/app/all-time/page";
import HomePage from "@/app/page";
import BracketsPage from "@/app/brackets/page";
import DraftWaiversPage from "@/app/draft-waivers/page";
import RecordsPage from "@/app/records/page";
import StandingsPage from "@/app/standings/page";
import { ShiftBadge } from "./Badge";
import { BracketTree } from "./BracketTree";
import { DraftOrderCard, SeasonBracket } from "./BracketsView";
import { NAV_ITEMS } from "./Nav";
import { RecordBook } from "./RecordBook";
import { SortableTable } from "./SortableTable";
import { WaiverActivity, type WaiverSeasonView } from "./WaiverActivity";
import { bracketSeasonViews } from "@/lib/views";
import lastRefresh from "@/data/last_refresh.json";
import { formatUpdated } from "@/lib/format";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/standings",
  useRouter: () => ({ replace: () => {} }),
}));
const html = (el: React.ReactElement) => renderToStaticMarkup(el);

describe("pages", () => {
  it("renders the home page with the $40 prize and trophy case", () => {
    const out = html(<HomePage />);
    expect(out).toContain("Reigning champion");
    expect(out).toContain("$40 prize");
    expect(out).toContain("Hall of Shame");
  });
  it("lists each trophy case season under its own heading with a labeled Losers Bracket champ", () => {
    const out = html(<HomePage />);
    const caseHtml = out.slice(out.indexOf("Trophy case"), out.indexOf(">Hall of Shame</h2>"));
    expect(caseHtml).toMatch(/<h3[^>]*>2025<\/h3>/);
    expect(caseHtml).toContain("Champion: ");
    expect(caseHtml).toContain("Losers Bracket champ");
    expect(caseHtml.match(/<li /g)?.length).toBe(caseHtml.match(/<h3/g)?.length);
  });
  it("renders this week's matchups with week number and Central timestamp", () => {
    const out = html(<HomePage />);
    expect(out).toContain("This week&#x27;s matchups");
    // The committed last refresh changes with every scheduled data refresh.
    const at = lastRefresh.fetched_at;
    expect(out).toMatch(new RegExp(`Week \\d+ · Updated <time dateTime="${at}">${formatUpdated(at)}</time>`));
  });
  it("renders all-time table including Elliut Fonseca and the H2H comparator", () => {
    const out = html(<AllTimePage />);
    expect(out).toContain("Elliut Fonseca");
    expect(out).toContain("Head-to-head");
  });
  it("renders the record book in percent view with the scoring eras panel", () => {
    const out = html(<RecordsPage />);
    expect(out).toContain("Highest single week");
    expect(out).toContain("%");
    expect(out).toContain("Scoring eras");
    expect(out).toContain("Points per reception");
    expect(out).toContain('aria-pressed="true"');
  });
  it("lists the highest week first in the raw view", () => {
    const item = (value: string) => ({ key: value, value, who: "x", detail: "d" });
    const data = { highest_week: [item("300.8"), item("290.1")], lowest_week: [], biggest_blowout: [], highest_season_pf: [] };
    const pct = { ...data, highest_week: [item("173.4")] };
    const out = html(<RecordBook percent={pct} raw={data} closest={[]} initialMode="raw" />);
    expect(out.indexOf("300.8")).toBeGreaterThan(-1);
    expect(out.indexOf("300.8")).toBeLessThan(out.indexOf("290.1"));
    expect(out).not.toContain("173.4");
  });
  it("renders standings with the playoff cutoff note", () => {
    const out = html(<StandingsPage />);
    expect(out).toContain("Standings");
    expect(out).toContain("Playoff cutoff");
  });
  it("links Standings from the nav and the brackets page", () => {
    expect(NAV_ITEMS.some((n) => n.href === "/standings" && n.label === "Standings")).toBe(true);
    expect(html(<BracketsPage />)).toContain('href="/standings"');
  });
});

describe("brackets", () => {
  const views = bracketSeasonViews();
  it("shows No bracket data for a null tree", () => {
    expect(html(<BracketTree tree={null} labels={{}} title="x" />)).toContain("No bracket data");
  });
  it("renders single8 and dual6 seasons with byes only in the dual format", () => {
    const single = views.find((v) => v.format === "single8")!;
    const dual = views.find((v) => v.format === "dual6")!;
    expect(html(<SeasonBracket season={single} />)).not.toContain("BYE");
    const dualOut = html(<SeasonBracket season={dual} />);
    expect(dualOut).toContain("BYE");
    expect(dualOut).toContain("Losers Bracket");
  });
  it("shows the Winners 5th place game and the rule-based Losers Bracket for 2024 and 2025", () => {
    for (const year of [2024, 2025]) {
      const season = views.find((v) => v.year === year)!;
      const out = html(<SeasonBracket season={season} />);
      expect(out).toContain("5th place game");
      expect(out).toContain("Decides 5th and 6th overall");
      expect(out).toContain("Decides 11th and 12th overall");
      expect(out).toContain("3rd place game");
      expect(out).toContain("Decides 9th and 10th overall");
      expect(out).toContain("Bye · advances to round 2");
      expect(out).toContain("(7th overall)");
      expect(out).not.toContain("No matching ESPN game");
    }
  });
  it("labels bye cards, placement games and missing ESPN games", () => {
    const side = (seed: number, id: number, score: number | null) => ({ seed, team_id: id, score });
    const tree = {
      seeds: [
        { seed: 7, team_id: 1, bye: true },
        { seed: 9, team_id: 2 },
        { seed: 12, team_id: 3 },
      ],
      rounds: [
        {
          round: 1,
          name: "Round 1",
          matchups: [
            { id: "L-R1-BYE7", top: side(7, 1, null), bottom: null, winner_team_id: null, bye: true },
            { id: "L-R1-9v12", top: side(9, 2, 100), bottom: side(12, 3, 90), winner_team_id: 2 },
          ],
        },
      ],
      placement_games: [
        {
          id: "L-PLACE-5",
          top: side(9, 2, null),
          bottom: side(12, 3, null),
          winner_team_id: null,
          label: "5th place game",
          overall_places: [11, 12],
          no_espn_game: true,
        },
      ],
      notes: ["no matching ESPN game: Losers Bracket 5th place game (seed 9 v seed 12, week 17)"],
      placements: [{ place: 1, team_id: 1, manager: "alpha", overall_place: 7 }],
    };
    const labels = { 1: { name: "A", manager: "Alpha" }, 2: { name: "B", manager: "Bravo" }, 3: { name: "C", manager: "Cy" } };
    const out = html(<BracketTree tree={tree} labels={labels} title="t" />);
    expect(out).toContain("Bye · advances to round 2");
    expect(out).toContain('aria-label="Seed 7, Alpha, bye to the next round"');
    expect(out).toContain("5th place game");
    expect(out).toContain("Decides 11th and 12th overall");
    expect(out).toContain("No matching ESPN game");
    expect(out).toContain("no matching ESPN game: Losers Bracket 5th place game");
    expect(out).toContain("(7th overall)");
  });
  it("shows game stakes for 2026 and none before 2026", () => {
    const out2026 = html(<SeasonBracket season={views.find((v) => v.year === 2026)!} />);
    expect(out2026).toContain("Winner $175</span>");
    expect(out2026).toContain("Loser $125</span>");
    expect(out2026).toContain("Winner $60</span>");
    expect(out2026).toContain("Winner pick #7</span>");
    expect(out2026).toContain("Loser pick #8</span>");
    expect(out2026).toContain("Winner pick #1</span>");
    expect(out2026).toContain("Winner: Championship ($175 / $125)</span>");
    expect(out2026).toContain("Loser: 3rd place game ($60 / $0)</span>");
    expect(out2026).toContain("Winner: Semifinal (picks #1-#4)</span>");
    expect(out2026).toContain("Loser: 5th place game (pick #5 / #6)</span>");
    for (const year of [2018, 2023, 2024, 2025]) {
      const season = views.find((v) => v.year === year);
      if (!season) continue;
      const out = html(<SeasonBracket season={season} />);
      expect(out).not.toContain("Winner $");
      expect(out).not.toContain("Winner pick");
      expect(out).not.toContain("Winner: ");
    }
  });
  it("renders an in-progress Winners Bracket with byes, TBD slots, live scores and every game", () => {
    const side = (seed: number, id: number, score: number | null = null) => ({ seed, team_id: id, score });
    const tbd = (id: string, week: number, top: ReturnType<typeof side> | null = null) => ({
      id, top, bottom: null, winner_team_id: null, week, no_espn_game: false,
    });
    const tree = {
      seeds: [1, 2, 3, 4, 5, 6].map((s) => ({ seed: s, team_id: s, bye: s <= 2 })),
      rounds: [
        {
          round: 1,
          name: "Quarterfinal",
          matchups: [
            { id: "W-R1-BYE1", top: side(1, 1), bottom: null, winner_team_id: null, bye: true, week: null },
            { id: "W-R1-M1", top: side(3, 3, 61.5), bottom: side(6, 6, 48.3), winner_team_id: null, week: 15 },
            { id: "W-R1-M2", top: side(4, 4), bottom: side(5, 5), winner_team_id: null, week: 15 },
            { id: "W-R1-BYE2", top: side(2, 2), bottom: null, winner_team_id: null, bye: true, week: null },
          ],
        },
        { round: 2, name: "Semifinal", matchups: [tbd("W-R2-M1", 16, side(1, 1)), tbd("W-R2-M2", 16, side(2, 2))] },
        { round: 3, name: "Final", matchups: [tbd("W-R3-M1", 17)] },
      ],
      placement_games: [
        { ...tbd("W-PLACE-3", 17), label: "3rd place game", overall_places: [3, 4] },
        { ...tbd("W-PLACE-5", 16), label: "5th place game", overall_places: [5, 6] },
      ],
      notes: [],
      placements: [],
    };
    const labels = Object.fromEntries(
      [1, 2, 3, 4, 5, 6].map((i) => [i, { name: `Team ${i}`, manager: `Manager ${i}` }]),
    );
    const out = html(<BracketTree tree={tree} labels={labels} title="2026 Winners" />);
    for (const name of ["Quarterfinal", "Semifinal", "Final", "3rd place game", "5th place game"]) {
      expect(out).toContain(name);
    }
    expect(out).toContain('aria-label="Seed 1, Manager 1, bye to the next round"');
    expect(out).toContain('aria-label="Seed 2, Manager 2, bye to the next round"');
    for (const i of [3, 4, 5, 6]) expect(out).toContain(`Manager ${i}`);
    expect(out).toContain("61.5");
    expect(out).toContain("48.3");
    expect(out).toContain("–");
    expect(out.match(/TBD/g)?.length).toBe(8);
    expect(out).toContain("Decides 3rd and 4th overall");
    expect(out).toContain("Decides 5th and 6th overall");
  });
  it("says the draft order is set after the playoffs while a season is in progress", () => {
    const base = views.find((v) => v.format === "dual6" && v.year >= 2026)!;
    const out = html(<DraftOrderCard season={{ ...base, status: "in_progress", draft_order: null }} />);
    expect(out).toContain("2027 draft order");
    expect(out).toContain("Set after the playoffs");
    expect(out).toContain('href="/power-rankings"');
  });
  it("handles a season with no bracket", () => {
    const none = views.find((v) => v.format === "none");
    if (none) expect(html(<SeasonBracket season={none} />)).toContain("No bracket data");
  });
  it("shows draft order only from 2024, random before", () => {
    const base = views.find((v) => v.format === "dual6")!;
    const early = { ...base, year: 2023 };
    expect(html(<DraftOrderCard season={early} />)).toContain("Random draft order");
    const late = views.find((v) => v.format === "dual6" && v.year >= 2024 && v.draft_order)!;
    expect(html(<DraftOrderCard season={late} />)).toContain("#12");
  });
  it("shows null draft slots as TBD", () => {
    // Real data may have every slot filled, so blank one slot of a real draft order.
    const base = views.find((v) => v.year >= 2024 && v.draft_order)!;
    const withTbd = { ...base, draft_order: base.draft_order!.map((d, i) => (i === 0 ? { ...d, manager: "TBD" } : d)) };
    expect(html(<DraftOrderCard season={withTbd!} />)).toContain("TBD");
  });
});

describe("shared components", () => {
  it("renders rank shifts with arrows and signs", () => {
    expect(html(<ShiftBadge change={2} />)).toContain("▲");
    expect(html(<ShiftBadge change={2} />)).toContain("+2");
    expect(html(<ShiftBadge change={-3} />)).toContain("▼");
    expect(html(<ShiftBadge change={0} />)).toContain("●");
  });
  it("renders a sortable table with aria-sort and handles empty rows", () => {
    const cols = [{ key: "n", label: "Name" }, { key: "v", label: "Value", format: "int" as const }];
    const out = html(
      <SortableTable caption="t" columns={cols} rows={[{ n: "A", v: 1 }]} rowKey="n" defaultSort={{ key: "v", dir: "desc" }} />,
    );
    expect(out).toContain('aria-sort="descending"');
    expect(html(<SortableTable caption="t" columns={cols} rows={[]} rowKey="n" />)).toContain("No rows");
  });
});

describe("waiver wire activity", () => {
  const season = (year: number, extra: Partial<WaiverSeasonView> = {}): WaiverSeasonView => ({
    year,
    status: "final",
    available: true,
    reason: null,
    leaders: ["Ann"],
    leader_total: 9,
    total_moves: 14,
    rows: [
      { manager: "Ann", claims: 4, free_agent_adds: 5, total: 9, leader: true },
      { manager: "Bo", claims: 2, free_agent_adds: 3, total: 5, leader: false },
    ],
    ...extra,
  });
  const allTime = [
    { manager: "Ann", total: 9, claims: 4, free_agent_adds: 5, seasons_counted: 1, seasons_led: 1, record: "9 (2025)", record_total: 9 },
  ];
  const view = (seasons: WaiverSeasonView[]) => ({ seasons, allTime, asOf: "2026-12-08T14:43:07Z", currentYear: 2026, minSeasons: 3 });

  it("states the definition, highlights the leader and shows claims, FA adds and total", () => {
    const out = html(<WaiverActivity view={view([season(2025)])} />);
    expect(out).toContain("Waiver wire activity");
    expect(out).toContain("successful player pickup");
    expect(out).toContain("failed or cancelled claims do not");
    expect(out).toMatch(/>Claims</);
    expect(out).toMatch(/>FA adds</);
    expect(out).toMatch(/>Total</);
    expect(out).toContain(">Leader<");
    expect(out).toContain("bg-amber-400/10");
  });

  it("shows tied leaders and a running total with an as-of time for the in-progress season", () => {
    const tied = season(2026, {
      status: "in_progress",
      leaders: ["Ann", "Bo"],
      leader_total: 2,
      rows: [
        { manager: "Ann", claims: 1, free_agent_adds: 1, total: 2, leader: true },
        { manager: "Bo", claims: 0, free_agent_adds: 2, total: 2, leader: true },
      ],
    });
    const out = html(<WaiverActivity view={view([tied, season(2025)])} />);
    expect(out).toContain("Tied for most moves");
    expect(out).toContain("Tied leader");
    expect(out).toContain("Ann &amp; Bo (2)");
    expect(out).toMatch(/Running total[\s\S]*updated[\s\S]*Dec 8, 8:43 AM CST/);
    expect(out).toContain('dateTime="2026-12-08T14:43:07Z"');
  });

  it("marks seasons without ESPN data as not available instead of zeros", () => {
    const gone = season(2016, {
      available: false,
      reason: "ESPN returned no transaction records for any of the 16 weeks.",
      leaders: [],
      leader_total: null,
      total_moves: null,
      rows: [],
    });
    const out = html(<WaiverActivity view={view([gone])} />);
    expect(out).toContain("2016 (not available)");
    expect(out).toContain("Not available for 2016");
    expect(out).toContain("no transaction records for any of the 16 weeks");
  });

  it("renders the all-time tally as a sortable table with seasons led and the single-season record", () => {
    const out = html(<WaiverActivity view={view([season(2025)])} />);
    expect(out).toContain("All-time tally");
    expect(out).toContain('aria-sort="descending"');
    expect(out).toContain("Seasons led");
    expect(out).toContain("Managers with fewer than 3 seasons are not included.");
    expect(out).toContain("9 (2025)");
  });

  it("is on the Draft & Waivers page with real data", () => {
    const out = html(<DraftWaiversPage />);
    expect(out).toContain("Waiver wire activity");
    expect(out).toContain("All-time tally");
    expect(out).toContain("2016 (not available)");
  });
});
