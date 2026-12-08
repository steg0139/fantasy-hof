import { ManagerLink } from "@/components/ManagerLink";
import { AwardsList } from "@/components/AwardsList";
import { Badge } from "@/components/Badge";
import { Card, EmptyState, PageHeading } from "@/components/Card";
import Link from "next/link";
import { MatchupsCard } from "@/components/MatchupsCard";
import { PowerRankingsSnippet } from "@/components/PowerRankings";
import {
  displayName,
  getBracketsFile,
  getLastRefresh,
  getPowerRankingsFile,
  getRecordsFile,
  getScoreboardFile,
  getSeasons,
  getWeeklyAwardsFile,
} from "@/lib/data";
import { formatMoney, formatScore } from "@/lib/format";
import { awardsRows } from "@/lib/views";
import {
  currentSeasonHigh,
  currentWeekAwards,
  hallOfShame,
  reigningChampion,
  trophyCase,
  visiblePowerRankings,
  visibleScoreboard,
} from "@/lib/selectors";

const HIGH_SCORE_PRIZE = 40;

export default function HomePage() {
  const seasons = getSeasons();
  const currentYear = getRecordsFile().meta.current_year;
  const high = currentSeasonHigh(seasons, currentYear, HIGH_SCORE_PRIZE);
  const board = visibleScoreboard(getScoreboardFile(), seasons, currentYear);
  const awards = currentWeekAwards(getWeeklyAwardsFile(), seasons, currentYear);
  const power = visiblePowerRankings(getPowerRankingsFile(), currentYear);
  const champ = reigningChampion(seasons);
  const trophies = trophyCase(seasons, getBracketsFile());
  const shame = hallOfShame(seasons);
  const inProgress = seasons.filter((s) => s.status === "in_progress");

  return (
    <div className="space-y-6">
      <PageHeading title="Trophy Room" subtitle="Champions, weekly high scores and the Hall of Shame." />

      {champ ? (
        <Card accent>
          <p className="text-sm font-semibold uppercase tracking-wide text-amber-300">Reigning champion · {champ.year}</p>
          <p className="mt-1 text-2xl font-bold text-slate-50 sm:text-3xl">🏆 <ManagerLink id={champ.champion} /></p>
          {champ.team_name ? <p className="text-slate-300">{champ.team_name}</p> : null}
        </Card>
      ) : (
        <EmptyState>No champion has been crowned yet.</EmptyState>
      )}

      {board ? <MatchupsCard board={board} updatedAt={getLastRefresh()} /> : null}
      {awards ? (
        <Card title={`Week ${awards.week} awards`}>
          <AwardsList awards={awardsRows(awards)} />
          <p className="mt-3 text-sm">
            <Link href={`/awards?season=${currentYear}&week=${awards.week}`} className="text-amber-300 underline">
              See all weekly awards
            </Link>
          </p>
        </Card>
      ) : null}
      {power ? <PowerRankingsSnippet file={power} updatedAt={getLastRefresh()} /> : null}
      <Card title={`${currentYear} weekly high-score prize`}>
        {high ? (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-lg font-semibold text-slate-100">
                <ManagerLink id={high.manager} /> <span className="font-normal text-slate-300">· {high.team_name}</span>
              </p>
              <p className="text-sm text-slate-300">
                Week {high.week} vs <ManagerLink id={high.opponent} />
              </p>
              {high.tied_with.length > 0 ? (
                <p className="text-sm text-slate-300">Tied with {high.tied_with.map(displayName).join(", ")}</p>
              ) : null}
            </div>
            <div className="text-right">
              <p className="text-3xl font-bold tabular-nums text-amber-300">{formatScore(high.score)}</p>
              <Badge tone="gold">{formatMoney(high.prize)} prize</Badge>
            </div>
          </div>
        ) : (
          <p className="text-slate-300">No games played yet this season.</p>
        )}
      </Card>

      <Card title="Trophy case">
        <ul className="space-y-3">
          {inProgress.map((s) => (
            <li key={s.year} className="rounded-lg border border-slate-800 bg-slate-950/50 p-3 sm:grid sm:grid-cols-[4rem_1fr_auto] sm:items-center sm:gap-x-4">
              <h3 className="text-lg font-bold tabular-nums text-amber-300">{s.year}</h3>
              <p className="mt-1 text-slate-300 sm:mt-0">Season in progress</p>
              <div className="mt-1 sm:mt-0">
                <Badge tone="info">Week {s.weeks_played}</Badge>
              </div>
            </li>
          ))}
          {trophies.map((t) => (
            <li key={t.year} className="rounded-lg border border-slate-800 bg-slate-950/50 p-3 sm:grid sm:grid-cols-[4rem_1fr_auto] sm:items-baseline sm:gap-x-4">
              <h3 className="text-lg font-bold tabular-nums text-amber-300">{t.year}</h3>
              <p className="mt-1 sm:mt-0">
                <span className="sr-only">Champion: </span>
                <span className="font-semibold text-slate-100">🏆 <ManagerLink id={t.champion} /></span>
                {t.team_name ? <span className="block text-sm text-slate-300">{t.team_name}</span> : null}
              </p>
              {t.losers_champion ? (
                <p className="mt-2 flex items-baseline justify-between gap-3 border-t border-slate-800 pt-2 text-sm sm:mt-0 sm:block sm:border-0 sm:pt-0 sm:text-right">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-400 sm:block">Losers Bracket champ</span>
                  <span className="text-slate-200"><ManagerLink id={t.losers_champion} /></span>
                </p>
              ) : null}
            </li>
          ))}
        </ul>
        {trophies.length === 0 && inProgress.length === 0 ? <EmptyState>No seasons yet.</EmptyState> : null}
      </Card>

      <Card title="Hall of Shame">
        {shame.length === 0 ? (
          <EmptyState>Nobody has finished last yet.</EmptyState>
        ) : (
          <ul className="divide-y divide-slate-800">
            {shame.map((s) => (
              <li key={s.year} className="flex items-start gap-3 py-2.5">
                <span className="w-12 shrink-0 font-semibold tabular-nums text-rose-300">{s.year}</span>
                <span className="min-w-0 flex-1">
                  <span className="font-medium text-slate-100"><ManagerLink id={s.manager} /></span>
                  <span className="block text-sm text-slate-300">{s.team_name}</span>
                </span>
                <span className="shrink-0 text-sm tabular-nums text-slate-300">
                  {s.wins}-{s.losses}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
