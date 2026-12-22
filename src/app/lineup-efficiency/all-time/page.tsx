import { PageHeading } from "@/components/Card";
import { LineupAllTimeView } from "@/components/LineupView";
import { displayName, getLineupEfficiencyFile, getMinSeasonsAllTime } from "@/lib/data";
import type { LineupAllTime, LineupEfficiencyFile } from "@/lib/types";
import { lineupBlunderView, lineupSeasonViews } from "@/lib/views";

export const metadata = { title: "Lineup Efficiency All-Time | Fantasy Football Hall of Fame" };

export default function LineupAllTimePage() {
  const file = getLineupEfficiencyFile();
  const toRow = (r: LineupAllTime) => ({
    id: r.manager,
    mid: r.manager,
    name: displayName(r.manager),
    seasons: r.seasons,
    weeks: r.weeks,
    bench_left: r.bench_left,
    efficiency: r.efficiency,
    perfect_weeks: r.perfect_weeks,
    best: r.best_year ? `${r.best_year} (${r.best_efficiency?.toFixed(1)}%)` : "–",
    worst: r.worst_year ? `${r.worst_year} (${r.worst_efficiency?.toFixed(1)}%)` : "–",
  });
  const toBlunder = (b: LineupEfficiencyFile["biggest_blunder"]) => b && { ...lineupBlunderView(b.year, b), year: b.year };
  const rows = file.all_time.map(toRow);
  const playoffRows = (file.all_time_playoffs ?? []).map(toRow);
  const biggest = toBlunder(file.biggest_blunder);
  const playoffBiggest = toBlunder(file.biggest_playoff_blunder ?? null);
  const notAvailable = lineupSeasonViews()
    .filter((s) => !s.available)
    .map((s) => ({ year: s.year, reason: s.reason }));
  return (
    <div className="space-y-6">
      <PageHeading
        title="Lineup Efficiency All-Time"
        subtitle="Each manager's started points as a share of the best lineup they could have started, over every season with lineup data. Regular season and playoffs are shown separately."
      />
      <LineupAllTimeView
        rows={rows}
        biggest={biggest}
        playoffRows={playoffRows}
        playoffBiggest={playoffBiggest}
        notAvailable={notAvailable}
        minSeasons={getMinSeasonsAllTime()}
      />
    </div>
  );
}
