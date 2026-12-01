import { describe, expect, it } from "vitest";
import { getSeasons } from "./data";
import { standingsSeasonViews } from "./views";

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
