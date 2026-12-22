// Pure selectors over the loaded data. Each takes its inputs explicitly so it can be unit tested.
import type {
  BracketsFile,
  ManagerId,
  OwnersMap,
  PlayoffPowerRankings,
  PowerHistoryEntry,
  PowerRankingsFile,
  PowerRankingsHistoryFile,
  PredictionsFile,
  PredictionsHistoryEntry,
  PredictionsHistoryFile,
  ScoreboardFile,
  Season,
  WeeklyAwardsFile,
  WeeklyAwardsWeek,
} from "./types";

export const FEE_START_YEAR = 2020;

export function winPct(wins: number, losses: number, ties = 0): number {
  const games = wins + losses + ties;
  return games === 0 ? 0 : (wins + 0.5 * ties) / games;
}

/** Fee owed for a season: buy-in counts only from 2020 on. */
export function seasonFee(season: Pick<Season, "year" | "finances">): number {
  return season.year >= FEE_START_YEAR ? season.finances.buy_in : 0;
}

export function netProfit(lines: { year: number; earnings: number; buy_in: number }[]): number {
  return lines.reduce(
    (sum, l) => sum + l.earnings - (l.year >= FEE_START_YEAR ? l.buy_in : 0),
    0,
  );
}

export interface CareerRow {
  manager: ManagerId;
  display_name: string;
  seasons: number;
  wins: number;
  losses: number;
  ties: number;
  win_pct: number;
  rings: number;
  playoff_berths: number;
  pf: number;
  pa: number;
  gross_earnings: number;
  entry_fees_paid: number;
  net_profit: number;
}

const round1 = (n: number) => Math.round(n * 10) / 10;

export function careerTable(seasons: Season[], owners: OwnersMap): CareerRow[] {
  const rows = new Map<ManagerId, CareerRow>();
  for (const season of seasons) {
    const fee = seasonFee(season);
    for (const t of season.teams) {
      let row = rows.get(t.manager);
      if (!row) {
        row = {
          manager: t.manager,
          display_name: owners.managers[t.manager]?.display_name ?? t.manager,
          seasons: 0,
          wins: 0,
          losses: 0,
          ties: 0,
          win_pct: 0,
          rings: 0,
          playoff_berths: 0,
          pf: 0,
          pa: 0,
          gross_earnings: 0,
          entry_fees_paid: 0,
          net_profit: 0,
        };
        rows.set(t.manager, row);
      }
      row.seasons += 1;
      row.wins += t.wins;
      row.losses += t.losses;
      row.ties += t.ties;
      row.pf += t.pf;
      row.pa += t.pa;
      if (t.final_rank === 1 && season.status === "final") row.rings += 1;
      if (t.made_winners_bracket) row.playoff_berths += 1;
      row.entry_fees_paid += fee;
      row.gross_earnings += season.finances.payouts
        .filter((p) => p.manager === t.manager)
        .reduce((s, p) => s + p.amount, 0);
    }
  }
  return [...rows.values()]
    .map((r) => ({
      ...r,
      pf: round1(r.pf),
      pa: round1(r.pa),
      win_pct: winPct(r.wins, r.losses, r.ties),
      net_profit: r.gross_earnings - r.entry_fees_paid,
    }))
    .sort((a, b) => b.net_profit - a.net_profit || a.manager.localeCompare(b.manager));
}

export interface H2HGameRow {
  year: number;
  week: number;
  a_score: number;
  b_score: number;
  playoff: boolean;
}
export interface H2HSummary {
  a: ManagerId;
  b: ManagerId;
  a_wins: number;
  b_wins: number;
  ties: number;
  a_pf: number;
  b_pf: number;
  games: H2HGameRow[];
}

