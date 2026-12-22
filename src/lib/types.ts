export type ManagerId = string;

export interface Meta {
  generated_at: string;
  is_mock: boolean;
  current_year: number;
  source: string;
}

export const PAYOUT_CATEGORIES = [
  "first",
  "second",
  "third",
  "regular_season_first",
  "losers_bracket_winner",
  "first_losers_bracket",
  "highest_week",
] as const;
export type PayoutCategory = (typeof PAYOUT_CATEGORIES)[number];

export type BracketFormat = "single8" | "dual6" | "none";

// ---- Hand-edited inputs ----
export interface OwnersMap {
  managers: Record<
    ManagerId,
    {
      display_name: string;
      aliases: string[];
      espn_owner_ids: string[];
      active_years: number[] | null;
    }
  >;
}

export interface DraftOrderEntry {
  choice: number;
  manager: ManagerId | null;
  note: string;
}

export interface LegacyPayout {
  manager: ManagerId;
  category: PayoutCategory;
  amount: number;
}

export interface LegacySeason {
  teams: number;
  buy_in: number;
  pot: number;
  rules?: Partial<Record<PayoutCategory, number>>;
  payouts?: LegacyPayout[];
  highest_week?: { manager: ManagerId; week: number | null; score: number };
  draft_order_next: DraftOrderEntry[] | null;
}

export interface LegacyOverrides {
  seasons: Record<string, LegacySeason>;
}

export type Lore = Record<string, string>;

// ---- Generated files ----
export interface TeamSeason {
  team_id: number;
  manager: ManagerId;
  team_name: string;
  wins: number;
  losses: number;
  ties: number;
  pf: number;
  pa: number;
  regular_season_rank: number;
  final_rank: number | null;
  losers_bracket_rank: number | null;
  made_winners_bracket: boolean;
}

export interface Game {
  home: number;
  away: number;
  home_score: number;
  away_score: number;
  is_playoff: boolean;
}

export interface SeasonPayout {
  manager: ManagerId;
  category: PayoutCategory;
  amount: number;
  computed: boolean;
  needs_review: boolean;
}

export interface Season {
  year: number;
  status: "final" | "in_progress";
  weeks_played: number;
  regular_season_weeks: number;
  teams: TeamSeason[];
  weeks: { week: number; games: Game[] }[];
  champion: ManagerId | null;
  last_place: ManagerId | null;
  finances: { buy_in: number; pot: number; payouts: SeasonPayout[] };
  scoring: Record<string, number>;
}
export interface SeasonsFile {
  meta: Meta;
  seasons: Season[];
}

export interface ScoreboardSide {
  team_id: number;
  manager: ManagerId;
  team_name: string;
  score: number;
}
export interface ScoreboardMatchup {
  home: ScoreboardSide;
  away: ScoreboardSide;
  status: "final" | "in_progress" | "scheduled";
  is_playoff: boolean;
}
export interface ScoreboardFile {
  meta: Meta;
  season: number | null;
  week: number | null;
  matchups: ScoreboardMatchup[];
}

