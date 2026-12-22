import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import ConstitutionPage from "@/app/constitution/page";
import { formatSpans, potRows } from "./Constitution";
import { NAV_SECTIONS } from "./Nav";
import { getLegacyOverrides, getRulesFile } from "@/lib/data";
import { formatMoney } from "@/lib/format";

describe("Constitution page", () => {
  const out = renderToStaticMarkup(<ConstitutionPage />);

  it("has one h1 and a heading per rule group", () => {
    expect(out.match(/<h1/g)?.length).toBe(1);
    for (const h of ["Money", "Playoffs and tiebreakers", "Draft order", "Scoring and records", "How the site works"]) {
      expect(out).toContain(`>${h}</span></h2>`);
    }
    expect(out).toContain("Scoring eras");
  });

  it("renders every season's pot from legacy_overrides.json", () => {
    const seasons = getLegacyOverrides().seasons;
    const rows = potRows(seasons);
    expect(rows.map((r) => r.year)).toEqual(Object.keys(seasons).map(Number).sort((a, b) => a - b));
    for (const r of rows) {
      expect(out).toContain(`<th scope="row" class="py-2 pr-3 font-semibold text-slate-100">${r.year}</th>`);
      expect(out).toContain(formatMoney(r.pot));
    }
  });

  it("quotes the thresholds from rules.json", () => {
    const d = getRulesFile().draft_awards;
    expect(out).toContain(`round ${d.steal_round} or later`);
    expect(out).toContain(`top ${d.steal_finish}`);
    expect(out).toContain("10,000 simulated seasons");
    expect(getRulesFile().head_to_head.min_games).toBe(5);
    expect(out).toContain("at least 5 times");
    expect(getRulesFile().head_to_head.active_managers_use_current_members).toBe(true);
    expect(out).toContain("opponents who also have a team this season");
  });

  it("states the playoff rules for power rankings and lineup efficiency from rules.json", () => {
    const ppr = getRulesFile().playoff_power_rankings;
    expect(ppr.points).toBe("per game");
    expect(out).toContain("Playoff power rankings update after each completed playoff week");
    expect(out).toContain(`last ${ppr.form_weeks} weeks the team played`);
    expect(out).toContain("points for 40%");
    expect(out).toContain("only the first week counts");
  });
  it("states the all-time qualification rule from rules.json", () => {
    expect(getRulesFile().all_time.min_seasons).toBe(3);
    expect(out).toContain("Who counts in all-time stats");
    expect(out).toContain("Managers with fewer than 3 seasons are not included.");
  });
  it("states that highest week counts all weeks and the fee start year", () => {
    expect(out).toContain("counts every week of the season, regular season and playoffs");
    expect(out).toContain("Fees count from 2020 on");
  });

  it("is in the League nav section", () => {
    expect(NAV_SECTIONS.find((s) => s.id === "league")!.tabs.map((t) => t.href)).toContain("/constitution");
  });

  it("groups bracket formats into spans", () => {
    expect(formatSpans({ "2016": "single8", "2017": "single8", "2018": "dual6", "2019": "none" })).toEqual([
      { format: "single8", from: 2016, to: 2017 },
      { format: "dual6", from: 2018, to: 2018 },
    ]);
  });
});
