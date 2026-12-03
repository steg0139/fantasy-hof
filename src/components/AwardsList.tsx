import { ManagerLink } from "./ManagerLink";
import { formatScore } from "@/lib/format";
import type { AwardKey } from "@/lib/types";

export interface AwardRow {
  name: string;
  mid?: string;
  team_name: string;
  opponent_name: string;
  opponent_mid?: string;
  score: number;
  opponent_score: number;
}
export type AwardsRows = Record<AwardKey, AwardRow[]>;

export const AWARD_LABELS: { key: AwardKey; label: string; hint: string }[] = [
  { key: "high_score", label: "High score", hint: "Most points in the week" },
  { key: "low_score", label: "Low score", hint: "Fewest points in the week" },
  { key: "biggest_blowout", label: "Biggest blowout", hint: "Largest margin of victory" },
  { key: "closest_game", label: "Closest game", hint: "Smallest margin of victory" },
  { key: "most_points_in_loss", label: "Most points in a loss", hint: "Highest score by a loser" },
  { key: "fewest_points_in_win", label: "Fewest points in a win", hint: "Lowest score by a winner" },
];

/** The six awards of one week. Ties list every tied team. Uses h3, so place it under an h2. */
export function AwardsList({ awards }: { awards: AwardsRows }) {
  return (
    <ul className="grid gap-3 sm:grid-cols-2">
      {AWARD_LABELS.map(({ key, label, hint }) => (
        <li key={key} className="rounded-lg border border-slate-800 bg-slate-950/50 p-3">
          <h3 className="font-semibold text-amber-300">{label}</h3>
          <p className="mb-2 text-xs text-slate-400">{hint}</p>
          {awards[key].length === 0 ? (
            <p className="text-sm text-slate-300">No award this week.</p>
          ) : (
            <ul className="divide-y divide-slate-800">
              {awards[key].map((r) => (
                <li key={`${r.name}|${r.opponent_name}`} className="py-1.5">
                  <p className="break-words font-medium text-slate-100">
                    <ManagerLink id={r.mid} name={r.name} /> <span className="font-normal text-slate-300">· {r.team_name}</span>
                  </p>
                  <p className="text-sm tabular-nums text-slate-300">
                    {formatScore(r.score)} vs <ManagerLink id={r.opponent_mid} name={r.opponent_name} /> {formatScore(r.opponent_score)}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </li>
      ))}
    </ul>
  );
}
