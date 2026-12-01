import { Badge } from "@/components/Badge";
import { Card, EmptyState, PageHeading } from "@/components/Card";
import { MatchupsCard } from "@/components/MatchupsCard";
import { displayName, getBracketsFile, getRecordsFile, getScoreboardFile, getSeasons } from "@/lib/data";
import { formatMoney, formatScore } from "@/lib/format";
import { currentSeasonHigh, hallOfShame, reigningChampion, trophyCase, visibleScoreboard } from "@/lib/selectors";

const HIGH_SCORE_PRIZE = 40;

export default function HomePage() {
  const seasons = getSeasons();
  const currentYear = getRecordsFile().meta.current_year;
  const high = currentSeasonHigh(seasons, currentYear, HIGH_SCORE_PRIZE);
  const board = visibleScoreboard(getScoreboardFile(), seasons, currentYear);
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
          <p className="mt-1 text-2xl font-bold text-slate-50 sm:text-3xl">🏆 {displayName(champ.champion)}</p>
          {champ.team_name ? <p className="text-slate-300">{champ.team_name}</p> : null}
        </Card>
      ) : (
        <EmptyState>No champion has been crowned yet.</EmptyState>
      )}

      {board ? <MatchupsCard board={board} /> : null}
      <Card title={`${currentYear} weekly high-score prize`}>
        {high ? (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-lg font-semibold text-slate-100">
                {displayName(high.manager)} <span className="font-normal text-slate-300">· {high.team_name}</span>
              </p>
              <p className="text-sm text-slate-300">
                Week {high.week} vs {displayName(high.opponent)}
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
        <ul className="divide-y divide-slate-800">
          {inProgress.map((s) => (
            <li key={s.year} className="flex items-center justify-between gap-3 py-2">
              <span className="w-14 font-semibold tabular-nums text-amber-300">{s.year}</span>
              <span className="flex-1 text-slate-300">Season in progress</span>
              <Badge tone="info">Week {s.weeks_played}</Badge>
            </li>
          ))}
          {trophies.map((t) => (
            <li key={t.year} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2">
              <span className="w-14 font-semibold tabular-nums text-amber-300">{t.year}</span>
              <span className="flex-1 font-medium text-slate-100">
                🏆 {displayName(t.champion)}
                {t.team_name ? <span className="font-normal text-slate-300"> · {t.team_name}</span> : null}
              </span>
              {t.losers_champion ? (
                <span className="text-sm text-slate-300">Losers Bracket champ: {displayName(t.losers_champion)}</span>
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
              <li key={s.year} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2">
                <span className="w-14 font-semibold tabular-nums text-rose-300">{s.year}</span>
                <span className="flex-1 font-medium text-slate-100">
                  {displayName(s.manager)}
                  <span className="font-normal text-slate-300"> · {s.team_name}</span>
                </span>
                <span className="text-sm tabular-nums text-slate-300">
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
