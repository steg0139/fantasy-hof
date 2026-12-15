import fs from "node:fs";
import path from "node:path";
import Ajv from "ajv";
import { describe, expect, it } from "vitest";
import {
  getBracketsFile,
  getLegacyOverrides,
  getOwnersMap,
  getRecordsFile,
  getSeasons,
  getAllMeta,
} from "./data";
import { PAYOUT_CATEGORIES } from "./types";

const ROOT = path.resolve(__dirname, "../..");
const DATA_FILES = [
  "owners_map",
  "legacy_overrides",
  "lore",
  "seasons",
  "managers",
  "records",
  "draft_awards",
  "waiver_gems",
  "waiver_activity",
  "median_standings",
  "scoreboard",
  "power_rankings",
  "power_rankings_history",
  "predictions",
  "predictions_history",
  "brackets",
  "draft_selections",
  "unmapped_owners",
];
const readJson = (p: string) => JSON.parse(fs.readFileSync(path.join(ROOT, p), "utf8"));

describe("data files", () => {
  const ajv = new Ajv({ allErrors: true, strict: false });

  it.each(DATA_FILES)("%s.json validates against its schema", (name) => {
    const schema = readJson(`scripts/schemas/${name}.schema.json`);
    const data = readJson(`src/data/${name}.json`);
    const validate = ajv.compile(schema);
    const ok = validate(data);
    expect(validate.errors ?? []).toEqual([]);
    expect(ok).toBe(true);
  });

  it("every generated file has meta", () => {
    for (const m of getAllMeta()) {
      expect(typeof m.is_mock).toBe("boolean");
      expect(m.current_year).toBeGreaterThanOrEqual(2016);
    }
  });
});

describe("payout validation (R3.5)", () => {
  const seasons = getSeasons();
  const overrides = getLegacyOverrides().seasons;
  const slugs = new Set(Object.keys(getOwnersMap().managers));

  it("final seasons pay out exactly the pot unless flagged needs_review", () => {
    for (const s of seasons) {
      // In-progress seasons are validated once resolved; ties are left for commissioner review.
      if (s.status === "in_progress" || s.finances.payouts.some((p) => p.needs_review)) continue;
      const total = s.finances.payouts.reduce((sum, p) => sum + p.amount, 0);
      expect(total, `season ${s.year}`).toBe(s.finances.pot);
    }
  });

  it("computed payouts are marked computed and only used where overrides lack payouts", () => {
    for (const s of seasons) {
      const o = overrides[String(s.year)];
      for (const p of s.finances.payouts) expect(p.computed, `${s.year}`).toBe(!o.payouts);
    }
  });

  it("legacy overrides: explicit payouts and rules sum to the pot", () => {
    for (const [year, o] of Object.entries(overrides)) {
      expect(o.pot, year).toBe(o.teams * o.buy_in);
      if (o.payouts) {
        expect(o.payouts.reduce((s, p) => s + p.amount, 0), year).toBe(o.pot);
      } else {
        expect(o.rules, year).toBeDefined();
        expect(Object.values(o.rules ?? {}).reduce((s, v) => s + (v ?? 0), 0), year).toBe(o.pot);
      }
    }
  });

  it("explicit legacy payouts appear verbatim and uncomputed in seasons.json", () => {
    for (const s of seasons) {
      const o = overrides[String(s.year)];
      if (!o?.payouts) continue;
      const got = s.finances.payouts.map((p) => [p.manager, p.category, p.amount, p.computed]);
      const want = o.payouts.map((p) => [p.manager, p.category, p.amount, false]);
      expect(got, String(s.year)).toEqual(want);
    }
  });

  it("categories are valid and manager slugs exist", () => {
    const cats = new Set<string>(PAYOUT_CATEGORIES);
    for (const s of seasons) {
      for (const p of s.finances.payouts) {
        expect(cats.has(p.category), `${s.year} ${p.category}`).toBe(true);
        expect(slugs.has(p.manager), `${s.year} ${p.manager}`).toBe(true);
      }
      for (const t of s.teams) expect(slugs.has(t.manager), `${s.year} ${t.manager}`).toBe(true);
    }
    for (const [year, o] of Object.entries(overrides)) {
      for (const p of o.payouts ?? []) {
        expect(cats.has(p.category), year).toBe(true);
        expect(slugs.has(p.manager), `${year} ${p.manager}`).toBe(true);
      }
      for (const d of o.draft_order_next ?? []) {
        if (d.manager !== null) expect(slugs.has(d.manager), `${year} ${d.manager}`).toBe(true);
      }
    }
    for (const b of Object.values(getBracketsFile().brackets)) {
      for (const d of b.draft_order_next ?? []) {
        if (d.manager !== null) expect(slugs.has(d.manager)).toBe(true);
      }
    }
  });
});

describe("records", () => {
  it("Bob's 300.8 in 2023 is the all-time highest week", () => {
    const top = getRecordsFile().records.highest_week[0];
    expect(top).toMatchObject({ manager: "bob", year: 2023, score: 300.8 });
    const max = Math.max(
      // Regular-season games only: real 2021-2023 playoff matchups span two NFL weeks, so their
      // stored scores are two-week totals; records.json splits them per week.
      ...getSeasons().flatMap((s) =>
        s.weeks.flatMap((w) => w.games.filter((g) => !g.is_playoff).flatMap((g) => [g.home_score, g.away_score])),
      ),
    );
    expect(max).toBe(300.8);
  });
  it("has percent lists, season levels and per-season scoring", () => {
    const r = getRecordsFile().records;
    expect(r.percent.highest_week.length).toBeGreaterThan(1);
    expect(r.percent.highest_week[0].pct).toBeGreaterThanOrEqual(r.percent.highest_week[1].pct);
    expect(r.season_levels.length).toBe(getSeasons().length);
    for (const s of getSeasons()) expect(Object.keys(s.scoring).length, String(s.year)).toBeGreaterThan(0);
  });
});
