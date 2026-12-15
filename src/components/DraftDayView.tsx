"use client";
import { ManagerLink } from "./ManagerLink";
import Link from "next/link";
import { Badge } from "./Badge";
import { AllTimeNote } from "./AllTimeNote";
import { Card, EmptyState } from "./Card";
import { SeasonSelect, yearOptions } from "./SeasonSelect";
import { SortableTable, type Column, type Row } from "./SortableTable";
import { useSeasonParam } from "./useSeasonParam";

export interface DraftOrderRowView {
  choice: number;
  manager: string;
  mid?: string | null;
  confirmed: boolean;
  /** Draft slot (1-12) the manager chose, once chosen. */
  slot?: number | null;
}
export interface DraftBoardSeasonView {
  year: number;
  available: boolean;
  reason: string | null;
  draft_type: "snake" | "auction" | null;
  pick_count: number;
  missing_names: number;
  unknown_positions: number;
  /** Board rows: id, overall, round, manager, team_name, player, position, price. */
  picks: Row[];
  /** Rounds 1-2 position counts per manager for this season. */
  early: Row[];
}
export interface DraftDayViewData {
  next_year: number | null;
  next_order: DraftOrderRowView[];
  seasons: DraftBoardSeasonView[];
  /** One row per manager: rounds 1-2 position counts, first-pick averages, unknown picks. */
  tendencies: Row[];
  /** Seasons a manager needs to be in the tendencies table. */
  minSeasons: number;
}

export const POSITION_KEYS = ["QB", "RB", "WR", "TE", "K", "DST"] as const;
const label = (p: string) => (p === "DST" ? "D/ST" : p);

const earlyColumns = (): Column[] => [
  { key: "manager", label: "Manager", managerKey: "mid" },
  ...POSITION_KEYS.map((p) => ({ key: p, label: label(p), format: "int" as const })),
];
const TENDENCY_COLUMNS: Column[] = [
  ...earlyColumns(),
  { key: "avg_QB", label: "First QB, avg pick", format: "dec" },
  { key: "avg_TE", label: "First TE, avg pick", format: "dec" },
  { key: "avg_K", label: "First K, avg pick", format: "dec" },
  { key: "avg_DST", label: "First D/ST, avg pick", format: "dec" },
  { key: "unknown", label: "Unknown-position picks", format: "int" },
];

function boardColumns(auction: boolean): Column[] {
  return [
    { key: "overall", label: "Pick", format: "int" },
    { key: "round", label: "Round", format: "int" },
    { key: "manager", label: "Manager", managerKey: "mid" },
    { key: "team_name", label: "Team" },
    { key: "player", label: "Player" },
    { key: "position", label: "Position" },
    ...(auction ? [{ key: "price", label: "Price", format: "money" as const }] : []),
  ];
}

function NextOrder({ year, order }: { year: number | null; order: DraftOrderRowView[] }) {
  if (year === null || order.length === 0) {
    return (
      <Card title="Next draft order">
        <EmptyState>The next draft order is not set yet. It is known once the playoffs finish.</EmptyState>
      </Card>
    );
  }
  const confirmed = order.filter((o) => o.confirmed).length;
  return (
    <Card title={`${year} draft order`}>
      <p className="mb-3 text-sm text-slate-300">
        {confirmed} of {order.length} picks are confirmed. The others are computed from the playoff results using
        the league&apos;s draft order rules.
      </p>
      <ol className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {order.map((o) => (
          <li
            key={o.choice}
            className="flex min-h-11 items-center justify-between gap-3 rounded-lg border border-slate-800 bg-slate-950 px-3 py-2"
          >
            <span className="flex min-w-0 items-baseline gap-2">
              <span className="w-6 shrink-0 text-right font-bold tabular-nums text-amber-300">{o.choice}</span>
              <span className="truncate font-semibold text-slate-100"><ManagerLink id={o.mid} name={o.manager} /></span>
            </span>
            <span className="flex shrink-0 items-center gap-2">
              {o.slot ? <Badge tone="gold">Slot {o.slot} ✓ Confirmed</Badge> : null}
              {o.confirmed ? <Badge tone="up">✓ Confirmed</Badge> : <Badge tone="info">Computed</Badge>}
            </span>
          </li>
        ))}
      </ol>
    </Card>
  );
}

