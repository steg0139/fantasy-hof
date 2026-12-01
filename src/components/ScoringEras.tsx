import { Card } from "./Card";
import { formatScore } from "@/lib/format";
import { formatSpan, scoringChanges } from "@/lib/scoring";
import type { Season, SeasonLevel } from "@/lib/types";

export function ScoringEras({ seasons, levels }: { seasons: Season[]; levels: SeasonLevel[] }) {
  const changes = scoringChanges(seasons);
  return (
    <Card title="Scoring eras">
      <p className="mb-3 text-sm text-slate-300">
        League scoring changed over the years, so raw scores are not comparable across seasons. Points per stat that
        changed:
      </p>
      <ul className="divide-y divide-slate-800">
        {changes.map((c) => (
          <li key={c.statId} className="py-2">
            <span className="font-medium text-slate-100">{c.label}</span>
            <span className="block text-sm tabular-nums text-slate-300">{c.spans.map(formatSpan).join(", ")}</span>
          </li>
        ))}
      </ul>
      <h3 className="mb-1 mt-4 font-semibold text-slate-100">Average weekly team score</h3>
      <ul className="grid grid-cols-2 gap-x-4 text-sm tabular-nums text-slate-300 sm:grid-cols-3">
        {levels.map((l) => (
          <li key={l.year}>
            {l.year}: {formatScore(l.avg_weekly_score)}
          </li>
        ))}
      </ul>
    </Card>
  );
}
