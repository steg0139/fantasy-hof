import { Suspense } from "react";
import { AllTimeNote } from "@/components/AllTimeNote";
import { Card, PageHeading } from "@/components/Card";
import { MedianView, type MedianSeasonView } from "@/components/MedianView";
import { SortableTable, type Column, type Row } from "@/components/SortableTable";
import { displayName, getMedianStandingsFile, getMinSeasonsAllTime } from "@/lib/data";

export const metadata = { title: "Median Lab | Fantasy Football Hall of Fame" };

const COLUMNS: Column[] = [
  { key: "name", label: "Manager", managerKey: "id" },
  { key: "median_wins", label: "Median W", format: "int" },
  { key: "median_losses", label: "Median L", format: "int" },
  { key: "median_pct", label: "Median Win %", format: "pct" },
  { key: "actual_pct", label: "Actual Win %", format: "pct" },
  { key: "diff", label: "Diff", format: "pct" },
];

export default function MedianPage() {
  const file = getMedianStandingsFile();
  const seasons: MedianSeasonView[] = Object.entries(file.seasons)
    .map(([year, s]) => ({
      year: Number(year),
      teams: s.teams.map((t) => ({
        team_id: t.team_id,
        name: displayName(t.manager),
        mid: t.manager,
        actual: t.actual,
        median: t.median,
        rank_change: t.rank_change,
        playoff_shift: t.playoff_shift,
      })),
    }))
    .sort((a, b) => a.year - b.year);
  const rows: Row[] = file.all_time.map((r) => ({
    id: r.manager,
    name: displayName(r.manager),
    median_wins: r.median_wins,
    median_losses: r.median_losses,
    median_pct: r.median_win_pct,
    actual_pct: r.actual_win_pct,
    diff: r.diff,
  }));

  return (
    <div className="space-y-6">
      <PageHeading
        title="Median Lab"
        subtitle="What standings would look like if every team also played the weekly median score."
      />
      {seasons.length > 0 ? (
        <Suspense fallback={<p className="text-slate-300">Loading seasons…</p>}>
          <MedianView seasons={seasons} />
        </Suspense>
      ) : null}
      <Card title="All-time median leaderboard">
        <AllTimeNote minSeasons={getMinSeasonsAllTime()} className="mb-3" />
        <SortableTable
          caption="All-time median leaderboard"
          columns={COLUMNS}
          rows={rows}
          rowKey="id"
          defaultSort={{ key: "median_pct", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