export function headToHead(seasons: Season[], a: ManagerId, b: ManagerId): H2HSummary {
  const out: H2HSummary = { a, b, a_wins: 0, b_wins: 0, ties: 0, a_pf: 0, b_pf: 0, games: [] };
  for (const season of seasons) {
    const idOf = new Map(season.teams.map((t) => [t.manager, t.team_id]));
    const aId = idOf.get(a);
    const bId = idOf.get(b);
    if (aId === undefined || bId === undefined) continue;
    for (const week of season.weeks) {
      for (const g of week.games) {
        let aScore: number;
        let bScore: number;
        if (g.home === aId && g.away === bId) {
          aScore = g.home_score;
          bScore = g.away_score;
        } else if (g.home === bId && g.away === aId) {
          aScore = g.away_score;
          bScore = g.home_score;
        } else continue;
        if (aScore > bScore) out.a_wins += 1;
        else if (bScore > aScore) out.b_wins += 1;
        else out.ties += 1;
        out.a_pf += aScore;
        out.b_pf += bScore;
        out.games.push({
          year: season.year,
          week: week.week,
          a_score: aScore,
          b_score: bScore,
          playoff: g.is_playoff,
        });
      }
    }
  }
  out.a_pf = round1(out.a_pf);
  out.b_pf = round1(out.b_pf);
  return out;
}

export interface TrophyCaseEntry {
  year: number;
  champion: ManagerId | null;
  team_name: string | null;
  losers_champion: ManagerId | null;
}

export function trophyCase(seasons: Season[], brackets: BracketsFile): TrophyCaseEntry[] {
  return seasons
    .filter((s) => s.status === "final")
    .map((s) => {
      const champ = s.teams.find((t) => t.manager === s.champion) ?? null;
      const losers = brackets.brackets[String(s.year)]?.losers;
      const losersChamp = losers?.placements.find((p) => p.place === 1)?.manager ?? null;
      return {
        year: s.year,
        champion: s.champion,
        team_name: champ?.team_name ?? null,
        losers_champion: losersChamp,
      };
    })
    .sort((a, b) => b.year - a.year);
}

export function reigningChampion(seasons: Season[]): TrophyCaseEntry | null {
  const finals = seasons.filter((s) => s.status === "final" && s.champion);
  if (finals.length === 0) return null;
  const latest = finals.reduce((a, b) => (b.year > a.year ? b : a));
  const team = latest.teams.find((t) => t.manager === latest.champion);
  return {
    year: latest.year,
    champion: latest.champion,
    team_name: team?.team_name ?? null,
    losers_champion: null,
  };
}

export interface ShameEntry {
  year: number;
  manager: ManagerId;
  team_name: string;
  wins: number;
  losses: number;
}

/** Overall last place per final season (the worst Losers Bracket finisher where that format exists). */
export function hallOfShame(seasons: Season[]): ShameEntry[] {
  const out: ShameEntry[] = [];
  for (const s of seasons) {
    if (s.status !== "final" || !s.last_place) continue;
    const t = s.teams.find((x) => x.manager === s.last_place);
    if (!t) continue;
    out.push({ year: s.year, manager: t.manager, team_name: t.team_name, wins: t.wins, losses: t.losses });
  }
  return out.sort((a, b) => b.year - a.year);
}

export interface WeeklyHigh {
  year: number;
  week: number;
  manager: ManagerId;
  team_name: string;
  opponent: ManagerId;
  score: number;
  prize: number;
  tied_with: ManagerId[];
}

/** Highest single-week score in a season, all weeks counted (regular season and playoffs). */
export function seasonHighScore(season: Season, prize: number): WeeklyHigh | null {
  const byId = new Map(season.teams.map((t) => [t.team_id, t]));
  let best: { score: number; week: number; team: number; opp: number }[] = [];
  for (const week of season.weeks) {
    for (const g of week.games) {
      for (const [team, opp, score] of [
        [g.home, g.away, g.home_score],
        [g.away, g.home, g.away_score],
      ] as const) {
        if (best.length === 0 || score > best[0].score) best = [{ score, week: week.week, team, opp }];
        else if (score === best[0].score) best.push({ score, week: week.week, team, opp });
      }
    }
  }
  if (best.length === 0) return null;
  const top = best[0];
  const t = byId.get(top.team)!;
  return {
    year: season.year,
    week: top.week,
    manager: t.manager,
    team_name: t.team_name,
    opponent: byId.get(top.opp)?.manager ?? "",
    score: top.score,
    prize,
    tied_with: best.slice(1).map((b) => byId.get(b.team)?.manager ?? ""),
  };
}