export interface PowerRecord {
  wins: number;
  losses: number;
  ties: number;
}
export interface PowerComponents {
  points_for: number;
  all_play: number;
  recent_form: number;
  win_pct: number;
}
export interface PowerRankingRow {
  team_id: number;
  manager: ManagerId;
  team_name: string;
  rank: number;
  previous_rank: number | null;
  /** Positive = moved up since the previous stored ranking. Null when there is no earlier week. */
  change: number | null;
  score: number;
  record: PowerRecord;
  points_for: number;
  all_play: PowerRecord & { pct: number };
  recent_form: { average: number; scores: number[] };
  win_pct: number;
  normalized: PowerComponents;
  reason: string;
}
export interface PlayoffPowerRow extends PowerRankingRow {
  points_per_game: number;
  /** Weeks played: regular-season weeks plus counting playoff scoring periods (a bye is not a game). */
  games: number;
}
export interface PlayoffEliminated {
  team_id: number;
  manager: ManagerId;
  team_name: string;
  /** Overall place decided by the team's last game (1-6 Winners Bracket, 7-12 Losers Bracket). */
  finish: number;
  eliminated_week: number;
  record: PowerRecord;
  points_for: number;
  points_per_game: number;
}
export interface PlayoffPowerRankings {
  /** False until the first playoff week is complete. */
  started: boolean;
  /** True after the last playoff week: nobody is left to rank. */
  complete: boolean;
  week: number | null;
  /** Playoff round of `week` (1 = first playoff week). */
  round: number | null;
  next_week: number | null;
  formula: { weights: PowerComponents; form_weeks: number; normalization: string };
  rankings: PlayoffPowerRow[];
  eliminated: PlayoffEliminated[];
}
export interface PowerRankingsFile {
  meta: Meta;
  season: number | null;
  week: number | null;
  formula: { weights: PowerComponents; form_weeks: number; normalization: string };
  rankings: PowerRankingRow[];
  /** True once `week` is the last regular-season week: the ranking above is frozen. */
  regular_season_final: boolean;
  playoffs: PlayoffPowerRankings;
}
export interface PowerHistoryEntry {
  week: number;
  teams: { team_id: number; manager: ManagerId; rank: number; score: number }[];
}
export interface PowerRankingsHistoryFile {
  meta: Meta;
  seasons: Record<string, PowerHistoryEntry[]>;
  /** Playoff power rankings per completed playoff week, a separate append-only series. */
  playoff_seasons: Record<string, PowerHistoryEntry[]>;
}
export interface PredictionsHistoryEntry {
  week: number;
  teams: { team_id: number; manager: ManagerId; playoff_odds: number; title_odds: number }[];
}
export interface PredictionsHistoryFile {
  meta: Meta;
  seasons: Record<string, PredictionsHistoryEntry[]>;
}
export interface PredictionTeam {
  team_id: number;
  manager: ManagerId;
  team_name: string;
  wins: number;
  losses: number;
  ties: number;
  points_for: number;
  mean_score: number;
  std_score: number;
  projected_wins: number;
  projected_record: { wins: number; losses: number };
  /** Index 0 = seed 1. */
  seed_odds: number[];
  winners_bracket_odds: number;
  bye_odds: number;
  champion_odds: number;
  losers_champion_odds: number;
  /** Index 0 = draft choice 1. */
  draft_odds: number[];
}
export interface PredictedGame {
  id: string;
  week: number;
  top: number;
  bottom: number;
  winner: number;
  known: boolean;
  top_win_prob: number;
}
export interface PredictionFinalRow {
  team_id: number;
  manager: ManagerId;
  team_name: string;
  wins: number;
  losses: number;
  ties: number;
  points_for: number;
  final_rank: number;
  draft_choice: number | null;
}
export interface PredictionsFile {
  meta: Meta;
  season: number | null;
  status: "none" | "in_progress" | "final";
  week: number | null;
  simulations: number;
  seed: string | null;
  model: {
    half_life_weeks: number;
    std_prior_weeks: number;
    espn_projection: { used: boolean; weeks: number[]; weight: number };
  } | null;
  regular_season_weeks: number | null;
  remaining_games: number;
  teams: PredictionTeam[];
  most_likely: {
    /** Team ids by seed 1..12. */
    seeds: number[];
    games: PredictedGame[];
    winners_places: number[];
    losers_places: number[];
    /** Team ids by draft choice 1..12. */
    draft_order: number[];
  } | null;
  final: PredictionFinalRow[];
}

export interface BracketSide {
  seed: number;
  team_id: number;
  score: number | null;
}
export interface BracketMatchup {
  id: string;
  top: BracketSide | null;
  bottom: BracketSide | null;
  winner_team_id: number | null;
  /** Rule-based brackets (2024 on): a bye card has only `top`. */
  bye?: boolean;
  /** ESPN scoring week the game is read from. */
  week?: number | null;
  /** Both teams are known and finished the week, but ESPN has no matchup between them that week. */
  no_espn_game?: boolean;
  /** Placement games only, e.g. "5th place game". */
  label?: string;
  /** Overall league places the game decides, e.g. [11, 12]. */
  overall_places?: number[];
  /** What the game is played for (2026 on): money, draft choices, or the next game. */
  stakes?: { winner: string; loser: string };
}
export interface BracketRound {
  round: number;
  name: string;
  matchups: BracketMatchup[];
}
export interface BracketPlacement {
  place: number;
  team_id: number;
  manager: ManagerId;
  /** League-wide place; the Losers Bracket 1st is 7th overall. Rule-based brackets only. */
  overall_place?: number;
}
export interface BracketTree {
  seeds: { seed: number; team_id: number; bye?: boolean }[];
  rounds: BracketRound[];
  /** Rule-based brackets: games outside the tree (3rd and 5th place). */
  placement_games?: BracketMatchup[];
  /** Rule-based brackets: one line per game ESPN has no matching matchup for. */
  notes?: string[];
  placements: BracketPlacement[];
}
export interface DraftOrderNext {
  choice: number;
  manager: ManagerId | null;
  source: string;
  confirmed: boolean;
}
export interface SeasonBracket {
  format: BracketFormat;
  winners: BracketTree | null;
  losers: BracketTree | null;
  draft_order_next: DraftOrderNext[] | null;
}
export interface BracketsFile {
  meta: Meta;
  brackets: Record<string, SeasonBracket>;
}

