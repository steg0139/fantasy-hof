import { EmptyState, PageHeading } from "@/components/Card";
import { OddsChart } from "@/components/OddsChart";
import {
  FormulaCard,
  PlayoffFormulaCard,
  PlayoffRankingsList,
  PlayoffRankingsPending,
  PlayoffRankMovement,
  PredictionsSection,
  RankingsList,
  RankMovement,
} from "@/components/PowerRankings";
import {
  displayName,
  getLastRefresh,
  getPowerRankingsFile,
  getPowerRankingsHistoryFile,
  getPredictionsFile,
  getPredictionsHistoryFile,
  getRecordsFile,
} from "@/lib/data";
import {
  seasonPlayoffPowerHistory,
  seasonPowerHistory,
  seasonPredictionsHistory,
  visiblePlayoffRankings,
  visiblePowerRankings,
  visiblePredictions,
} from "@/lib/selectors";
export const metadata = { title: "Power Rankings | Fantasy Football Hall of Fame" };
export default function PowerRankingsPage() {
  const currentYear = getRecordsFile().meta.current_year;
  const updatedAt = getLastRefresh();
  const rankings = visiblePowerRankings(getPowerRankingsFile(), currentYear);
  const predictions = visiblePredictions(getPredictionsFile(), currentYear);
  const history = seasonPowerHistory(getPowerRankingsHistoryFile(), currentYear);
  const playoffs = rankings ? visiblePlayoffRankings(rankings, currentYear) : null;
  const playoffHistory = seasonPlayoffPowerHistory(getPowerRankingsHistoryFile(), currentYear);
  const oddsHistory = seasonPredictionsHistory(getPredictionsHistoryFile(), currentYear);
  const names: Record<number, string> = {};
  for (const t of oddsHistory[oddsHistory.length - 1]?.teams ?? []) names[t.team_id] = displayName(t.manager);
  return (
    <div className="space-y-6">
      <PageHeading
        title="Power Rankings"
        subtitle={`Who is actually good in ${currentYear}, and how the rest of the season might play out.`}
      />
      {playoffs ? (
        <div className="space-y-6">
          {playoffs.started ? (
            <>
              <PlayoffRankingsList file={playoffs} season={rankings!.season!} updatedAt={updatedAt} />
              <PlayoffRankMovement file={playoffs} history={playoffHistory} />
              <PlayoffFormulaCard file={playoffs} />
            </>
          ) : (
            <PlayoffRankingsPending file={playoffs} />
          )}
        </div>
      ) : null}
      {rankings ? (
        <div className="space-y-6">
          <RankingsList file={rankings} updatedAt={updatedAt} />
          <RankMovement file={rankings} history={history} />
          <FormulaCard file={rankings} />
        </div>
      ) : (
        <EmptyState>No power rankings yet: the {currentYear} season has no completed week.</EmptyState>
      )}
      {rankings || predictions ? <PredictionsSection file={predictions} updatedAt={updatedAt} /> : null}
      {predictions && oddsHistory.length > 0 ? <OddsChart entries={oddsHistory} names={names} /> : null}
    </div>
  );
}
