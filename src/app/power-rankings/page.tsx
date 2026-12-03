import { EmptyState, PageHeading } from "@/components/Card";
import { FormulaCard, PredictionsSection, RankingsList, RankMovement } from "@/components/PowerRankings";
import { getPowerRankingsFile, getPowerRankingsHistoryFile, getPredictionsFile, getRecordsFile } from "@/lib/data";
import { seasonPowerHistory, visiblePowerRankings, visiblePredictions } from "@/lib/selectors";

export const metadata = { title: "Power Rankings | Fantasy Football Hall of Fame" };

export default function PowerRankingsPage() {
  const currentYear = getRecordsFile().meta.current_year;
  const rankings = visiblePowerRankings(getPowerRankingsFile(), currentYear);
  const predictions = visiblePredictions(getPredictionsFile(), currentYear);
  const history = seasonPowerHistory(getPowerRankingsHistoryFile(), currentYear);
  return (
    <div className="space-y-6">
      <PageHeading
        title="Power Rankings"
        subtitle={`Who is actually good in ${currentYear}, and how the rest of the season might play out.`}
      />
      {rankings ? (
        <>
          <RankingsList file={rankings} />
          <RankMovement file={rankings} history={history} />
          <FormulaCard file={rankings} />
        </>
      ) : (
        <EmptyState>No power rankings yet: the {currentYear} season has no completed week.</EmptyState>
      )}
      {rankings || predictions ? <PredictionsSection file={predictions} /> : null}
    </div>
  );
}
