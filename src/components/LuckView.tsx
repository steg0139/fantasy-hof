"use client";
import { ManagerLink } from "./ManagerLink";

import { AllTimeNote } from "./AllTimeNote";
import { Card, EmptyState } from "./Card";
import { SeasonSelect, yearOptions } from "./SeasonSelect";
import { SortableTable, type Column, type Row } from "./SortableTable";
import { useSeasonParam } from "./useSeasonParam";

export interface LuckSeasonView {
  year: number;
  rows: { id: string; mid?: string; name: string; team_name: string; games: number; actual: number; expected: number; luck: number }[];
}
export interface LuckPickView {
  year: number;
  name: string;
  mid?: string;
  team_name: string;
  actual: number;
  expected: number;
  luck: number;
}

const SEASON_COLUMNS: Column[] = [
  { key: "name", label: "Manager", managerKey: "mid" },
  { key: "team_name", label: "Team" },
  { key: "actual", label: "Wins", format: "dec" },
  { key: "expected", label: "Expected wins", format: "dec" },
  { key: "luck", label: "Luck", format: "luck" },
];

const fmt = (n: number) => (n > 0 ? `+${n.toFixed(2)}` : n.toFixed(2));

export function LuckPick({ title, pick, tone }: { title: string; pick: LuckPickView | null; tone: string }) {
  return (
    <Card title={title}>
      {pick ? (
        <>
          <p className={`text-3xl font-bold tabular-nums ${tone}`}>{fmt(pick.luck)}</p>
          <p className="mt-1 font-semibold text-slate-100">
            <ManagerLink id={pick.mid} name={pick.name} /> <span className="font-normal text-slate-300">· {pick.year}</span>
          </p>
          <p className="text-sm text-slate-300">{pick.team_name}</p>
          <p className="text-sm tabular-nums text-slate-300">
            {pick.actual.toFixed(1)} wins, {pick.expected.toFixed(2)} expected
          </p>
        </>
      ) : (
        <EmptyState>No finished seasons yet.</EmptyState>
      )}
    </Card>
  );
}

/** Per-season luck table with a season picker. Render inside <Suspense>. */
export function LuckSeasonTable({ seasons }: { seasons: LuckSeasonView[] }) {
  const years = seasons.map((s) => s.year);
  const latest = String(Math.max(...years));
  const selected = useSeasonParam(years.map(String), latest);
  const season = seasons.find((s) => String(s.year) === selected) ?? seasons[0];
  const rows: Row[] = season.rows.map((r) => ({ ...r, id: r.id }));
  return (
    <div className="space-y-4">
      <SeasonSelect options={yearOptions(years)} fallback={latest} />
      <Card title={`${season.year} luck by team`}>
        <SortableTable
          caption={`${season.year} luck by team`}
          columns={SEASON_COLUMNS}
          rows={rows}
          rowKey="id"
          defaultSort={{ key: "luck", dir: "desc" }}
        />
      </Card>
    </div>
  );
}

const ALL_TIME_COLUMNS: Column[] = [
  { key: "name", label: "Manager", managerKey: "mid" },
  { key: "seasons", label: "Seasons", format: "int" },
  { key: "actual", label: "Wins", format: "dec" },
  { key: "expected", label: "Expected wins", format: "dec" },
  { key: "luck", label: "Luck", format: "luck" },
];

export type LuckAllTimeRow = {
  id: string;
  mid?: string;
  name: string;
  seasons: number;
  actual: number;
  expected: number;
  luck: number;
};

/** Luck index page body: luckiest and unluckiest season, per-season table, all-time manager table. */
export function LuckView({
  seasons,
  allTime,
  minSeasons,
  luckiest,
  unluckiest,
}: {
  seasons: LuckSeasonView[];
  allTime: LuckAllTimeRow[];
  minSeasons: number;
  luckiest: LuckPickView | null;
  unluckiest: LuckPickView | null;
}) {
  return (
    <div className="space-y-6">
      <div className="grid gap-6 sm:grid-cols-2">
        <LuckPick title="Luckiest season ever" pick={luckiest} tone="text-emerald-300" />
        <LuckPick title="Unluckiest season ever" pick={unluckiest} tone="text-rose-300" />
      </div>
      {seasons.length > 0 ? <LuckSeasonTable seasons={seasons} /> : <EmptyState>No seasons yet.</EmptyState>}
      <Card title="All-time luck by manager">
        <AllTimeNote minSeasons={minSeasons} className="mb-3" />
        <SortableTable
          caption="All-time luck by manager"
          columns={ALL_TIME_COLUMNS}
          rows={allTime}
          rowKey="id"
          defaultSort={{ key: "luck", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