export interface H2HGame {
  year: number;
  week: number;
  score: number;
  opp_score: number;
  playoff: boolean;
}
export interface H2HRecord {
  wins: number;
  losses: number;
  ties: number;
  pf: number;
  pa: number;
  games: H2HGame[];
}
export interface ManagerSeasonLine {
  year: number;
  team_name: string;
  wins: number;
  losses: number;
  pf: number;
  pa: number;
  final_rank: number | null;
  earnings: number;
  fee: number;
}
export interface ManagerCareer {
  wins: number;
  losses: number;
  ties: number;
  win_pct: number;
  pf: number;
  pa: number;
  rings: number;
  losers_bracket_titles: number;
  playoff_berths: number;
  gross_earnings: number;
  entry_fees_paid: number;
  net_profit: number;
  median_wins: number;
  median_losses: number;
}
export interface Manager {
  id: ManagerId;
  display_name: string;
  seasons_played: number[];
  /** False when the manager played fewer than rules.all_time.min_seasons seasons. */
  all_time_eligible: boolean;
  career: ManagerCareer;
  by_season: ManagerSeasonLine[];
  h2h: Record<ManagerId, H2HRecord>;
}
export interface ManagersFile {
  meta: Meta;
  managers: Manager[];
}

export interface RecordWeek {
  score: number;
  manager: ManagerId;
  team_name: string;
  year: number;
  week: number;
  opponent: ManagerId;
  is_playoff: boolean;
}
export interface RecordGame {
  margin: number;
  winner: ManagerId;
  loser: ManagerId;
  winner_score: number;
  loser_score: number;
  year: number;
  week: number;
  is_playoff: boolean;
}
export interface RecordSeasonPf {
  pf: number;
  manager: ManagerId;
  year: number;
}
export interface PctRecordWeek extends RecordWeek {
  pct: number;
  season_avg: number;
}
export interface PctRecordGame extends RecordGame {
  pct: number;
  season_avg: number;
}
export interface PctRecordSeasonPf extends RecordSeasonPf {
  pct: number;
  season_avg: number;
}
export interface SeasonLevel {
  year: number;
  avg_weekly_score: number;
}
export interface RecordsFile {
  meta: Meta;
  records: {
    percent: {
      highest_week: PctRecordWeek[];
      lowest_week: PctRecordWeek[];
      biggest_blowout: PctRecordGame[];
      highest_season_pf: PctRecordSeasonPf[];
    };
    season_levels: SeasonLevel[];
    highest_week: RecordWeek[];
    lowest_week: RecordWeek[];
    biggest_blowout: RecordGame[];
    closest_game: RecordGame[];
    highest_season_pf: RecordSeasonPf[];
    current_season_high: (RecordWeek & { prize: number }) | null;
  };
}

export interface DraftAward {
  player: string;
  position: string;
  manager: ManagerId;
  round: number | null;
  pick: number | null;
  price: number | null;
  pos_finish: number;
  points: number;
  score: number;
}
export interface DraftAwardsFile {
  meta: Meta;
  seasons: Record<
    string,
    { draft_type: "snake" | "auction"; steals: DraftAward[]; busts: DraftAward[] }
  >;
}

export interface WaiverGem {
  player: string;
  position: string;
  manager: ManagerId;
  acquired_week: number;
  acquisition: "WAIVER" | "FA";
  points_for_team: number;
}
export interface WaiverGemsFile {
  meta: Meta;
  seasons: Record<string, WaiverGem[]>;
}

