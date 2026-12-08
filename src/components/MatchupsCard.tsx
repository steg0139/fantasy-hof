import { ManagerLink } from "./ManagerLink";
import { displayName } from "@/lib/data";
import { formatScore, formatUpdated } from "@/lib/format";
import type { ScoreboardFile, ScoreboardMatchup, ScoreboardSide } from "@/lib/types";
import { Badge } from "./Badge";
import { Card } from "./Card";

const STATUS_LABEL = { final: "Final", in_progress: "In progress", scheduled: "Not started" } as const;

function Side({ side, state }: { side: ScoreboardSide; state: "leading" | "won" | "tied" | "none" }) {
  const note = state === "leading" ? "Leading" : state === "won" ? "Won" : state === "tied" ? "Tied" : "";
  return (
    <div className="flex items-center justify-between gap-3 py-2">
      <div className="min-w-0">
        <p className={`break-words ${state === "leading" || state === "won" ? "font-semibold text-slate-50" : "text-slate-200"}`}>
          <ManagerLink id={side.manager} />
        </p>
        <p className="break-words text-sm text-slate-300">{side.team_name}</p>
      </div>
      <div className="shrink-0 text-right">
        <p className="text-xl font-bold tabular-nums text-slate-100">{formatScore(side.score)}</p>
        {note ? <p className="text-xs font-semibold uppercase tracking-wide text-amber-300">{note}</p> : null}
      </div>
    </div>
  );
}

function sideStates(m: ScoreboardMatchup): ["leading" | "won" | "tied" | "none", "leading" | "won" | "tied" | "none"] {
  if (m.status === "scheduled") return ["none", "none"];
  if (m.home.score === m.away.score) return ["tied", "tied"];
  const lead = m.status === "final" ? "won" : "leading";
  return m.home.score > m.away.score ? [lead, "none"] : ["none", lead];
}

export function MatchupsCard({ board, updatedAt }: { board: ScoreboardFile; updatedAt: string }) {
  return (
    <Card title="This week's matchups">
      <p className="mb-3 text-sm text-slate-300">
        Week {board.week} · Updated <time dateTime={updatedAt}>{formatUpdated(updatedAt)}</time>
      </p>
      <ul className="divide-y divide-slate-800">
        {board.matchups.map((m) => {
          const [homeState, awayState] = sideStates(m);
          return (
            <li key={m.home.team_id} className="py-3 first:pt-0 last:pb-0">
              <h3 className="sr-only">
                {displayName(m.home.manager)} vs {displayName(m.away.manager)}
              </h3>
              <div className="mb-2">
                <Badge tone={m.status === "final" ? "gold" : "info"}>{STATUS_LABEL[m.status]}</Badge>
              </div>
              <div className="divide-y divide-slate-800 rounded-lg bg-slate-950/50 px-3 py-1">
                <Side side={m.home} state={homeState} />
                <Side side={m.away} state={awayState} />
              </div>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
