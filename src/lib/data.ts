// Typed build-time loaders for the JSON files in src/data.
import brackets from "@/data/brackets.json";
import draftAwards from "@/data/draft_awards.json";
import draftBoard from "@/data/draft_board.json";
import draftSelections from "@/data/draft_selections.json";
import headToHead from "@/data/head_to_head.json";
import lastRefresh from "@/data/last_refresh.json";
import legacyOverrides from "@/data/legacy_overrides.json";
import lore from "@/data/lore.json";
import lineupEfficiency from "@/data/lineup_efficiency.json";
import luck from "@/data/luck.json";
import managers from "@/data/managers.json";
import medianStandings from "@/data/median_standings.json";
import ownersMap from "@/data/owners_map.json";
import rules from "@/data/rules.json";
import powerRankings from "@/data/power_rankings.json";
import powerRankingsHistory from "@/data/power_rankings_history.json";
import predictionsHistory from "@/data/predictions_history.json";
import predictions from "@/data/predictions.json";
import records from "@/data/records.json";
import scoreboard from "@/data/scoreboard.json";
import seasons from "@/data/seasons.json";
import unmappedOwners from "@/data/unmapped_owners.json";
import waiverActivity from "@/data/waiver_activity.json";
import waiverGems from "@/data/waiver_gems.json";
import weeklyAwards from "@/data/weekly_awards.json";
import type {
  BracketsFile,
  DraftAwardsFile,
  DraftBoardFile,
  DraftSelectionsFile,
  HeadToHeadFile,
  LegacyOverrides,
  LineupEfficiencyFile,
  LuckFile,
  Lore,
  ManagersFile,
  MedianStandingsFile,
  Meta,
  OwnersMap,
  PowerRankingsFile,
  PowerRankingsHistoryFile,
  PredictionsFile,
  PredictionsHistoryFile,
  RecordsFile,
  RulesFile,
  ScoreboardFile,
  Season,
  SeasonsFile,
  UnmappedOwnersFile,
  WaiverActivityFile,
  WaiverGemsFile,
  WeeklyAwardsFile,
} from "./types";

// JSON imports widen literal unions (e.g. "final" to string), so cast once here.
export const getSeasonsFile = (): SeasonsFile => seasons as unknown as SeasonsFile;
export const getBracketsFile = (): BracketsFile => brackets as unknown as BracketsFile;
export const getManagersFile = (): ManagersFile => managers as unknown as ManagersFile;
export const getRecordsFile = (): RecordsFile => records as unknown as RecordsFile;
export const getDraftAwardsFile = (): DraftAwardsFile => draftAwards as unknown as DraftAwardsFile;
export const getDraftBoardFile = (): DraftBoardFile => draftBoard as unknown as DraftBoardFile;
export const getDraftSelections = (): DraftSelectionsFile =>
  draftSelections as unknown as DraftSelectionsFile;
export const getWaiverGemsFile = (): WaiverGemsFile => waiverGems as unknown as WaiverGemsFile;
export const getWaiverActivityFile = (): WaiverActivityFile =>
  waiverActivity as unknown as WaiverActivityFile;
export const getMedianStandingsFile = (): MedianStandingsFile =>
  medianStandings as unknown as MedianStandingsFile;
export const getHeadToHeadFile = (): HeadToHeadFile => headToHead as unknown as HeadToHeadFile;
export const getRulesFile = (): RulesFile => rules as unknown as RulesFile;
export const getLuckFile = (): LuckFile => luck as unknown as LuckFile;
export const getLineupEfficiencyFile = (): LineupEfficiencyFile =>
  lineupEfficiency as unknown as LineupEfficiencyFile;
export const getWeeklyAwardsFile = (): WeeklyAwardsFile =>
  weeklyAwards as unknown as WeeklyAwardsFile;
/** When a real refresh run last fetched ESPN (ISO, UTC). Every "Updated" label reads this. */
export const getLastRefresh = (): string => (lastRefresh as { fetched_at: string }).fetched_at;
export const getScoreboardFile = (): ScoreboardFile => scoreboard as unknown as ScoreboardFile;
export const getPowerRankingsFile = (): PowerRankingsFile => powerRankings as unknown as PowerRankingsFile;
export const getPowerRankingsHistoryFile = (): PowerRankingsHistoryFile =>
  powerRankingsHistory as unknown as PowerRankingsHistoryFile;
export const getPredictionsHistoryFile = (): PredictionsHistoryFile =>
  predictionsHistory as unknown as PredictionsHistoryFile;
export const getPredictionsFile = (): PredictionsFile => predictions as unknown as PredictionsFile;
export const getUnmappedOwnersFile = (): UnmappedOwnersFile =>
  unmappedOwners as unknown as UnmappedOwnersFile;
export const getOwnersMap = (): OwnersMap => ownersMap as unknown as OwnersMap;
export const getLegacyOverrides = (): LegacyOverrides =>
  legacyOverrides as unknown as LegacyOverrides;
export const getLore = (): Lore => lore as Lore;

/** Seasons a manager needs to appear in all-time and rivalry stats (MIN_SEASONS_ALL_TIME in the generator). */
export const getMinSeasonsAllTime = (): number => getRulesFile().all_time.min_seasons;
/** Manager ids that appear in all-time and rivalry stats. */
export const getAllTimeEligibleIds = (): Set<string> =>
  new Set(getManagersFile().managers.filter((m) => m.all_time_eligible).map((m) => m.id));
export const getSeasons = (): Season[] => getSeasonsFile().seasons;
export const getSeason = (year: number): Season | undefined =>
  getSeasons().find((s) => s.year === year);
export const getSeasonYears = (): number[] => getSeasons().map((s) => s.year);

export function getAllMeta(): Meta[] {
  return [
    getSeasonsFile().meta,
    getBracketsFile().meta,
    getManagersFile().meta,
    getRecordsFile().meta,
    getDraftAwardsFile().meta,
    getDraftBoardFile().meta,
    getWaiverGemsFile().meta,
    getWaiverActivityFile().meta,
    getMedianStandingsFile().meta,
    getScoreboardFile().meta,
    getPowerRankingsFile().meta,
    getPowerRankingsHistoryFile().meta,
    getPredictionsFile().meta,
    getPredictionsHistoryFile().meta,
    getLuckFile().meta,
    getHeadToHeadFile().meta,
    getRulesFile().meta,
    getWeeklyAwardsFile().meta,
    getLineupEfficiencyFile().meta,
    getUnmappedOwnersFile().meta,
  ];
}

export const isMockData = (): boolean => getAllMeta().some((m) => m.is_mock);

export function displayName(id: string | null | undefined): string {
  if (!id) return "TBD";
  return getOwnersMap().managers[id]?.display_name ?? id;
}