export interface WaiverActivityTeam {
  manager: ManagerId;
  claims: number;
  free_agent_adds: number;
  total: number;
}
export interface WaiverActivitySeason {
  status: "final" | "in_progress";
  available: boolean;
  /** Why the season is not available; null when it is. */
  reason: string | null;
  periods_checked: number;
  periods_with_records: number;
  teams: WaiverActivityTeam[];
  leaders: ManagerId[];
  leader_total: number | null;
  total_moves: number | null;
}
export interface WaiverActivityAllTime {
  manager: ManagerId;
  claims: number;
  free_agent_adds: number;
  total: number;
  seasons_counted: number;
  seasons_led: number;
  best_total: number;
  best_year: number | null;
}
export interface WaiverActivityFile {
  meta: Meta;
  seasons: Record<string, WaiverActivitySeason>;
  all_time: WaiverActivityAllTime[];
}
export interface MedianLine {
  w: number;
  l: number;
  t: number;
  rank: number;
}
export interface MedianTeam {
  team_id: number;
  manager: ManagerId;
  actual: MedianLine;
  median: MedianLine;
  rank_change: number;
  playoff_shift: "gained" | "lost" | "none";
}
export interface MedianStandingsFile {
  meta: Meta;
  seasons: Record<string, { teams: MedianTeam[] }>;
  all_time: {
    manager: ManagerId;
    median_wins: number;
    median_losses: number;
    median_win_pct: number;
    actual_win_pct: number;
    diff: number;
  }[];
}

export interface UnmappedOwnersFile {
  meta: Meta;
  unmapped: { year: number; owner_id: string; display_name: string; team_name: string }[];
}

export interface LuckTeam {
  team_id: number;
  manager: ManagerId;
  team_name: string;
  games: number;
  actual_wins: number;
  expected_wins: number;
  luck: number;
}
export interface LuckSeasonPick {
  year: number;
  manager: ManagerId;
  team_name: string;
  actual_wins: number;
  expected_wins: number;
  luck: number;
}
export interface LuckFile {
  meta: Meta;
  seasons: Record<string, { teams: LuckTeam[] }>;
  all_time: {
    manager: ManagerId;
    seasons: number;
    games: number;
    actual_wins: number;
    expected_wins: number;
    luck: number;
  }[];
  luckiest: LuckSeasonPick | null;
  unluckiest: LuckSeasonPick | null;
}

