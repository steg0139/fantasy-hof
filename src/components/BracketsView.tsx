"use client";
import Link from "next/link";
import { ManagerLink } from "./ManagerLink";

import { Badge } from "./Badge";
import { BracketTree, type TeamLabel } from "./BracketTree";
import { Card, EmptyState } from "./Card";
import { PayoutCard, type PayoutLine } from "./PayoutCard";
import { SeasonSelect, yearOptions } from "./SeasonSelect";
import { useSeasonParam } from "./useSeasonParam";
import type { BracketFormat, BracketTree as Tree } from "@/lib/types";

/** The Losers Bracket decided next-year draft order from the 2024 season on. Earlier drafts were random. */
export const DRAFT_ORDER_FIRST_YEAR = 2024;

export interface DraftOrderRow {
  choice: number;
  manager: string;
  mid?: string | null;
  source: string;
  confirmed: boolean;
  /** Draft slot (1-12) the manager chose, once chosen. */
  slot?: number | null;
}

export interface BracketSeasonView {
  year: number;
  status: "final" | "in_progress";
  format: BracketFormat;
  winners: Tree | null;
  losers: Tree | null;
  draft_order: DraftOrderRow[] | null;
  labels: Record<number, TeamLabel>;
  pot: number;
  payouts: PayoutLine[];
}

const FORMAT_LABEL: Record<BracketFormat, string> = {
  single8: "8-team single bracket",
  dual6: "Dual 6-team brackets (Winners and Losers)",
  none: "No bracket data",
};

export function DraftOrderCard({ season }: { season: BracketSeasonView }) {
  if (season.format !== "dual6") return null;
  if (season.year < DRAFT_ORDER_FIRST_YEAR) {
    return (
      <Card title={`${season.year + 1} draft order`}>
        <p className="text-slate-300">Random draft order (no bracket-based order).</p>
      </Card>
    );
  }
  if (!season.draft_order) {
    if (season.status !== "in_progress") return null;
    return (
      <Card title={`${season.year + 1} draft order`}>
        <p className="text-sm text-slate-300">
          Set after the playoffs: Losers Bracket 1st to 6th get picks 1 to 6, Winners Bracket 6th to champion get
          picks 7 to 12
          {season.year >= 2026 ? " (the Winners 5th/6th place game is not played for money, so its winner picks 7th)" : ""}
          . Projected odds are on <Link href="/power-rankings" className="text-amber-300 underline">Power Rankings</Link>.
        </p>
      </Card>
    );
  }
  return (
    <Card title={`${season.year + 1} draft order`}>
      {season.year >= 2026 ? (
        <p className="mb-2 text-sm text-slate-300">
          From the 2026 season, a playoff game not played for money gives its winner the better pick. The Winners Bracket 5th/6th place game is not played for money, so its winner picks 7th and the loser picks 8th.
        </p>
      ) : null}
      <ol className="divide-y divide-slate-800">
        {season.draft_order.map((d) => (
          <li key={d.choice} className="flex flex-wrap items-center justify-between gap-2 py-2">
            <span className="flex items-center gap-3">
              <span className="w-8 font-semibold tabular-nums text-amber-300">#{d.choice}</span>
              <span className={d.manager === "TBD" ? "text-slate-400" : "font-medium text-slate-100"}><ManagerLink id={d.mid} name={d.manager} /></span>
            </span>
            <span className="flex items-center gap-2 text-sm text-slate-300">
              {d.source}
              {d.slot ? <Badge tone="gold">Slot {d.slot} ✓ Confirmed</Badge> : null}
              {d.confirmed ? <Badge tone="gold">✓ Confirmed</Badge> : <Badge tone="flat">Computed</Badge>}
            </span>
          </li>
        ))}
      </ol>
    </Card>
  );
}

export function SeasonBracket({ season }: { season: BracketSeasonView }) {
  const hasBracket = season.format !== "none" && season.winners !== null;
  return (
    <div className="space-y-6">
      <p className="flex flex-wrap items-center gap-2 text-slate-300">
        <span>{FORMAT_LABEL[season.format]}</span>
        {season.status === "in_progress" ? <Badge tone="info">In progress</Badge> : null}
      </p>

      {hasBracket ? (
        <>
          <Card title="Winners Bracket">
            <BracketTree tree={season.winners} labels={season.labels} title={`${season.year} Winners`} />
          </Card>
          {season.format === "dual6" ? (
            <Card title="Losers Bracket">
              <BracketTree tree={season.losers} labels={season.labels} title={`${season.year} Losers`} />
            </Card>
          ) : null}
        </>
      ) : (
        <EmptyState>
          No bracket data{season.status === "in_progress" ? ". The playoffs have not started yet." : " for this season."}
        </EmptyState>
      )}

      <DraftOrderCard season={season} />
      <PayoutCard
        year={season.year}
        pot={season.pot}
        payouts={season.payouts}
        inProgress={season.status === "in_progress"}
      />
    </div>
  );
}

export function BracketsView({ seasons }: { seasons: BracketSeasonView[] }) {
  const years = seasons.map((s) => s.year);
  const latest = String(Math.max(...years));
  const selected = useSeasonParam(years.map(String), latest);
  const season = seasons.find((s) => String(s.year) === selected) ?? seasons[0];
  return (
    <div className="space-y-6">
      <SeasonSelect options={yearOptions(years)} fallback={latest} />
      <SeasonBracket season={season} />
    </div>
  );
}
