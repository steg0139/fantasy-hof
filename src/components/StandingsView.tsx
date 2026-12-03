"use client";
import { ManagerLink } from "./ManagerLink";

import { Card, EmptyState } from "./Card";
import { SeasonSelect, yearOptions } from "./SeasonSelect";
import { useSeasonParam } from "./useSeasonParam";
import { formatScore } from "@/lib/format";

export interface StandingsRow {
  team_id: number;
  rank: number;
  manager: string;
  mid?: string;
  team_name: string;
  record: string;
  win_pct: string;
  pf: number;
  pa: number;
  playoff_result: string;
  finish: string;
}
export interface StandingsSeasonView {
  year: number;
  status: "final" | "in_progress";
  cutoff: number | null;
  rows: StandingsRow[];
}

export function StandingsView({ seasons }: { seasons: StandingsSeasonView[] }) {
  const years = seasons.map((s) => s.year);
  const latest = String(Math.max(...years));
  const selected = useSeasonParam(years.map(String), latest);
  const season = seasons.find((s) => String(s.year) === selected) ?? seasons[0];
  const title = `${season.year} regular season standings`;
  const cutoffNote =
    season.cutoff == null ? "Playoff cutoff: not set yet." : `Playoff cutoff: top ${season.cutoff} make the playoffs.`;
  return (
    <div className="space-y-6">
      <SeasonSelect options={yearOptions(years)} fallback={latest} />
      {season.rows.length === 0 ? (
        <EmptyState>No standings for {season.year}.</EmptyState>
      ) : (
        <Card title={title}>
          <p className="mb-3 text-sm text-slate-300">
            {cutoffNote}
            {season.status === "in_progress" ? " Season in progress." : ""}
          </p>
          <p className="mb-2 text-xs text-slate-400 md:hidden">Swipe the table sideways for PF, PA and playoff results.</p>
          <div className="overflow-x-auto">
            <table className="w-full whitespace-nowrap text-sm">
              <caption className="sr-only">{title}</caption>
              <thead className="text-left text-slate-300">
                <tr>
                  <th scope="col" className="w-8 py-1 pr-2">#</th>
                  <th scope="col" className="py-1 pr-3">Manager</th>
                  <th scope="col" className="hidden py-1 pr-3 sm:table-cell">Team</th>
                  <th scope="col" className="py-1 pr-3 text-right">Record</th>
                  <th scope="col" className="py-1 pr-3 text-right">Win %</th>
                  <th scope="col" className="py-1 pr-3 text-right">PF</th>
                  <th scope="col" className="py-1 pr-3 text-right">PA</th>
                  <th scope="col" className="py-1 pr-3">Playoffs</th>
                  <th scope="col" className="py-1 text-right">Finish</th>
                </tr>
              </thead>
              <tbody>
                {season.rows.map((r, i) => (
                  <tr
                    key={r.team_id}
                    className={
                      season.cutoff != null && i === season.cutoff
                        ? "border-t-2 border-amber-400/70"
                        : "border-t border-slate-800"
                    }
                  >
                    <td className="py-1.5 pr-2 tabular-nums text-slate-300">{r.rank}</td>
                    <th scope="row" className="py-1.5 pr-3 text-left font-medium text-slate-100">
                      <ManagerLink id={r.mid} name={r.manager} />
                      <span className="block text-xs font-normal text-slate-300 sm:hidden">{r.team_name}</span>
                    </th>
                    <td className="hidden py-1.5 pr-3 text-slate-300 sm:table-cell">{r.team_name}</td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">{r.record}</td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">{r.win_pct}</td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">{formatScore(r.pf)}</td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">{formatScore(r.pa)}</td>
                    <td className="py-1.5 pr-3">{r.playoff_result}</td>
                    <td className="py-1.5 text-right tabular-nums">{r.finish}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
