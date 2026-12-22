import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import ManagerPage, { generateStaticParams } from "@/app/managers/[slug]/page";
import ManagersPage from "@/app/managers/page";
import {
  getDraftAwardsFile,
  getHeadToHeadFile,
  getLineupEfficiencyFile,
  getLuckFile,
  getManagersFile,
  getOwnersMap,
  getPowerRankingsFile,
  getSeasons,
  getWaiverActivityFile,
  getWaiverGemsFile,
} from "@/lib/data";
import { buildManagerProfile, type ProfileSources } from "@/lib/managerProfile";
import { ManagerLink } from "./ManagerLink";
import { ManagerProfileView } from "./ManagerProfile";
import { SortableTable } from "./SortableTable";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(""),
  usePathname: () => "/managers",
  useRouter: () => ({ replace: () => {} }),
}));

const html = (el: React.ReactElement) => renderToStaticMarkup(el);

const real = (): ProfileSources => ({
  owners: getOwnersMap(),
  seasons: getSeasons(),
  managers: getManagersFile(),
  draftAwards: getDraftAwardsFile(),
  waiverGems: getWaiverGemsFile(),
  waiverActivity: getWaiverActivityFile(),
  luck: getLuckFile(),
  lineup: getLineupEfficiencyFile(),
  headToHead: getHeadToHeadFile(),
  power: getPowerRankingsFile(),
  minSeasons: 3,
});

describe("ManagerLink", () => {
  it("links a manager with a profile and keeps plain text for others", () => {
    const id = getManagersFile().managers[0].id;
    expect(html(<ManagerLink id={id} />)).toContain(`href="/managers/${id}"`);
    expect(html(<ManagerLink id="unmapped-9" name="Ghost" />)).toBe("Ghost");
    expect(html(<ManagerLink id={null} />)).toBe("TBD");
  });

  it("links names inside a SortableTable column", () => {
    const out = html(
      <SortableTable
        caption="t"
        columns={[{ key: "name", label: "Manager", managerKey: "id" }, { key: "n", label: "N", format: "int" }]}
        rows={[{ id: getManagersFile().managers[0].id, name: "Pat", n: 1 }]}
        rowKey="id"
      />,
    );
    expect(out).toContain('href="/managers/');
    expect(out).toContain(">Pat<");
  });
});

describe("manager profile pages", () => {
  it("generates a page for every manager slug", () => {
    const slugs = generateStaticParams().map((p) => p.slug);
    expect(slugs).toEqual(getManagersFile().managers.map((m) => m.id));
    expect(new Set(slugs).size).toBe(slugs.length);
  });

  it("renders a full profile with real headings, tables and head-to-head", async () => {
    const src = real();
    const full = src.managers.managers
      .map((m) => m.id)
      .map((id) => buildManagerProfile(src, id))
      .sort((a, b) => b.seasons.length - a.seasons.length)[0];
    const out = html(await ManagerPage({ params: Promise.resolve({ slug: full.id }) }));
    expect(out.match(/<h1/g)?.length).toBe(1);
    expect(out).toContain(`>${full.name}</h1>`);
    for (const h of ["Career", "Seasons, finishes and payouts", "Draft and waivers", "Luck and lineups", "Head-to-head"]) {
      expect(out).toContain(`>${h}</h2>`);
    }
    expect(out).toContain("Nemesis");
    expect(out).toContain("Favorite victim");
    expect(out).toContain("<caption");
    expect(out).toContain("Best season");
    expect(out).toContain("Lineup efficiency (regular season)");
    expect(out).toContain("Playoff lineup efficiency");
    if (full.lineup_playoffs) {
      expect(out).toContain(`${full.lineup_playoffs.efficiency.toFixed(1)}%`);
      expect(out).toContain(`over ${full.lineup_playoffs.weeks} playoff weeks`);
    }
    expect(full.seasons.length).toBeGreaterThan(3);
  });

  it("obeys the minimum game count for nemesis and favorite victim", () => {
    const src = real();
    for (const m of src.managers.managers) {
      const p = buildManagerProfile(src, m.id);
      for (const o of [p.nemesis, p.favorite_victim]) {
        if (o) expect(o.games).toBeGreaterThanOrEqual(src.headToHead.min_games);
      }
    }
  });

  it("picks an active manager's nemesis and victim only from current members and labels them", async () => {
    const h2h = getHeadToHeadFile();
    const current = getSeasons().find((s) => s.year === h2h.meta.current_year);
    const active = new Set((current?.teams ?? []).map((t) => t.manager));
    expect(active.size).toBeGreaterThan(0);
    for (const [id, h] of Object.entries(h2h.managers)) {
      expect(h.rival_pool).toBe(active.has(id) ? "current_members" : "all");
      if (!active.has(id)) continue;
      for (const o of [h.nemesis, h.favorite_victim]) if (o) expect(active.has(o.opponent)).toBe(true);
    }
    const id = [...active].find((m) => h2h.managers[m]?.nemesis)!;
    const out = html(await ManagerPage({ params: Promise.resolve({ slug: id }) }));
    expect(out).toContain("Nemesis (among current members)");
    expect(out).toContain("Favorite victim (among current members)");
    const former = Object.entries(h2h.managers).find(([m, h]) => !active.has(m) && h.nemesis)?.[0];
    if (former) {
      const page = html(await ManagerPage({ params: Promise.resolve({ slug: former }) }));
      expect(page).not.toContain("(among current members)");
    }
  });
  it("renders a manager with no data without crashing", () => {
    const src = real();
    const empty: ProfileSources = {
      ...src,
      seasons: [],
      managers: { ...src.managers, managers: [] },
      draftAwards: { ...src.draftAwards, seasons: {} },
      waiverGems: { ...src.waiverGems, seasons: {} },
      waiverActivity: { ...src.waiverActivity, seasons: {}, all_time: [] },
      luck: { ...src.luck, all_time: [] },
      lineup: { ...src.lineup, all_time: [], all_time_playoffs: [] },
      headToHead: { ...src.headToHead, managers: {} },
      power: null,
    };
    const profile = buildManagerProfile(empty, "nobody");
    const out = html(<ManagerProfileView profile={profile} />);
    expect(out).toContain(">nobody</h1>");
    expect(out).toContain("No seasons yet");
    expect(out).toContain("No career totals yet");
    expect(out).toContain("Not available");
    expect(out).toContain("No opponent met at least 5 times yet");
    expect(out).not.toContain("Current power ranking");
  });

  it("shows the current power ranking only for active managers", () => {
    const src = real();
    const ranked = src.power?.rankings[0];
    if (ranked) {
      const out = html(<ManagerProfileView profile={buildManagerProfile(src, ranked.manager)} />);
      expect(out).toContain(">Current power ranking</h2>");
    }
  });

  it("lists every manager on the index with profile links", () => {
    const out = html(<ManagersPage />);
    expect(out.match(/<h1/g)?.length).toBe(1);
    expect(out).toContain('href="/managers/');
  });
});
