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
