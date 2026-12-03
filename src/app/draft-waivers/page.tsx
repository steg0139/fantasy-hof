import { Suspense } from "react";
import { PageHeading } from "@/components/Card";
import { DraftWaiversView, type DraftWaiverSeason, type PickItem } from "@/components/DraftWaiversView";
import { displayName, getDraftAwardsFile, getLore, getSeasonYears, getWaiverGemsFile } from "@/lib/data";
import { formatMoney, formatScore } from "@/lib/format";
import type { DraftAward } from "@/lib/types";
import { waiverActivityView } from "@/lib/views";
import { WaiverActivity } from "@/components/WaiverActivity";

export const metadata = { title: "Draft & Waivers | Fantasy Football Hall of Fame" };

export default function DraftWaiversPage() {
  const lore = getLore();
  const draft = getDraftAwardsFile().seasons;
  const waivers = getWaiverGemsFile().seasons;

  const draftItem = (kind: "steal" | "bust", year: number, a: DraftAward): PickItem => ({
    key: `${kind}-${year}-${a.player}`,
    year,
    player: a.player,
    position: a.position,
    manager: displayName(a.manager),
    mid: a.manager,
    detail:
      (a.price !== null ? `${formatMoney(a.price)} auction` : a.round !== null ? `Round ${a.round}, pick ${a.pick ?? "?"}` : "Draft slot unknown") +
      `, finished ${a.position}${a.pos_finish} with ${formatScore(a.points)} pts`,
    stat: a.score.toFixed(1),
    rank_value: a.score,
    lore: lore[`${kind}:${year}:${a.player}`] ?? null,
  });

  const seasons: DraftWaiverSeason[] = [...getSeasonYears()]
    .sort((a, b) => a - b)
    .map((year) => {
      const d = draft[String(year)];
      const w = waivers[String(year)] ?? [];
      return {
        year,
        draft_type: d?.draft_type ?? null,
        steals: (d?.steals ?? []).map((a) => draftItem("steal", year, a)),
        busts: (d?.busts ?? []).map((a) => draftItem("bust", year, a)),
        waivers: w.map((g) => ({
          key: `waiver-${year}-${g.player}`,
          year,
          player: g.player,
          position: g.position,
          manager: displayName(g.manager),
          mid: g.manager,
          detail: `${g.acquisition === "FA" ? "Free agent" : "Waiver"} in week ${g.acquired_week}`,
          stat: `${formatScore(g.points_for_team)} pts`,
          rank_value: g.points_for_team,
          lore: lore[`waiver:${year}:${g.player}`] ?? null,
        })),
      };
    });

  return (
    <>
      <PageHeading title="Draft and Waivers" subtitle="The best and worst draft picks, and the pickups that saved seasons." />
      <div className="space-y-10">
        <Suspense fallback={<p className="text-slate-300">Loading…</p>}>
          <DraftWaiversView seasons={seasons} />
        </Suspense>
        <WaiverActivity view={waiverActivityView()} />
      </div>
    </>
  );
}