export function currentSeasonHigh(seasons: Season[], currentYear: number, prize: number): WeeklyHigh | null {
  const season = seasons.find((s) => s.year === currentYear);
  return season ? seasonHighScore(season, prize) : null;
}

/** The scoreboard to show, or null (card hidden) when the season is over or ESPN has no current week. */
export function visibleScoreboard(file: ScoreboardFile, seasons: Season[], currentYear: number): ScoreboardFile | null {
  const season = seasons.find((s) => s.year === currentYear);
  if (!season || season.status !== "in_progress") return null;
  if (file.season !== currentYear || file.week == null || file.matchups.length === 0) return null;
  return file;
}

/** Key for a manager pair, "idA|idB" with idA < idB. */
export const pairKey = (a: ManagerId, b: ManagerId): string => (a < b ? `${a}|${b}` : `${b}|${a}`);

/** Power rankings to show, or null (sections hidden) when they are not for the current season or empty. */
export function visiblePowerRankings(file: PowerRankingsFile, currentYear: number): PowerRankingsFile | null {
  if (file.season !== currentYear || file.week == null || file.rankings.length === 0) return null;
  return file;
}

/** Predictions to show, or null when they are not for the current season or there is nothing to show. */
export function visiblePredictions(file: PredictionsFile, currentYear: number): PredictionsFile | null {
  if (file.season !== currentYear) return null;
  if (file.status === "in_progress" && file.teams.length > 0 && file.most_likely) return file;
  if (file.status === "final" && file.final.length > 0) return file;
  return null;
}

/** The current season's stored weekly rankings, oldest first. */
export function seasonPowerHistory(file: PowerRankingsHistoryFile, season: number): PowerHistoryEntry[] {
  return [...(file.seasons[String(season)] ?? [])].sort((a, b) => a.week - b.week);
}

/** Playoff ranking history for a season, sorted by week (a series separate from the regular season). */
export function seasonPlayoffPowerHistory(file: PowerRankingsHistoryFile, season: number): PowerHistoryEntry[] {
  return [...(file.playoff_seasons?.[String(season)] ?? [])].sort((a, b) => a.week - b.week);
}

/** The playoff section to show: null before the regular season is over or for another season. */
export function visiblePlayoffRankings(file: PowerRankingsFile, currentYear: number): PlayoffPowerRankings | null {
  if (file.season !== currentYear || !file.playoffs) return null;
  if (!file.playoffs.started && !file.regular_season_final) return null;
  return file.playoffs;
}

export function seasonPredictionsHistory(file: PredictionsHistoryFile, season: number): PredictionsHistoryEntry[] {
  return [...(file.seasons[String(season)] ?? [])].sort((a, b) => a.week - b.week);
}

/** Odds as a whole percent: "–" for none, "<1%" and ">99%" at the edges, "100%" when certain. */
export function formatOdds(p: number): string {
  if (p <= 0) return "–";
  if (p >= 1) return "100%";
  if (p < 0.005) return "<1%";
  if (p > 0.995) return ">99%";
  return `${Math.round(p * 100)}%`;
}

/** Latest week's awards of the in-progress current season, or null (card hidden) when there are none. */
export function currentWeekAwards(
  file: WeeklyAwardsFile,
  seasons: Season[],
  currentYear: number,
): WeeklyAwardsWeek | null {
  const season = seasons.find((s) => s.year === currentYear);
  if (!season || season.status !== "in_progress") return null;
  const weeks = file.seasons[String(currentYear)]?.weeks ?? [];
  return weeks.length === 0 ? null : weeks[weeks.length - 1];
}
