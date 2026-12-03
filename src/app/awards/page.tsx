import { Suspense } from "react";
import { AwardsView, type AwardsSeasonView } from "@/components/AwardsView";
import { PageHeading } from "@/components/Card";
import { getWeeklyAwardsFile } from "@/lib/data";
import { awardsRows } from "@/lib/views";

export const metadata = { title: "Weekly Awards | Fantasy Football Hall of Fame" };

export default function AwardsPage() {
  const file = getWeeklyAwardsFile();
  const seasons: AwardsSeasonView[] = Object.entries(file.seasons)
    .map(([year, s]) => ({
      year: Number(year),
      weeks: s.weeks.map((w) => ({ week: w.week, is_playoff: w.is_playoff, awards: awardsRows(w) })),
    }))
    .sort((a, b) => a.year - b.year);
  return (
    <div className="space-y-6">
      <PageHeading
        title="Weekly Awards"
        subtitle="High and low score, biggest blowout, closest game, most points in a loss and fewest points in a win, for every week."
      />
      <Suspense fallback={<p className="text-slate-300">Loading awards…</p>}>
        <AwardsView seasons={seasons} />
      </Suspense>
    </div>
  );
}
