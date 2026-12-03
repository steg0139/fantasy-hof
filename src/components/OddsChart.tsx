"use client";

import { useState } from "react";
import { formatOdds } from "@/lib/selectors";
import type { PredictionsHistoryEntry } from "@/lib/types";
import { Card } from "./Card";

type Metric = "playoff_odds" | "title_odds";

const METRICS: { key: Metric; label: string }[] = [
  { key: "playoff_odds", label: "Playoff odds" },
  { key: "title_odds", label: "Title odds" },
];

/** Twelve distinguishable colors on the dark card background. */
const COLORS = [
  "#fbbf24", "#38bdf8", "#f87171", "#4ade80", "#c084fc", "#fb923c",
  "#2dd4bf", "#f472b6", "#a3e635", "#818cf8", "#e2e8f0", "#facc15",
];

const W = 600;
const H = 280;
const PAD = { left: 40, right: 16, top: 12, bottom: 28 };

const wholePct = (p: number) => `${Math.round(p * 100)}%`;

/**
 * Playoff or title odds by week for each team: an SVG line chart (hidden from screen readers behind a text
 * label) plus a data table with the same numbers. With fewer than two weeks only the table is shown.
 */
export function OddsChart({
  entries,
  names,
}: {
  entries: PredictionsHistoryEntry[];
  /** team_id -> display name. */
  names: Record<number, string>;
}) {
  const [metric, setMetric] = useState<Metric>("playoff_odds");
  const [hidden, setHidden] = useState<Set<number>>(new Set());
  const metricLabel = METRICS.find((m) => m.key === metric)!.label;
  const latest = entries[entries.length - 1];
  if (!latest) return null;

  const teams = [...latest.teams].sort(
    (a, b) => b[metric] - a[metric] || (names[a.team_id] ?? "").localeCompare(names[b.team_id] ?? "") || a.team_id - b.team_id,
  );
  const colorOf = new Map(
    [...latest.teams].sort((a, b) => a.team_id - b.team_id).map((t, i) => [t.team_id, COLORS[i % COLORS.length]]),
  );
  const valueAt = (e: PredictionsHistoryEntry, id: number) => e.teams.find((t) => t.team_id === id)?.[metric] ?? null;
  const toggle = (id: number) =>
    setHidden((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const multi = entries.length >= 2;
  const first = entries[0].week;
  const last = latest.week;
  const x = (week: number) => PAD.left + ((week - first) / Math.max(last - first, 1)) * (W - PAD.left - PAD.right);
  const y = (p: number) => PAD.top + (1 - p) * (H - PAD.top - PAD.bottom);
  const ticks = [0, 0.25, 0.5, 0.75, 1];
  const shown = teams.filter((t) => !hidden.has(t.team_id));

  return (
    <Card title="Odds over time">
      <p className="mb-3 text-sm text-slate-300">
        {multi
          ? `Chance of making the Winners Bracket and of winning the title after each completed week, weeks ${first} to ${last}.`
          : `History starts with week ${first}. The chart appears after the next completed week; until then the table below has the numbers.`}
      </p>
      <div role="group" aria-label="Odds to show" className="mb-3 flex flex-wrap gap-2">
        {METRICS.map((m) => (
          <button
            key={m.key}
            type="button"
            aria-pressed={metric === m.key}
            onClick={() => setMetric(m.key)}
            className={`min-h-11 rounded-full border px-4 text-sm font-medium focus:outline-2 focus:outline-amber-400 ${
              metric === m.key
                ? "border-amber-400 bg-amber-400 text-slate-900"
                : "border-slate-700 bg-slate-800 text-slate-200"
            }`}
          >
            {m.label}
          </button>
        ))}
      </div>
      {multi ? (
        <>
          <svg
            viewBox={`0 0 ${W} ${H}`}
            role="img"
            aria-label={`Line chart of ${metricLabel.toLowerCase()} by week for ${shown.length} teams. The table below has the same numbers.`}
            className="mb-3 h-auto w-full max-w-full rounded-lg bg-slate-950"
          >
            {ticks.map((t) => (
              <g key={t}>
                <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} stroke="#334155" strokeWidth="1" />
                <text x={PAD.left - 6} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#cbd5e1">
                  {wholePct(t)}
                </text>
              </g>
            ))}
            {entries.map((e) => (
              <text key={e.week} x={x(e.week)} y={H - 8} textAnchor="middle" fontSize="11" fill="#cbd5e1">
                {e.week}
              </text>
            ))}
            {shown.map((t) => {
              const pts = entries
                .map((e) => ({ week: e.week, v: valueAt(e, t.team_id) }))
                .filter((p): p is { week: number; v: number } => p.v !== null);
              const color = colorOf.get(t.team_id)!;
              return (
                <g key={t.team_id}>
                  <polyline
                    fill="none"
                    stroke={color}
                    strokeWidth="2"
                    strokeLinejoin="round"
                    points={pts.map((p) => `${x(p.week)},${y(p.v)}`).join(" ")}
                  />
                  {pts.map((p) => (
                    <circle key={p.week} cx={x(p.week)} cy={y(p.v)} r="3" fill={color} />
                  ))}
                </g>
              );
            })}
          </svg>
          <p className="mb-2 text-xs text-slate-300">Week</p>
        </>
      ) : null}
      {multi ? (
        <fieldset className="mb-4">
          <legend className="mb-1 text-sm font-medium text-slate-200">Teams on the chart</legend>
          <ul className="grid grid-cols-1 gap-x-4 sm:grid-cols-2 lg:grid-cols-3">
            {teams.map((t) => (
              <li key={t.team_id}>
                <label className="flex min-h-11 items-center gap-2 text-sm text-slate-100">
                  <input
                    type="checkbox"
                    checked={!hidden.has(t.team_id)}
                    onChange={() => toggle(t.team_id)}
                    className="h-5 w-5 accent-amber-400"
                  />
                  <span aria-hidden="true" className="inline-block h-3 w-3 shrink-0 rounded-full" style={{ background: colorOf.get(t.team_id) }} />
                  <span className="min-w-0 truncate">{names[t.team_id] ?? `Team ${t.team_id}`}</span>
                </label>
              </li>
            ))}
          </ul>
        </fieldset>
      ) : null}
      <div
        role="region"
        aria-label={`${metricLabel} by week, table`}
        tabIndex={0}
        className="-mx-4 overflow-x-auto px-4 focus:outline-2 focus:outline-amber-400 sm:mx-0 sm:px-0"
      >
        <table className="w-full text-sm">
          <caption className="sr-only">{metricLabel} by week</caption>
          <thead className="text-left text-slate-300">
            <tr>
              <th scope="col" className="sticky left-0 bg-slate-900 py-1 pr-3">Manager</th>
              {entries.map((e) => (
                <th key={e.week} scope="col" className="px-2 py-1 text-right tabular-nums">
                  Wk {e.week}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {teams.map((t) => (
              <tr key={t.team_id} className="border-t border-slate-800">
                <th scope="row" className="sticky left-0 bg-slate-900 py-1.5 pr-3 text-left font-medium text-slate-100">
                  {names[t.team_id] ?? `Team ${t.team_id}`}
                </th>
                {entries.map((e) => {
                  const v = valueAt(e, t.team_id);
                  return (
                    <td key={e.week} className="px-2 py-1.5 text-right tabular-nums">
                      {v === null ? "–" : formatOdds(v)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
