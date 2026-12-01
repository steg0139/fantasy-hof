// Server-side helpers that shape loaded data into small, serializable props for pages and client views.
import type { BracketSeasonView } from "@/components/BracketsView";
import type { PayoutLine } from "@/components/PayoutCard";
import type { TeamLabel } from "@/components/BracketTree";
import { displayName, getBracketsFile, getSeasons } from "./data";
import type { PayoutCategory, Season } from "./types";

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
    category: PAYOUT_LABELS[p.category] ?? p.category,
    amount: p.amount,
    computed: p.computed,
    needs_review: p.needs_review,
  }));
}

export function teamLabels(season: Season): Record<number, TeamLabel> {
  return Object.fromEntries(
    season.teams.map((t) => [t.team_id, { name: t.team_name, manager: displayName(t.manager) }]),
  );
}

export function bracketSeasonViews(): BracketSeasonView[] {
  const brackets = getBracketsFile().brackets;
  return getSeasons().map((s) => {
    const b = brackets[String(s.year)];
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
          source: d.source.replace(/_/g, " "),
          confirmed: d.confirmed,
        })) ?? null,
      labels: teamLabels(s),
      pot: s.finances.pot,
      payouts: payoutLines(s),
    };
  });
}