export interface LineupTopBench {
  player_id: number;
  name: string | null;
  position: string | null;
  points: number;
}
export interface LineupBlunder {
  week: number;
  team_id: number;
  manager: ManagerId;
  team_name: string;
  actual: number;
  optimal: number;
  bench_left: number;
  top_bench: LineupTopBench | null;
}
export interface LineupTeamSeason {
  team_id: number;
  manager: ManagerId;
  team_name: string;
  weeks: number;
  actual: number;
  optimal: number;
  bench_left: number;
  efficiency: number;
  perfect_weeks: number;
  unknown_players: number;
}
export interface LineupWeekRow {
  team_id: number;
  manager: ManagerId;
  team_name: string;
  week: number;
  actual: number;
  optimal: number;
  bench_left: number;
  efficiency: number;
  unknown_players: number;
}
/** Lineup numbers for one set of team-weeks (the regular season, or the playoffs). */
export interface LineupSection {
  available: boolean;
  reason: string | null;
  weeks: number[];
  score_mismatch_weeks: number;
  teams: LineupTeamSeason[];
  rows: LineupWeekRow[];
  weekly_blunders: LineupBlunder[];
  best_setters: ManagerId[];
  worst_setters: ManagerId[];
}
/** Top-level fields are the regular season only; `playoffs` holds the counting playoff team-weeks separately. */
export interface LineupSeason extends LineupSection {
  status: "final" | "in_progress";
  playoffs: LineupSection;
}
export interface LineupAllTime {
  manager: ManagerId;
  seasons: number;
  weeks: number;
  actual: number;
  optimal: number;
  bench_left: number;
  efficiency: number;
  perfect_weeks: number;
  best_year: number | null;
  best_efficiency: number | null;
  worst_year: number | null;
  worst_efficiency: number | null;
}
export interface LineupEfficiencyFile {
  meta: Meta;
  seasons: Record<string, LineupSeason>;
  all_time: LineupAllTime[];
  biggest_blunder: (LineupBlunder & { year: number }) | null;
  /** Same table over playoff team-weeks only. */
  all_time_playoffs: LineupAllTime[];
  biggest_playoff_blunder: (LineupBlunder & { year: number }) | null;
}
export interface DraftBoardPick {
  overall: number;
  round: number;
  round_pick: number;
  team_id: number;
  manager: ManagerId;
  team_name: string;
  player_id: number;
  /** "Unknown player (ESPN id N)" when ESPN's data has no name. */
  player: string;
  name_known: boolean;
  /** null when the position could not be worked out. */
  position: string | null;
  /** Auction price; null for snake drafts. */
  price: number | null;
}
export interface DraftBoardSeason {
  status: "final" | "in_progress";
  available: boolean;
  reason: string | null;
  draft_type: "snake" | "auction" | null;
  pick_count: number;
  missing_names: number;
  unknown_positions: number;
  picks: DraftBoardPick[];
}
export type DraftPositionCounts = Record<string, number>;
export interface DraftTendency {
  manager: ManagerId;
  seasons: number;
  unknown_positions: number;
  rounds_1_2: { overall: DraftPositionCounts; by_year: Record<string, DraftPositionCounts> };
  first_pick: Record<string, { seasons: number; average: number | null }>;
}
export interface DraftBoardFile {
  meta: Meta;
  seasons: Record<string, DraftBoardSeason>;
  tendencies: DraftTendency[];
}
export const AWARD_KEYS = [
  "high_score",
  "low_score",
  "biggest_blowout",
  "closest_game",
  "most_points_in_loss",
  "fewest_points_in_win",
] as const;
export type AwardKey = (typeof AWARD_KEYS)[number];
export interface AwardEntry {
  manager: ManagerId;
  team_name: string;
  opponent: ManagerId;
  opponent_team_name: string;
  score: number;
  opponent_score: number;
}
export interface WeeklyAwardsWeek {
  week: number;
  is_playoff: boolean;
  awards: Record<AwardKey, AwardEntry[]>;
}
export interface WeeklyAwardsFile {
  meta: Meta;
  seasons: Record<string, { weeks: WeeklyAwardsWeek[] }>;
}
export interface HeadToHeadLine {
  opponent: ManagerId;
  games: number;
  wins: number;
  losses: number;
  ties: number;
  win_pct: number;
  pf: number;
  pa: number;
}
export interface HeadToHeadManager {
  opponents: HeadToHeadLine[];
  /** Worst win percentage against an opponent met at least min_games times. */
  nemesis: HeadToHeadLine | null;
  /** Best win percentage against an opponent met at least min_games times. */
  favorite_victim: HeadToHeadLine | null;
  /** "current_members" when the manager has a team this season (rivals come only from current members), else "all". */
  rival_pool: "current_members" | "all";
}
export interface HeadToHeadFile {
  meta: Meta;
  min_games: number;
  managers: Record<ManagerId, HeadToHeadManager>;
}

/** Numeric rules written from the Python constants (scripts/hof/rules.py). */
export interface RulesFile {
  meta: Meta;
  draft_awards: {
    top_n: number;
    steal_round: number;
    steal_price: number;
    steal_finish: number;
    bust_round: number;
    bust_price: number;
    special_positions: string[];
    special_early_rank: number;
    special_bust_bottom: number;
    special_late_rank: number;
    special_steal_top: number;
  };
  predictions: {
    n_sims: number;
    half_life_weeks: number;
    std_prior_weeks: number;
    projection_weight: number;
    n_teams: number;
    n_playoff: number;
  };
  power_rankings: { weights: Record<string, number>; form_weeks: number; normalization: string };
  /** Playoff power rankings: same weights, points per game, scaled across the teams still playing. */
  playoff_power_rankings: { weights: Record<string, number>; form_weeks: number; normalization: string; points: string };
  /** A manager needs this many seasons (the one in progress counts) to appear in all-time and rivalry stats. */
  all_time: { min_seasons: number };
  head_to_head: { min_games: number; active_managers_use_current_members: boolean };
  records: { top_n: number; fee_start_year: number };
  draft_order: { bracket_first_year: number; non_money_pick_first_year: number };
}

export interface DraftPick {
  choice: number;
  manager: ManagerId;
  slot: number;
  picked_at: string;
}
export interface DraftSelectionsFile {
  seasons: Record<string, { picks: DraftPick[] }>;
}
