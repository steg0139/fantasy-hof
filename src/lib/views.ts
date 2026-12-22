// Server-side helpers that shape loaded data into small, serializable props for pages and client views.
import type { BracketSeasonView } from "@/components/BracketsView";
import type { StandingsSeasonView } from "@/components/StandingsView";
import type { PayoutLine } from "@/components/PayoutCard";
import type { TeamLabel } from "@/components/BracketTree";
import type { AwardsRows } from "@/components/AwardsList";
import type { WaiverActivityView, WaiverSeasonView } from "@/components/WaiverActivity";
import type { LineupBlunderView, LineupSeasonView, LineupSectionView } from "@/components/LineupView";
import type { DraftBoardSeasonView, DraftDayViewData } from "@/components/DraftDayView";
import { picksFor } from "./draftSlots/storage";
import { displayName, getBracketsFile, getDraftBoardFile, getDraftSelections, getLastRefresh, getLineupEfficiencyFile, getMinSeasonsAllTime, getSeasonYears, getSeasons, getWaiverActivityFile } from "./data";
import { formatPct, formatRecord, ordinal } from "./format";
import { AWARD_KEYS, type LineupBlunder, type LineupSection, type PayoutCategory, type Season, type WeeklyAwardsWeek } from "./types";

export const PAYOUT_LABELS: Record<PayoutCategory, string> = {
  first: "Champion",
  second: "Runner-up",
  third: "Third place",
  regular_season_first: "Regular season 1st",
  losers_bracket_winner: "Losers Bracket winner",
  first_losers_bracket: "First Losers Bracket win",
  highest_week: "Highest single week",
};

export function payoutLines(season: Season): PayoutLine[] {
  return season.finances.payouts.map((p) => ({
    manager: displayName(p.manager),
    mid: p.manager,
    category: PAYOUT_LABELS[p.category] ?? p.category,
    amount: p.amount,
    computed: p.computed,
    needs_review: p.needs_review,
  }));
}

export function teamLabels(season: Season): Record<number, TeamLabel> {
  return Object.fromEntries(
    season.teams.map((t) => [t.team_id, { name: t.team_name, manager: displayName(t.manager), mid: t.manager }]),
  );
}

/** Chosen draft slot per choice number for one draft year (empty when nothing is chosen yet). */
function slotsByChoice(draftYear: number): Map<number, number> {
  return new Map(picksFor(getDraftSelections(), draftYear).map((p) => [p.choice, p.slot]));
}

export function bracketSeasonViews(): BracketSeasonView[] {
  const brackets = getBracketsFile().brackets;
  return getSeasons().map((s) => {
    const b = brackets[String(s.year)];
    const slots = slotsByChoice(s.year + 1);
    return {
      year: s.year,
      status: s.status,
      format: b?.format ?? "none",
      winners: b?.winners ?? null,
      losers: b?.losers ?? null,
      draft_order:
        b?.draft_order_next?.map((d) => ({
          choice: d.choice,
          manager: displayName(d.manager),
          mid: d.manager,
          source: d.source.replace(/_/g, " "),
          confirmed: d.confirmed,
          slot: slots.get(d.choice) ?? null,
        })) ?? null,
      labels: teamLabels(s),
      pot: s.finances.pot,
      payouts: payoutLines(s),
    };
  });
}

function playoffResult(t: Season["teams"][number]): string {
  if (t.final_rank === 1) return "Champion";
  if (t.final_rank === 2) return "Runner-up";
  if (t.final_rank === 3) return "Third place";
  return t.made_winners_bracket ? "Made playoffs" : "Missed playoffs";
}

export function standingsSeasonViews(): StandingsSeasonView[] {
  return getSeasons().map((s) => {
    const made = s.teams.filter((t) => t.made_winners_bracket).length;
    return {
      year: s.year,
      status: s.status,
      cutoff: made > 0 ? made : null,
      rows: [...s.teams]
        .sort((a, b) => a.regular_season_rank - b.regular_season_rank)
        .map((t) => {
          const games = t.wins + t.losses + t.ties;
          return {
            team_id: t.team_id,
            rank: t.regular_season_rank,
            manager: displayName(t.manager),
            mid: t.manager,
            team_name: t.team_name,
            record: formatRecord(t.wins, t.losses, t.ties),
            win_pct: formatPct(games ? (t.wins + 0.5 * t.ties) / games : 0),
            pf: t.pf,
            pa: t.pa,
            playoff_result: playoffResult(t),
            finish: t.final_rank == null ? "\u2013" : ordinal(t.final_rank),
          };
        }),
    };
  });
}

