"use client";

import { useState, type ReactNode } from "react";
import { Card, EmptyState } from "./Card";

export interface RecordItem {
  key: string;
  value: string;
  who: ReactNode;
  detail: string;
}
export interface RecordBookData {
  highest_week: RecordItem[];
  lowest_week: RecordItem[];
  biggest_blowout: RecordItem[];
  highest_season_pf: RecordItem[];
}
type Mode = "percent" | "raw";

function RecordList({ title, items }: { title: string; items: RecordItem[] }) {
  return (
    <Card title={title}>
      {items.length === 0 ? (
        <EmptyState>No records yet.</EmptyState>
      ) : (
        <ol className="divide-y divide-slate-800">
          {items.map((it, i) => (
            <li key={it.key} className="flex items-baseline gap-3 py-2">
              <span className="w-5 text-sm text-slate-400">{i + 1}</span>
              <span className="w-20 font-bold tabular-nums text-amber-300">{it.value}</span>
              <span className="flex-1">
                <span className="font-medium text-slate-100">{it.who}</span>
                <span className="block text-sm text-slate-300">{it.detail}</span>
              </span>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}

export function RecordBook({
  percent,
  raw,
  closest,
  initialMode = "percent",
}: {
  percent: RecordBookData;
  raw: RecordBookData;
  closest: RecordItem[];
  initialMode?: Mode;
}) {
  const [mode, setMode] = useState<Mode>(initialMode);
  const data = mode === "percent" ? percent : raw;
  const btn = (m: Mode, label: string) => (
    <button
      type="button"
      aria-pressed={mode === m}
      onClick={() => setMode(m)}
      className={`min-h-11 rounded-md px-4 text-sm font-medium ${
        mode === m ? "bg-amber-400 text-slate-950" : "text-slate-300 hover:bg-slate-800 hover:text-slate-100"
      }`}
    >
      {label}
    </button>
  );
  return (
    <div className="space-y-6">
      <div role="group" aria-label="Score view" className="inline-flex gap-1 rounded-lg border border-slate-800 p-1">
        {btn("percent", "Percent")}
        {btn("raw", "Raw")}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <RecordList title="Highest single week" items={data.highest_week} />
        <RecordList title="Lowest single week" items={data.lowest_week} />
        <RecordList title="Biggest blowout" items={data.biggest_blowout} />
        <RecordList title="Closest game" items={closest} />
        <RecordList title="Highest single-season PF" items={data.highest_season_pf} />
      </div>
    </div>
  );
}
