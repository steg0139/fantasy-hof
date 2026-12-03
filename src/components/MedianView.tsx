"use client";
import { ManagerLink } from "./ManagerLink";

import { PlayoffShiftBadge, ShiftBadge } from "./Badge";
import { Card, EmptyState } from "./Card";
import { SeasonSelect, yearOptions } from "./SeasonSelect";
import { useSeasonParam } from "./useSeasonParam";
import { formatRecord } from "@/lib/format";

export interface MedianRow {
  team_id: number;
  name: string;
  mid?: string;
  actual: { w: number; l: number; t: number; rank: number };
  median: { w: number; l: number; t: number; rank: number };
  rank_change: number;
  playoff_shift: "gained" | "lost" | "none";
}

export interface MedianSeasonView {
  year: number;
  teams: MedianRow[];
}

function Standings({ title, rows, kind }: { title: string; rows: MedianRow[]; kind: "actual" | "median" }) {
  const sorted = [...rows].sort((a, b) => a[kind].rank - b[kind].rank);
  return (
    <Card title={title}>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <caption className="sr-only">{title}</caption>
          <thead className="text-left text-slate-300">
            <tr>
              <th scope="col" className="w-8 py-1 pr-2">#</th>
              <th scope="col" className="py-1 pr-2">Manager</th>
              <th scope="col" className="py-1 text-right">Record</th>
              {kind === "median" ? <th scope="col" className="py-1 pl-2 text-right">Shift</th> : null}
            </tr>
          </thead>
          <tbody>
            {sorted.map((t) => (
              <tr key={t.team_id} className="border-t border-slate-800">
                <td className="py-1.5 pr-2 tabular-nums text-slate-300">{t[kind].rank}</td>
                <th scope="row" className="py-1.5 pr-2 text-left font-medium text-slate-100"><ManagerLink id={t.mid} name={t.name} /></th>
                <td className="py-1.5 text-right tabular-nums">{formatRecord(t[kind].w, t[kind].l, t[kind].t)}</td>
                {kind === "median" ? (
                  <td className="py-1.5 pl-2 text-right">
                    <ShiftBadge change={t.rank_change} />
                  </td>
                ) : null}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

export function MedianView({ seasons }: { seasons: MedianSeasonView[] }) {
  const years = seasons.map((s) => s.year);
  const latest = String(Math.max(...years));
  const selected = useSeasonParam(years.map(String), latest);
  const season = seasons.find((s) => String(s.year) === selected) ?? seasons[0];
  const swaps = season.teams.filter((t) => t.playoff_shift !== "none");
  return (
    <div className="space-y-6">
      <SeasonSelect options={yearOptions(years)} fallback={latest} />
      {season.teams.length === 0 ? (
        <EmptyState>No median data for {season.year}.</EmptyState>
      ) : (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            <Standings title="Actual standings" rows={season.teams} kind="actual" />
            <Standings title="Median standings" rows={season.teams} kind="median" />
          </div>
          <Card title="Bracket swaps">
            {swaps.length === 0 ? (
              <p className="text-slate-300">The median format would not change who makes the playoffs in {season.year}.</p>
            ) : (
              <ul className="divide-y divide-slate-800">
                {swaps.map((t) => (
                  <li key={t.team_id} className="flex items-center justify-between gap-3 py-2">
                    <span className="font-medium text-slate-100"><ManagerLink id={t.mid} name={t.name} /></span>
                    <PlayoffShiftBadge shift={t.playoff_shift} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
