import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import AllTimePage from "@/app/all-time/page";
import ManagerPage from "@/app/managers/[slug]/page";
import LineupAllTimePage from "@/app/lineup-efficiency/all-time/page";
import ManagersPage from "@/app/managers/page";
import MedianPage from "@/app/median/page";
import {
  getHeadToHeadFile,
  getLineupEfficiencyFile,
  getLuckFile,
  getManagersFile,
  getMedianStandingsFile,
  getMinSeasonsAllTime,
  getRulesFile,
  getSeasons,
  getWaiverActivityFile,
  getDraftBoardFile,
} from "@/lib/data";
import { draftDayView, waiverActivityView } from "@/lib/views";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(""),
  usePathname: () => "/x",
  useRouter: () => ({ replace: () => {} }),
}));

const html = (el: React.ReactElement) => renderToStaticMarkup(el);
const managers = getManagersFile().managers;
const seasonsPlayed = (id: string) => getSeasons().filter((s) => s.teams.some((t) => t.manager === id)).length;
const out = managers.filter((m) => !m.all_time_eligible).map((m) => m.id);
const inn = new Set(managers.filter((m) => m.all_time_eligible).map((m) => m.id));

describe("all-time eligibility in the generated data", () => {
  it("uses MIN_SEASONS_ALL_TIME from rules.json and counts seasons with a team", () => {
    const min = getMinSeasonsAllTime();
    expect(min).toBe(3);
    expect(out.length).toBeGreaterThan(0);
    for (const m of managers) expect(m.all_time_eligible).toBe(seasonsPlayed(m.id) >= min);
  });

  it("keeps Kathleen (merged Thomas George seasons) and counts the in-progress season", () => {
    const kathleen = managers.find((m) => m.id === "kathleen");
    expect(kathleen?.all_time_eligible).toBe(true);
    expect(kathleen?.seasons_played.length).toBeGreaterThanOrEqual(3);
  });

  it("never lists a non-qualifying manager in an all-time table", () => {
    const names = (rows: { manager: string }[]) => rows.map((r) => r.manager);
    for (const rows of [
      names(getLuckFile().all_time),
      names(getLineupEfficiencyFile().all_time),
      names(getWaiverActivityFile().all_time),
      names(getMedianStandingsFile().all_time),
      names(getDraftBoardFile().tendencies),
    ]) {
      expect(rows.filter((m) => out.includes(m))).toEqual([]);
      expect(rows.length).toBeGreaterThan(0);
    }
  });

  it("never picks a non-qualifying opponent as nemesis or victim and gives them neither", () => {
    for (const [id, h] of Object.entries(getHeadToHeadFile().managers)) {
      expect(out.includes(id) ? [h.nemesis, h.favorite_victim] : []).toEqual(out.includes(id) ? [null, null] : []);
      for (const o of [h.nemesis, h.favorite_victim]) if (o) expect(inn.has(o.opponent)).toBe(true);
      for (const o of [h.nemesis, h.favorite_victim]) if (o) expect(o.games).toBeGreaterThanOrEqual(getRulesFile().head_to_head.min_games);
      for (const o of [h.nemesis, h.favorite_victim]) if (o) expect(o.games).toBeGreaterThanOrEqual(5);
      expect(h.opponents.filter((o) => out.includes(o.opponent))).toEqual([]);
    }
  });

  it("keeps non-qualifying managers in single-season tables", () => {
    const luck = getLuckFile().seasons;
    const inSeasons = new Set(Object.values(luck).flatMap((s) => s.teams.map((t) => t.manager)));
    for (const id of out) expect(inSeasons.has(id)).toBe(true);
    const early = draftDayView().seasons.flatMap((s) => s.early.map((r) => r.mid));
    expect(out.some((id) => early.includes(id))).toBe(true);
    for (const t of draftDayView().tendencies) expect(out.includes(t.mid as string)).toBe(false);
  });
});

describe("all-time eligibility in the pages", () => {
  it("states the rule on every affected page", () => {
    const note = "Managers with fewer than 3 seasons are not included.";
    expect(html(<AllTimePage />)).toContain(note);
    expect(html(<MedianPage />)).toContain(note);
    expect(html(<LineupAllTimePage />)).toContain(note);
    expect(html(<ManagersPage />)).toContain(note);
    expect(waiverActivityView().minSeasons).toBe(3);
    expect(draftDayView().minSeasons).toBe(3);
  });

  it("leaves non-qualifying managers out of the All-Time table and the comparator", () => {
    const page = html(<AllTimePage />);
    for (const m of managers) {
      const listed = page.includes(`>${m.display_name}<`);
      expect(listed).toBe(m.all_time_eligible);
    }
  });

  it("lists non-qualifying managers under Former members on the index", () => {
    const page = html(<ManagersPage />);
    const [ranked, former] = page.split(">Former members</h2>");
    expect(former).toBeDefined();
    for (const m of managers) {
      const link = `href="/managers/${m.id}"`;
      expect(ranked.includes(link)).toBe(m.all_time_eligible);
      expect(former.includes(link)).toBe(!m.all_time_eligible);
    }
  });

  it("shows no nemesis or favorite victim on a non-qualifying profile and keeps their seasons", async () => {
    const slug = out[0];
    const page = html(await ManagerPage({ params: Promise.resolve({ slug }) }));
    expect(page).not.toContain("Nemesis");
    expect(page).not.toContain("Favorite victim");
    expect(page).toContain("Managers with fewer than 3 seasons are not included.");
    expect(page).toContain("Seasons, finishes and payouts");
    const full = html(await ManagerPage({ params: Promise.resolve({ slug: "kathleen" }) }));
    expect(full).toContain("Nemesis");
  });
});
