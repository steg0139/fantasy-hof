import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import AwardsPage from "@/app/awards/page";
import LuckPage from "@/app/luck/page";
import HomePage from "@/app/page";
import { currentWeekAwards } from "@/lib/selectors";
import type { Season, WeeklyAwardsFile } from "@/lib/types";
import { AwardsView } from "./AwardsView";
import { LuckView } from "./LuckView";
import { NAV_SECTIONS } from "./Nav";

let query = "";
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(query),
  usePathname: () => "/awards",
  useRouter: () => ({ replace: () => {} }),
}));

const html = (el: React.ReactElement) => renderToStaticMarkup(el);
const row = (name: string, score: number) => ({
  name,
  team_name: `${name} FC`,
  opponent_name: "Zed",
  score,
  opponent_score: 90,
});
const awards = {
  high_score: [row("Ann", 150), row("Bo", 150)],
  low_score: [row("Cy", 50)],
  biggest_blowout: [],
  closest_game: [row("Di", 101)],
  most_points_in_loss: [row("Ed", 120)],
  fewest_points_in_win: [row("Flo", 80)],
};
const seasons = [
  { year: 2024, weeks: [{ week: 1, is_playoff: false, awards }, { week: 2, is_playoff: true, awards }] },
  { year: 2025, weeks: [{ week: 1, is_playoff: false, awards }] },
];

describe("AwardsView", () => {
  it("shows the latest season and week with six awards and every tied winner", () => {
    query = "";
    const out = html(<AwardsView seasons={seasons} />);
    expect(out).toContain("2025 week 1 awards");
    for (const label of ["High score", "Low score", "Biggest blowout", "Closest game", "Most points in a loss", "Fewest points in a win"]) {
      expect(out).toContain(label);
    }
    expect(out).toContain("Ann");
    expect(out).toContain("Bo");
    expect(out).toContain("No award this week.");
    expect(out).toMatch(/<h3[^>]*>High score<\/h3>/);
  });
  it("honors ?season= and ?week= and labels playoff weeks", () => {
    query = "season=2024&week=2";
    const out = html(<AwardsView seasons={seasons} />);
    expect(out).toContain("2024 week 2 (playoffs) awards");
    expect(out).toContain('aria-pressed="true"');
    expect(out).toContain('for="awards-week"');
  });
  it("falls back to the latest week for an unknown week", () => {
    query = "season=2024&week=99";
    expect(html(<AwardsView seasons={seasons} />)).toContain("2024 week 2");
  });
  it("shows an empty state without data", () => {
    expect(html(<AwardsView seasons={[]} />)).toContain("No weekly awards yet.");
  });
});

describe("LuckView", () => {
  const luckSeasons = [
    { year: 2024, rows: [{ id: "2024-1", name: "Ann", team_name: "A FC", games: 14, actual: 10, expected: 7.5, luck: 2.5 }] },
  ];
  const allTime = [{ id: "ann", name: "Ann", seasons: 1, actual: 10, expected: 7.5, luck: 2.5 }];
  const pick = { year: 2024, name: "Ann", team_name: "A FC", actual: 10, expected: 7.5, luck: 2.5 };
  it("renders the picks, a captioned season table and the all-time table", () => {
    query = "";
    const out = html(<LuckView seasons={luckSeasons} allTime={allTime} minSeasons={3} luckiest={pick} unluckiest={null} />);
    expect(out).toContain("Luckiest season ever");
    expect(out).toContain("+2.50");
    expect(out).toContain("No finished seasons yet.");
    expect(out).toContain("<caption");
    expect(out).toContain("All-time luck by manager");
    expect(out).toContain("Managers with fewer than 3 seasons are not included.");
    expect(out).toMatch(/<h2[^>]*>2024 luck by team<\/h2>/);
  });
});

describe("pages", () => {
  it("renders the luck page from real data with one h1", () => {
    query = "";
    const out = html(<LuckPage />);
    expect(out.match(/<h1/g)?.length).toBe(1);
    expect(out).toContain("Luckiest season ever");
  });
  it("renders the awards page from real data", () => {
    query = "";
    const out = html(<AwardsPage />);
    expect(out).toMatch(/<h1[^>]*>Weekly Awards<\/h1>/);
    expect(out).toContain("High score");
  });
  it("shows the current week awards card on the home page", () => {
    query = "";
    expect(html(<HomePage />)).toMatch(/Week \d+ awards/);
  });
  it("links both pages from the nav", () => {
    const hrefs = NAV_SECTIONS.flatMap((s) => s.tabs.map((t) => `${s.id}:${t.href}`));
    expect(hrefs).toContain("season:/awards");
    expect(hrefs).toContain("history:/luck");
  });
});

describe("currentWeekAwards", () => {
  const file = {
    seasons: { "2026": { weeks: [{ week: 1 }, { week: 2 }] } },
  } as unknown as WeeklyAwardsFile;
  const season = (status: string) => [{ year: 2026, status }] as unknown as Season[];
  it("returns the latest week of the in-progress season", () => {
    expect(currentWeekAwards(file, season("in_progress"), 2026)?.week).toBe(2);
  });
  it("is hidden when the season is final, missing or has no weeks", () => {
    expect(currentWeekAwards(file, season("final"), 2026)).toBeNull();
    expect(currentWeekAwards(file, [], 2026)).toBeNull();
    expect(currentWeekAwards({ seasons: {} } as unknown as WeeklyAwardsFile, season("in_progress"), 2026)).toBeNull();
  });
});
