import { Card, EmptyState, PageHeading } from "@/components/Card";
import { displayName, getRecordsFile } from "@/lib/data";
import { formatScore } from "@/lib/format";
import type { ReactNode } from "react";

export const metadata = { title: "Record Book | Fantasy Football Hall of Fame" };

interface Item {
  key: string;
  value: string;
  who: ReactNode;
  detail: string;
}

function RecordList({ title, items }: { title: string; items: Item[] }) {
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

const playoffTag = (p: boolean) => (p ? " (playoffs)" : "");

export default function RecordsPage() {
  const r = getRecordsFile().records;
  const week = (w: (typeof r.highest_week)[number]): Item => ({
    key: `${w.year}-${w.week}-${w.manager}`,
    value: formatScore(w.score),
    who: displayName(w.manager),
    detail: `${w.year} Week ${w.week} vs ${displayName(w.opponent)}${playoffTag(w.is_playoff)}`,
  });
  const game = (g: (typeof r.biggest_blowout)[number]): Item => ({
    key: `${g.year}-${g.week}-${g.winner}`,
    value: formatScore(g.margin),
    who: `${displayName(g.winner)} over ${displayName(g.loser)}`,
    detail: `${formatScore(g.winner_score)} to ${formatScore(g.loser_score)}, ${g.year} Week ${g.week}${playoffTag(g.is_playoff)}`,
  });
  return (
    <div className="space-y-6">
      <PageHeading title="Record Book" subtitle="Single-week and single-season bests, all weeks counted." />
      <div className="grid gap-6 lg:grid-cols-2">
        <RecordList title="Highest single week" items={r.highest_week.map(week)} />
        <RecordList title="Lowest single week" items={r.lowest_week.map(week)} />
        <RecordList title="Biggest blowout" items={r.biggest_blowout.map(game)} />
        <RecordList title="Closest game" items={r.closest_game.map(game)} />
        <RecordList
          title="Highest single-season PF"
          items={r.highest_season_pf.map((s) => ({
            key: `${s.year}-${s.manager}`,
            value: formatScore(s.pf),
            who: displayName(s.manager),
            detail: String(s.year),
          }))}
        />
      </div>
    </div>
  );
}
