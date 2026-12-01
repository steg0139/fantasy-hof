"use client";

import { useState } from "react";
import { Card, EmptyState } from "./Card";
import { formatScore } from "@/lib/format";
import { pairKey, type H2HSummary } from "@/lib/selectors";

export interface H2HManager {
  id: string;
  name: string;
}


export function H2HComparator({ managers, pairs }: { managers: H2HManager[]; pairs: Record<string, H2HSummary> }) {
  const [a, setA] = useState(managers[0]?.id ?? "");
  const [b, setB] = useState(managers[1]?.id ?? "");
  const nameOf = (id: string) => managers.find((m) => m.id === id)?.name ?? id;

  const summary = a && b && a !== b ? pairs[pairKey(a, b)] : undefined;
  // Stored summaries are oriented to the sorted key, so flip when A is the second id.
  const flip = summary ? summary.a !== a : false;
  const aWins = summary ? (flip ? summary.b_wins : summary.a_wins) : 0;
  const bWins = summary ? (flip ? summary.a_wins : summary.b_wins) : 0;
  const aPf = summary ? (flip ? summary.b_pf : summary.a_pf) : 0;
  const bPf = summary ? (flip ? summary.a_pf : summary.b_pf) : 0;

  const select = (id: string, value: string, set: (v: string) => void, label: string) => (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-slate-300">
        {label}
      </label>
      <select
        id={id}
        value={value}
        onChange={(e) => set(e.target.value)}
        className="min-h-10 rounded-md border border-slate-600 bg-slate-900 px-3 py-1.5 text-slate-100"
      >
        {managers.map((m) => (
          <option key={m.id} value={m.id}>
            {m.name}
          </option>
        ))}
      </select>
    </div>
  );

  return (
    <Card title="Head-to-head">
      <div className="mb-4 grid gap-3 sm:grid-cols-2">
        {select("h2h-a", a, setA, "Manager A")}
        {select("h2h-b", b, setB, "Manager B")}
      </div>
      {a === b ? (
        <EmptyState>Pick two different managers.</EmptyState>
      ) : !summary || summary.games.length === 0 ? (
        <EmptyState>
          {nameOf(a)} and {nameOf(b)} have never played each other.
        </EmptyState>
      ) : (
        <div aria-live="polite">
          <p className="text-lg font-semibold text-slate-100">
            {nameOf(a)} <span className="tabular-nums text-amber-300">{aWins}</span>
            {" – "}
            <span className="tabular-nums text-amber-300">{bWins}</span> {nameOf(b)}
            {summary.ties ? <span className="text-slate-300"> ({summary.ties} tied)</span> : null}
          </p>
          <p className="mb-3 text-sm text-slate-300">
            Points: {formatScore(aPf)} to {formatScore(bPf)} over {summary.games.length} games
          </p>
          <div className="max-h-72 overflow-auto rounded-lg border border-slate-800">
            <table className="w-full text-sm">
              <caption className="sr-only">
                Games between {nameOf(a)} and {nameOf(b)}
              </caption>
              <thead className="sticky top-0 bg-slate-900 text-left text-slate-300">
                <tr>
                  <th scope="col" className="px-3 py-2">Season</th>
                  <th scope="col" className="px-3 py-2">Week</th>
                  <th scope="col" className="px-3 py-2 text-right">{nameOf(a)}</th>
                  <th scope="col" className="px-3 py-2 text-right">{nameOf(b)}</th>
                </tr>
              </thead>
              <tbody>
                {summary.games.map((g) => {
                  const as = flip ? g.b_score : g.a_score;
                  const bs = flip ? g.a_score : g.b_score;
                  return (
                    <tr key={`${g.year}-${g.week}`} className="border-t border-slate-800">
                      <td className="px-3 py-1.5">{g.year}</td>
                      <td className="px-3 py-1.5">
                        {g.week}
                        {g.playoff ? " (playoff)" : ""}
                      </td>
                      <td className={`px-3 py-1.5 text-right tabular-nums ${as > bs ? "font-semibold text-amber-300" : ""}`}>
                        {formatScore(as)}
                        {as > bs ? " W" : ""}
                      </td>
                      <td className={`px-3 py-1.5 text-right tabular-nums ${bs > as ? "font-semibold text-amber-300" : ""}`}>
                        {formatScore(bs)}
                        {bs > as ? " W" : ""}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </Card>
  );
}
