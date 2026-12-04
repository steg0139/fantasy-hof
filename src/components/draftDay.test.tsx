import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import DraftDayPage from "@/app/draft-day/page";
import { DraftDayView, type DraftBoardSeasonView, type DraftDayViewData } from "./DraftDayView";
import { NAV_SECTIONS } from "./Nav";
import { getDraftBoardFile } from "@/lib/data";
import { draftDayView } from "@/lib/views";

let query = "";
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(query),
  usePathname: () => "/draft-day",
  useRouter: () => ({ replace: () => {} }),
}));

const html = (el: React.ReactElement) => renderToStaticMarkup(el);
const season = (year: number, available: boolean, auction = false): DraftBoardSeasonView => ({
  year,
  available,
  reason: available ? null : "No draft picks are in ESPN's data for this season.",
  draft_type: available ? (auction ? "auction" : "snake") : null,
  pick_count: available ? 2 : 0,
  missing_names: available ? 1 : 0,
  unknown_positions: available ? 1 : 0,
  picks: available
    ? [
        { id: `${year}-1`, overall: 1, round: 1, manager: "Ann", team_name: "A FC", player: "Real QB", position: "QB", price: 40 },
        { id: `${year}-2`, overall: 2, round: 1, manager: "Bo", team_name: "B FC", player: "Unknown player (ESPN id 7)", position: "Unknown", price: null },
      ]
    : [],
  early: available ? [{ id: `${year}-ann`, manager: "Ann", QB: 1, RB: 0, WR: 0, TE: 0, K: 0, DST: 0 }] : [],
});
const data = (over: Partial<DraftDayViewData> = {}): DraftDayViewData => ({
  next_year: 2027,
  next_order: [
    { choice: 1, manager: "Ann", confirmed: true },
    { choice: 2, manager: "Bo", confirmed: false },
  ],
  seasons: [season(2016, false), season(2025, true), season(2026, true)],
  tendencies: [{ id: "ann", manager: "Ann", QB: 2, RB: 1, WR: 0, TE: 0, K: 0, DST: 0, avg_QB: 12.5, avg_TE: null, avg_K: null, avg_DST: null, unknown: 3 }],
  minSeasons: 3,
  ...over,
});

describe("DraftDayView", () => {
  it("marks each pick as Confirmed or Computed in text and shows real headings", () => {
    query = "";
    const out = html(<DraftDayView data={data()} />);
    expect(out).toMatch(/<h2[^>]*>2027 draft order<\/h2>/);
    expect(out).toContain("Confirmed");
    expect(out).toContain("Computed");
    expect(out).toMatch(/<h2[^>]*>Draft boards<\/h2>/);
    expect(out).toMatch(/<h2[^>]*>Draft tendencies by manager<\/h2>/);
    expect(out).toContain("<caption");
  });
  it("shows the latest season board with the missing-names note and a steals and busts link", () => {
    query = "";
    const out = html(<DraftDayView data={data()} />);
    expect(out).toContain("2026 draft board");
    expect(out).toContain("Unknown player (ESPN id 7)");
    expect(out).toContain("1 of 2 picks are missing player names");
    expect(out).toContain('href="/draft-waivers?season=2026"');
    expect(out).toContain("Not available: 2016.");
  });
  it("says a season without a draft is not available instead of showing a board", () => {
    query = "season=2016";
    const out = html(<DraftDayView data={data()} />);
    expect(out).toContain("2016 draft board: not available.");
    expect(out).not.toContain("steals and busts");
  });
  it("shows the price column only for auction drafts", () => {
    query = "season=2025";
    expect(html(<DraftDayView data={data({ seasons: [season(2025, true, true)] })} />)).toContain("Price");
    expect(html(<DraftDayView data={data({ seasons: [season(2025, true, false)] })} />)).not.toContain("Price");
  });
  it("explains when the next order is not set and handles no data at all", () => {
    query = "";
    expect(html(<DraftDayView data={data({ next_year: null, next_order: [] })} />)).toContain("not set yet");
    expect(html(<DraftDayView data={data({ seasons: [], tendencies: [] })} />)).toContain("No draft data yet.");
  });
});

describe("Draft Day page", () => {
  it("renders from the real data with one h1 and every season's pick count matching the file", () => {
    query = "";
    const out = html(<DraftDayPage />);
    expect(out.match(/<h1/g)?.length).toBe(1);
    const view = draftDayView();
    const file = getDraftBoardFile();
    for (const s of view.seasons) {
      expect(s.picks.length).toBe(file.seasons[String(s.year)].pick_count);
    }
  });
  it("lists Draft Day under Draft & Waivers", () => {
    const tabs = NAV_SECTIONS.find((s) => s.id === "draft")!.tabs.map((t) => t.href);
    expect(tabs).toContain("/draft-day");
    expect(tabs).toContain("/draft-waivers");
  });
});
