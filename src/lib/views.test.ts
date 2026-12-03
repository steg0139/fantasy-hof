import { describe, expect, it } from "vitest";
import { getSeasons, getWaiverActivityFile } from "./data";
import { standingsSeasonViews, waiverActivityView } from "./views";

describe("standingsSeasonViews", () => {
  const views = standingsSeasonViews();
  it("has a view per season sorted by regular season rank", () => {
    expect(views.map((v) => v.year)).toEqual(getSeasons().map((s) => s.year));
    for (const v of views) {
      const ranks = v.rows.map((r) => r.rank);
      expect(ranks, String(v.year)).toEqual([...ranks].sort((a, b) => a - b));
    }
  });
  it("computes win pct with ties as half a win and a cutoff from the winners bracket", () => {
    const s = getSeasons()[0];
    const t = [...s.teams].sort((a, b) => a.regular_season_rank - b.regular_season_rank)[0];
    const row = views[0].rows[0];
    const pct = (t.wins + 0.5 * t.ties) / (t.wins + t.losses + t.ties);
    expect(row.win_pct).toBe(pct >= 1 ? pct.toFixed(3) : pct.toFixed(3).replace(/^0/, ""));
    expect(views[0].cutoff).toBe(s.teams.filter((x) => x.made_winners_bracket).length || null);
    expect(row.playoff_result).toMatch(/Champion|Runner-up|Third place|Made playoffs|Missed playoffs/);
  });
});

describe("waiver activity data", () => {
  const file = getWaiverActivityFile();
  const entries = Object.entries(file.seasons);

  it("has an entry for every season; unavailable seasons carry a reason and no zeros", () => {
    expect(entries.map(([y]) => Number(y)).sort()).toEqual(getSeasons().map((s) => s.year).sort());
    for (const [year, s] of entries) {
      if (s.available) {
        expect(s.reason, year).toBeNull();
        expect(s.teams.length, year).toBeGreaterThan(0);
      } else {
        expect(s.reason, year).toBeTruthy();
        expect(s.teams, year).toEqual([]);
        expect(s.total_moves, year).toBeNull();
      }
    }
  });

  it("totals are claims plus free-agent adds, sorted, and the leaders hold the top total", () => {
    for (const [year, s] of entries.filter(([, e]) => e.available)) {
      for (const t of s.teams) expect(t.total, `${year} ${t.manager}`).toBe(t.claims + t.free_agent_adds);
      const totals = s.teams.map((t) => t.total);
      expect(totals, year).toEqual([...totals].sort((a, b) => b - a));
      expect(s.total_moves, year).toBe(totals.reduce((a, b) => a + b, 0));
      expect(s.leader_total, year).toBe(totals[0] > 0 ? totals[0] : null);
      expect(s.leaders.sort(), year).toEqual(s.teams.filter((t) => t.total === totals[0] && totals[0] > 0).map((t) => t.manager).sort());
    }
  });

  it("all-time totals equal the sum of the available seasons", () => {
    for (const row of file.all_time) {
      const mine = entries.flatMap(([, s]) => (s.available ? s.teams.filter((t) => t.manager === row.manager) : []));
      expect(row.total, row.manager).toBe(mine.reduce((a, t) => a + t.total, 0));
      expect(row.claims, row.manager).toBe(mine.reduce((a, t) => a + t.claims, 0));
      expect(row.seasons_counted, row.manager).toBe(mine.length);
    }
    const sorted = file.all_time.map((r) => r.total);
    expect(sorted).toEqual([...sorted].sort((a, b) => b - a));
  });

  it("the view lists seasons newest first with display names", () => {
    const v = waiverActivityView();
    const years = v.seasons.map((s) => s.year);
    expect(years).toEqual([...years].sort((a, b) => b - a));
    const current = v.seasons.find((s) => s.year === v.currentYear);
    expect(current?.status).toBe("in_progress");
    expect(v.allTime.length).toBe(file.all_time.length);
    expect(v.seasons.find((s) => s.year === 2016)?.available).toBe(false);
  });
});
