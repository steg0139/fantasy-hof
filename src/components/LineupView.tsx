"use client";
import { ManagerLink } from "./ManagerLink";
import { AllTimeNote } from "./AllTimeNote";
import { Card, EmptyState } from "./Card";
import { SeasonSelect, yearOptions } from "./SeasonSelect";
import { SortableTable, type Column, type Row } from "./SortableTable";
import { useSeasonParam } from "./useSeasonParam";

export interface LineupBlunderView {
  id: string;
  week: number;
  name: string;
  mid?: string;
  team_name: string;
  bench_left: number;
  actual: number;
  optimal: number;
  /** Best-scoring player left on the bench, e.g. "Justin Herbert (QB), 61.2 pts"; null when unknown. */
  top_bench: string | null;
}

export interface LineupSeasonView {
  year: number;
  status: "final" | "in_progress";
  available: boolean;
  reason: string | null;
  /** Team-weeks where lineup points differ from the official score. */
  mismatch: number;
  unknown_players: number;
  teams: {
    id: string;
    name: string;
    mid?: string;
    team_name: string;
    weeks: number;
    actual: number;
    optimal: number;
    bench_left: number;
    efficiency: number;
    perfect_weeks: number;
  }[];
  blunders: LineupBlunderView[];
  best: string[];
  worst: string[];
  best_ids?: string[];
  worst_ids?: string[];
}

export type LineupAllTimeRowView = {
  id: string;
  name: string;
  mid?: string;
  seasons: number;
  weeks: number;
  bench_left: number;
  efficiency: number;
  perfect_weeks: number;
  best: string;
  worst: string;
};

export interface LineupBiggestBlunderView extends LineupBlunderView {
  year: number;
}

const f1 = (n: number) => n.toFixed(1);

export function LineupCaveat({ unknown = 0, mismatch = 0 }: { unknown?: number; mismatch?: number }) {
  return (
    <div className="space-y-1 text-sm text-slate-300">
      <p>
        The best lineup is the highest-scoring set of starters that fits the league&apos;s slots (FLEX and combo
        seats included), chosen from the players on the roster that week. Injured reserve is left out.
      </p>
      <p>
        ESPN no longer lists every player who was dropped during a season, so a player whose position cannot be
        worked out is left out of the best lineup and the best lineup is a minimum.
        {unknown > 0 ? ` ${unknown} player-weeks this season have an unknown position.` : ""}
        {mismatch > 0
          ? ` Lineup points differ from the official score in ${mismatch} team-weeks, because ESPN corrected stats afterwards.`
          : ""}
      </p>
    </div>
  );
}

export function NotAvailableList({ seasons }: { seasons: { year: number; reason: string | null }[] }) {
  if (seasons.length === 0) return null;
  return (
    <Card title="Seasons without lineup data">
      <ul className="space-y-2 text-sm text-slate-300">
        {seasons.map((s) => (
          <li key={s.year}>
            <span className="font-semibold text-slate-100">{s.year}</span>: not available. {s.reason}
          </li>
        ))}
      </ul>
    </Card>
  );
}

const TEAM_COLUMNS: Column[] = [
  { key: "name", label: "Manager", managerKey: "mid" },
  { key: "team_name", label: "Team" },
  { key: "efficiency", label: "Efficiency %", format: "dec" },
  { key: "bench_left", label: "Points left on bench", format: "dec" },
  { key: "actual", label: "Started", format: "dec" },
  { key: "optimal", label: "Best lineup", format: "dec" },
  { key: "perfect_weeks", label: "Perfect weeks", format: "int" },
];

const BLUNDER_COLUMNS: Column[] = [
  { key: "week", label: "Week", format: "int" },
  { key: "name", label: "Manager", managerKey: "mid" },
  { key: "bench_left", label: "Points left", format: "dec" },
  { key: "actual", label: "Started", format: "dec" },
  { key: "optimal", label: "Best lineup", format: "dec" },
  { key: "top_bench", label: "Best benched player" },
];

export function BlunderCard({ title, blunder }: { title: string; blunder: LineupBiggestBlunderView | null }) {
  return (
    <Card title={title}>
      {blunder ? (
        <>
          <p className="text-3xl font-bold tabular-nums text-rose-300">{f1(blunder.bench_left)} pts</p>
          <p className="mt-1 font-semibold text-slate-100">
            <ManagerLink id={blunder.mid} name={blunder.name} /> <span className="font-normal text-slate-300">· {blunder.year} week {blunder.week}</span>
          </p>
          <p className="text-sm text-slate-300">{blunder.team_name}</p>
          <p className="text-sm tabular-nums text-slate-300">
            Started {f1(blunder.actual)}, best lineup {f1(blunder.optimal)}
          </p>
          {blunder.top_bench ? <p className="text-sm text-slate-300">Benched: {blunder.top_bench}</p> : null}
        </>
      ) : (
        <EmptyState>No lineup data yet.</EmptyState>
      )}
    </Card>
  );
}

