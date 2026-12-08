"use client";
import { ManagerLink } from "./ManagerLink";

import { useState } from "react";
import { formatUpdated } from "@/lib/format";
import { Badge } from "./Badge";
import { AllTimeNote } from "./AllTimeNote";
import { Card, EmptyState } from "./Card";
import { SortableTable, type Column, type Row } from "./SortableTable";

export interface WaiverRow {
  manager: string;
  mid?: string;
  claims: number;
  free_agent_adds: number;
  total: number;
  leader: boolean;
}

export interface WaiverSeasonView {
  year: number;
  status: "final" | "in_progress";
  available: boolean;
  reason: string | null;
  /** Display names of the season leader(s); several when tied. */
  leaders: string[];
  leader_total: number | null;
  total_moves: number | null;
  rows: WaiverRow[];
}

export interface WaiverActivityView {
  /** Newest season first. */
  seasons: WaiverSeasonView[];
  allTime: Row[];
  /** ISO time of the last data refresh. */
  asOf: string;
  currentYear: number;
  /** Seasons a manager needs to be in the all-time tally. */
  minSeasons: number;
}

const ALL_TIME_COLUMNS: Column[] = [
  { key: "manager", label: "Manager", managerKey: "mid" },
  { key: "total", label: "Total", format: "int" },
  { key: "claims", label: "Claims", format: "int" },
  { key: "free_agent_adds", label: "FA adds", format: "int" },
  { key: "seasons_counted", label: "Seasons", format: "int" },
  { key: "seasons_led", label: "Seasons led", format: "int" },
  { key: "record", label: "Best season", sortKey: "record_total" },
];

function AsOf({ iso }: { iso: string }) {
  return (
    <>
      updated <time dateTime={iso}>{formatUpdated(iso)}</time>
    </>
  );
}

function leaderText(s: WaiverSeasonView): string {
  return s.leaders.length ? `${s.leaders.join(" & ")} (${s.leader_total})` : "–";
}

export function WaiverActivity({ view }: { view: WaiverActivityView }) {
  const firstAvailable = view.seasons.find((s) => s.available) ?? view.seasons[0];
  const [year, setYear] = useState<string>(firstAvailable ? String(firstAvailable.year) : "");
  const season = view.seasons.find((s) => String(s.year) === year) ?? firstAvailable;
  const running = season?.status === "in_progress";
  const hasAllTime = view.allTime.length > 0;

  return (
    <section aria-labelledby="waiver-wire-heading" className="space-y-6">
      <div>
        <h2 id="waiver-wire-heading" className="text-xl font-bold tracking-tight text-amber-400">
          Waiver wire activity
        </h2>
        <p className="mt-1 text-sm text-slate-300">
          A move is a successful player pickup: a waiver claim or a free-agent add that went through. The drop that
          comes with an add is not counted separately. Standalone drops, trades, and failed or cancelled claims do not
          count. {view.currentYear} is a running total <AsOf iso={view.asOf} />.
        </p>
      </div>

      {season ? (
        <Card title="By season">
          <div className="mb-3 flex items-center gap-2">
            <label htmlFor="waiver-season" className="text-sm font-medium text-slate-300">
              Season
            </label>
            <select
              id="waiver-season"
              value={String(season.year)}
              onChange={(e) => setYear(e.target.value)}
              className="min-h-11 rounded-md border border-slate-600 bg-slate-900 px-3 py-1.5 text-slate-100"
            >
              {view.seasons.map((s) => (
                <option key={s.year} value={s.year}>
                  {s.year}
                  {s.available ? "" : " (not available)"}
                </option>
              ))}
            </select>
          </div>
          {season.available ? (
            <>
              <p className="mb-3 text-sm text-slate-300">
                {running ? (
                  <>
                    Running total <AsOf iso={view.asOf} />.{" "}
                  </>
                ) : null}
                {season.leaders.length > 1 ? "Tied for most moves: " : "Most moves: "}
                <strong className="text-amber-300">{season.leaders.join(", ") || "nobody"}</strong>
                {season.leader_total !== null ? ` with ${season.leader_total}` : ""}. League total: {season.total_moves}.
              </p>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <caption className="sr-only">{`${season.year} waiver wire moves by manager, most moves first`}</caption>
                  <thead className="text-left text-slate-300">
                    <tr>
                      <th scope="col" className="py-1 pr-2">
                        Manager
                      </th>
                      <th scope="col" className="px-2 py-1 text-right">
                        Claims
                      </th>
                      <th scope="col" className="px-2 py-1 text-right">
                        FA adds
                      </th>
                      <th scope="col" className="py-1 pl-2 text-right">
                        Total
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {season.rows.map((r) => (
                      <tr
                        key={r.manager}
                        className={`border-t border-slate-800 ${r.leader ? "bg-amber-400/10" : ""}`}
                      >
                        <th scope="row" className="py-2 pr-2 text-left font-semibold text-slate-100">
                          <span className="break-words"><ManagerLink id={r.mid} name={r.manager} /></span>
                          {r.leader ? (
                            <span className="ml-2 align-middle">
                              <Badge tone="gold">{season.leaders.length > 1 ? "Tied leader" : "Leader"}</Badge>
                            </span>
                          ) : null}
                        </th>
                        <td className="px-2 py-2 text-right tabular-nums">{r.claims}</td>
                        <td className="px-2 py-2 text-right tabular-nums">{r.free_agent_adds}</td>
                        <td className={`py-2 pl-2 text-right font-semibold tabular-nums ${r.leader ? "text-amber-300" : ""}`}>
                          {r.total}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : (
            <EmptyState>
              Not available for {season.year}. {season.reason}
            </EmptyState>
          )}
        </Card>
      ) : null}

      <Card title="Most moves each season">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <caption className="sr-only">Waiver wire leader for each season</caption>
            <thead className="text-left text-slate-300">
              <tr>
                <th scope="col" className="py-1 pr-2">
                  Season
                </th>
                <th scope="col" className="py-1 pl-2">
                  Leader (moves)
                </th>
              </tr>
            </thead>
            <tbody>
              {view.seasons.map((s) => (
                <tr key={s.year} className="border-t border-slate-800">
                  <th scope="row" className="py-2 pr-2 text-left font-semibold text-slate-100">
                    {s.year}
                    {s.status === "in_progress" ? <span className="ml-2 text-xs font-normal text-slate-400">running</span> : null}
                  </th>
                  <td className="break-words py-2 pl-2">{s.available ? leaderText(s) : <span className="text-slate-400">Not available</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="All-time tally">
        <AllTimeNote minSeasons={view.minSeasons} className="mb-3" />
        <p className="mb-3 text-sm text-slate-300">
          Totals add up every season with data. Seasons led and the best season count finished seasons only, so
          {` ${view.currentYear}`} adds to the totals but not to those two. Ties credit every tied manager.
        </p>
        {hasAllTime ? (
          <SortableTable
            columns={ALL_TIME_COLUMNS}
            rows={view.allTime}
            rowKey="manager"
            defaultSort={{ key: "total", dir: "desc" }}
            caption="All-time waiver wire moves by manager"
          />
        ) : (
          <EmptyState>No waiver activity data yet.</EmptyState>
        )}
      </Card>
    </section>
  );
}
