import { describe, expect, it } from "vitest";
import { getSeasons } from "./data";
import { formatSpan, scoringChanges } from "./scoring";
import type { Season } from "./types";

const mk = (year: number, scoring: Record<string, number>) => ({ year, scoring }) as unknown as Season;

describe("scoringChanges", () => {
  it("groups consecutive equal seasons and treats a missing id as 0", () => {
    const out = scoringChanges([
      mk(2018, { "53": 1, "4": 5, "99": 2 }),
      mk(2016, { "4": 4, "99": 2 }),
      mk(2017, { "53": 0, "4": 4, "99": 2 }),
    ]);
    expect(out.map((c) => c.statId)).toEqual(["53", "4"]);
    expect(out[0].label).toBe("Points per reception");
    expect(out[0].spans).toEqual([
      { from: 2016, to: 2017, points: 0 },
      { from: 2018, to: 2018, points: 1 },
    ]);
    expect(out[1].spans.map(formatSpan)).toEqual(["2016-2017: 4", "2018: 5"]);
  });

  it("falls back to Stat #id for unknown ids", () => {
    const out = scoringChanges([mk(2016, { "9999": 1 }), mk(2017, { "9999": 2 })]);
    expect(out[0].label).toBe("Stat #9999");
  });

  it("derives reception and passing TD changes from real data", () => {
    const out = scoringChanges(getSeasons());
    expect(out[0].statId).toBe("53");
    expect(out[0].spans.map((s) => s.points)).toEqual([0, 1]);
    const td = out.find((c) => c.statId === "4")!;
    expect(td.spans.map((s) => s.points)).toEqual([4, 5, 6]);
  });
});