export function waiverActivityView(): WaiverActivityView {
  const file = getWaiverActivityFile();
  const seasons: WaiverSeasonView[] = [...getSeasonYears()]
    .sort((a, b) => b - a)
    .map((year) => {
      const s = file.seasons[String(year)];
      if (!s || !s.available) {
        return {
          year,
          status: s?.status ?? "final",
          available: false,
          reason: s?.reason ?? "No waiver activity data for this season.",
          leaders: [],
          leader_total: null,
          total_moves: null,
          rows: [],
        };
      }
      return {
        year,
        status: s.status,
        available: true,
        reason: null,
        leaders: s.leaders.map(displayName),
        leader_total: s.leader_total,
        total_moves: s.total_moves,
        rows: s.teams.map((t) => ({
          manager: displayName(t.manager),
          mid: t.manager,
          claims: t.claims,
          free_agent_adds: t.free_agent_adds,
          total: t.total,
          leader: s.leaders.includes(t.manager),
        })),
      };
    });
  const allTime = file.all_time.map((r) => ({
    manager: displayName(r.manager),
    mid: r.manager,
    total: r.total,
    claims: r.claims,
    free_agent_adds: r.free_agent_adds,
    seasons_counted: r.seasons_counted,
    seasons_led: r.seasons_led,
    record: r.best_year === null ? "–" : `${r.best_total} (${r.best_year})`,
    record_total: r.best_year === null ? null : r.best_total,
  }));
  return {
    seasons,
    allTime,
    asOf: getLastRefresh(),
    currentYear: file.meta.current_year,
    minSeasons: getMinSeasonsAllTime(),
  };
}

/** Resolve manager ids to display names for the weekly awards components. */
export function awardsRows(week: WeeklyAwardsWeek): AwardsRows {
  const rows = {} as AwardsRows;
  for (const key of AWARD_KEYS) {
    rows[key] = week.awards[key].map((e) => ({
      name: displayName(e.manager),
      mid: e.manager,
      team_name: e.team_name,
      opponent_name: displayName(e.opponent),
      opponent_mid: e.opponent,
      score: e.score,
      opponent_score: e.opponent_score,
    }));
  }
  return rows;
}

export function lineupBlunderView(year: number, b: LineupBlunder): LineupBlunderView {
  const t = b.top_bench;
  const who = t ? (t.name ?? "Unknown player (ESPN id " + t.player_id + ")") : "";
  return {
    id: year + "-" + b.week + "-" + b.team_id,
    week: b.week,
    name: displayName(b.manager),
    mid: b.manager,
    team_name: b.team_name,
    bench_left: b.bench_left,
    actual: b.actual,
    optimal: b.optimal,
    top_bench: t ? who + (t.position ? " (" + t.position + ")" : "") + ", " + t.points.toFixed(1) + " pts" : null,
  };
}

const NO_PLAYOFFS: LineupSectionView = {
  available: false, reason: null, mismatch: 0, unknown_players: 0, teams: [], blunders: [], best: [], worst: [],
};

function lineupSectionView(year: string, s: LineupSection): LineupSectionView {
  return {
    available: s.available,
    reason: s.reason,
    mismatch: s.score_mismatch_weeks,
    unknown_players: s.teams.reduce((n, t) => n + t.unknown_players, 0),
    teams: s.teams.map((t) => ({
      id: year + "-" + t.team_id,
      name: displayName(t.manager),
      mid: t.manager,
      team_name: t.team_name,
      weeks: t.weeks,
      actual: t.actual,
      optimal: t.optimal,
      bench_left: t.bench_left,
      efficiency: t.efficiency,
      perfect_weeks: t.perfect_weeks,
    })),
    blunders: s.weekly_blunders.map((b) => lineupBlunderView(Number(year), b)),
    best: s.best_setters.map(displayName),
    worst: s.worst_setters.map(displayName),
    best_ids: s.best_setters,
    worst_ids: s.worst_setters,
  };
}