function Board({ season }: { season: DraftBoardSeasonView }) {
  if (!season.available) {
    return (
      <EmptyState>
        {season.year} draft board: not available. {season.reason}
      </EmptyState>
    );
  }
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <Badge tone="info">{season.draft_type === "auction" ? "Auction draft" : "Snake draft"}</Badge>
        <span className="text-sm text-slate-300">{season.pick_count} picks</span>
        <Link
          href={`/draft-waivers?season=${season.year}`}
          className="inline-flex min-h-11 items-center rounded-md px-1 font-medium text-amber-300 underline underline-offset-2 hover:text-amber-200"
        >
          See {season.year} steals and busts
        </Link>
      </div>
      {season.missing_names > 0 ? (
        <p className="text-sm text-slate-300">
          {season.missing_names} of {season.pick_count} picks are missing player names in ESPN&apos;s data and show
          as &quot;Unknown player (ESPN id N)&quot;. {season.unknown_positions} picks have no known position.
        </p>
      ) : null}
      <SortableTable
        caption={`${season.year} draft board`}
        columns={boardColumns(season.draft_type === "auction")}
        rows={season.picks}
        rowKey="id"
        defaultSort={{ key: "overall", dir: "asc" }}
      />
      <h3 className="pt-2 text-base font-semibold text-slate-100">{season.year} rounds 1 and 2 by manager</h3>
      <SortableTable
        caption={`${season.year} positions drafted in rounds 1 and 2`}
        columns={earlyColumns()}
        rows={season.early}
        rowKey="id"
        defaultSort={{ key: "manager", dir: "asc" }}
      />
    </div>
  );
}

export function DraftDayView({ data }: { data: DraftDayViewData }) {
  const years = data.seasons.map((s) => s.year);
  const withDraft = data.seasons.filter((s) => s.available).map((s) => s.year);
  const pool = withDraft.length ? withDraft : years;
  const latest = String(pool.length ? Math.max(...pool) : 0);
  const selected = useSeasonParam(years.map(String), latest);
  const season = data.seasons.find((s) => String(s.year) === selected) ?? null;
  const notAvailable = data.seasons.filter((s) => !s.available);
  return (
    <div className="space-y-6">
      <NextOrder year={data.next_year} order={data.next_order} />
      <Card title="Draft boards">
        {season ? (
          <div className="space-y-4">
            <SeasonSelect options={yearOptions(years)} fallback={latest} label="Season" />
            <Board season={season} />
          </div>
        ) : (
          <EmptyState>No draft data yet.</EmptyState>
        )}
        {notAvailable.length > 0 ? (
          <p className="mt-4 text-sm text-slate-300">
            Not available: {notAvailable.map((s) => s.year).join(", ")}.
          </p>
        ) : null}
      </Card>
      <Card title="Draft tendencies by manager">
        <AllTimeNote minSeasons={data.minSeasons} className="mb-3" />
        <p className="mb-3 text-sm text-slate-300">
          Players drafted in rounds 1 and 2 by position across every season with a draft, and the average overall
          pick at which each manager took their first QB, TE, K and D/ST. Picks whose position is unknown are left
          out and counted in the last column, so the averages are rough where that count is high.
        </p>
        <SortableTable
          caption="Draft tendencies by manager"
          columns={TENDENCY_COLUMNS}
          rows={data.tendencies}
          rowKey="id"
          defaultSort={{ key: "manager", dir: "asc" }}
        />
      </Card>
    </div>
  );
}
