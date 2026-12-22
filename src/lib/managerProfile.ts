// Manager profile view model built only from the generated files, so it can be unit tested with fixtures.
import { formatRecord } from "./format";
import { seasonFee, winPct } from "./selectors";
import type {
  DraftAward,
  DraftAwardsFile,
  HeadToHeadFile,
  HeadToHeadLine,
  LineupAllTime,
  LineupEfficiencyFile,
  LuckFile,
  ManagerCareer,
  ManagerId,
  ManagersFile,
  OwnersMap,
  PowerRankingRow,
  PowerRankingsFile,
  Season,
  WaiverActivityAllTime,
  WaiverActivityFile,
  WaiverGem,
  WaiverGemsFile,
} from "./types";

export interface ProfileSources {
  owners: OwnersMap;
  seasons: Season[];
  managers: ManagersFile;
  draftAwards: DraftAwardsFile;
  waiverGems: WaiverGemsFile;
  waiverActivity: WaiverActivityFile;
  luck: LuckFile;
  lineup: LineupEfficiencyFile;
  headToHead: HeadToHeadFile;
  power: PowerRankingsFile | null;
  /** Seasons a manager needs to appear in all-time and rivalry stats. */
  minSeasons: number;
}

export interface ProfileSeason {
  year: number;
  team_name: string;
  record: string;
  win_pct: number;
  pf: number;
  final_rank: number | null;
  champion: boolean;
  losers_champion: boolean;
  earnings: number;
  fee: number;
  in_progress: boolean;
}

export interface ProfileOpponent extends HeadToHeadLine {
  name: string;
}

export interface ManagerProfile {
  id: ManagerId;
  name: string;
  career: ManagerCareer | null;
  seasons: ProfileSeason[];
  titles: number[];
  losers_titles: number[];
  best_season: ProfileSeason | null;
  worst_season: ProfileSeason | null;
  best_steal: (DraftAward & { year: number }) | null;
  worst_bust: (DraftAward & { year: number }) | null;
  best_gem: (WaiverGem & { year: number }) | null;
  waiver: WaiverActivityAllTime | null;
  luck: LuckFile["all_time"][number] | null;
  lineup: LineupAllTime | null;
  /** Playoff team-weeks only, separate from `lineup` (regular season). */
  lineup_playoffs: LineupAllTime | null;
  h2h: ProfileOpponent[];
  nemesis: ProfileOpponent | null;
  favorite_victim: ProfileOpponent | null;
  min_games: number;
  /** "current_members" for a manager with a team this season: nemesis and victim come only from current members. */
  rival_pool: "current_members" | "all";
  /** False when the manager has too few seasons for all-time stats, nemesis and favorite victim. */
  all_time_eligible: boolean;
  min_seasons: number;
  power: PowerRankingRow | null;
}

/** Every manager id that has a profile page, in managers.json order. */
export const profileIds = (managers: ManagersFile): ManagerId[] => managers.managers.map((m) => m.id);

function pickBest<T>(items: T[], score: (t: T) => number): T | null {
  let best: T | null = null;
  for (const it of items) if (best === null || score(it) > score(best)) best = it;
  return best;
}

/** One manager's profile. Missing data gives nulls and empty lists. */
export function buildManagerProfile(src: ProfileSources, id: ManagerId): ManagerProfile {
  const name = (m: ManagerId) => src.owners.managers[m]?.display_name ?? m;
  const manager = src.managers.managers.find((m) => m.id === id) ?? null;
  const seasons: ProfileSeason[] = [];
  for (const s of [...src.seasons].sort((a, b) => a.year - b.year)) {
    const t = s.teams.find((x) => x.manager === id);
    if (!t) continue;
    const final = s.status === "final";
    const line = manager?.by_season.find((b) => b.year === s.year);
    seasons.push({
      year: s.year,
      team_name: t.team_name,
      record: formatRecord(t.wins, t.losses, t.ties),
      win_pct: winPct(t.wins, t.losses, t.ties),
      pf: t.pf,
      final_rank: t.final_rank,
      champion: final && t.final_rank === 1,
      losers_champion: final && t.losers_bracket_rank === 1,
      earnings: line?.earnings ?? 0,
      fee: line?.fee ?? seasonFee(s),
      in_progress: !final,
    });
  }
  const finished = seasons.filter((s) => !s.in_progress);
  // Best and worst season: win percentage, then points for.
  const rank = (s: ProfileSeason) => s.win_pct * 10000 + s.pf / 1000;
  const pickYear = <T extends { manager: ManagerId }>(rows: Record<string, T[]>, score: (t: T) => number) =>
    pickBest(
      Object.entries(rows).flatMap(([y, list]) =>
        list.filter((r) => r.manager === id).map((r) => ({ ...r, year: Number(y) })),
      ),
      score,
    );
  const steals = Object.fromEntries(Object.entries(src.draftAwards.seasons).map(([y, d]) => [y, d.steals]));
  const busts = Object.fromEntries(Object.entries(src.draftAwards.seasons).map(([y, d]) => [y, d.busts]));
  const h2h = src.headToHead.managers[id];
  const eligible = manager?.all_time_eligible ?? true;
  const withName = (l: HeadToHeadLine | null | undefined): ProfileOpponent | null =>
    l ? { ...l, name: name(l.opponent) } : null;
  return {
    id,
    name: name(id),
    career: manager?.career ?? null,
    seasons,
    titles: seasons.filter((s) => s.champion).map((s) => s.year),
    losers_titles: seasons.filter((s) => s.losers_champion).map((s) => s.year),
    best_season: pickBest(finished, rank),
    worst_season: pickBest(finished, (s) => -rank(s)),
    best_steal: pickYear(steals, (d) => d.score),
    worst_bust: pickYear(busts, (d) => d.score),
    best_gem: pickYear(src.waiverGems.seasons, (g) => g.points_for_team),
    waiver: src.waiverActivity.all_time.find((w) => w.manager === id) ?? null,
    luck: src.luck.all_time.find((l) => l.manager === id) ?? null,
    lineup: src.lineup.all_time.find((l) => l.manager === id) ?? null,
    lineup_playoffs: (src.lineup.all_time_playoffs ?? []).find((l) => l.manager === id) ?? null,
    h2h: (h2h?.opponents ?? [])
      .map((o) => ({ ...o, name: name(o.opponent) }))
      .sort((a, b) => b.games - a.games || a.name.localeCompare(b.name)),
    nemesis: eligible ? withName(h2h?.nemesis) : null,
    favorite_victim: eligible ? withName(h2h?.favorite_victim) : null,
    min_games: src.headToHead.min_games,
    rival_pool: h2h?.rival_pool ?? "all",
    all_time_eligible: eligible,
    min_seasons: src.minSeasons,
    power: src.power?.rankings.find((r) => r.manager === id) ?? null,
  };
}