/** Every season with lineup data, oldest first; seasons without data keep their reason. The playoff
 * team-weeks are a separate section and never part of the regular-season numbers. */
export function lineupSeasonViews(): LineupSeasonView[] {
  return Object.entries(getLineupEfficiencyFile().seasons)
    .map(([year, s]) => ({
      year: Number(year),
      status: s.status,
      ...lineupSectionView(year, s),
      playoffs: s.playoffs ? lineupSectionView(year, s.playoffs) : NO_PLAYOFFS,
    }))
    .sort((a, b) => a.year - b.year);
}

const DRAFT_POSITIONS = ["QB", "RB", "WR", "TE", "K", "D/ST"] as const;
const posKey = (p: string) => (p === "D/ST" ? "DST" : p);

/** Rounds 1 and 2 position counts per manager for one season, from its own picks (every manager, not only all-time qualifiers). */
function earlyByManager(picks: { round: number; manager: string; position: string | null }[]): [string, Record<string, number>][] {
  const out = new Map<string, Record<string, number>>();
  for (const p of picks) {
    if (!p.manager || p.round > 2 || !p.position || !(DRAFT_POSITIONS as readonly string[]).includes(p.position)) continue;
    const c = out.get(p.manager) ?? {};
    c[p.position] = (c[p.position] ?? 0) + 1;
    out.set(p.manager, c);
  }
  return [...out.entries()].sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
}

/** Draft Day page data: the next order (when its draft has not happened yet), boards and tendencies. */
export function draftDayView(): DraftDayViewData {
  const brackets = getBracketsFile().brackets;
  const file = getDraftBoardFile();
  const orderYear = Object.keys(brackets)
    .map(Number)
    .filter((y) => (brackets[String(y)]?.draft_order_next ?? []).length > 0)
    .sort((a, b) => b - a)[0];
  // An order whose draft already happened is history, not the next draft.
  const upcoming = orderYear && !file.seasons[String(orderYear + 1)]?.available ? orderYear : 0;
  const order = upcoming ? (brackets[String(upcoming)].draft_order_next ?? []) : [];
  const slots = upcoming ? slotsByChoice(upcoming + 1) : new Map<number, number>();
  const counts = (c: Record<string, number> | undefined) =>
    Object.fromEntries(DRAFT_POSITIONS.map((p) => [posKey(p), c?.[p] ?? 0]));
  const seasons: DraftBoardSeasonView[] = Object.entries(file.seasons)
    .map(([year, s]) => ({
      year: Number(year),
      available: s.available,
      reason: s.reason,
      draft_type: s.draft_type,
      pick_count: s.pick_count,
      missing_names: s.missing_names,
      unknown_positions: s.unknown_positions,
      picks: s.picks.map((p) => ({
        id: `${year}-${p.overall}`,
        overall: p.overall,
        round: p.round,
        manager: displayName(p.manager),
        mid: p.manager,
        team_name: p.team_name,
        player: p.player,
        position: p.position ?? "Unknown",
        price: p.price,
      })),
      early: earlyByManager(s.picks).map(([mid, c]) => ({
        id: `${year}-${mid}`,
        manager: displayName(mid),
        mid,
        ...counts(c),
      })),
    }))
    .sort((a, b) => a.year - b.year);
  return {
    next_year: upcoming ? upcoming + 1 : null,
    next_order: order.map((d) => ({ choice: d.choice, manager: displayName(d.manager), mid: d.manager, confirmed: d.confirmed, slot: slots.get(d.choice) ?? null })),
    seasons,
    minSeasons: getMinSeasonsAllTime(),
    tendencies: file.tendencies.map((t) => ({
      id: t.manager,
      manager: displayName(t.manager),
      mid: t.manager,
      ...counts(t.rounds_1_2.overall),
      avg_QB: t.first_pick["QB"]?.average ?? null,
      avg_TE: t.first_pick["TE"]?.average ?? null,
      avg_K: t.first_pick["K"]?.average ?? null,
      avg_DST: t.first_pick["D/ST"]?.average ?? null,
      unknown: t.unknown_positions,
    })),
  };
}