function SetterCard({ title, names, ids, tone }: { title: string; names: string[]; ids?: string[]; tone: string }) {
  return (
    <Card title={title}>
      <p className={`text-xl font-bold ${tone}`}>{names.length ? names.map((n, i) => (
          <span key={n}>
            {i > 0 ? ", " : ""}
            <ManagerLink id={ids?.[i]} name={n} />
          </span>
        )) : "–"}</p>
    </Card>
  );
}

/** This Season page: season picker (?season=), best and worst setters, team table, weekly bench blunders. */
export function LineupSeasonPanel({ seasons }: { seasons: LineupSeasonView[] }) {
  const years = seasons.map((s) => s.year);
  const latest = String(Math.max(...years));
  const selected = useSeasonParam(years.map(String), latest);
  const season = seasons.find((s) => String(s.year) === selected) ?? seasons[0];
  const inProgress = season.status === "in_progress" ? " so far" : "";
  const rows: Row[] = season.teams.map((t) => ({ ...t }));
  const blunders: Row[] = season.blunders.map((b) => ({ ...b }));
  return (
    <div className="space-y-6">
      <SeasonSelect options={yearOptions(years)} fallback={latest} />
      {season.available ? (
        <>
          <div className="grid gap-6 sm:grid-cols-2">
            <SetterCard title={`Best lineup setter${season.best.length > 1 ? "s" : ""}${inProgress}`} names={season.best} ids={season.best_ids} tone="text-emerald-300" />
            <SetterCard title={`Worst lineup setter${season.worst.length > 1 ? "s" : ""}${inProgress}`} names={season.worst} ids={season.worst_ids} tone="text-rose-300" />
          </div>
          <Card title={`${season.year} lineup efficiency by team`}>
            <SortableTable
              caption={`${season.year} lineup efficiency by team`}
              columns={TEAM_COLUMNS}
              rows={rows}
              rowKey="id"
              defaultSort={{ key: "efficiency", dir: "desc" }}
            />
          </Card>
          <Card title="Biggest bench blunder each week">
            <SortableTable
              caption={`${season.year} biggest bench blunder each week`}
              columns={BLUNDER_COLUMNS}
              rows={blunders}
              rowKey="id"
              defaultSort={{ key: "week", dir: "asc" }}
            />
          </Card>
          <LineupCaveat unknown={season.unknown_players} mismatch={season.mismatch} />
        </>
      ) : (
        <NotAvailableList seasons={[{ year: season.year, reason: season.reason }]} />
      )}
    </div>
  );
}

const ALL_TIME_COLUMNS: Column[] = [
  { key: "name", label: "Manager", managerKey: "mid" },
  { key: "efficiency", label: "Efficiency %", format: "dec" },
  { key: "bench_left", label: "Points left on bench", format: "dec" },
  { key: "perfect_weeks", label: "Perfect weeks", format: "int" },
  { key: "weeks", label: "Weeks", format: "int" },
  { key: "seasons", label: "Seasons", format: "int" },
  { key: "best", label: "Best season" },
  { key: "worst", label: "Worst season" },
];

/** History page body: biggest blunder ever, all-time table by manager, seasons without data. */
export function LineupAllTimeView({
  rows,
  biggest,
  notAvailable,
  minSeasons,
}: {
  rows: LineupAllTimeRowView[];
  biggest: LineupBiggestBlunderView | null;
  notAvailable: { year: number; reason: string | null }[];
  minSeasons: number;
}) {
  return (
    <div className="space-y-6">
      <BlunderCard title="Biggest bench blunder ever" blunder={biggest} />
      <Card title="All-time lineup efficiency by manager">
        <AllTimeNote minSeasons={minSeasons} className="mb-3" />
        <SortableTable
          caption="All-time lineup efficiency by manager"
          columns={ALL_TIME_COLUMNS}
          rows={rows}
          rowKey="id"
          defaultSort={{ key: "efficiency", dir: "desc" }}
        />
      </Card>
      <NotAvailableList seasons={notAvailable} />
      <LineupCaveat />
    </div>
  );
}
