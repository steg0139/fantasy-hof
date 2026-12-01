import { Suspense } from "react";
import { PageHeading } from "@/components/Card";
import { StandingsView } from "@/components/StandingsView";
import { standingsSeasonViews } from "@/lib/views";

export const metadata = { title: "Standings | Fantasy Football Hall of Fame" };

export default function StandingsPage() {
  return (
    <>
      <PageHeading title="Standings" subtitle="Final regular season standings for every season, with playoff results." />
      <Suspense fallback={<p className="text-slate-300">Loading seasons…</p>}>
        <StandingsView seasons={standingsSeasonViews()} />
      </Suspense>
    </>
  );
}
