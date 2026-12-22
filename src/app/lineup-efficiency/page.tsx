import { Suspense } from "react";
import { EmptyState, PageHeading } from "@/components/Card";
import { LineupSeasonPanel } from "@/components/LineupView";
import { lineupSeasonViews } from "@/lib/views";

export const metadata = { title: "Lineup Efficiency | Fantasy Football Hall of Fame" };

export default function LineupEfficiencyPage() {
  const seasons = lineupSeasonViews();
  return (
    <div className="space-y-6">
      <PageHeading
        title="Lineup Efficiency"
        subtitle="How many points each team started compared with the best lineup it could have started that week. The best and worst lineup setters and the biggest bench blunder of every week, for the regular season and, separately, the playoffs."
      />
      {seasons.length > 0 ? (
        <Suspense fallback={<p className="text-slate-300">Loading lineup efficiency…</p>}>
          <LineupSeasonPanel seasons={seasons} />
        </Suspense>
      ) : (
        <EmptyState>No lineup data yet.</EmptyState>
      )}
    </div>
  );
}
