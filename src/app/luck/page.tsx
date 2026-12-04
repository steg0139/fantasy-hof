import { Suspense } from "react";
import { PageHeading } from "@/components/Card";
import { LuckView, type LuckPickView } from "@/components/LuckView";
import { displayName, getLuckFile, getMinSeasonsAllTime } from "@/lib/data";
import type { LuckSeasonPick } from "@/lib/types";

export const metadata = { title: "Luck Index | Fantasy Football Hall of Fame" };

const pickView = (p: LuckSeasonPick | null): LuckPickView | null =>
  p && {
    year: p.year,
    name: displayName(p.manager),
    mid: p.manager,
    team_name: p.team_name,
    actual: p.actual_wins,
    expected: p.expected_wins,
    luck: p.luck,
  };

export default function LuckPage() {
  const file = getLuckFile();
  const seasons = Object.entries(file.seasons)
    .map(([year, s]) => ({
      year: Number(year),
      rows: s.teams.map((t) => ({
        id: `${year}-${t.team_id}`,
        mid: t.manager,
        name: displayName(t.manager),
        team_name: t.team_name,
        games: t.games,
        actual: t.actual_wins,
        expected: t.expected_wins,
        luck: t.luck,
      })),
    }))
    .filter((s) => s.rows.length > 0)
    .sort((a, b) => a.year - b.year);
  const allTime = file.all_time.map((r) => ({
    id: r.manager,
    mid: r.manager,
    name: displayName(r.manager),
    seasons: r.seasons,
    actual: r.actual_wins,
    expected: r.expected_wins,
    luck: r.luck,
  }));
  return (
    <div className="space-y-6">
      <PageHeading
        title="Luck Index"
        subtitle="Actual wins minus the wins a team would expect from playing every other team each week (all-play). Positive means luckier than the scores deserved."
      />
      <Suspense fallback={<p className="text-slate-300">Loading luck…</p>}>
        <LuckView
          seasons={seasons}
          allTime={allTime}
          minSeasons={getMinSeasonsAllTime()}
          luckiest={pickView(file.luckiest)}
          unluckiest={pickView(file.unluckiest)}
        />
      </Suspense>
    </div>
  );
}
